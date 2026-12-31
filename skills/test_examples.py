#!/usr/bin/env python3
"""Exercise the bundled PCB training examples. Expected nonzero exits are checked explicitly."""
from pathlib import Path
import json
import os
import subprocess
import sys

PCB = Path(__file__).resolve().parent / "pcb-layout"
CASES = [
    ("D01", 3, "read_device_rules.py assets/device-rules.example.json --context assets/device-context.example.json --ref U4 --phase routing --net SW_A",
     "U4, 3 selected, 2 missing sources",
     lambda x: x["ref"] == "U4" and x["selected_count"] == 3 and len(x["gaps"]) == 2),
    ("D02", 1, "check_impedance.py assets/impedance-example/rules.json assets/impedance-example/board.json assets/impedance-example/mapping.json",
     "4 paths, expected subset failure", lambda x: x["path_count"] == 4 and x["subset"] == "failure"),
    ("D03", 0, "length_inventory.py assets/impedance-example/board.json --details",
     "12 straight lines, 2 vias, 80 mm",
     lambda x: len(x["objects"]) == 14 and x["snapshot_total"]["line_count"] == 12
     and x["snapshot_total"]["via_count"] == 2 and x["snapshot_total"]["straight_mm"] == 80.0),
    ("D04", 1, "inspect_traces.py assets/impedance-example/board.json assets/trace-scope.example.json",
     "failure at U1.C2 on b1, missing exit limit at U8.H2",
     lambda x: x["failures"] == ["U1.C2: above required on b1"]
     and x["gaps"] == ["U8.H2: no evidenced exit limit"]),
    ("D05", 0, "measure_tuning.py assets/tuning-example.json",
     "CMD_A L3, centerline delta +1.331371 mm", lambda x: x["net"] == "CMD_A" and x["layer"] == "L3"
     and abs(x["centerline_delta_mm"] - 1.331370849898476) < 1e-8),
]


def main():
    for key, expected, args, diagnostic, check in CASES:
        cmd = [sys.executable, "-B", "scripts/" + args.split()[0], *args.split()[1:]]
        p = subprocess.run(cmd, cwd=PCB, capture_output=True, env={
            **os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
        if p.returncode != expected:
            raise SystemExit(f"FAIL {key} exit {p.returncode}, expected {expected}")
        x = json.loads(p.stdout)
        if x.get("source") != "demo" or not check(x):
            raise SystemExit(f"FAIL {key} expected {diagnostic}")
        print(f"PASS {key} | demo, child exit {expected} | {diagnostic}")


if __name__ == "__main__":
    main()
