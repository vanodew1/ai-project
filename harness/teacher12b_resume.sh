#!/bin/bash
# Resume the 12B teacher run (seed 1) on the training bugs not yet done in teacher12b-train-s1*.
# Needs llama-server with the 12B on :8089. Results go to teacher12b-train-s1-partN.
cd "/d/AI Project"
export MSYS_NO_PATHCONV=1
ids=$(python - <<'PY'
import json, glob
done = set()
for f in glob.glob("harness_runs/teacher12b-train-s1*/task_results.jsonl"):
    for l in open(f):
        d = json.loads(l)
        if not str(d.get("error") or "").startswith("Sandbox execution error: litellm.InternalServerError"):
            done.add(d.get("instance_id") or d.get("task_id"))
print(" ".join(t for t in json.load(open("bench_runs/train_set.json")) if t not in done))
PY
)
n=$(ls -d harness_runs/teacher12b-train-s1-part* 2>/dev/null | wc -l); out=harness_runs/teacher12b-train-s1-part$((n+2))
dir=harness_runs/agents/teacher12b-s1
rm -rf $dir; cp -r pilot/submissions/agent_v11 $dir
sed -i "s/seed: 42/seed: 1/; s/gemma-4-e4b-it-qat-w4a16-ct/gemma-4-12b-it-qat-w4a16-ct/" $dir/agent.yaml
echo "resuming $(echo $ids | wc -w) bugs into $out"
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "D:/AI Project:/proj" \
  -e OPENAI_BASE_URL=http://host.docker.internal:8089/v1 -e OPENAI_API_KEY=EMPTY harness-runner:latest eval \
  --tasks gemma-4-developer-agent/tasks.jsonl --snapshots-dir gemma-4-developer-agent/snapshots \
  --submission-dir $dir --results-dir $out \
  --max-time-minutes 12 --max-tool-calls 40 --max-turns 80 --timeout-seconds 120 --display quiet \
  --task-ids $ids > $out.out 2>&1
pilot/.venv/Scripts/python.exe harness_runs/grade_patches.py $out 2>&1 | tail -1
