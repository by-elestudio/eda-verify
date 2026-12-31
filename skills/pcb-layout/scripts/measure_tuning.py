#!/usr/bin/env python3
"""Measure one explicitly delimited PCB tuning replacement. No routing or selection."""
import argparse
import sys
from decimal import Decimal as D, localcontext
from fractions import Fraction
from pathlib import Path

sys.dont_write_bytecode = True
from check_geometry import Copper, box_lower_limit, bounds, segment_distance2, self_findings
from check_impedance import dump, load, need, number, seq, text
from inspect_traces import exact, inspect


def points(values, scale):
    need(isinstance(values, list) and len(values) >= 2, "supply an ordered polyline")
    result = [tuple(Fraction(c) * scale for c in seq(p, 2, False)) for p in values]
    need(result[0] != result[-1], "distinct anchors required")
    need(all(a != b for a, b in zip(result, result[1:])), "zero length segment")
    return result


def read_run(request, path):
    repl = request["replacement"]
    exact(repl, "snapshot_id board_sha256 ids")
    board, sha = load(path)
    need(board["source"] in ("eda", "export"), "readback requires an EDA or exported board")
    need(board["unit"] == request["unit"] and
         board["binding"]["revision"] == request["revision"], "unit or revision mismatch")
    base = request["baseline"]["points"]
    run = dict(net=request["net"], layer=request["layer"], start=base[0], end=base[-1],
               ids=repl["ids"])
    spec = dict(scope=request["scope"], snapshot_id=repl["snapshot_id"],
                board_sha256=repl["board_sha256"], runs={"interval": run}, pins={})
    result = inspect(board, sha, spec)
    data = result["runs"]["interval"]["pieces"]
    need(len({line["width_mm"] for line in data}) == 1, "split width changes")
    need(not any(x.startswith("interval: check branch at ") for x in result["review"]),
         "split branches at their junction")
    actual = [data[0]["start_mm"]] + [line["end_mm"] for line in data]
    anchors = {tuple(base[0]), tuple(base[-1])}
    extra = [oid for oid in result["unlisted_ids"] if
             (line := board["objects"][oid])["kind"] == "line" and
             (line["net"], line["layer"]) == (run["net"], run["layer"]) and
             {tuple(line["a"]), tuple(line["b"])} == anchors]
    evidence = dict(board_sha256=sha, snapshot_id=board["snapshot_id"], binding=board["binding"],
                    board_source=board["source"], ids=repl["ids"], trace_notes=result["review"],
                    acquisition_gaps=result["gaps"], extra_direct_ids=extra)
    return [tuple(map(Fraction, p)) for p in actual], Fraction(data[0]["width_mm"]), evidence


def decimal_value(value):
    return D(value.numerator) / D(value.denominator)


def separation(a, b):
    square = segment_distance2(a.p, a.q, b.p, b.q)
    radii = a.radius + b.radius
    # Decide contact exactly. The rationalized difference avoids cancellation near touch.
    signed = decimal_value(square - radii ** 2) / (decimal_value(square).sqrt() + decimal_value(radii))
    return signed, square <= radii ** 2


def interval(poly, layer, width, name, notes):
    parts = [Copper(i, (layer,), a, b, width / 2) for i, (a, b) in
             enumerate(zip(poly, poly[1:]), 1)]
    for level, kind, first, second in self_findings(parts):
        need(level == "note", f"{name} {kind} at {first}, {second}")
    boxes = [bounds(a) for a in parts]
    for i, a in enumerate(parts):
        for j in range(i - 1):
            if box_lower_limit(boxes[i], boxes[j]) <= width and separation(a, parts[j])[1]:
                notes.append(f"{name}: inspect same-net copper contact at segments {j+1}, {i+1}")
    length = sum(decimal_value((a.q[0] - a.p[0])**2 + (a.q[1] - a.p[1])**2).sqrt()
                 for a in parts)
    return parts, length


