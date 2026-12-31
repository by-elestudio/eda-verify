#!/usr/bin/env python3
"""Read-only impedance audit of supplied, ordered PCB objects. Never creates a route."""
import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict
from decimal import Decimal as D, DecimalException, getcontext
from pathlib import Path

getcontext().prec = 40
ZERO = D(0)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, f"duplicate JSON key {k}")
        result[k] = v
    return result


def load(path):
    raw = Path(path).read_bytes()
    obj = json.loads(raw.decode("utf-8-sig"), parse_float=D, parse_int=D,
                     object_pairs_hook=unique, parse_constant=lambda x: need(False, x))
    need(isinstance(obj, dict), "expected JSON object")
    return obj, hashlib.sha256(raw).hexdigest()


def text(s):
    return isinstance(s, str) and bool(s.strip())


def names(xs, size=None, distinct=False):
    need(isinstance(xs, list) and xs and all(text(x) for x in xs), "invalid names")
    need(size is None or size == len(xs), f"expected {size} names")
    need(not distinct or len(xs) == len(set(xs)), "duplicate name")
    return xs


def number(x, positive=True):
    need(isinstance(x, D) and x.is_finite() and abs(x) < D("1e12")
         and x.as_tuple().exponent >= -18 and (not positive or x > 0), f"invalid number {x}")
    return x


def seq(xs, count, positive=True):
    need(isinstance(xs, list) and len(xs) == count, f"expected {count} numbers")
    return tuple(number(x, positive) for x in xs)


def interval(xs, nominal):
    lo, hi = seq(xs, 2)
    need(lo <= nominal <= hi, "nominal outside declared interval")
    return lo, hi


def dump(value):
    def convert(x):
        if isinstance(x, D):
            return float(x)
        raise TypeError(type(x).__name__)
    return json.dumps(value, ensure_ascii=False, allow_nan=False, default=convert, indent=2)


def profiles(rules, layers):
    """Exact design geometry only. Never interpolate across widths or environments."""
    sections, library, by_id = rules["sections"], {}, {}
    for sid, s in sections.items():
        refs = names(s["refs"], distinct=True)
        need(text(sid) and s["layer"] in layers and text(s["details"]) and text(s["source"]),
             f"section {sid}: missing stack/evidence")
        for ref in refs:
            layer, _, net = ref.partition(":")
            need(layer in layers and layer != s["layer"] and text(net), f"{sid}: bad reference")
    for pid, p in rules["profiles"].items():
        sid, method = p["section"], p["method"]
        need(text(pid) and sid in sections and text(p["source"]), f"bad profile {pid}")
        s = sections[sid]
        n = len(p["widths"])
        need(n in (1, 2) and ("gap" in p) == (n == 2), f"{pid}: gap only for differential")
        widths = seq(p["widths"], n)
        key = (sid, widths, number(p["gap"]) if n == 2 else None)
        need(key not in library, f"ambiguous duplicate cross-section {pid}")
        if method == "microstrip":
            need(n == 1 and s.get("structure") == "bare_isolated_microstrip"
                 and len(s["refs"]) == 1 and s["layer"] in (layers[0], layers[-1])
                 and "ohm" not in p and "window" not in p, f"{pid}: invalid analytic model")
            h, t, er, w = (number(p[k]) for k in ("h", "t", "er", "finished_width"))
            ratio = D("5.98") * h / (D("0.8") * w + t)
            need(er > 1 and ratio > 1, f"{pid}: invalid microstrip parameters")
            z = D(87) / (er + D("1.41")).sqrt() * D(str(math.log(float(ratio))))
            need(z > 0, f"{pid}: nonphysical approximation")
        else:
            need(method in ("solver", "fab", "example"), f"unsupported model {method}")
            z = number(p["ohm"])
        window = None
        if "window" in p:
            need(text(p.get("window_source")), f"{pid}: missing process evidence")
            window = interval(p["window"], z)
        result = dict(id=pid, method=method, ohm=z, source=p["source"], window=window,
                      window_source=p.get("window_source"))
        library[key] = by_id[pid] = result
    return library, by_id


def minus(b, a):
    return b[0] - a[0], b[1] - a[1]


def cross(v, w):
    return v[0]*w[1] - v[1]*w[0]


def dot(v, w):
    return v[0]*w[0] + v[1]*w[1]


def state(fail, missing):
    return "failure" if fail else "unverified" if missing else "within_model"


