"""Offline research: could the agent's own repro scripts pick the right patch among several candidates?

For every screen bug: collect the distinct candidate patches from all real-harness runs and the last
/tmp/*.py repro script each trajectory wrote. In one container per bug, run every repro on the base code
and on each candidate. A repro "discriminates" when it fails (nonzero exit) on base. Then simulate:
pick the candidate that the most discriminating repros pass, and compare with the true grades.

  python harness_runs/repro_oracle.py            -> harness_runs/repro_oracle.json + summary
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pilot" / "submissions"))
import local_bench as lb  # noqa: E402

RUNS = [r for r in sorted((ROOT / "harness_runs").glob("real-v*-screen-s*")) if (r / "home_grades.json").exists()]
TASKS = {t["instance_id"]: t for t in lb.load_tasks()}
HEREDOC = re.compile(r"cat\s*>\s*(/tmp/[\w.-]+\.py)\s*<<\s*'?(\w+)'?\n(.*?)\n\2", re.S)


def norm(p):
    return tuple(sorted(l[0] + re.sub(r"\s+", "", l[1:]) for l in p.splitlines()
                        if l[:1] in "+-" and not l.startswith(("+++", "---")) and l[1:].strip()))


def collect(iid):
    cands, repros = {}, []
    for run in RUNS:
        grades = json.loads((run / "home_grades.json").read_text(encoding="utf-8"))
        pf = run / "patches" / f"{iid}.patch"
        patch = pf.read_text(encoding="utf-8") if pf.exists() else ""
        if patch.strip():
            cands.setdefault(norm(patch), {"patch": patch, "resolved": grades.get(iid, {}).get("resolved", False),
                                           "runs": []})["runs"].append(run.name)
        tf = run / "traces" / f"trace_{iid}.json"
        if tf.exists():
            last = None
            for step in json.loads(tf.read_text(encoding="utf-8"))["steps"]:
                for call in step.get("tool_calls") or []:
                    cmd = (call.get("arguments") or {}).get("command") or ""
                    for m in HEREDOC.finditer(cmd):
                        last = m.group(3)
            if last:
                repros.append({"run": run.name, "code": last})
    return list(cands.values()), repros


def run_repros(box, repros):
    out = []
    for i, r in enumerate(repros):
        box.sh(f"cat > /tmp/r{i}.py", stdin=r["code"].encode("utf-8"))
        rc, so, se = box.sh(f"cd /workspace && python /tmp/r{i}.py", timeout=60)
        out.append(rc)
    return out


def study(iid):
    cands, repros = collect(iid)
    row = {"instance_id": iid, "n_cands": len(cands), "n_fixed_cands": sum(c["resolved"] for c in cands),
           "n_repros": len(repros)}
    if not cands or not repros:
        return row
    with lb.Box(TASKS[iid]) as box:
        box.prepare("base")
        base = run_repros(box, repros)
        for c in cands:
            box.sh("git checkout -q -- . && git clean -fdq")
            box.sh("cat > /tmp/c.patch", stdin=(lb.strip_protected(c["patch"]).rstrip("\n") + "\n").encode())
            c["applied"] = lb.apply_patch(box, "/tmp/c.patch")
            c["rc"] = run_repros(box, repros) if c["applied"] else [None] * len(repros)
    row["base_rc"] = base
    row["cands"] = [{k: c[k] for k in ("resolved", "runs", "applied", "rc")} for c in cands]
    return row


def main():
    bugs = sorted(json.loads((ROOT / "bench_runs" / "screen_set.json").read_text()))
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(study, bugs))
    (ROOT / "harness_runs" / "repro_oracle.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    disc_total = rep_total = 0
    for r in rows:
        if "cands" not in r:
            print(r["instance_id"], "no data")
            continue
        disc = [i for i, rc in enumerate(r["base_rc"]) if rc not in (0, None)]
        disc_total += len(disc)
        rep_total += len(r["base_rc"])
        scored = [(sum(c["rc"][i] == 0 for i in disc), c["resolved"]) for c in r["cands"]]
        top = max(s for s, _ in scored) if scored else 0
        picks = [ok for s, ok in scored if s == top]
        print(f"{r['instance_id']:15} cands {r['n_cands']} fixed {r['n_fixed_cands']} repros {r['n_repros']}"
              f" discriminating {len(disc)} | scores fixed={[s for s, ok in scored if ok]}"
              f" wrong={[s for s, ok in scored if not ok]} | pick-fixed-rate {sum(picks)/len(picks):.2f}")
    print(f"repros failing on base (could act as tests): {disc_total}/{rep_total}")


if __name__ == "__main__":
    main()
