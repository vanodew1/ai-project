#!/bin/bash
# Real-harness agent runs on the 17-bug screen set, several seeds, graded with the home grader.
cd "/d/AI Project"
export MSYS_NO_PATHCONV=1
ids=$(python -c "import json;print(' '.join(json.load(open('bench_runs/screen_set.json'))))")
run() {  # agent_dir label seed
  src=$1; label=$2; seed=$3; dir=harness_runs/agents/$label-s$seed
  rm -rf $dir; cp -r $src $dir; sed -i "s/seed: 42/seed: $seed/" $dir/agent.yaml
  out=harness_runs/real-$label-screen-s$seed
  [ -f $out/summary.json ] && return
  docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "D:/AI Project:/proj" \
    -e OPENAI_BASE_URL=http://host.docker.internal:8089/v1 -e OPENAI_API_KEY=EMPTY harness-runner:latest eval \
    --tasks gemma-4-developer-agent/tasks.jsonl --snapshots-dir gemma-4-developer-agent/snapshots \
    --submission-dir $dir --results-dir $out \
    --max-time-minutes 4.5 --max-tool-calls 40 --max-turns 80 --timeout-seconds 120 --display quiet \
    --task-ids $ids > $out.out 2>&1
  pilot/.venv/Scripts/python.exe harness_runs/grade_patches.py $out 2>&1 | tail -1
}
run pilot/submissions/agent_v11 v11 42
run harness_runs/agents/v1/sample_submission v1 1
run harness_runs/agents/v10/sample_submission v10 1
run pilot/submissions/agent_v11 v11 1
run harness_runs/agents/v1/sample_submission v1 2
run harness_runs/agents/v10/sample_submission v10 2
run pilot/submissions/agent_v11 v11 2
