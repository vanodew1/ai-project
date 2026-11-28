#!/bin/bash
# Make training examples: the 12B runs agent v11 in the real harness on the 73 training bugs, several seeds,
# with a relaxed time limit (speed does not matter for examples). Each run is graded with the home grader;
# passing traces become training data. Needs llama-server with the 12B on :8089.
cd "/d/AI Project"
export MSYS_NO_PATHCONV=1
ids=$(python -c "import json;print(' '.join(json.load(open('bench_runs/train_set.json'))))")
run() {  # seed
  seed=$1; dir=harness_runs/agents/teacher12b-s$seed; out=harness_runs/teacher12b-train-s$seed
  [ -f $out/summary.json ] && return
  rm -rf $dir; cp -r pilot/submissions/agent_v11 $dir
  sed -i "s/seed: 42/seed: $seed/; s/gemma-4-e4b-it-qat-w4a16-ct/gemma-4-12b-it-qat-w4a16-ct/" $dir/agent.yaml
  docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "D:/AI Project:/proj" \
    -e OPENAI_BASE_URL=http://host.docker.internal:8089/v1 -e OPENAI_API_KEY=EMPTY harness-runner:latest eval \
    --tasks gemma-4-developer-agent/tasks.jsonl --snapshots-dir gemma-4-developer-agent/snapshots \
    --submission-dir $dir --results-dir $out \
    --max-time-minutes 12 --max-tool-calls 40 --max-turns 80 --timeout-seconds 120 --display quiet \
    --task-ids $ids > $out.out 2>&1
  pilot/.venv/Scripts/python.exe harness_runs/grade_patches.py $out 2>&1 | tail -1
}
for s in 1 2 3; do run $s; done
