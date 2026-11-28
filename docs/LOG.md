# Work log: final stretch (Nov 28 – Dec 2, 2026)

Short, dated notes of what we did and why. Scores are on our 17-bug home test set (held out from
training), 3 runs each, unless marked Kaggle.

## Where we started (Nov 28)

- Best Kaggle score: **0.05** (v1, small model E4B). v6 (several agents in a row) got 0.01.
- v1 to v11 all tie at home: about **7 of 17**. Prompt and tool changes stopped helping.
- Kaggle takes about a day to score a submission, so only 2–3 more scores fit before Dec 2.

## Nov 28

**Plan.** Two tracks at once:
1. **v12**, a better agent with no training (`submissions/agent_v12/`).
2. **Training**: the 12B model solves practice bugs; we train a small add-on (LoRA) for E4B on
   its successful runs (`harness/teacher12b*.sh`, `make_sft_data.py`, `train_lora.py`).

**v12: what changed from v11**
- Up to 3 attempts per bug. `dt save` stores an attempt and checks whether it breaks tests
  that passed before. The best attempt stays in the code, so submitting at any time sends the best fix.
  `dt retry` starts a new attempt from the original code. A timer stops new attempts after ~130 s.
- **Edit typo fix.** E4B often ends a code block with `EOF'` or `EOF:` instead of `EOF`. Bash then
  passes that line in as code and the edit is rejected. In past runs this hit about 1 in 8 code blocks
  (18 of 139). `dt` now drops the bad line, accepts new code passed as an argument, and
  `dt write` writes test scripts the same way.
- Removed `edit_file` (a third of its calls failed). Limits: 70 tool calls, 4.0 min per bug
  (keeps the whole Kaggle run under 12 h).

**Bugs found while testing v12 (fixed before scoring)**
- The first version wiped the code after each attempt. When the model submitted right after that,
  the fix was empty. Now the best attempt stays in place.
- The first typo fix only covered `EOF'`; the model also writes `EOF:`.

**Training track**
- 12B teacher run started on the 73 training bugs. About 6–7 min per bug, and it solves roughly 1 in 4.
  Paused while v12 is tested (one model fits on the GPU at a time); `teacher12b_resume.sh` continues it.
- Training script ready: 4-bit base, rank-16 adapter on attention layers only. It's kept small
  because large adapters reportedly made Kaggle runs go over the 12 h limit.
- Still needed: the full-precision E4B weights from Kaggle (needs a Kaggle API token).

**Not done (and why)**
- v11 was not submitted. It would score about the same as v1 and would block the one-at-a-time
  Kaggle queue for about a day.
- Fixing the home test environment for fastapi (a library version mismatch) was dropped: too slow
  for the time left. It doesn't affect Kaggle.

## Results

| Version | Home (of 17), 3 runs | Kaggle |
|---|---|---|
| v1 | 8 / 7 / 5 | 0.05 |
| v11 | 7 / 7 / 7 | not sent |
| v12 | running | |

**Kaggle notebook test of v12 (2026-11-28)**
- Made `submissions/agent_v12_kaggle_cell.py`: one cell that writes the v12 folder (with the dt skill)
  into a copy of the Getting Started notebook, sets the seed, and picks the 17 screen bugs.
- Checked at home: the files it writes match agent_v12 exactly. Next: run seeds 1 and 2 on Kaggle.
