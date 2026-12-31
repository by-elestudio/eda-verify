#!/usr/bin/env python3
"""Screen explicitly ordered, already drawn PCB lines. No route generation or EDA calls."""
import argparse
import math
import sys
from decimal import Decimal as D, DecimalException
from pathlib import Path

from check_impedance import cross, dot, dump, load, minus, names, need, number, seq, text


def exact(obj, required, optional=""):
    keys = set(required.split())
    need(isinstance(obj, dict) and keys <= obj.keys() <= keys | set(optional.split()),
         "expected " + required + " (optional: " + optional + ")")


def inspect(board, digest, spec):
    exact(spec, "snapshot_id board_sha256 scope runs pins")
    need(text(spec["scope"]) and text(board["snapshot_id"]) and
         (board["snapshot_id"], digest) == (spec["snapshot_id"], spec["board_sha256"]),
         "scope, snapshot or board digest mismatch")
    need(board["source"] in ("eda", "export", "demo") and board["unit"] in ("mm", "mil"),
         "invalid readback source or unit")
    binding = board["binding"]
    for key in ("board_id", "project_id", "variant", "revision", "frame", "stack_id"):
        need(text(binding[key]), "missing " + key)
    layers = names(binding["layers"], distinct=True)
    nets = names(board["nets"], distinct=True)
    scale = D("0.0254") if board["unit"] == "mil" else D(1)
    objects, pads = board["objects"], board["pads"]
    runs, pins = spec["runs"], spec["pins"]
    for m in (runs, pins, objects, pads):
        need(isinstance(m, dict) and all(text(k) and isinstance(v, dict) for k, v in m.items()),
             "bad ID inventory")
    need(runs or pins, "empty inspection")
    need(isinstance(board["incomplete"], list) and all(text(x) for x in board["incomplete"]),
         "invalid acquisition warnings")
    gaps = list(board["incomplete"])
    review, failures, used, checked, traces = [], [], set(), {}, {}
    ends = {}
    for oid, obj in objects.items():
        if obj["kind"] == "line":
            for end in ("a", "b"):
                point = seq(obj[end], 2, False)
                ends.setdefault((obj["net"], obj["layer"], point), set()).add(oid)

    def xy(coords):
        return [v * scale for v in coords]

    def get_line(oid, net, layer):
        obj = objects[oid]
        need(net in nets and layer in layers and obj["kind"] == "line" and
             (obj["net"], obj["layer"]) == (net, layer), "not a line on this net/layer: " + oid)
        a, b = seq(obj["a"], 2, False), seq(obj["b"], 2, False)
        need(a != b, "zero length: " + oid)
        used.add(oid)
        return a, b, number(obj["width"]) * scale

    for rid, run in runs.items():
        exact(run, "net layer start end ids")
        start, end = (seq(run[k], 2, False) for k in ("start", "end"))
        net, layer = run["net"], run["layer"]
        need(text(net) and text(layer), "invalid run " + rid)
        cursor, chord = start, minus(end, start)
        pieces, events, opposite = [], [], []
        prev, last_w, last_sign = None, None, 0
        lengths = []
        if start == end:
            review.append(rid + ": closed chain")
        for oid in names(run["ids"], distinct=True):
            a, b, width = get_line(oid, net, layer)
            need(cursor in (a, b), "verify line order/contact at " + oid)
            nxt = b if cursor == a else a
            v = minus(nxt, cursor)
            length = math.hypot(*v) * float(scale)
            lengths.append(length)
            pieces.append(dict(id=oid, start_mm=xy(cursor), end_mm=xy(nxt),
                               width_mm=width, length_mm=length))
            if dot(v, chord) < 0:
                opposite.append(oid)
            if prev is not None:
                at = dict(before=pieces[-2]["id"], after=oid, xy_mm=xy(cursor))
                prod, det = dot(prev, v), cross(prev, v)
                if det or prod < 0:
                    angle = math.degrees(math.atan2(float(abs(det)), float(prod)))
                    events.append(dict(**at, kind="turn", change_deg=angle,
                                       at_least_90=prod <= 0))
                    if prod <= 0:
                        review.append(rid + ": check turn at " + oid)
                if width != last_w:
                    sign = 1 if width > last_w else -1
                    events.append(dict(**at, kind="width", from_mm=last_w, to_mm=width,
                                       reverses_change=last_sign == -sign))
                    last_sign = sign
                    review.append(rid + ": check width change at " + oid)
                if len(ends[(net, layer, cursor)]) > 2:
                    review.append(rid + ": check branch at " + oid)
            cursor, prev, last_w = nxt, v, width
        need(cursor == end, "end mismatch: " + rid)
        if opposite:
            review.append(rid + ": negative projection on end-to-end direction")
        traces[rid] = dict(net=net, layer=layer, pieces=pieces, events=events,
                           planar_mm=math.fsum(lengths), opposite_ids=opposite)

    for key, request in pins.items():
        exact(request, "net layer ids", "land limit")
        pad = pads[key]
        net, layer = request["net"], request["layer"]
        need(text(pad["id"]) and net in nets and layer in layers and
             (pad["net"], pad["layer"]) == (net, layer), "pad identity mismatch: " + key)
        center = seq(pad["at"], 2, False)
        ids = request["ids"]
        need(isinstance(ids, list), "expected line ID array")
        if ids:
            names(ids, distinct=True)
        else:
            gaps.append(key + ": no specified anchor-connected line")
        other = sorted(ends.get((net, layer, center), set()) - set(ids))
        if other:
            gaps.append(key + ": other anchor contacts " + ", ".join(other))
        land, limit = request.get("land"), request.get("limit")
        if "land" in request:
            exact(land, "mm basis")
            number(land["mm"])
            need(text(land["basis"]), "missing projected land evidence")
        if "limit" in request:
            exempt = limit.get("level") == "not_applicable"
            exact(limit, "level basis" if exempt else "mm level basis")
            if not exempt:
                number(limit["mm"])
            need(text(limit["basis"]) and limit["level"] in ("required", "preferred", "upper_bound", "not_applicable"),
                 "invalid limit basis or type")
        else:
            gaps.append(key + ": no evidenced exit limit")
        items = []
        for oid in ids:
            a, b, width = get_line(oid, net, layer)
            need(center in (a, b), "not an anchor-connected line: " + oid)
            row = dict(id=oid, width_mm=width)
            if land:
                row["over_land_mm"] = width - land["mm"]
                if width > land["mm"]:
                    review.append(key + ": wider than supplied land, inspect copper and mask")
            if limit and limit["level"] != "not_applicable":
                row["margin_mm"] = limit["mm"] - width
                if width > limit["mm"]:
                    bucket = review if limit["level"] == "preferred" else failures
                    bucket.append(key + ": above " + limit["level"] + " on " + oid)
                elif limit["level"] == "upper_bound":
                    gaps.append(key + ": upper bound alone cannot qualify this width")
            items.append(row)
        checked[key] = dict(id=pad["id"], at_mm=xy(center), net=net, layer=layer, lines=items,
                            projected_land=land, declared_limit=limit)
    return dict(source=board["source"], board_sha256=digest, binding=binding,
                snapshot_id=board["snapshot_id"], scope=spec["scope"], runs=traces, pins=checked,
                failures=failures, review=review, gaps=gaps, unlisted_ids=sorted(set(objects)-used),
                unlisted_pads=sorted(set(pads)-pins.keys()),
                limits="Specified straight centerlines only. No contact, mask, return, DFM, SI or load proof.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("scope", type=Path, nargs="?")
    parser.add_argument("--fingerprint", action="store_true")
    args = parser.parse_args()
    try:
        board, sha = load(args.board)
        if args.fingerprint:
            need(args.scope is None, "fingerprint only takes a board")
            print(dump(dict(board_sha256=sha, snapshot_id=board["snapshot_id"])))
            return 0
        need(args.scope is not None, "supply a scope file")
        spec, spec_hash = load(args.scope)
        report = inspect(board, sha, spec)
        report["scope_sha256"] = spec_hash
        print(dump(report))
        if report["failures"]:
            return 1
        return 3 if report["review"] or report["gaps"] else 0
    except (OSError, KeyError, ValueError, TypeError, AttributeError, DecimalException,
            OverflowError, RecursionError) as error:
        print("Input error:", error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
