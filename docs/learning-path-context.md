# Context: Learning-Path Effort

Companion to **`learning-path.md`**. Says why the plan looks the way it does and where things
stand. Old versions saved as `*.old-2026-11-23.md`.

## What this is
A learning path so the user can explain our Gemma agent project end to end for the AI course
(CS/CE 351/363, Group 9, "Improving a Gemma 4 coding agent").

## The bar (updated 2026-11-28)
- Earlier: prof said deep mechanistic understanding = full marks.
- **2026-11-28:** prof said the Rung 1 depth was too much and to **keep it project-specific**. A
  question the user asked from CS329Z notes was "too much".
- So: a clear general picture of how each piece of *our* pipeline works and why, in plain words.
  Nothing outside the project loop.

## What changed in the plan
- Dropped: CS329A/CS329Z lectures, 3Blue1Brown, Illustrated Transformer, Attention / LoRA / QLoRA /
  Hinton / Gemma 3 papers, the self-improving-agents rung, the Stanford appendix.
- Kept as papers: only the three from our proposal (SWE-bench, SWE-agent, Reflexion), one line each.
- Study material is now our own files (harness README, agent configs, run traces, grading scripts).
- Rungs reordered around the project: 0 task+grading, 1 loop, 2 E4B, 3 prompt/tools/skill,
  4 measuring, 5 LoRA + 12B teacher, 6 capstone.
- Accuracy fix: our "distillation" is training E4B on the 12B teacher's *passing runs*, not Hinton
  soft targets. Stated that way in Rung 5.

## Things to have straight for the prof
- Proposal said 31B was the only allowed model; that was wrong (31B/12B/E4B/E2B allowed). We use E4B.
- Proposal's plan (search tool A + test-and-retry B) = our v1/v6; later versions (v7–v11) and LoRA came after.
- LoRA is the step beyond the proposal (proposal called it an optional extra).

## Progress (as of 2026-11-28)
- Rung 0 done. Watched Karpathy Intro to LLMs and CS329Z #1 (no longer needed).
- Next: Rung 1 exercise on `harness_runs/real-v11-screen-s42/traces/trace_requests_7205.json`.

## Open threads
- Check the LoRA teacher-run status before presenting Rung 5 (teacher script ready, runs not seen in files).
- Kaggle final deadline 2026-12-02.

## Working style
- Plain language, show-and-teach every step, one rung per sitting, each with a small explainer.
