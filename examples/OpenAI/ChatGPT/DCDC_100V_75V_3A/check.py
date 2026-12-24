"""Read-only structural regression tests for the DC100-75-03 REV A.2 example.

Run with Python 3.10+. All checks use the standard library. The snapshot and
the expected endpoint list belong to this case only. No editor or network I/O.
"""
import argparse
import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
INDEX = ROOT / "DCDC_100V_75V_3A.eprj3"
SHEET = ROOT / "sch/单向四开关 DC-DC/100V 至 75V 3A.esch2"
SCH = SHEET.with_name("单向四开关 DC-DC.ecfg")
BOARD = ROOT / "pcb/PCB1.epcb2"
PANEL = ROOT / "panel/Panel1.epan2"
MM = 0.0254  # PCB coordinates are in mil.
LEGACY_LINE = "dfd90a1314b8c266"


def require(check, detail):
    if not check:
        raise ValueError(detail)


def compare(label, expected, found):
    wanted, actual = Counter(expected), Counter(found)
    if wanted != actual:
        missing = list((wanted - actual).elements())[:5]
        extra = list((actual - wanted).elements())[:5]
        raise ValueError(f"{label}: missing={missing}, extra={extra}")


def read_table(name, key):
    with (EVIDENCE / name).open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    table = {row[key]: row for row in rows}
    require(len(table) == len(rows) and all(table), f"{name}: duplicate/empty key")
    return table