class Audit:
    def __init__(self, rules, board, mapping):
        self.r, self.b, self.m = rules, board, mapping
        binding = board["binding"]
        for k in ("project_id", "board_id", "variant", "revision", "frame", "stack_id"):
            need(text(binding[k]), f"missing {k}")
        need(binding == rules["binding"], "board, frame, stack, layers or revision mismatch")
        self.layers = names(binding["layers"], distinct=True)
        need(len(self.layers) >= 2, "need at least two physical copper layers")
        need(text(board["snapshot_id"]) and board["source"] in ("eda", "export", "demo"),
             "need a PCB readback, independent export or labelled demo")
        need(board["unit"] in ("mm", "mil"), "expected mm or mil")
        self.scale = D("0.0254") if board["unit"] == "mil" else D(1)
        self.lib, self.by_id = profiles(rules, self.layers)
        self.demo = board["source"] == "demo" or rules.get("demo") is True
        need(self.demo or not any(p["method"] == "example" for p in self.by_id.values()),
             "example values cannot be applied to a real board")
        self.objects, self.pads = board["objects"], board["pads"]
        need(isinstance(self.objects, dict) and isinstance(self.pads, dict), "bad object inventory")
        need(isinstance(board["incomplete"], list) and all(text(s) for s in board["incomplete"]),
             "incomplete must be an array of evidence gaps")
        self.gaps = list(board["incomplete"])
        self.used, self.pins = defaultdict(list), set()
        self.copper_ok = (mapping.get("copper_current") is True and text(mapping.get("copper_id"))
                          and mapping.get("copper_id") == board.get("copper_id"))
        self.roundoff = rules.get("representation_decimals")
        if self.roundoff is not None:
            need(number(self.roundoff) in range(10, 16) and text(rules.get("representation_source")),
                 "only documented decimal representation precision (10..15 places in mm)")
            self.roundoff = D(1).scaleb(-int(self.roundoff))
        if not self.copper_ok:
            self.gaps.append("missing or stale final copper evidence")
        need(isinstance(mapping["areas"], dict) and isinstance(mapping["paths"], dict),
             "invalid review tables")
        need(isinstance(rules["paths"], dict) and rules["paths"], "empty scope")
        need(not set(mapping["paths"]).difference(rules["paths"]), "unexpected path in review")
        self.nets = set(names(board["nets"], distinct=True))
        checked = set()
        for key, pad in self.pads.items():
            need(text(key) and text(pad["id"]) and pad["id"] not in checked, "duplicate pad ID")
            checked.add(pad["id"])
            need(pad["net"] in self.nets, f"pad {key} outside readback scope")
        for oid, obj in self.objects.items():
            need(text(oid) and obj["net"] in self.nets and text(obj["kind"]),
                 f"object {oid} outside readback scope")

    def mm(self, x):
        return number(x) * self.scale

    def match_value(self, x):
        return x.quantize(self.roundoff) if self.roundoff and x is not None else x

    def xy(self, pt):
        return tuple(x * self.scale for x in seq(pt, 2, False))

    def pad(self, key, net, gaps, failures):
        p = self.pads.get(key)
        if not p:
            gaps.append("missing endpoint " + key)
            return None
        self.pins.add(key)
        if p["net"] != net:
            failures.append("endpoint net mismatch " + key)
            return None
        if p.get("layer") not in self.layers:
            gaps.append("unverified endpoint layer " + key)
            return None
        return self.xy(p["at"]), p["layer"]

    def area(self, row, layer, gaps):
        if not self.copper_ok:
            gaps.append("missing or stale final copper evidence")
            return None
        area = self.m["areas"].get(row.get("area"))
        if not area or not text(area.get("evidence")):
            gaps.append("missing environment evidence")
            return None
        sid = area.get("section")
        section = self.r["sections"].get(sid)
        if not section or section["layer"] != layer or area.get("refs") != section["refs"]:
            gaps.append("section layer/reference mismatch")
            return None
        if area.get("reference") != "continuous":
            gaps.append("reference gap or unknown return")
            return None
        return sid

    def path(self, label, rule):
        nets = names(rule["nets"], distinct=True)
        n = len(nets)
        need(n in (1, 2), "one single net or a P/N pair expected")
        starts, ends = (names(rule[k], n, True) for k in ("start", "end"))
        need(not set(starts).intersection(ends), "ambiguous endpoints")
        failures, gaps, records, steps, events = [], [], [], [], []
        limits = None
        if text(rule.get("basis")) and rule.get("target") is not None and "limits" in rule:
            limits = interval(rule["limits"], number(rule["target"]))
        else:
            gaps.append("missing target, limits or basis")
        allowed = rule.get("allowed", [])
        if allowed:
            names(allowed, distinct=True)
            need(all(k in self.by_id for k in allowed), "unknown approved profile")
        else:
            gaps.append("no approved profiles")
        if not set(nets) <= self.nets:
            gaps.append("net absent from readback")
        here = [self.pad(k, net, gaps, failures) for k, net in zip(starts, nets)]
        goal = [self.pad(k, net, gaps, failures) for k, net in zip(ends, nets)]
        rows = self.m["paths"].get(label, [])
        need(isinstance(rows, list), "expected ordered rows")
        if not rows:
            gaps.append("missing or unrouted path")
        lengths, modelled, outside = [ZERO]*n, ZERO, ZERO
        zs, margins, width_changes, gap_changes, all_changes = [], [], 0, 0, 0
        previous_widths = None
        prior = None
        process_fail = process_missing = approximate = False
        for index, row in enumerate(rows):
            ids = row["ids"]
            need(isinstance(ids, list) and len(ids) == n and any(ids), f"{label}: invalid IDs")
            need(all(x is None or text(x) for x in ids), "bad object ID")
            parts = row.get("parts", [None]*n)
            need(isinstance(parts, list) and len(parts) == n, "one part per lane")
            row_gaps, row_fail, lines, kinds = [], [], [], []
            rec = dict(index=index, ids=ids, at_mm=lengths[0], area=row.get("area"),
                       event=row.get("event"), planned=row.get("planned"), gaps=row_gaps,
                       failures=row_fail, vias=[], parts=parts, has_limits=limits is not None)
            records.append(rec)
            for i, oid in enumerate(ids):
                if oid is None:
                    row_gaps.append("unpaired interval")
                    continue
                obj = self.objects.get(oid)
                if not obj:
                    row_gaps.append("absent object " + oid)
                    here[i] = None
                    continue
                left, right = ZERO, D(1)
                if parts[i] is not None:
                    left, right = seq(parts[i], 2, False)
                    need(obj["kind"] == "line" and ZERO <= left < right <= 1, "invalid line interval")
                self.used[oid].append((left, right))
                if obj["net"] != nets[i]:
                    row_fail.append("net or polarity mismatch " + oid)
                    here[i] = None
                    continue
                kind = obj["kind"]
                kinds.append(kind)
                if kind == "via":
                    at, to, span = self.xy(obj["at"]), row.get("to"), obj.get("span")
                    rec["vias"].append(dict(lane=i, at=at, entry=here[i][1] if here[i] else None,
                                            to=to, span=span, diameter=self.mm(obj["diameter"]),
                                            drill=self.mm(obj["drill"])))
                    need(self.mm(obj["diameter"]) > self.mm(obj["drill"]), "invalid via geometry")
                    if not here[i] or here[i][0] != at or to not in self.layers or to == here[i][1]:
                        row_gaps.append("check via location / entry / exit " + oid)
                    elif not span:
                        row_gaps.append("unknown physical span " + oid)
                    else:
                        lo, hi = sorted(self.layers.index(x) for x in names(span, 2, True))
                        if not all(lo <= self.layers.index(x) <= hi for x in (here[i][1], to)):
                            row_fail.append("via does not span both layers " + oid)
                    here[i] = (at, to) if to in self.layers else None
                    continue
                if kind != "line":
                    row_gaps.append("complex object, separate extraction required " + oid)
                    here[i] = None
                    continue
                a, b, layer = self.xy(obj["a"]), self.xy(obj["b"]), obj["layer"]
                need(a != b, "zero length " + oid)
                if parts[i] is not None:
                    v = minus(b, a)
                    a, b = [tuple(pos+f*delta for pos,delta in zip(a,v)) for f in (left,right)]
                if here[i] == (b, layer):
                    a, b = b, a
                if layer not in self.layers or here[i] != (a, layer):
                    row_gaps.append("check ordered copper contact/layer " + oid)
                here[i] = (b, layer) if layer in self.layers else None
                v = minus(b, a)
                length = dot(v, v).sqrt()
                lines.append(dict(lane=i, a=a, b=b, layer=layer, width=self.mm(obj["width"]),
                                  mm=length, vector=v))
                lengths[i] += length
            rec.update(end_mm=lengths[0], lines=lines)
            if len(lines) != n or row.get("event"):
                rec["event"] = row.get("event") or ("via" if "via" in kinds else "unmodelled")
                events.append(index)
                prior = None
                continue
            line = lines[0]
            layer, v = line["layer"], line["vector"]
            widths = tuple(t["width"] for t in lines)
            if previous_widths and previous_widths != widths:
                all_changes += 1
            previous_widths = widths
            rec.update(layer=layer, widths=widths)
            gap = None
            if n == 2:
                other = lines[1]
                sep = minus(other["a"], line["a"])
                if other["layer"] != layer or other["vector"] != v or dot(v, sep) != 0:
                    row_gaps.append("not aligned identical-extent parallel P/N; split or extract")
                else:
                    gap = abs(cross(v, sep)) / line["mm"] - sum(widths)/2
                    rec["gap"] = gap
                    if gap <= 0:
                        row_fail.append("P/N copper touches or overlaps")
            sid = self.area(row, layer, row_gaps)
            rec["section"] = sid
            measured = tuple(self.match_value(w) for w in widths)
            measured_gap = self.match_value(gap)
            model = self.lib.get((sid, measured, measured_gap))
            if row.get("planned") is not None:
                spec = self.r["profiles"][row["planned"]]
                expected_layer = self.r["sections"][spec["section"]]["layer"]
                if (list(measured) != spec["widths"] or layer != expected_layer
                        or (gap is not None and measured_gap != spec.get("gap"))
                        or (sid and sid != spec["section"])):
                    row_fail.append("actual profile differs from plan")
            if prior:
                if prior["widths"] != widths:
                    width_changes += 1
                    rec["width_change"] = True
                if n == 2 and gap is not None and prior.get("gap") is not None and gap != prior["gap"]:
                    gap_changes += 1
                prev = prior["lines"][0]["vector"]
                if cross(prev, v) or dot(prev, v) <= 0:
                    rec["boundary"] = "bend"
                    if not cross(prev, v):
                        row_gaps.append("backtracking copper; review geometry")
                elif sid != prior["section"]:
                    rec["boundary"] = "environment"
                if rec.get("boundary"):
                    events.append(index)
            if not model:
                if sid and not row_gaps:
                    row_gaps.append("no exact profile for observed geometry")
                    if allowed and rule.get("approved_geometry_complete") is True:
                        row_fail.append("outside the confirmed geometry list")
            elif not row_gaps:
                pid, z, window = model["id"], model["ohm"], model["window"]
                rec.update(profile=pid, ohm=z, method=model["method"], window=window)
                if allowed and pid not in allowed:
                    row_fail.append("unapproved profile " + pid)
                modelled += line["mm"]
                zs.append(z)
                rough = model["method"] == "microstrip"
                approximate |= rough
                if limits:
                    lo, hi = limits
                    margins.append((z-lo, hi-z))
                    if not (lo <= z <= hi):
                        outside += line["mm"]
                        rec["out_of_band"] = True
                        if not rough:
                            row_fail.append("nominal outside limits")
                    if window and (window[0] < lo or window[1] > hi):
                        process_fail = True
                        row_fail.append("process range exceeds limits")
                process_missing |= not window
                if prior and "ohm" in prior and not rec.get("boundary"):
                    before = prior["ohm"]
                    if before != z:
                        steps.append(dict(index=index, at_mm=rec["at_mm"], before=before,
                                          after=z, delta=z-before, gamma=(z-before)/(z+before)))
            prior = rec
        for now, end, key in zip(here, goal, ends):
            if end is None or now != end:
                gaps.append("check endpoint contact " + key)
        if not zs:
            gaps.append("no modelled uniform interval")
        if any(r.get("event") and r["lines"] for r in records):
            gaps.append("unmodelled planar interval")
        if approximate:
            gaps.append("analytic trend only; check with fabricator/solver")
        for rec in records:
            prefix = f'row {rec["index"]}: '
            gaps.extend(prefix + s for s in rec["gaps"])
            failures.extend(prefix + s for s in rec["failures"])
        extrema = [min(zs), max(zs)] if zs else None
        return dict(path=label, nets=nets, start=starts, end=ends, target=rule.get("target"),
                    limits=limits, basis=rule.get("basis"), planar_mm=lengths,
                    estimated_mm=modelled, out_of_band_mm=outside, extrema=extrema,
                    spread_ohm=max(zs)-min(zs) if zs else None,
                    margin_ohm=[min(m) for m in zip(*margins)] if margins else None,
                    width_changes=width_changes, all_width_changes=all_changes, gap_changes=gap_changes,
                    steps=steps, max_step=max(steps, key=lambda s: abs(s["delta"]), default=None),
                    event_rows=events, records=records, failures=failures, gaps=gaps,
                    nominal=state(any("nominal outside" in f for f in failures), gaps or not self.copper_ok),
                    process=state(process_fail, gaps or process_missing or not self.copper_ok),
                    subset=state(failures, gaps or not self.copper_ok))

    def run(self):
        paths = [self.path(k, r) for k, r in self.r["paths"].items()]
        seen = set(self.used)
        unassigned = sorted(set(self.objects) - seen)
        extra_pads = sorted(set(self.pads) - self.pins)
        repeated, partial = set(), set()
        for oid, parts in self.used.items():
            cursor = ZERO
            for start, stop in sorted(parts):
                if start < cursor:
                    repeated.add(oid)
                if start > cursor:
                    partial.add(oid)
                cursor = max(cursor, stop)
            if cursor < 1:
                partial.add(oid)
        extra_nets = sorted(self.nets - {n for p in paths for n in p["nets"]})
        if unassigned or repeated or partial or extra_pads or extra_nets:
            self.gaps.append("reconcile unmapped or reused objects, pads and nets")
        subset = state(any(p["failures"] for p in paths), self.gaps or any(p["gaps"] for p in paths))
        return dict(binding=self.b["binding"], snapshot_id=self.b["snapshot_id"],
                    source=self.b["source"], demo=self.demo, copper_id=self.m.get("copper_id"),
                    profiles=self.by_id, paths=paths, scope_gaps=self.gaps, subset=subset,
                    path_count=len(paths), paths_with_estimates=sum(bool(p["extrema"]) for p in paths),
                    objects_total=len(self.objects), objects_named=len(seen & set(self.objects)),
                    unassigned=unassigned, repeated=sorted(repeated), partial=sorted(partial),
                    extra_pads=extra_pads, extra_nets=extra_nets,
                    not_verified=["input provenance", "scope completeness outside supplied lists",
                                  "actual return copper", "pad/via/bend transitions", "timing, SI, DRC",
                                  "manufacturing and measurements"])


