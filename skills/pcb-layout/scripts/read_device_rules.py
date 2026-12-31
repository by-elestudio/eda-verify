#!/usr/bin/env python3
"""Read local PCB constraints. No network, document execution, EDA access or edits."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

PHASES = ("placement", "routing", "dfm", "review")
LEVELS = ("required", "forbidden", "preferred", "advisory", "unknown")
STATES = ("applies", "excluded", "unknown", "conflict")
BOARD = "project_id board_id variant revision bom_id netlist_id stack_id process_id"
PART = "maker mpn package device_rev"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def text(s):
    return isinstance(s, str) and s and s == s.strip()


def unique(pairs):
    obj = dict(pairs)
    require(len(pairs) == len(obj), "Duplicate JSON key")
    return obj


def load(p):
    raw = p.read_bytes()
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                      parse_constant=lambda s: require(False, "Nonfinite " + s))
    return data, hashlib.sha256(raw).hexdigest()


def mapping(obj):
    require(isinstance(obj, dict) and all(text(k) for k in obj), "Invalid object or ID")
    return obj


def fields(obj, names):
    require(all(text(mapping(obj).get(k)) for k in names.split()), "Expected fields: " + names)


def strings(items):
    require(isinstance(items, list) and all(text(s) for s in items)
            and len(items) == len(set(items)), "Expected unique nonempty strings")
    return items


def identity(item, dev):
    return {**{k: dev[k] for k in PART.split()},
            **{k: item[k] for k in ("footprint_id", "mode")}}


def select(db, ctx, ref, phase=None, pin=None, net=None):
    require(text(ref) and all(v is None or text(v) for v in (pin, net)),
            "Empty or whitespace-padded ID")
    require(db["format"] == "pcb-device-rules/1" and db["source"] in ("project", "demo"),
            "Unsupported library format/source")
    fields(db["binding"], BOARD)
    item = mapping(db["instances"])[ref]
    fields(item, "device footprint_id mode")
    dev = mapping(db["devices"])[item["device"]]
    fields(dev, PART)
    ids = strings(dev["documents"])
    require(ids, "Missing device sources")
    docs = {k: mapping(db["documents"])[k] for k in ids}
    warnings, stale, rows = [], [], []
    for doc_id, doc in docs.items():
        fields(doc, "title revision reference coverage")
        warnings.extend(doc_id + ": " + s for s in strings(doc["gaps"]))
    ident = identity(item, dev)
    if ctx is None:
        warnings.append("No independent context. Candidates only.")
    else:
        fields(ctx["binding"], BOARD)
        if ctx["source"] != db["source"]:
            stale.append("source")
        for key in sorted(set(ctx["binding"]) | set(db["binding"])):
            if key not in ctx["binding"] or key not in db["binding"] or ctx["binding"][key] != db["binding"][key]:
                stale.append("board: " + key)
        current = mapping(ctx["instances"]).get(ref)
        if current is None:
            stale.append("instance: " + ref)
        else:
            for key, value in ident.items():
                if mapping(current).get(key) != value:
                    stale.append("instance: " + ref + "." + key)
        revisions = mapping(ctx["documents"])
        for key, doc in docs.items():
            if revisions.get(key) != doc["revision"]:
                stale.append("document: " + key)
    rules, assigned = mapping(dev["rules"]), mapping(item["bindings"])
    require(set(assigned) <= set(rules), "Binding refers to an absent rule")
    require(rules, "Empty rule library")
    for key, rule in rules.items():
        fields(rule, "level when subject rule check")
        relevant = strings(rule["phase"])
        require(relevant and set(relevant) <= set(PHASES) and rule["level"] in LEVELS,
                "Invalid phase/level: " + key)
        loc = mapping(rule["at"])
        require(loc and set(loc) <= set(docs) and all(text(v) for v in loc.values()),
                "Missing document or location: " + key)
        link = assigned.get(key, {"state": "unknown", "pins": [], "nets": [],
                                  "evidence": "No instance binding"})
        fields(link, "state evidence")
        require(link["state"] in STATES, "Invalid state: " + key)
        pins, nets = strings(link["pins"]), strings(link["nets"])
        unresolved = link["state"] in ("conflict", "unknown") or rule["level"] == "unknown"
        if unresolved:
            warnings.append(key + ": unresolved")
        # Pending applicability and conflicting evidence must survive scope filters.
        outside = ((phase is not None and phase not in relevant) or
                   (pin is not None and bool(pins) and pin not in pins) or
                   (net is not None and bool(nets) and net not in nets))
        if outside and not unresolved:
            continue
        match = "specific"
        if outside:
            match = "pending_elsewhere"
        elif (pin is not None and not pins) or (net is not None and not nets):
            match = "general"
        elif pin is not None and net is not None and len(pins) > 1 and len(nets) > 1:
            match = "pair_unverified"
            warnings.append(key + ": verify the pin/net pairing in a multi-endpoint record")
        elif pin is None and net is None:
            match = "unfiltered"
        rows.append({"id": key, "match": match, "rule": rule, "binding_record": link})
    if not rows:
        warnings.append("No matching records. This does not imply no constraints.")
    if (pin is not None or net is not None) and not any(
            row["match"] == "specific" and row["binding_record"]["state"] == "applies"
            and row["rule"]["level"] != "unknown" for row in rows):
        warnings.append("No applicable object-specific record. Verify the requested pin/net.")
    selected = [] if stale else rows
    return {"source": db["source"], "ref": ref, "part": ident, "binding": db["binding"],
            "documents": docs, "not_current": stale, "gaps": warnings,
            "filters": {"phase": phase, "pin": pin, "net": net},
            "all_rule_count": len(rules), "filtered_count": len(rows), "selected_count": len(selected),
            "match_counts": {k: sum(row["match"] == k for row in selected)
                             for k in ("specific", "general", "pair_unverified", "pending_elsewhere", "unfiltered")},
            "candidates": selected,
            "scope": "Read-only index. Verify sources, coverage, conditions and live objects separately."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("--ref", required=True)
    parser.add_argument("--context", type=Path)
    parser.add_argument("--phase", choices=PHASES)
    parser.add_argument("--pin")
    parser.add_argument("--net")
    a = parser.parse_args()
    try:
        db, sha = load(a.library)
        ctx, actual = load(a.context) if a.context else (None, None)
        require(not a.context or isinstance(ctx, dict), "Invalid context")
        report = select(db, ctx, a.ref, a.phase, a.pin, a.net)
        report.update(library_sha256=sha, context_sha256=actual)
        print(json.dumps(report, ensure_ascii=True, indent=2, allow_nan=False))
        return 3 if report["not_current"] or report["gaps"] else 0
    except (KeyError, ValueError, TypeError, OSError, RecursionError) as err:
        print("Invalid input or unknown reference: " + str(err), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