def document(path, target):
    """Select one document, not the library definitions preceding it."""
    records = defaultdict(list)
    active = False
    with path.open(encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            a, b = line.rstrip("\r\n").split("||", 1)
            head = json.loads(a)
            body = b.removesuffix("|")
            if not body:  # Empty payload records do not describe placed objects.
                continue
            if head["type"] == "DOCHEAD":
                active = json.loads(body)["docType"] == target
            if active:
                data = json.loads(body)
                require(isinstance(data, dict), f"{path.name}:{number}: payload")
                records[head["type"]].append((head.get("id"), data))
    require(len(records["DOCHEAD"]) == 1, f"{path.name}: expected one {target}")
    return records


def designators(doc):
    attrs = [a for _, a in doc["ATTR"] if a["key"] == "Designator"]
    result = {a["parentId"]: a["value"] for a in attrs}
    require(len(result) == len(attrs), "duplicate designator attribute")
    return result


def check_files():
    profile = json.loads(INDEX.read_bytes())["profile"]
    baseline = json.loads((EVIDENCE / "review-2026-12-18.json").read_bytes())
    hashes = baseline["交付版本文件指纹"]
    docs = [(SHEET, "SCH_PAGE", "sheets"), (SCH, "SCH", "schematics"),
            (BOARD, "PCB", "pcbs"), (PANEL, "PANEL", "panels")]
    paths = [INDEX] + [item[0] for item in docs]
    compare("project file list", list(hashes), [p.relative_to(ROOT).as_posix() for p in paths])
    for path in paths:
        key = path.relative_to(ROOT).as_posix()
        require(hashlib.sha256(path.read_bytes()).hexdigest() == hashes[key],
                f"{key}: SHA-256 differs from archived revision")
    linked = {}
    for path, kind, collection in docs:
        header = document(path, kind)["DOCHEAD"][0][1]
        item = profile[collection][header["uuid"]]
        linked[kind] = item
        if kind in ("SCH_PAGE", "PCB"):
            require(str(item["version"]) == str(header["version"]), f"{kind}: version")
    require(linked["SCH_PAGE"]["schematic_uuid"] == linked["SCH"]["uuid"], "sheet link")
    require(linked["SCH"]["board"] == linked["PCB"]["board"]
            and linked["PCB"]["board"] in profile["boards"], "board link")
    return "5 source files match archived SHA-256 and project links"


def inside(item, bounds):
    left, top, right, bottom = bounds
    return left <= item["x"] <= right and bottom <= item["y"] <= top


def check_zones():
    doc = document(SHEET, "SCH_PAGE")
    zones = read_table("zones.csv", "区号")
    compare("zones", [f"B{i}" for i in range(1, 10)], list(zones))
    rects = [(v["dotX1"], v["dotY1"], v["dotX2"], v["dotY2"]) for _, v in doc["RECT"]]
    refs = designators(doc)
    assigned = {}
    expected = []
    for key, zone in zones.items():
        x, y, w, h = (int(zone[k]) for k in ("左上角 X", "左上角 Y", "宽", "高"))
        bounds = (x, y, x + w, y - h)
        expected.append(bounds)
        label = key + " / " + zone["标题"]
        titles = [v for _, v in doc["TEXT"] if v["value"] == label]
        require(len(titles) == 1 and inside(titles[0], bounds), f"{key}: title")
        members = zone["成员位号"].split()
        require(len(members) == int(zone["数量"]), f"{key}: count")
        for ref in members:
            require(ref not in assigned, f"{key}: duplicate member {ref}")
            assigned[ref] = (key, bounds)
    compare("rectangles", expected, rects)
    # U12 has four separate comparator units sharing one physical designator.
    compare("schematic units", list(assigned) + ["U12"] * 3, refs.values())
    parts = dict(doc["COMPONENT"])
    for obj, ref in refs.items():
        zone, bounds = assigned[ref]
        require(inside(parts[obj], bounds), f"{zone}: {ref} origin outside rectangle")
    require(len(assigned) == 158, "unexpected component count")
    return "9 zones / 158 designators / 161 symbol units"


def pcb_nets(doc):
    names = designators(doc)
    compare("PCB components", list(names), [k for k, _ in doc["COMPONENT"]])
    require(len(names) == len(set(names.values())) == 158, "PCB designators")
    nets = defaultdict(list)
    unassigned = []
    for key, data in doc["PAD_NET"]:
        kind, obj, pin, _ = json.loads(key)
        require(kind == "PAD_NET", f"unexpected pad {key}")
        ref = f"{names[obj]}.{pin}"
        if data["padNet"]:
            nets[data["padNet"]].append(ref)
        else:
            unassigned.append(ref)
    return nets, unassigned


def check_nets():
    sheet = document(SHEET, "SCH_PAGE")
    nets, unused = pcb_nets(document(BOARD, "PCB"))
    expected = read_table("netlist.csv", "网络")
    routed = read_table("routing.csv", "网络")
    labels = {a["value"] for _, a in sheet["ATTR"] if a["key"] == "NET"}
    compare("schematic labels", list(expected), labels)
    compare("PCB networks", list(expected), list(nets))
    compare("route table networks", list(expected), list(routed))
    differences = []
    for key, row in expected.items():
        pins = row["预期端点"].split()
        require(len(pins) == int(row["端点数"]) == int(routed[key]["焊盘数"]), f"{key}: count")
        compare(f"{key} schematic snapshot", pins, row["实际端点"].split())
        compare(f"{key} PCB snapshot", pins, routed[key]["焊盘表"].split(" | "))
        try:
            compare(f"{key} PCB pads", pins, nets[key])
        except ValueError as issue:
            differences.append(str(issue))
    require(not differences, " | ".join(differences))
    count = sum(map(len, nets.values()))
    require((len(nets), count, len(unused)) == (76, 414, 34), "endpoint totals")
    return "76 nets / 414 assigned pads / 34 unassigned pads"


def check_layers():
    doc = document(BOARD, "PCB")
    routed = read_table("routing.csv", "网络")
    for kind, target in [("COMPONENT", {1: 95, 2: 63}), ("POUR", {1: 14, 2: 10}),
                         ("LINE", {1: 539, 2: 466})]:
        counts = Counter(r["layerId"] for _, r in doc[kind])
        require(counts == target, f"{kind}: layer counts {dict(counts)}")
    # A short out-of-board VIN record in the saved file is absent from the
    # editor's exported route list. Account for this exact record explicitly.
    legacy = [r for key, r in doc["LINE"] if key == LEGACY_LINE]
    require(len(legacy) == 1, "missing known off-board record")
    sample = legacy[0]
    require((sample["netName"], sample["layerId"], sample["startX"], sample["startY"],
             sample["endX"], sample["endY"], sample["width"]) ==
            ("VIN", 1, 726.377, 4958.6768, 726.377, 4958.654, 65), "legacy VIN record changed")
    tracks = [r for key, r in doc["LINE"] if key != LEGACY_LINE]
    lengths = defaultdict(float)
    for row in tracks:
        dx = row["endX"] - row["startX"]
        dy = row["endY"] - row["startY"]
        lengths[row["netName"], row["layerId"]] += math.hypot(dx, dy) * MM
    for layer, column in [(1, "顶层线长_mm"), (2, "底层线长_mm")]:
        for net, row in routed.items():
            # The CSV stores lengths rounded to 0.0001 mm.
            error = abs(lengths[net, layer] - float(row[column]))
            require(error <= 0.000051, f"{net}: layer {layer} length differs by {error:.6f} mm")
    for records, column in [(tracks, "线段数"), ([r for _, r in doc["VIA"]], "过孔数"),
                            ([r for _, r in doc["POUR"]], "覆铜区数")]:
        actual = Counter(r["netName"] for r in records)
        wanted = Counter({net: int(row[column]) for net, row in routed.items()})
        require(actual == wanted, f"{column}: missing={wanted - actual}, extra={actual - wanted}")
    require(len(doc["VIA"]) == 208, "via count")
    return "1005 raw lines / 1004 routed (538 top + 466 bottom) / 208 vias / 24 pours; 1 known off-board VIN"


CHECKS = {"files": check_files, "zones": check_zones, "nets": check_nets, "layers": check_layers}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["all", *CHECKS], nargs="?", default="all")
    args = parser.parse_args()
    status = 0
    for name, run in CHECKS.items():
        if args.case not in ("all", name):
            continue
        try:
            detail = run()
        except (OSError, KeyError, ValueError, TypeError, IndexError, csv.Error) as exc:
            print(f"FAIL {name}: {exc}", file=sys.stderr)
            status = 1
        else:
            print(f"PASS {name}: {detail}")
    return status


if __name__ == "__main__":
    sys.exit(main())