def leg_data(parts, pairs, notes):
    need(isinstance(pairs, list), "leg_pairs must be a list")
    seen, result = set(), []
    for pair in pairs:
        raw = seq(pair, 2)
        need(all(n == n.to_integral_value() and n <= len(parts) for n in raw),
             "segment numbers are 1-based integers")
        i, j = sorted(map(int, raw))
        need(j > i + 1 and (i, j) not in seen, "expected distinct nonadjacent pairs")
        seen.add((i, j))
        a, b = parts[i - 1], parts[j - 1]
        gap, contact = separation(a, b)
        dx, dy = a.q[0] - a.p[0], a.q[1] - a.p[1]
        ex, ey = b.q[0] - b.p[0], b.q[1] - b.p[1]
        overlap = None
        if dx * ey == dy * ex:
            length2 = dx * dx + dy * dy
            lo, hi = sorted((p[0] - a.p[0]) * dx + (p[1] - a.p[1]) * dy for p in (b.p, b.q))
            overlap = decimal_value(max(0, min(length2, hi) - max(0, lo))) / decimal_value(length2).sqrt()
        if not overlap:
            notes.append(f"{i}, {j}: no exact parallel run with positive overlap")
        result.append(dict(segments=[i, j], edge_gap_mm=gap, touch_or_overlap=contact,
                           parallel_overlap_mm=overlap))
    if not pairs:
        notes.append("no leg pairs supplied")
    return result


def measure(request, board_path):
    exact(request, "source revision scope net layer unit baseline replacement leg_pairs")
    need(all(text(request[k]) for k in ("scope", "revision", "net", "layer")), "empty scope or identity")
    source, unit = request["source"], request["unit"]
    need(source in ("demo", "plan", "readback") and unit in ("mm", "mil"), "source or unit invalid")
    need((source == "readback") == (board_path is not None), "supply --board only for readback")
    scale = Fraction(127, 5000) if unit == "mil" else Fraction(1)
    base, repl = request["baseline"], request["replacement"]
    exact(base, "basis points")
    need(text(base["basis"]), "identify the feasible main path including required detours")
    original = points(base["points"], scale)
    notes, evidence = [], None
    if board_path is not None:
        changed, width, evidence = read_run(request, board_path)
        notes.extend(evidence["acquisition_gaps"])
        notes.extend(evidence["trace_notes"])
        if evidence["extra_direct_ids"]:
            notes.append("unlisted same-net line connects both anchors, check for a remaining bypass")
    else:
        exact(repl, "width points")
        changed = points(repl["points"], scale)
        width = Fraction(number(repl["width"])) * scale
    need((original[0], original[-1]) == (changed[0], changed[-1]), "anchor or direction mismatch")
    _, before = interval(original, request["layer"], width, "baseline", notes)
    pieces, after = interval(changed, request["layer"], width, "replacement", notes)
    pairs = leg_data(pieces, request["leg_pairs"], notes)
    delta = after - before
    # Split collinear segments may differ by the last digits of a rounded square root.
    rounding = (before.next_plus() - before) + (after.next_plus() - after)
    if delta.copy_abs() <= rounding * (len(original) + len(changed)):
        delta = D(0)
    if delta <= 0:
        notes.append("no positive centerline increment")
    return dict(source=source, revision=request["revision"], net=request["net"], layer=request["layer"],
                scope=request["scope"], baseline_basis=base["basis"], width_mm=float(width),
                baseline_mm=before, replacement_mm=after,
                centerline_delta_mm=delta, leg_pairs=pairs, readback=evidence, review=notes,
                limits="Local round-ended straight segments of one width only. Check baseline feasibility, "
                       "actual copper, tolerances, return, coupling, full path and timing separately.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("interval", type=Path)
    cli.add_argument("--board", type=Path)
    args = cli.parse_args()
    try:
        request, sha = load(args.interval)
        with localcontext() as ctx:
            ctx.prec = 80
            result = measure(request, args.board)
        result["interval_sha256"] = sha
        print(dump(result))
        return 3 if result["review"] else 0
    except (OSError, KeyError, ValueError, TypeError, AttributeError, ArithmeticError,
            IndexError, RecursionError) as exc:
        print(f"Input: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
