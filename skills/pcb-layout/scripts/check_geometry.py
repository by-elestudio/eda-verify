"""Check explicitly supplied PCB segments against selected circular, line and box obstacles.

Read one JSON plan and an optional independent endpoint snapshot. Write JSON to stdout. No path selection,
coordinate generation, EDA access, board edits or search for alternative routes.
"""
import argparse
import json
import math
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple


class Copper(NamedTuple):
    name: str
    layers: tuple
    p: tuple
    q: tuple
    radius: Fraction
    box: bool = False


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_dict(pairs):
    data = dict(pairs)
    require(len(pairs) == len(data), "duplicate JSON field")
    return data


def fields(item, keys):
    require(isinstance(item, dict) and set(item) == set(keys.split()), f"expected fields: {keys}")


def label(value):
    require(isinstance(value, str) and value.strip(), "expected a nonempty name")
    return value


def mm(value, *, positive=False):
    require(isinstance(value, Decimal) and value.is_finite(), "expected a finite mm value")
    require(abs(value) <= 1_000_000 and value.as_tuple().exponent >= -12, "unsupported mm precision/range")
    require(not positive or value > 0, "width, diameter, drill and clearance must be positive")
    return Fraction(value)


def point(pair):
    require(isinstance(pair, list) and len(pair) == 2, "expected [x,y]")
    return tuple(mm(v) for v in pair)


def point_pair(pair):
    require(isinstance(pair, list) and len(pair) == 2, "expected two points")
    a, b = map(point, pair)
    require(a != b, "zero length object")
    return a, b


def layer(name, stack):
    require(name in stack, f"unknown layer: {name}")
    return name


def span(names, stack):
    require(isinstance(names, list) and len(names) == 2, "via needs physical span")
    a, b = sorted(stack.index(layer(k, stack)) for k in names)
    require(a < b, "invalid via span")
    return stack[a:b+1]


def plan_objects(plan, stack):
    for end in ("source", "target"):
        item = plan[end]
        fields(item, "pad layer at")
        label(item["pad"])
        layer(item["layer"], stack)
    cursor = point(plan["source"]["at"])
    current = plan["source"]["layer"]
    steps = plan["steps"]
    require(isinstance(steps, list) and steps, "missing explicit steps")
    objects = []
    holes = set()
    for n, step in enumerate(steps, 1):
        tag = f"step {n}"
        require(isinstance(step, dict), f"{tag}: expected an object")
        if "via" in step:
            fields(step, "via at from to span diameter drill")
            via = label(step["via"])
            require(via not in holes, f"{tag}: duplicate via")
            holes.add(via)
            layers = span(step["span"], stack)
            diameter = mm(step["diameter"], positive=True)
            require(mm(step["drill"], positive=True) < diameter, f"{tag}: invalid via drill")
            require(point(step["at"]) == cursor and step["from"] == current, f"{tag}: misplaced via")
            require(current in layers and step["to"] in layers and step["to"] != current,
                    f"{tag}: transfer outside physical span or no layer change")
            objects.append(Copper(f"{n}:{via}", layers, cursor, cursor, diameter / 2))
            current = step["to"]
        else:
            fields(step, "layer width points")
            require(step["layer"] == current, f"{tag}: layer jump without via")
            width = mm(step["width"], positive=True)
            pts = step["points"]
            require(isinstance(pts, list) and len(pts) >= 2, f"{tag}: missing points")
            require(point(pts[0]) == cursor, f"{tag}: discontinuity")
            for j, xy in enumerate(pts[1:], 1):
                nxt = point(xy)
                require(nxt != cursor, f"{tag}: zero length")
                objects.append(Copper(f"{n}.{j}", (current,), cursor, nxt, width / 2))
                cursor = nxt
    require(cursor == point(plan["target"]["at"]) and current == plan["target"]["layer"],
            "path does not terminate at declared target")
    return objects


def obstacle(item, stack):
    require(isinstance(item, dict), "invalid obstacle")
    if "span" in item:
        fields(item, "id clearance span at diameter")
        layers = span(item["span"], stack)
    else:
        layers = (layer(item.get("layer"), stack),)
    if "line" in item:
        fields(item, "id clearance layer line width")
        a, b = point_pair(item["line"])
        r = mm(item["width"], positive=True) / 2
    elif "box" in item:
        fields(item, "id clearance layer box")
        a, b = point_pair(item["box"])
        require(a[0] < b[0] and a[1] < b[1], "expected increasing box corners")
        r = Fraction(0)
    else:
        if "span" not in item:
            fields(item, "id clearance layer at diameter")
        a = b = point(item["at"])
        r = mm(item["diameter"], positive=True) / 2
    return Copper(label(item["id"]), layers, a, b, r, "box" in item), mm(item["clearance"], positive=True)


