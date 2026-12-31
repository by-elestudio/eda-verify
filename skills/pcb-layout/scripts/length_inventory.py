#!/usr/bin/env python3
"""Read one PCB snapshot. Report lengths by object ID, never paths or alternatives."""
import argparse
from collections import defaultdict
from decimal import Decimal as D, DecimalException, localcontext
from math import gcd
import sys

sys.dont_write_bytecode = True
from check_impedance import dump, load, names, need, number, seq, text


def overlap_key(layer, a, b):
    """Exact collinear interval in source units. seq accepts at most 18 decimals."""
    (x, y), (u, v) = sorted((a, b))
    dx, dy = int((u - x).scaleb(18)), int((v - y).scaleb(18))
    k = gcd(dx, dy)
    dx, dy = dx // k, dy // k
    return (layer, dx, dy, dx * y - dy * x), (x, u) if dx else (y, v)


def inventory(board, digest, group_file=None, details=False):
    binding = board["binding"]
    need(isinstance(binding, dict) and all(text(binding.get(k)) for k in
         ("project_id", "board_id", "variant", "revision", "frame", "stack_id")), "missing binding")
    layers = names(binding["layers"], distinct=True)
    nets = names(board["nets"], distinct=True)
    need(board["source"] in ("eda", "export", "demo") and text(board["snapshot_id"]), "bad source")
    need(board["unit"] in ("mm", "mil"), "expected mm or mil")
    factor = D(1) if board["unit"] == "mm" else D("0.0254")
    need(isinstance(board["incomplete"], list) and all(text(g) for g in board["incomplete"]),
         "expected a list of capture gaps")
    gaps = list(board["incomplete"])
    groups, memberships = {}, {net: [] for net in nets}
    if group_file is not None:
        spec, _ = load(group_file)
        need(set(spec) == {"board_sha256", "snapshot_id", "groups"}
             and spec["board_sha256"] == digest and spec["snapshot_id"] == board["snapshot_id"],
             "group file does not match the snapshot")
        groups = spec["groups"]
        need(isinstance(groups, dict) and groups, "expected named groups")
        for group, members in groups.items():
            need(text(group), "empty group name")
            for net in names(members, distinct=True):
                need(net in memberships, f"unknown member {net}")
                memberships[net].append(group)

    mm = {net: defaultdict(D) for net in nets}
    lines, vias, other = defaultdict(int), defaultdict(int), defaultdict(int)
    intervals, records = defaultdict(list), {}
    objects = board["objects"]
    need(isinstance(objects, dict), "expected objects keyed by ID")
    for oid, obj in objects.items():
        need(text(oid) and isinstance(obj, dict), "invalid object ID or value")
        net, kind = obj["net"], obj["kind"]
        need(text(kind) and text(net) and net in memberships, f"{oid}: invalid kind or net")
        rec = dict(net=net, kind=kind)
        if kind == "line":
            layer = obj["layer"]
            need(layer in layers, f"{oid}: unknown layer")
            a, b = (seq(obj[p], 2, False) for p in ("a", "b"))
            need(a != b, f"{oid}: zero length")
            number(obj["width"])
            length = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2).sqrt() * factor
            mm[net][layer] += length
            lines[net] += 1
            rec.update(layer=layer, straight_mm=length)
            key, (lo, hi) = overlap_key(layer, a, b)
            intervals[key].append((lo, hi, oid))
        elif kind == "via":
            seq(obj["at"], 2, False)
            need(number(obj["drill"]) < number(obj["diameter"]), f"{oid}: check via dimensions")
            span = obj.get("span")
            if span is None:
                gaps.append(f"{oid}: unknown via span")
            else:
                need(all(p in layers for p in names(span, 2, True)), f"{oid}: invalid via span")
            rec.update(span=span)
            vias[net] += 1
        else:
            other[net] += 1
            gaps.append(f"{oid}: {kind} excluded from straight length")
        if details:
            records[oid] = rec

    # Coincident centerlines make the by-ID sum unsuitable as a physical union.
    for segments in intervals.values():
        end, prior = None, None
        for lo, hi, oid in sorted(segments):
            if end is not None and lo < end:
                gaps.append(f"{prior}, {oid}: overlapping centerlines, raw IDs counted separately")
            if end is None or hi > end:
                end, prior = hi, oid
    for net in nets:
        if not lines[net]:
            gaps.append(f"{net}: no straight objects, length unknown")

    def subtotal(members):
        by_layer = defaultdict(D)
        for net in members:
            for layer, value in mm[net].items():
                by_layer[layer] += value
        return dict(straight_mm=sum(by_layer.values()) if by_layer else None,
                    by_layer_mm={k: by_layer[k] for k in layers if k in by_layer},
                    line_count=sum(lines[n] for n in members), via_count=sum(vias[n] for n in members),
                    excluded_count=sum(other[n] for n in members))

    result = dict(source=board["source"], binding=binding, snapshot_id=board["snapshot_id"],
                  board_sha256=digest, input_unit=board["unit"],
                  scope="Supplied line IDs only. No vertical, path, connectivity, timing or coverage proof.",
                  gaps=gaps, net_totals={n: subtotal([n]) for n in nets}, snapshot_total=subtotal(nets))
    if groups:
        result.update(groups={g: dict(members=v, **subtotal(v)) for g, v in groups.items()},
                      shared_nets={n: g for n, g in memberships.items() if len(g) > 1},
                      ungrouped_nets=[n for n in nets if not memberships[n]])
    if details:
        result["objects"] = records
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", help="board.json from one capture")
    parser.add_argument("--groups", help="snapshot-bound group membership JSON")
    parser.add_argument("--details", action="store_true", help="include measurements by ID")
    args = parser.parse_args()
    try:
        with localcontext() as ctx:
            ctx.prec = 80
            result = inventory(*load(args.board), group_file=args.groups, details=args.details)
        print(dump(result))
        return 3 if result["gaps"] else 0
    except (OSError, KeyError, TypeError, ValueError, DecimalException, OverflowError) as error:
        print(f"Invalid inventory input: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
