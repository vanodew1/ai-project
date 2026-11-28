"""Offline research: do wrong candidate patches break the repo's EXISTING tests (before the hidden test patch)?
Run the existing versions of the test files the reference test_patch touches, on base and on each candidate."""
import json, re, sys, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import repro_oracle as ro
lb = ro.lb

def failing(box, files):
    q = " ".join(f"'{f}'" for f in files)
    box.sh(f"PYTHONSAFEPATH=1 python3 -s -m pytest {q} --junitxml=/tmp/j.xml -p no:anyio -o timeout=0 -q -x --co -q >/dev/null 2>&1; "
           f"PYTHONSAFEPATH=1 python3 -s -m pytest {q} --junitxml=/tmp/j.xml -p no:anyio -o timeout=0 -q", timeout=240)
    _, xml, _ = box.sh("cat /tmp/j.xml")
    try: root = ET.fromstring(xml)
    except ET.ParseError: return None
    bad = set()
    for tc in root.iter("testcase"):
        if tc.find("failure") is not None or tc.find("error") is not None:
            bad.add(tc.get("classname", "") + "::" + tc.get("name", ""))
    return bad

def study(iid):
    cands, _ = ro.collect(iid)
    t = ro.TASKS[iid]
    files = [f for f in lb.changed_files(t["test_patch"]) if f.endswith(".py")]
    out = {"instance_id": iid, "cands": []}
    with lb.Box(t) as box:
        box.prepare("base")
        files = [f for f in files if box.read(f) is not None]
        if not files or not cands: return out
        base = failing(box, files)
        for c in cands:
            box.sh("git checkout -q -- . && git clean -fdq")
            box.sh("cat > /tmp/c.patch", stdin=(lb.strip_protected(c["patch"]).rstrip("\n") + "\n").encode())
            ok = lb.apply_patch(box, "/tmp/c.patch")
            f = failing(box, files) if ok else None
            new = None if f is None or base is None else len(f - base)
            out["cands"].append({"resolved": c["resolved"], "new_failures": new})
    return out

bugs = sorted(json.loads((ro.ROOT / "bench_runs" / "screen_set.json").read_text()))
with ThreadPoolExecutor(4) as pool: rows = list(pool.map(study, bugs))
Path("regress_filter.json").write_text(json.dumps(rows, indent=1))
fx = [c["new_failures"] for r in rows for c in r["cands"] if c["resolved"]]
wr = [c["new_failures"] for r in rows for c in r["cands"] if not c["resolved"]]
for r in rows: print(r["instance_id"], [(c["resolved"], c["new_failures"]) for c in r["cands"]])
print("fixed candidates breaking existing tests:", sum(1 for x in fx if x), "/", len(fx))
print("wrong candidates breaking existing tests:", sum(1 for x in wr if x), "/", len(wr), " unknown:", sum(1 for x in wr if x is None))
