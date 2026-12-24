"""Three fault cases on temporary copies of the REV A.2 example.

Only the temporary directory is changed. Each subprocess runs the relevant
content check on its own, without using the archived file hash as a shortcut.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMATIC = "sch/单向四开关 DC-DC/100V 至 75V 3A.esch2"
PCB = "pcb/PCB1.epcb2"


def rewrite(path, doc_type, record_type, edit):
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    active, edits = False, 0
    for i, raw in enumerate(lines):
        if "||" not in raw:
            continue
        header, payload = raw.rstrip("\r\n").split("||", 1)
        kind = json.loads(header)["type"]
        if kind == "DOCHEAD":
            active = json.loads(payload.removesuffix("|"))["docType"] == doc_type
        if not active or kind != record_type or not payload.strip("|"):
            continue
        body = json.loads(payload.removesuffix("|"))
        if edit(body):
            ending = "|" if payload.endswith("|") else ""
            lines[i] = header + "||" + json.dumps(body, ensure_ascii=False) + ending + "\n"
            edits += 1
    if edits != 1:
        raise ValueError(f"expected one changed record, got {edits}")
    path.write_bytes("".join(lines).encode("utf-8"))


def rename_zone(row):
    if row["value"] == "B7 / 数字控制与在线调试":
        row["value"] = "B7 / 错误标题"
        return True


def change_first_pad():
    changed = False

    def edit(row):
        nonlocal changed
        if not changed and row["padNet"] == "SWDIO":
            row["padNet"] = "GND"
            changed = True
            return True
    return edit


def change_first_track():
    changed = False

    def edit(row):
        nonlocal changed
        if not changed and row["layerId"] == 1 and row["netName"] == "SWA":
            # Move the endpoint by 5 mil. The number of track records stays the same.
            delta = 5 if row["endX"] >= row["startX"] else -5
            row["endX"] += delta
            changed = True
            return True
    return edit


def run(path, name):
    return subprocess.run([sys.executable, "-X", "utf8", "-B", str(path / "check.py"), name],
                          capture_output=True, text=True, encoding="utf-8", check=False)


def main():
    cases = [
        ("zones", SCHEMATIC, "SCH_PAGE", "TEXT", rename_zone, "B7: title"),
        ("nets", PCB, "PCB", "PAD_NET", change_first_pad(), "SWDIO PCB pads"),
        ("layers", PCB, "PCB", "LINE", change_first_track(), "SWA: layer 1 length"),
    ]
    for name, relative, doc_type, kind, mutate, diagnostic in cases:
        with tempfile.TemporaryDirectory(prefix="eda-verify-") as tmp:
            dest = Path(tmp)
            for item in ("check.py", SCHEMATIC, PCB, "evidence/netlist.csv",
                         "evidence/routing.csv", "evidence/zones.csv"):
                target = dest / item
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(HERE / item, target)
            clean = run(dest, name)
            if clean.returncode != 0:
                sys.exit(f"FAIL {name} before injection: {clean.stderr.strip()}")
            rewrite(dest / relative, doc_type, kind, mutate)
            trial = run(dest, name)
            if trial.returncode != 1 or diagnostic not in trial.stderr:
                sys.exit(f"FAIL {name} unexpected result: {trial.stdout.strip()} {trial.stderr.strip()}")
            print(f"DETECTED {name}: {trial.stderr.strip()}")
    print("PASS: 3/3 injected changes detected on temporary copies")


if __name__ == "__main__":
    main()
