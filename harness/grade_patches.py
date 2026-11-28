"""Grade patches from a real-harness run with the home bench grader (local_bench.verify).

The real harness runs the agent exactly as Kaggle does; the home grader's environment is the one whose
56 gradable tasks were checked against the reference fixes.

  python harness_runs/grade_patches.py RUN_DIR [RUN_DIR...]   grade every patch in each run
  python harness_runs/grade_patches.py --dummy ID [ID...]       grade a harmless one-comment patch
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilot" / "submissions"))
import local_bench as lb  # noqa: E402

TASKS = {t["instance_id"]: t for t in lb.load_tasks()}
FREE = set()  # dummy-patch check: the home grader has no free passes


def dummy_patch(task):
    """A patch that adds one comment line to the first file the reference fix touches."""
    path = lb.changed_files(task["patch"])[0]
    return (f"--- a/{path}\n+++ b/{path}\n@@ -1,0 +1,1 @@\n+# no-op\n")


def grade_one(item):
    iid, patch = item
    r = lb.verify(TASKS[iid], patch)
    return iid, r


def main():
    args = sys.argv[1:]
    if args[:1] == ["--dummy"]:
        items = [(i, dummy_patch(TASKS[i])) for i in args[1:]]
        with ThreadPoolExecutor(4) as pool:
            for iid, r in pool.map(grade_one, items):
                print(iid, "PASSES WITH NO REAL FIX" if r["resolved"] else "fails (good)", r["error"])
        return
    for run in args:
        run = Path(run)
        items = [(p.stem, p.read_text(encoding="utf-8")) for p in sorted((run / "patches").glob("*.patch"))]
        rows = [json.loads(line) for line in open(run / "task_results.jsonl", encoding="utf-8")]
        for row in rows:  # tasks that ended with no patch file
            if row["instance_id"] not in {i for i, _ in items}:
                items.append((row["instance_id"], ""))
        with ThreadPoolExecutor(4) as pool:
            results = dict(pool.map(grade_one, items))
        (run / "home_grades.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
        fixed = sorted(i for i, r in results.items() if r["resolved"])
        real = [i for i in fixed if i not in FREE]
        print(f"{run.name}: {len(fixed)}/{len(results)} fixed, {len(real)} excluding free bugs: {real}")


if __name__ == "__main__":
    main()