def cross(a, b, p):
    return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])


def point_distance2(p, a, b):
    x, y = p[0]-a[0], p[1]-a[1]
    dx, dy = b[0]-a[0], b[1]-a[1]
    length2 = dx*dx + dy*dy
    proj = dx*x + dy*y
    if proj <= 0:
        return x*x + y*y
    if proj >= length2:
        return (p[0]-b[0])**2 + (p[1]-b[1])**2
    return cross(a, b, p)**2 / length2


def segment_distance2(a, b, c, d):
    if (cross(a, b, c)*cross(a, b, d) < 0 and cross(c, d, a)*cross(c, d, b) < 0):
        return Fraction(0)
    return min(point_distance2(a, c, d), point_distance2(b, c, d),
               point_distance2(c, a, b), point_distance2(d, a, b))


def distance2(path, other):
    a, b, c, d = path.p, path.q, other.p, other.q
    if not other.box:
        return segment_distance2(a, b, c, d)
    if any(c[0] <= x <= d[0] and c[1] <= y <= d[1] for x, y in (a, b)):
        return Fraction(0)
    corners = [c, (d[0], c[1]), d, (c[0], d[1]), c]
    return min(segment_distance2(a, b, i, j) for i, j in zip(corners, corners[1:]))


def verify_snapshot(plan, snapshot, stack):
    # This is an offline cross-check. A matching pair of files is not live EDA evidence.
    binding = plan.get("binding")
    if "binding" in plan:
        fields(binding, "board_id variant snapshot_id frame")
        for value in binding.values():
            label(value)
    if snapshot is None:
        return "unverified_no_snapshot"
    require(binding is not None, "snapshot requires plan binding")
    fields(snapshot, "binding revision unit layers pads")
    for key in ("binding", "revision", "unit", "layers"):
        require(plan[key] == snapshot[key], f"snapshot mismatch: {key}")
    pads = snapshot["pads"]
    require(isinstance(pads, dict), "snapshot pads must be indexed by stable pad ID")
    for end in ("source", "target"):
        expected = plan[end]
        actual = pads.get(expected["pad"])
        fields(actual, "net layers at")
        used = actual["layers"]
        require(isinstance(used, list) and all(k in stack for k in used) and
                len(used) == len(set(used)), f"{end}: invalid snapshot pad layers")
        require(actual["net"] == plan["net"], f"{end}: snapshot net mismatch")
        require(expected["layer"] in used, f"{end}: snapshot pad layer mismatch")
        require(point(actual["at"]) == point(expected["at"]), f"{end}: snapshot location mismatch")
    return "matched_supplied_snapshot_only"


def self_findings(pieces):
    """Inspect a single unbranched path. Never modify points or propose replacements."""
    extents = [bounds(item) for item in pieces]
    for i, a in enumerate(pieces):
        for j in range(i):
            b = pieces[j]
            near = i == j + 1
            if a.p == a.q == b.p == b.q:
                if a.layers == b.layers:
                    yield ("error", "duplicate_via", b.name, a.name)
                else:
                    yield ("review", "coaxial_vias", b.name, a.name)
                continue
            if not set(a.layers).intersection(b.layers) or box_lower_limit(extents[i], extents[j]) > 0:
                continue
            if a.p != a.q and b.p != b.q and not cross(b.p, b.q, a.p) and not cross(b.p, b.q, a.q):
                # Use the nonconstant axis. One shared endpoint has zero overlap length.
                k = int(b.p[0] == b.q[0])
                lo, hi = sorted((b.p[k], b.q[k]))
                x, y = sorted((a.p[k], a.q[k]))
                if max(x, lo) < min(y, hi):
                    kind = "backtrack" if near else "overlapping_segments"
                    yield ("error", kind, b.name, a.name)
                    continue
                if near and a.radius == b.radius:
                    yield ("note", "collinear_join", b.name, a.name)
            if not near and distance2(a, b) == 0:
                yield ("review", "nonadjacent_center_contact", b.name, a.name)


def bounds(item):
    return tuple(min(p, q) for p, q in zip(item.p, item.q)) + tuple(
        max(p, q) for p, q in zip(item.p, item.q))


def box_lower_limit(a, b):
    # Safe lower bound on centerline distance, also for axis-aligned box obstacles.
    return max(a[0]-b[2], b[0]-a[2], a[1]-b[3], b[1]-a[3], 0)


