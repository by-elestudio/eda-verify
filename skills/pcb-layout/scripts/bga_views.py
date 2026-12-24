"""Render supplied BGA assignments and total named width budgets. No EDA or routing."""
import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path


def need(condition, message):
    if not condition:
        raise ValueError(message)


def unique(items):
    obj = dict(items)
    need(len(obj) == len(items), "duplicate JSON field")
    return obj


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique,
                      parse_int=Decimal, parse_float=Decimal,
                      parse_constant=lambda _: need(False, "nonfinite value"))


def keys(obj, spec):
    need(isinstance(obj, dict) and set(obj) == set(spec.split()), "expected fields " + spec)


def text(s):
    need(isinstance(s, str) and s.strip() and s == s.strip() and len(s) <= 512
         and all(c.isprintable() for c in s), "expected a printable label without outside spaces")
    return s


def mapping(obj):
    need(isinstance(obj, dict), "expected an object")
    for name in obj:
        text(name)
    return obj


def number(value, lower=Decimal("-1000000")):
    need(isinstance(value, Decimal) and value.is_finite() and -6 <= value.as_tuple().exponent <= 6
         and lower <= value <= 1000000, "expected finite number, magnitude <=1e6, <=6 decimal places")
    return value


def names(items):
    need(isinstance(items, list) and items and all(text(v) for v in items)
         and len(set(items)) == len(items), "expected nonempty list of unique labels")
    return items


def load_balls(board):
    keys(board, "binding layers packages")
    keys(board["binding"], "board_id variant revision snapshot_id frame")
    for label in board["binding"].values():
        text(label)
    layers = names(board["layers"])
    balls = {}
    for ref, item in mapping(board["packages"]).items():
        keys(item, "face rotation balls")
        need("." not in ref and item["face"] in ("top", "bottom"), "bad reference or face")
        number(item["rotation"])
        positions = set()
        for pin, data in mapping(item["balls"]).items():
            need("." not in pin and isinstance(data, list) and len(data) == 3, "bad ball at " + ref)
            net, x, y = data
            key = ref + "." + pin
            if net is not None:
                text(net)
            pos = (number(x), number(y))
            need(pos not in positions, "duplicate ball center at " + key)
            positions.add(pos)
            balls[key] = net
        need(positions, "empty package " + ref)
    need(balls, "empty ball inventory")
    return layers, balls


def check_members(plan, layers, balls):
    owners, used_layers = {}, {}
    for gid, group in mapping(plan["groups"]).items():
        keys(group, "function members to exit runs via return")
        for label in ("function", "to", "exit", "via", "return"):
            text(group[label])
        runs = group["runs"]
        need(isinstance(runs, list) and runs, "missing layer use for " + gid)
        used_layers[gid] = set()
        for run in runs:
            need(isinstance(run, list) and len(run) == 3, "expected [layer, reference layer, net]")
            layer, plane, net = run
            need(layer in layers, "unknown layer at " + gid)
            if plane is None or net is None:
                need(plane is None and net is None, "incomplete reference at " + gid)
            else:
                need(plane in layers and plane != layer and text(net), "invalid reference at " + gid)
            used_layers[gid].add(layer)
        members = mapping(group["members"])
        need(members, "empty group " + gid)
        for ball, net in members.items():
            need(ball in balls and ball not in owners, "unknown or repeated assignment " + ball)
            need(text(net) == balls[ball], "net mismatch for " + ball)
            owners[ball] = gid
    for ball, reason in mapping(plan["exempt"]).items():
        need(ball in balls and balls[ball] is None and ball not in owners, "invalid exemption " + ball)
        text(reason)
        owners[ball] = None
    return owners, used_layers


def check_sections(sections, layers, used_layers):
    need(isinstance(sections, list), "expected sections list")
    seen = set()
    results = []
    for sec in sections:
        keys(sec, "id layer available_mm gaps_mm claims")
        name, layer = text(sec["id"]), text(sec["layer"])
        need(layer in layers and (name, layer) not in seen, "unknown layer or duplicate section " + name)
        seen.add((name, layer))
        available = number(sec["available_mm"], 0)
        gaps = number(sec["gaps_mm"], 0)
        totals = dict.fromkeys(("used", "reserved", "pending"), Decimal(0))
        demand = set()
        need(isinstance(sec["claims"], list) and sec["claims"], "empty section " + name)
        for claim in sec["claims"]:
            keys(claim, "id groups state mm")
            identifier = text(claim["id"])
            need(identifier not in demand, "duplicate demand " + identifier + " in " + name)
            demand.add(identifier)
            for gid in names(claim["groups"]):
                need(gid in used_layers and layer in used_layers[gid], "group/layer mismatch " + gid)
            state = text(claim["state"])
            width = number(claim["mm"], 0)
            need(state in totals and width > 0, "bad state or width for " + identifier)
            totals[state] += width
        required = gaps + sum(totals.values())
        results.append(dict(sec, totals=totals, required_mm=required,
                            margin_mm=available-required, over=required > available))
    return results


def analyze(board, plan):
    layers, balls = load_balls(board)
    keys(plan, "binding groups exempt sections")
    need(plan["binding"] == board["binding"], "board/variant/revision/snapshot/frame mismatch")
    owners, used_layers = check_members(plan, layers, balls)
    sections = check_sections(plan["sections"], layers, used_layers)
    missing = sorted(set(balls)-set(owners))
    return dict(board=board, groups=plan["groups"], owners=owners, exempt=plan["exempt"],
                missing=missing, sections=sections, over=sum(s["over"] for s in sections))


def write_page(report, destination):
    need(destination.suffix.lower() == ".html", "use a new .html file")
    template = (Path(__file__).resolve().parents[1] / "assets" / "bga-review.html").read_text("utf-8")
    marker = "__BGA_INPUT__"
    need(template.count(marker) == 1, "invalid HTML template")
    # Keep labels inert even when a net name contains markup or a script closing tag.
    data = json.dumps(report, default=str, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    with destination.open("x", encoding="utf-8") as stream:
        stream.write(template.replace(marker, data))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("board", type=Path)
    cli.add_argument("plan", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    try:
        report = analyze(read(args.board), read(args.plan))
        write_page(report, args.output)
    except (ValueError, OSError, ArithmeticError, RecursionError, TypeError, KeyError) as exc:
        print("Invalid BGA input/output: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(dict(scope="Declared ball inventory and width budgets only, no CAD checks.",
                          missing=report["missing"], over=report["over"], sections=report["sections"]),
                     default=str, ensure_ascii=True))
    return int(bool(report["missing"] or report["over"]))


if __name__ == "__main__":
    sys.exit(main())
