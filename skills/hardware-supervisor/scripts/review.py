"""Read-only cross-checks. No EDA mutation or automatic approval."""
import hashlib
import json
import sys
from pathlib import Path


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def present(x):
    return isinstance(x, str) and bool(x.strip())


def unique(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, "duplicate key " + k)
        out[k] = v
    return out


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def strings(items):
    require(isinstance(items, list) and items and all(map(present, items))
            and len(items) == len(set(items)), "expected nonempty distinct strings")
    return set(items)


def nets(groups):
    require(isinstance(groups, dict) and groups, "empty netlist")
    seen = set()
    result = {}
    for name, endpoints in groups.items():
        require(present(name), "missing net name")
        values = strings(endpoints)
        require(not seen.intersection(values), "endpoint on multiple nets")
        seen.update(values)
        result[name] = values
    return result


def diff(expected, actual):
    a, b = nets(expected), nets(actual)
    return {k: dict(missing=sorted(a.get(k,set())-b.get(k,set())),
                    extra=sorted(b.get(k,set())-a.get(k,set())))
            for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)}


def digest(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def file_hash(path):
    require(path.is_file() and path.stat().st_size > 0, "missing/empty " + str(path))
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot(base, sources):
    required = {"design", "netlist", "bom", "libraries", "rules", "requirements",
                "variants", "identity", "inventory"}
    require(isinstance(sources, dict) and required <= sources.keys(), "missing source groups")
    return {k: {f:file_hash(base/f) for f in sorted(strings(files))}
            for k,files in sources.items()}


STAGES = {f"G{i:02}" for i in range(12)}
CORE = {"requirements", "pages", "components", "pins", "nets", "footprints", "variants"}
STATES = {"PASS","FAIL","N/A","NOT_CHECKED","UNKNOWN","STALE","WAIVED","DEFERRED"}


def gate(base, doc, sign=None):
    blocks = []
    def check(ok, msg):
        if not ok:
            blocks.append(msg)
    for key in ("project","board","revision","run","confirmed_by","confirmed_at"):
        require(present(doc[key]), key)
    check(doc["mode"] == "full", "scope")
    check(doc["identity_confirmed"] is True, "identity")
    check(doc["erc"] == "PASS", "ERC")
    check(doc["budget"] in ("MET","NOT_HARD"), "budget")
    check(snapshot(base,doc["sources"]) == doc["snapshot"], "STALE inputs")
    for file in doc["sources"]["netlist"]:
        pair = read(base/file)
        check(not diff(pair["expected"],pair["actual"]), "net mismatch "+file)
    inventory_files = doc["sources"]["inventory"]
    require(len(inventory_files)==1, "one inventory file")
    inv = read(base/inventory_files[0])
    require(CORE <= inv.keys() and "stages" in inv, "inventory groups")
    require(strings(inv["stages"]) == STAGES, "stages")
    records = doc["checks"]
    check(set(records) == set(inv), "coverage groups")
    evidence = doc["evidence"]
    require(isinstance(evidence,dict) and evidence, "no evidence")
    for key in ("screenshot","erc_report","technical_report","handoff"):
        require(doc[key] in evidence, "missing evidence: "+key)
    for file, expected in evidence.items():
        check(file_hash(base/file) == expected, "STALE evidence " + file)
    require(len({doc[k] for k in ("screenshot","erc_report","technical_report","handoff")})==4,
            "provide distinct screenshot, ERC report, technical report and PCB handoff")
    def proof(row):
        require(strings(row["proof"]) <= evidence.keys(), "unbound proof")
        require(present(row["reason"]), "missing reason")
    counts = {}
    for group, ids in inv.items():
        wanted = strings(ids)
        rows = records.get(group,{})
        check(set(rows) == wanted, group + " coverage")
        counts[group] = {"expected":len(wanted),"recorded":len(wanted & rows.keys())}
        for item,row in rows.items():
            status = row["status"]
            require(status in STATES, "unknown status")
            counts[group][status] = counts[group].get(status,0)+1
            proof(row)
            if group in ("stages","pages","pins","nets","components","variants"):
                check(status=="PASS", item)
            elif status in ("WAIVED","DEFERRED"):
                check(row.get("critical") is False and present(row.get("owner"))
                      and present(row.get("action")) and (status=="DEFERRED"
                      and row.get("later_only") is True or status=="WAIVED"
                      and present(row.get("authorized_by"))), group+"/"+item)
            else:
                check(status in ("PASS","N/A"), group+"/"+item)
    issues = doc["issues"]
    require(isinstance(issues,dict), "issues must be object")
    for key,row in issues.items():
        proof(row)
        rank = row["priority"]
        require(rank in ("P0","P1","P2","P3"), "priority")
        state = row["state"]
        require(state in ("OPEN","VERIFIED","WAIVED"), "issue state")
        check(state=="VERIFIED" or rank=="P3" or (rank=="P2" and state=="WAIVED"
              and present(row.get("authorized_by")) and row.get("critical") is False), key)
    token = digest(doc)
    if sign is not None:
        check(sign.get("digest")==token and sign.get("decision")=="APPROVE_PCB"
              and all(present(sign.get(k)) for k in ("human","time","record")), "approval")
    status = "BLOCKED" if blocks else "AWAITING_SIGNOFF" if sign is None else "RELEASED"
    return dict(status=status, blockers=blocks, digest=token, coverage=counts)


def main(args):
    mode, path, *rest = args
    path = Path(path)
    data = read(path)
    require(mode in ("diff","snapshot","evidence","gate"), "mode")
    require(len(rest) <= int(mode=="gate"), "arguments")
    if mode == "diff":
        out = diff(data["expected"], data["actual"])
        code = 2 if out else 0
    elif mode == "evidence":
        out = {f:file_hash(path.parent/f) for f in sorted(strings(data["files"]))}
        code = 0
    elif mode == "snapshot":
        out = snapshot(path.parent,data)
        code = 0
    else:
        out = gate(path.parent,data,read(Path(rest[0])) if rest else None)
        code = {"RELEASED":0,"BLOCKED":2,"AWAITING_SIGNOFF":3}[out["status"]]
    print(json.dumps(out, indent=2))
    return code


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as exc:
        print(json.dumps(dict(status="BLOCKED",error=str(exc))))
        sys.exit(2)
