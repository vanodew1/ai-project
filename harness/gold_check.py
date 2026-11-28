"""Grade dev tasks with the real harness grading path (verify_task), once with the reference fix and
once with an empty patch. A task is usable for scoring only if gold passes and empty fails.

Run inside the harness-runner image (see chain scripts). Args: --image IMAGE [task ids...]
"""
import asyncio
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from swegemma.cli import _build_cli_model_registry
from swegemma.config import EvalConfig
from swegemma.deduplication import resolve_task_snapshot_paths
from swegemma.harness.verification import verify_task
from swegemma.models import load_tasks
from swegemma.sandbox import ContainerConfig, ContainerManager

args = sys.argv[1:]
image = "swebench-sandbox:latest"
if args[:1] == ["--image"]:
    image, args = args[1], args[2:]
DATA = Path("gemma-4-developer-agent")
SUB = Path("pilot/submissions/agent_v11")
OUT = Path(f"harness_runs/gold_check-{image.split(':')[0]}.json")

config = EvalConfig(tasks_path=DATA / "tasks.jsonl", snapshots_dir=DATA / "snapshots",
                    results_dir=Path("harness_runs/gold_check_tmp"), submission_dir=SUB,
                    models=_build_cli_model_registry(SUB), image=image)
sandbox = ContainerManager(ContainerConfig(image=image, timeout_seconds=300))
tasks = [t for t in load_tasks(DATA / "tasks.jsonl") if not args or t.instance_id in args]


def grade(task, patch):
    snap, base, ppath = resolve_task_snapshot_paths(DATA / "snapshots", task.instance_id, task.repo)
    res = asyncio.run(verify_task(sandbox, config, task, snap, base_snapshot_path=base, patch_path=ppath,
                                  agent_patch=patch))
    return res.resolved, (res.test_output or "")[-300:]


def check(task):
    gold_ok, gold_tail = grade(task, task.patch)
    empty_ok, _ = grade(task, "")
    row = {"instance_id": task.instance_id, "repo": task.repo, "gold": gold_ok, "empty": empty_ok,
           "usable": gold_ok and not empty_ok, "gold_tail": "" if gold_ok else gold_tail}
    print(json.dumps({k: row[k] for k in ("instance_id", "gold", "empty", "usable")}), flush=True)
    return row


with ThreadPoolExecutor(4) as pool:
    rows = list(pool.map(check, tasks))
OUT.write_text(json.dumps(rows, indent=1), encoding="utf-8")
by = {}
for r in rows:
    b = by.setdefault(r["repo"], [0, 0, 0])
    b[0] += r["usable"]
    b[1] += r["empty"]
    b[2] += 1
print("USABLE", sum(r["usable"] for r in rows), "of", len(rows), "| per repo [usable, free, total]:", by)
