"""Turn passing real-harness traces into chat-format training examples for the E4B LoRA.

  python harness_runs/make_sft_data.py OUT.jsonl RUN_DIR [RUN_DIR...]

A trace is kept only if the home grader marked its bug resolved (RUN_DIR/home_grades.json) and the bug is
not in the held-out lists (screen set + train_heldout_test). Each example is
{"id", "messages": [system, user, assistant/tool turns...]} in OpenAI-style chat format; the agent's thinking
text goes in "reasoning_content" so the training script can place it in Gemma's thought channel.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELD_OUT = set(json.load(open(ROOT / "bench_runs" / "screen_set.json"))) | set(
    json.load(open(ROOT / "bench_runs" / "train_heldout_test.json")))


def as_obj(x):
    if isinstance(x, str):
        try:
            return json.loads(x)
        except ValueError:
            return x
    return x


def convert(trace):
    msgs = []
    for s in trace["steps"]:
        src = s.get("source")
        text = s.get("message") or ""
        if src == "system":
            msgs.append({"role": "system", "content": text})
        elif src == "user":
            msgs.append({"role": "user", "content": text})
        elif src == "agent":
            calls = as_obj(s.get("tool_calls")) or []
            turn = {"role": "assistant", "content": "", "reasoning_content": text}
            if calls:
                turn["tool_calls"] = [{"id": c["tool_call_id"], "type": "function",
                                       "function": {"name": c["function_name"],
                                                    "arguments": json.dumps(as_obj(c["arguments"]))}}
                                      for c in calls]
            else:
                turn = {"role": "assistant", "content": text}
            msgs.append(turn)
            obs = as_obj(s.get("observation"))
            if calls and obs:
                content = obs.get("content") if isinstance(obs, dict) else obs
                msgs.append({"role": "tool", "tool_call_id": calls[0]["tool_call_id"],
                             "name": calls[0]["function_name"], "content": str(content)})
            if calls and any(c["function_name"] == "submit_patch" for c in calls):
                break  # nothing after the submit is worth imitating
    return msgs


def main():
    out, runs = sys.argv[1], sys.argv[2:]
    kept, skipped = [], {"not resolved": 0, "held out": 0, "no trace": 0}
    for run in map(Path, runs):
        grades = json.load(open(run / "home_grades.json"))
        for iid, g in grades.items():
            if iid in HELD_OUT:
                skipped["held out"] += 1
                continue
            if not g.get("resolved"):
                skipped["not resolved"] += 1
                continue
            tp = run / "traces" / f"trace_{iid}.json"
            if not tp.exists():
                skipped["no trace"] += 1
                continue
            kept.append({"id": f"{run.name}/{iid}", "messages": convert(json.load(open(tp, encoding="utf-8")))})
    with open(out, "w", encoding="utf-8") as fh:
        for ex in kept:
            fh.write(json.dumps(ex) + "\n")
    print(f"kept {len(kept)} examples ({len({e['id'].split('/')[1] for e in kept})} distinct bugs); skipped {skipped}")


if __name__ == "__main__":
    main()
