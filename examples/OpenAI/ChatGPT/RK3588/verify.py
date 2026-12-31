#!/usr/bin/env python3
"""Verify selected RK3588 R130 data and historical records. No EDA writes or network."""
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE / "evidence"
SKILLS = HERE.parents[3] / "skills"


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record(name):
    return json.loads((DATA / name).read_text(encoding="utf-8-sig"))


def table(name):
    with (DATA / name).open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def run_script(relpath, payload, *args, stream=False, code=0):
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    with TemporaryDirectory(prefix="eda-verify-") as td:
        command = [sys.executable, "-B", str(SKILLS / relpath), *args]
        if not stream:
            source = Path(td) / "input.json"
            source.write_bytes(raw)
            command.append(str(source))
        p = subprocess.run(command, input=raw if stream else None, capture_output=True,
                           cwd=td, env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
        if p.returncode != code:
            raise ValueError(relpath + " exit " + str(p.returncode) + " " +
                             (p.stderr or p.stdout).decode("utf-8", "replace")[:500])
        return json.loads(p.stdout)


def verify_files():
    manifest = (DATA / "sha256.txt").read_text(encoding="utf-8").splitlines()
    require({x.split("  ", 1)[1] for x in manifest} == {p.name for p in DATA.iterdir()
            if p.is_file() and p.name != "sha256.txt"}, "incomplete evidence manifest")
    for entry in manifest:
        digest, name = entry.split("  ", 1)
        require(Path(name).name == name and sha(DATA / name) == digest, "evidence " + name)
    sk = (SKILLS / "SHA256SUMS.txt").read_bytes().replace(b"\r\n", b"\n")
    snap = json.loads((SKILLS / "snapshot.json").read_text(encoding="utf-8"))
    require(hashlib.sha256(sk).hexdigest() == record("board.json")["skill_sha256"] ==
            snap["snapshot_sha256"] and len(sk.splitlines()) == snap["file_count"], "Skill snapshot")
    for entry in sk.decode("utf-8").splitlines():
        digest, name = entry.split("  ", 1)
        f = (SKILLS / name).resolve()
        require(SKILLS.resolve() in f.parents and
                hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest,
                "skill " + name)
    history = {r["id"]: r for r in record("history.json")["records"]}
    require(history["P34"]["fragments"] == [record("board.json")["pcb_sha256"]]
            and history["P25"]["fragments"] == [record("aux-change.json")["before_sha256"]],
            "handoff fingerprints")
    print(f"PASS R00 | {len(manifest)} evidence files, {snap['file_count']} Skill files")


def routing():
    # Only the fourteen straight segments of this net are distributed.
    board = record("board.json")
    layers = table("layers.csv")
    order = [row["layer"] for row in layers]
    require(order == [f"L{i}" for i in range(1, 9)], "physical layer sequence")
    require([int(r["export_id"]) for r in layers] == [1, 15, 16, 17, 18, 19, 20, 2], "EDA mapping")
    require(sum(int(r["pours"]) for r in layers) == board["copper_regions"] == 199, "pour count")
    require(sum(int(r["segments"]) for r in layers) == board["line_count"] == 11525
            and abs(sum(float(r["length_mm"]) for r in layers) - board["line_mm"]) < 0.00001,
            "layer summary")
    records = {}
    for t in table("dq14-lines.csv"):
        require(t["id"] not in records and t["net"] == "DB_DQ14", "unexpected line")
        records[t["id"]] = dict(kind="line", layer=t["layer"], net=t["net"],
                                 a=[float(t["x1_mil"]), float(t["y1_mil"])],
                                 b=[float(t["x2_mil"]), float(t["y2_mil"])],
                                 width=float(t["width_mil"]))
    require(len(records) == 14 and {r["layer"] for r in records.values()} == {"L1", "L3"},
            "line count or layers")
    data = dict(source="export", snapshot_id=board["pcb_sha256"], unit="mil", objects=records,
                binding=dict(project_id="RK3588", board_id="PCB1", variant="validation",
                             revision=board["version"], frame="EDA native XY, mil",
                             stack_id="RevC-8L", layers=order),
                nets=["DB_DQ14"], incomplete=[])
    measured = run_script("pcb-layout/scripts/length_inventory.py", data)
    total = measured["snapshot_total"]
    require(not measured["gaps"] and total["line_count"] == len(records) and
            abs(total["straight_mm"] - float(record("impedance.json")["sample"]["平面_mm"])) < 1e-5,
            "DB_DQ14 length disagreement")
    print(f"PASS R04 | DB_DQ14: {len(records)} lines, {total['straight_mm']:.3f} mm on L1/L3"
          " | archived totals: 8 layers, 11525 lines, 199 copper regions")


def spacing():
    gaps = defaultdict(list)
    for t in table("ddr-space.csv"):
        require({t["net_a"], t["net_b"]} == {"DB_DQ14", "DB_DMI0"} and t["layer"] == "3",
                "unexpected spacing pair")
        gaps[t["revision"]].append(Decimal(t["gap_mm"]))
    require({r: min(xs) for r, xs in gaps.items()} ==
            {"128": Decimal("0.211"), "129": Decimal("0.2915"), "130": Decimal("0.2915")},
            "L3 minimum spacing")
    print("PASS R05 | L3 DB_DMI0 / DB_DQ14, minima R128/R129/R130: 0.2110 / 0.2915 / 0.2915 mm")


def aux():
    change = record("aux-change.json")
    require(change["before"] == "Route129" and change["after"] == "Route130" and
            change["sha256"] == record("board.json")["pcb_sha256"] != change["before_sha256"],
            "AUX revision pair")
    moves = table("aux-moves.csv")
    require(len({t["via"] for t in moves}) == len(moves) == change["moved_vias"] == 12,
            "via counts")
    require(all(t["net"] == change["moved_net"] == "AUX33" and t["start_layer"] == "3" and
                t["end_layer"] == "6" and float(t["shift_mm"]) > 0 for t in moves), "via evidence")
    require(len(set(change["redrawn_zone_contours"])) == 3 and
            set(change["redrawn_zone_contours"]) <= set(change["refilled_zones_with_area_delta_gt_10um2"])
            and change["rule_count"] == 224 and all(change[k] is True for k in
            ("identical_rules", "all_line_objects_identical", "all_pad_objects_identical")),
            "recorded edit boundary")
    print("PASS R06 | AUX33 records: 12 via moves, 3 contours; 224 rules, pads and lines unchanged")


def drop():
    rows = table("dc-drop.csv")
    by_key = {(r["网络"], r["单位"]): r for r in rows}
    require(len(rows) == len(by_key) == 4, "drop record count")
    for t in rows:
        a, b = Decimal(t["R129"]), Decimal(t["R130"])
        require(a > 0 and abs(b - a - Decimal(t["R130减R129"])) < Decimal("0.0000002"),
                "delta mismatch " + t["网络"])
        require(abs((b / a - 1) * 100 - Decimal(t["相对变化_pct"])) < Decimal("0.001"),
                "relative change " + t["网络"])
    t = by_key[("AUX33", "mV")]
    require(t["工况或端子"].endswith("U86.1") and t["电流_A"] == "2.4" and
            t["网格_mm"] == "0.039" and t["量"] == "最差负载端平均压降", "AUX33 load case")
    a, b = Decimal(t["R129"]), Decimal(t["R130"])
    pct = (1 - b / a) * 100
    require(round(a, 2) == Decimal("117.20") and round(b, 2) == Decimal("60.42") and
            round(pct, 1) == Decimal("48.4"), "unexpected U86.1 result")
    for rail in ("GPU", "LOGIC"):
        other = by_key[rail, "mΩ"]
        require(other["电流_A"] == "1" and abs(Decimal(other["R130减R129"])) < Decimal("0.003"),
                f"distinct 1 A comparison {rail}")
    print(f"PASS R07 | U86.1 at 2.4 A distributed: {a:.2f} -> {b:.2f} mV (-{pct:.1f}%)"
          " | forward copper DC estimate only")


def impedance():
    data = record("impedance.json")
    t, board = data["sample"], data["scope"]
    length, model = float(t["平面_mm"]), float(t["可估_mm"])
    require(t["网络"] == "DB_DQ14" and 0 < model < length and
            abs(length - model - float(t["复杂_mm"])) < 1e-7, "interval accounting")
    require(t["制造"] == t["端到端"] == "未核" and int(t["转换数"]) == 2 and
            data["project_target_ohm"] == 40 and
            (round(float(t["最小Ω"]), 2), round(float(t["最大Ω"]), 2)) == (41.68, 42.41),
            "scope / estimates")
    pct = 100 * board["estimable_mm"] / board["planar_mm"]
    require(round(pct, 2) == 37.16 and board["nets"] == 336 and board["intervals"] == 38333
            and (board["projection_gaps"], board["affected_nets"]) == (63, 53), "scope totals")
    print(f"PASS R08 | DB_DQ14: {model:.3f}/{length:.3f} mm modeled | controlled length {pct:.2f}%"
          " | 63 projection gaps, 53 nets; end-to-end impedance unverified")


def gates():
    b, r = record("board.json"), record("reopen.json")
    m = {t["revision"]: t for t in record("milestones.json")}
    require(all((m[i]["rats"], m[i]["drc"]) == (0, n) for i, n in
                [(122, 4745), (124, 1284), (125, 321), (126, 0), (130, 0)]), "DRC timeline")
    require([m[i]["joined"] for i in (19, 50, 98, 122)] == [173, 530, 794, 842],
            "joined timeline")
    require(b["fully_joined"] == b["signal_or_supply_nets"] == m[130]["joined"] == 842
            and b["dependent_on_pours"] == 42 and b["shorts"] == b["floating"] == 0,
            "connectivity summary")
    require(b["components"] == sum(b["sides"].values()) == 1367 and
            b["physical_pads"] - b["schematic_pins"] == b["multiple_pad_pin"]["J24.20"] - 1
            and b["native_net_differences"] == b["physical_pad_differences"] == 0, "pin summary")
    x = r["after_extract"]
    require([v["board"] for v in r["eda"]] == ["Route130", "Route913", "Route914"] and
            all(v["ratlines"] == v["drc"]["totalCount"] == v["drc"]["failedItems"] == 0
                and v["drc"]["state"] == "passed" and v["drc"]["violations"] == [] for v in r["eda"]),
            "archived editor results")
    require(r["verified_files"] == 573 and r["native_files"] == 37 and x["verified_after_reopen"]
            and x["source_sha256"] == r["zip_sha256"] == b["archive_sha256"] and
            x["pcb_sha256"] == r["pcb_sha256"] == b["pcb_sha256"] and
            x["unrouted"] == x["net_differences"] == 0 and x["nets"] == 842, "archive linkage")
    print("PASS R09 | recorded DRC: R122 4745 -> R130 0; three reopen records at 0; 842 nets")
    print("HOLD | archive checks only; no new EDA run, fabrication release or hardware test")


def frames():
    pages = record("layout.json")
    zones = {z["zone"]: z for z in table("zones.csv")}
    counts = Counter()
    for pi in table("pins.csv"):
        z = pi["zone"]
        require(z in zones and pi["page"] == zones[z]["page"], "pin outside assigned sheet " + z)
        counts[z] += 1
    require({p["id"] for p in pages} == {"S%02d" % i for i in range(1, 32)} and
            len(pages) == 31, "schematic sheets")
    seen, seams = set(), 0
    for p in pages:
        for z in p["boxes"]:
            require(z in zones and z not in seen and zones[z]["page"] == p["id"], "zone " + z)
            require(0 <= counts[z] <= int(zones[z]["pins"]), "sample count " + z)
            seen.add(z)
        report = run_script("schematic-design/scripts/layout_check.py", p, stream=True)
        a = report["actual"]
        require(not a["violations"], p["id"] + " " + str(a["violations"][:3]))
        grid = a["grid"]
        for key in ("max_outer", "max_inside", "max_gap_error"):
            require(grid[key] in (0, None), p["id"] + " " + key)
        seams += len(grid["seams"])
    require(len(seen) == len(zones) == 87 and seams == 49, "zones or seams")
    require(counts["B61"] == int(zones["B61"]["pins"]) == 66 and
            sum(int(z["pins"]) for z in zones.values()) == record("board.json")["schematic_pins"],
            "B61 or complete zone summary")
    print("PASS R01 | 31 circuit sheets, 87 zones, 49 seams, no frame misalignment")


def pin_groups(rows, col):
    groups = defaultdict(list)
    for row in rows:
        endpoint = row["ref"] + "." + row["pin"]
        net = row[col] or "__NC__/" + endpoint
        groups[net].append(endpoint)
    return groups


def nets():
    pins = table("pins.csv")
    pads = table("pads.csv")
    by_pin = {(p["ref"], p["pin"]): p for p in pins}
    require(len(pins) == len(by_pin) == 132, "sample logical pins")
    anchor = by_pin["J24", "20"]
    require((anchor["page"], anchor["zone"], anchor["planned"]) == ("S25", "B61", "SHIELD"),
            "J24.20 mapping")
    expect = pin_groups(pins, "planned")
    actual = pin_groups(pins, "pcb")
    delta = run_script("hardware-supervisor/scripts/review.py",
                       {"expected": expect, "actual": actual}, "diff")
    require(delta == {}, "endpoint differences " + str(delta)[:260])

    for key, p in by_pin.items():
        require(p["planned"] == p["schematic"] == p["sch_readback"] == p["pcb"],
                "logical pin " + ".".join(key))
    seen = set()
    counts = Counter()
    for pad in pads:
        key = pad["ref"], pad["pin"]
        physical = key + (pad["local_pad"],)
        require(key in by_pin and physical not in seen, "unexpected or repeated pad " + str(physical))
        seen.add(physical)
        p = by_pin[key]
        require(p["planned"] == pad["schematic"] == pad["pcb_net"] == pad["actual_copper_net"],
                "pad " + ".".join(physical))
        counts[key] += 1
    require(len(seen) == 135 and counts[("J24", "20")] == 4, "J24.20 physical pad count")
    for key, p in by_pin.items():
        require(int(p["pad_count"]) == counts[key], "pad multiplicity " + ".".join(key))
    local = sorted(p["local_pad"] for p in pads if p["ref"] == "J24" and p["pin"] == "20")
    require(local == ["e48", "e49", "e50", "e51"], "shield pads")
    print("PASS R02 | 132 pins, 135 pads | S25 / B61 / J24.20 -> SHIELD: " + ", ".join(local)
          + " | 0 differences")


def supervision():
    issues = {r["id"]: r for r in table("supervision.csv")}
    expanded = {r["id"]: r for r in table("review.csv")}
    require(Counter(r["judgement"] for r in issues.values()) == {"FAIL": 5, "UNKNOWN": 7},
            "supervision snapshot")
    require(len(expanded) == 52 and
            Counter(r["category"] for r in expanded.values()) ==
            {"确定整改": 13, "条件整改": 1, "资料修正": 3, "待验证": 35}, "review ledger")
    for issue in issues.values():
        require(all(x in expanded for x in issue["expanded_as"].split(" / ")),
                "missing cross reference " + issue["id"])
    circuits = defaultdict(list)
    for row in table("pins.csv"):
        circuits[row["ref"]].append(row["schematic"])
    total = defaultdict(Decimal)
    included = set()
    for row in table("capacitors.csv"):
        key = row["ref"]
        require(Counter(circuits[key]) == Counter([row["rail"], row["other"]]),
                "capacitor terminals " + key)
        ground = row["other"] == "GND"
        require((row["included"] == "True") == ground, "ground return " + key)
        if ground:
            require(key not in included, "duplicated capacitor " + key)
            total[row["rail"]] += Decimal(row["nominal_uF"])
            included.add(key)
    require(len(included) == 31 and "C84" not in included and "C144" not in included, "rail count")
    outcomes = []
    for row in table("criteria.csv"):
        net = row["rail"]
        threshold = Decimal(row["strictly_greater_than_uF"])
        actual = total[net]
        status = "PASS" if actual > threshold else "FAIL"
        require(actual == Decimal(row["rated_sum_uF"]) and
                status == row["recorded"] == issues[row["issue"]]["judgement"] == "FAIL",
                "unexpected supervision result " + net)
        outcomes.append(f"{net} {actual:.1f} uF vs >{threshold} uF = {status}")
    require(len(outcomes) == 2, "two rail criteria required")
    print("PASS R03 | reproduced recorded findings | " + " | ".join(outcomes))
    print("HOLD hardware | 5 FAIL + 7 UNKNOWN in initial review; 13 correction items retained in expanded review")


def fault():
    pins = table("pins.csv")
    actual = pin_groups(pins, "pcb")
    require("J24.20" in actual["SHIELD"], "unexpected source")
    actual["SHIELD"].remove("J24.20")
    # This bounded sample contains only one SHIELD pin. An absent net is
    # represented by no entry, since the supervisor rejects empty net lists.
    if not actual["SHIELD"]:
        del actual["SHIELD"]
    actual["GND"].append("J24.20")
    result = run_script("hardware-supervisor/scripts/review.py",
                        {"expected": pin_groups(pins, "planned"), "actual": actual}, "diff", code=2)
    require(result == {"SHIELD": {"missing": ["J24.20"], "extra": []},
                       "GND": {"missing": [], "extra": ["J24.20"]}}, "wrong diagnosis")
    print("DETECTED RN1 | J24.20 missing on SHIELD, extra on GND; in-memory fault only")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    tests = {"files": verify_files, "frames": frames, "nets": nets, "supervision": supervision,
             "routing": routing, "spacing": spacing, "aux": aux, "drop": drop,
             "impedance": impedance, "gates": gates, "fault": fault}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", default="all", choices=["all", *tests])
    case = parser.parse_args().case
    for name, test in tests.items():
        if case not in (name, "all"):
            continue
        try:
            test()
        except (ValueError, OSError, KeyError, TypeError, ArithmeticError, IndexError) as error:
            raise SystemExit(f"FAIL {name} | {error}") from None


if __name__ == "__main__":
    main()