def check(plan, snapshot=None, details=None):
    keys = "revision unit net layers source target steps obstacles"
    fields(plan, keys + (" binding" if isinstance(plan, dict) and "binding" in plan else ""))
    require(plan["unit"] == "mm", "use mm in one top-view coordinate system")
    net, revision = label(plan["net"]), label(plan["revision"])
    require(isinstance(plan["layers"], list) and plan["layers"], "missing physical copper layer order")
    stack = tuple(label(name) for name in plan["layers"])
    require(len(set(stack)) == len(stack), "repeated layer name")
    pieces = plan_objects(plan, stack)
    require(plan["source"]["pad"] != plan["target"]["pad"], "expected two distinct endpoint IDs")
    binding = verify_snapshot(plan, snapshot, stack)
    require(isinstance(plan["obstacles"], list) and plan["obstacles"], "supply explicit obstacles")
    objects = [obstacle(entry, stack) for entry in plan["obstacles"]]
    require(len({ob.name for ob, _ in objects}) == len(objects), "repeated obstacle id")
    if details is None:
        details = len(objects) * len(pieces) <= 256
    checks, skipped, lengths = [], [], {}
    supplied = {name for ob, _ in objects for name in ob.layers}
    untested = {piece.name: [name for name in piece.layers if name not in supplied]
                for piece in pieces if not supplied.issuperset(piece.layers)}
    findings, counts = [], {"error": 0, "review": 0, "note": 0}
    for level, kind, first, second in self_findings(pieces):
        counts[level] += 1
        if details or counts[level] <= 24:
            findings.append(dict(level=level, kind=kind, steps=[first, second]))
    totals = {"below": 0, "at_limit": 0, "above": 0, "different_layers": 0}
    indexed = [(ob, gap, bounds(ob)) for ob, gap in objects]
    closest, reduced = [], 0
    for piece in pieces:
        if piece.p != piece.q:
            name = piece.layers[0]
            lengths[name] = lengths.get(name, 0.0) + math.dist(piece.p, piece.q)
        box = bounds(piece)
        best = None
        for ob, gap, other_box in indexed:
            common = [k for k in piece.layers if k in ob.layers]
            if not common:
                totals["different_layers"] += 1
                if details:
                    skipped.append([piece.name, ob.name])
                continue
            radii = piece.radius + ob.radius
            limit = radii + gap
            if not details and best is not None:
                # Discard only strict passes that cannot beat the smallest headroom.
                lower = box_lower_limit(box, other_box) - limit
                if lower > 0 and (lower + best[1])**2 >= best[0]:
                    totals["above"] += 1
                    reduced += 1
                    continue
            d2 = distance2(piece, ob)
            limit2 = limit**2
            state = "below" if d2 < limit2 else ("at_limit" if d2 == limit2 else "above")
            totals[state] += 1
            row = dict(step=piece.name, obstacle=ob.name, layers=common, result=state,
                       signed_gap_mm=round(math.sqrt(d2)-float(radii), 9),
                       required_mm=float(gap))
            if details or (state != "above" and len(checks) < 50):
                checks.append(row)
            if not details:
                # Only ranking for compact display uses floating point, never pass/fail.
                margin = math.sqrt(d2) - float(limit)
                if best is None or margin < best[2]:
                    best = (d2, limit, margin, row)
        if best is not None:
            closest.append(best[3])
    if totals["below"] or counts["error"]:
        status = "violation"
    elif counts["review"]:
        status = "review_required"
    elif not (totals["above"] + totals["at_limit"]):
        status = "no_common_layer"
    else:
        status = "subset_only"
    report = dict(status=status, revision=revision, net=net, endpoint_check=binding,
                  planar_mm_by_layer=lengths, planar_mm=math.fsum(lengths.values()),
                  mode="details" if details else "summary", pair_counts=totals,
                  checks=checks, self_findings=findings, self_counts=counts,
                  self_omitted=sum(counts.values()) - len(findings),
                  no_obstacles_supplied_by_step=untested,
                  scope="Supplied shapes only. Not live EDA, DRC, actual connectivity, reference or safety validation.")
    if "binding" in plan:
        report["binding"] = plan["binding"]
    if details:
        report["different_layers"] = skipped
    else:
        report.update(least_margin_by_step=closest, above_by_bounds=reduced,
                      omitted_below_or_limit=totals["below"]+totals["at_limit"]-len(checks))
    return report


def load_file(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_dict,
                      parse_int=Decimal, parse_float=Decimal)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--snapshot", type=Path, help="independent board and endpoint data")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--details", dest="details", action="store_true", help="list all comparisons")
    mode.add_argument("--summary", dest="details", action="store_false", help="bounded diagnostics")
    parser.set_defaults(details=None)
    args = parser.parse_args()
    try:
        snapshot = None
        if args.snapshot is not None:
            snapshot = load_file(args.snapshot)
            require(isinstance(snapshot, dict), "invalid snapshot")
        report = check(load_file(args.file), snapshot, args.details)
    except (OSError, ArithmeticError, ValueError, TypeError, KeyError, RecursionError) as exc:
        print(f"Invalid plan: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return {"subset_only": 0, "violation": 1, "no_common_layer": 3,
            "review_required": 4}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
