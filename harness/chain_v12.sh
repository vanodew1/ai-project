#!/bin/bash
# v12 (3 attempts + dt save/pick) on the 17-bug screen set, seeds 42/1/2, real harness, home grader.
# Same limits as v12's eval_config.yaml (the CLI ignores that file). Needs E4B llama-server on :8089.
cd "/d/AI Project"
export MSYS_NO_PATHCONV=1
ids=$(python -c "import json;print(' '.join(json.load(open('bench_runs/screen_set.json'))))")
for seed in 42 1 2; do
  dir=harness_runs/agents/v12-s$seed; out=harness_runs/real-v12-screen-s$seed
  [ -f $out/summary.json ] && continue
  rm -rf $dir; cp -r pilot/submissions/agent_v12 $dir; sed -i "s/seed: 42/seed: $seed/" $dir/agent.yaml
  docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "D:/AI Project:/proj" \
    -e OPENAI_BASE_URL=http://host.docker.internal:8089/v1 -e OPENAI_API_KEY=EMPTY -w /proj --entrypoint python3 harness-runner:latest harness_runs/eval_kaggle_like.py eval \
    --tasks gemma-4-developer-agent/tasks.jsonl --snapshots-dir gemma-4-developer-agent/snapshots \
    --submission-dir $dir --results-dir $out \
    --max-time-minutes 4.0 --max-tool-calls 70 --max-turns 120 --timeout-seconds 120 --display quiet \
    --task-ids $ids > $out.out 2>&1
  echo "v12 s$seed: $(pilot/.venv/Scripts/python.exe harness_runs/grade_patches.py $out 2>&1 | tail -1)"
done
