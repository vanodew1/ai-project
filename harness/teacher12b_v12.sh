#!/bin/bash
# Make training examples: the 12B runs agent v12 (same prompt/tools the trained E4B will use) on the
# 73 training bugs, seed 1, relaxed time limit. Resumable: skips bugs already finished in earlier parts.
# Needs llama-server with the 12B on :8089. Passing traces (home grader) become training data.
cd "/d/AI Project"
export MSYS_NO_PATHCONV=1
ids=$(python - <<'PY'
import json, glob
done = set()
for f in glob.glob("harness_runs/teacher12b-v12-s1-part*/task_results.jsonl"):
    for l in open(f):
        d = json.loads(l)
        if "InternalServerError" not in str(d.get("error") or ""):
            done.add(d.get("instance_id") or d.get("task_id"))
print(" ".join(t for t in json.load(open("bench_runs/train_set.json")) if t not in done))
PY
)
[ -z "$ids" ] && { echo "all training bugs done"; exit 0; }
n=$(ls -d harness_runs/teacher12b-v12-s1-part*/ 2>/dev/null | wc -l); out=harness_runs/teacher12b-v12-s1-part$((n+1))
dir=harness_runs/agents/teacher12b-v12-s1
rm -rf $dir; cp -r pilot/submissions/agent_v12 $dir
sed -i "s/seed: 42/seed: 1/; s/gemma-4-e4b-it-qat-w4a16-ct/gemma-4-12b-it-qat-w4a16-ct/" $dir/agent.yaml
echo "running $(echo $ids | wc -w) bugs into $out"
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "D:/AI Project:/proj" \
  -e OPENAI_BASE_URL=http://host.docker.internal:8089/v1 -e OPENAI_API_KEY=EMPTY -w /proj --entrypoint python3 harness-runner:latest harness_runs/eval_kaggle_like.py eval \
  --tasks gemma-4-developer-agent/tasks.jsonl --snapshots-dir gemma-4-developer-agent/snapshots \
  --submission-dir $dir --results-dir $out \
  --max-time-minutes 10 --max-tool-calls 70 --max-turns 120 --timeout-seconds 120 --display quiet \
  --task-ids $ids > $out.out 2>&1
pilot/.venv/Scripts/python.exe harness_runs/grade_patches.py $out 2>&1 | tail -1