def write_new(path, data):
    with Path(path).open("x", encoding="utf-8", newline="\n") as f:
        f.write(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("rules")
    ap.add_argument("board")
    ap.add_argument("mapping", nargs="?")
    ap.add_argument("--fingerprints", action="store_true")
    ap.add_argument("--html", help="new offline report file")
    ap.add_argument("--json", help="new detail file instead of stdout")
    args = ap.parse_args()
    rules, rh = load(args.rules)
    board, bh = load(args.board)
    keys = dict(rules_sha256=rh, board_sha256=bh)
    if args.fingerprints:
        need(not (args.mapping or args.html or args.json), "fingerprints only")
        print(dump(keys))
        return 0
    need(args.mapping, "need review mapping or --fingerprints")
    mapping, mh = load(args.mapping)
    need(all(mapping.get(k) == v for k,v in keys.items()), "review is stale: board/rules digest mismatch")
    result = Audit(rules, board, mapping).run()
    result.update(keys, mapping_sha256=mh)
    data = dump(result)
    for path in [args.html, args.json]:
        if path:
            need(not Path(path).exists(), f"refuse overwrite {path}")
    if args.html:
        need(not args.json or Path(args.html).resolve() != Path(args.json).resolve(), "distinct outputs")
        template = Path(__file__).resolve().parents[1] / "assets" / "impedance-review.html"
        html = template.read_text(encoding="utf-8")
        need(html.count("%%PAYLOAD%%") == 1, "invalid report template")
        write_new(args.html, html.replace("%%PAYLOAD%%", data.replace("<", "\\u003c")))
    if args.json:
        write_new(args.json, data + "\n")
        print(dump({k:result[k] for k in ("demo","subset","path_count","paths_with_estimates",
                                          "objects_total","objects_named","scope_gaps")}))
    else:
        print(data)
    return {"within_model":0, "failure":1, "unverified":3}[result["subset"]]


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError, TypeError, IndexError, AttributeError,
            DecimalException, OverflowError) as error:
        print("input/output error:", error, file=sys.stderr)
        sys.exit(2)
