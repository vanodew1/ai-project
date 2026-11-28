"""Build bench_runs/gold_known_failures.json from gold runs.

For each task where the reference fix ran its tests (exit code 1, some passed) but a few tests failed for
home-environment reasons (no network, a package missing from the official wheels), record exactly those
failing test ids. local_bench.verify then ignores only those ids for that task.

Tasks whose tests could not run at all (collection error, exit 2) are left out: they stay ungradable.

  python harness_runs/build_known_failures.py GOLD_RUN_DIR [GOLD_RUN_DIR...]
"""
import json
import sys
from pathlib import Path

OUT = Path(r"D:\AI Project\bench_runs\gold_known_failures.json")
MAX_SHARE = 0.25  # if the reference fix fails more than this share of tests, the task is not trustworthy


def main(run_dirs):
    known = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for run_dir in run_dirs:
        for row in json.loads((Path(run_dir) / "results.json").read_text(encoding="utf-8"))["tasks"]:
            ids, passed = row.get("failed_ids"), int(row.get("passed") or 0)
            if str(row.get("exit_code")) != "1" or not ids or passed == 0:
                continue
            if len(ids) > MAX_SHARE * (passed + len(ids)):
                print(f"skip {row['instance_id']}: reference fix fails {len(ids)} of {passed + len(ids)}")
                continue
            known[row["instance_id"]] = ids
    OUT.write_text(json.dumps(known, indent=1, sort_keys=True), encoding="utf-8")
    print(f"{len(known)} tasks with known home failures -> {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
