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

**Later on Nov 28: making home runs match Kaggle**
- v12, first home pass: **8 of 17** (v11 7, v1 8 on the same pass). It solved 3 bugs v11 missed and missed 2 that v11 solved.
  The model usually stops after one attempt, so the extra attempts are rarely used.
- Decision: put the GPU on training instead of more v12 passes. The other v12 passes can run in a free Kaggle notebook.
- **Two home vs Kaggle differences found and fixed** (all earlier home scores were measured without them):
  1. Thinking length. Kaggle caps the model's thinking at 2,048 tokens per step; our home server had no cap. The 12B
     thought until it was cut off and never ran a command. Fix: `--reasoning-budget 2048` on the home server.
  2. History compaction. Kaggle's scoring script summarises old steps once a run passes ~14k tokens (harness guide 7.2);
     the public command line leaves it off, so long runs overflowed the 32k window. Fix: `harness/eval_kaggle_like.py`
     runs the same harness with Kaggle's exact settings.
- Training data: the 12B now runs agent v12 (the same prompt and tools the trained model will use) on the 73 training bugs.
- Base model for training: `gemma-4-e4b-it-qat-q4_0-unquantized` from the competition's Kaggle model page. It is the
  full-precision form of the quantization-aware model that Kaggle serves.

## Results

| Version | Home (of 17), 3 runs | Kaggle |
|---|---|---|
| v1 | 8 / 7 / 5 | 0.05 |
| v11 | 7 / 7 / 7 | not sent |
| v12 | 8 / – / – (no thinking cap, no compaction) | |

**Kaggle notebook test of v12 (2026-11-28)**
- Made `submissions/agent_v12_kaggle_cell.py`: one cell that writes the v12 folder (with the dt skill)
  into a copy of the Getting Started notebook, sets the seed, and picks the 17 screen bugs.
- Checked at home: the files it writes match agent_v12 exactly. Next: run seeds 1 and 2 on Kaggle.

**v12b: fix for Kaggle shared /tmp (2026-11-28)**
- Found: on Kaggle the harness runs every bug as a plain process on one machine, so v12's `dt` kept
  attempts in one shared `/tmp/dt`. From bug 2 on it counted earlier bugs' attempts and could apply their patches.
- v12b keeps each bug's attempts and clock in its own folder (keyed on the workspace path). Same behavior at home.
- Tested with two fake tasks: v12 said "Attempt 2" on the second task, v12b says "Attempt 1". Cell: `agent_v12b_kaggle_cell.py`.

**Kaggle v12 seed 1 result (2026-11-28)**
- Kaggle grader: 2/17 resolved (fastapi_14301; requests_6644 counted resolved with an empty patch). Home seed 42 was 8/17.
- Shared-/tmp bug confirmed: the attempt counter climbed 1 -> 12 across bugs. In 7 bugs the agent made an edit,
  `dt save` then said "all attempts used", restored another bug's attempt, and the fix was lost (patch size 0).
- v12b (per-task state) is the fix; running it next on the same seed.

**Repo cleanup for sharing (2026-11-28)**
- Repo renamed gemma-pilot -> ai-project. Removed 5 harness/*.sh run scripts (paths for one PC only; still on disk, now ignored).
- Added docs/learning-path.md and docs/learning-path-context.md. `dt show FILE START-END` now works like `dt lines`.

**Kaggle v12b seed 1 result (2026-11-28)**
- Kaggle grader: 4/17 resolved (fastapi_14077, 14301, 14786, requests_6644), vs v12 2/17 on the same seed.
- Fix confirmed: every bug started at "Attempt 1", retries happened again, and 15/17 bugs kept a patch (v12: 6/17).
- Still weak: `dt replace` rejects many edits (indentation), and `dt save` hits its 45 s test cap on requests bugs.
- Home grader on the same v12b patches: 7/17 (adds requests_7205, 7309, 7315, which the notebook grader marked failed).
  v12 on the same seed: 1/17 at home. Home seed 42 for v12 was 8/17.

**v13: dt fixes from the Kaggle v12b traces (2026-11-28)**
- Read all 34 Kaggle traces. Main losses: line ranges in `dt show` failed (29 calls), line-number edits were stale or cut a
  statement (32 rejections in v12b), bad edits that parsed were accepted, and `dt save` timed out on requests (test_requests.py needs network).
- v13 dt: `show` takes ranges and prints small/text files in full; `Class.method` lookup; new `dt edit` (old lines ===== new lines, no line
  numbers); auto indentation repair; compile check; warnings for duplicated/removed lines; `find TEXT FILE` greps the file; save runs related tests first.
- Prompt: use `dt edit`, dt is a shell command not a tool, single quotes for find, no empty submits, retry when tests break. Cell: `agent_v13_kaggle_cell.py`.

**Kaggle v13 seed 1 + v14 (2026-11-28)**
- v13 home grade 7/17 (same count as v12b, different bugs: +14794, +14851, -14301, -6644). The model used dt edit 61 times but only
  13 worked: it pasted "131|" numbers into the new lines, added line numbers as arguments, or escaped quotes as \".
- v14 dt edit accepts all of those, picks the copy near the last dt show when a block repeats, and unescapes \" text.
  Replaying the v13 Kaggle edits on the real snapshots: 7/49 succeed with v13 dt, 24/49 with v14 (the rest quote code that is not in the file).
- **v14 Kaggle seed 1: 10/17 at home** (Kaggle grader 9/17), all 17 bugs kept a patch. v12b 7, v13 7, v12 1 on the same seed.
  New: 14458, 14492, 14873, 9753 (all had failed edits before). Every dt edit in the run landed after at most 3 tries.

## v14 Kaggle seed 2 + v15 (2026-11-28)
- v14 seed 2 on Kaggle: 6/17 by the Kaggle grader (seed 1 was 9). Files lost when the session reset, so no home grade.
- Found: the official harness deletes changes to pyproject.toml, setup.cfg, tox.ini, conftest.py and test files before grading (verification.py). On 14492 the agent only edited pyproject.toml, so its patch was empty.
- v15 = v14 + dt warns right after an edit to one of those files, dt save leaves them out (and does not use up an attempt if nothing else changed), prompt says so.

**Kaggle section 5 fix (2026-11-28)**
- v15 run failed every bug in 5 s: App rejected EventsCompactionConfig (class loaded twice in the notebook). Cell now passes a plain dict, which App always accepts.
- v15 also (from the v14 seed 1 traces and the seed 2 log):
  - dt save runs whole test files first (as the grader does) and prints each broken test's error message; it refuses to save the same broken change twice. Before, a `-k` name filter missed broken tests (7205, 14851).
  - dt understands START-100, START-1 END-20, AFTER_LINE 5 and END. `dt edit FILE N` with no new lines no longer deletes the line. Inline words form one line. A failed edit always restores the file. Output goes to stdout only, because the harness hides stdout on failure.
  - It reports a no-op edit as NO CHANGE and shows which old lines an edit replaced. unescape no longer adds blank lines. dt find keeps quoted keys like "$ref" as search terms.
  - Replay of the past Kaggle edits with the v15 dt: v14 traces 12 -> 14 OK, v13 traces 24 -> 28 OK.

## v16 (2026-11-28): research-driven find/show changes
- Research (17 bugs x 4 Kaggle runs, published scaffolds, harness settings) showed the agent mostly fails by editing the wrong function, and it uses only ~63 of 240 s.
- `dt find` now also lists the 6 best-matching functions with line ranges. It skips docs/scripts unless the issue is about docs, and keeps short quoted keys like "$ref". Offline check on the 17 snapshots: gold function listed 0 -> 11 of 16; gold file in top 3: 11 -> 13.
- `dt show` prints the "relies on" hints before the code and cuts code to fit the harness's 5000-char output (the hints used to get cut off; for 9555 they point at the gold function).
- Prompt: the repro must call the real library, not a mock.
- v15 Kaggle seed 1: 8/17 home grade (v14 seed 1: 10). It lost 14492 (edited tutorial001 instead of tutorial001_1), 9753 (first opened scripts/translate.py) and 6644, and gained 7315. The same mistakes still happen: wrong function on 7427 (proxy_bypass_registry), and a pile of failed line-number edits on 9555. v16's find/show changes target 9753, 7427 and 9555.
- v16 Kaggle seed 1: 7/17 home grade (Kaggle grader 4). New: requests_7427 solved for the first time ever (dt find listed should_bypass_proxies first); 7205 and 7315 solved too. Lost: 14873, because v16 cut long dt show output to fit and the agent never saw the __init__ body. Also lost 14458 and 14794 (different logic, model luck) and 6644.

## v17 (2026-11-28)
- dt show NAME on a long function (fastapi's huge Doc() signatures) shows the first lines, skips the rest of the signature/docstring with a note, and shows the body. For 14873 the whole APIRouter.__init__ body now fits in 2.7k chars.
- dt save removes stray untracked files created by shell redirects (14077's patch had a junk file named "=0.40.0,").

## v18 (2026-11-29): research on bigger levers
- Research covered sub-agents/multi-agent in ADK, LoRA status, the unused built-in tools and sampling. Notes are local only.
- Dropped:
  - Graph tools: the gold function in 6/16 vs dt find's 11/16, and 0 new.
  - Parallel/Loop agents: shared /workspace, nudges restart workflows.
  - Callbacks: the harness ignores them.
  - Skill resources: never loaded.
- v18 = v17 plus:
  - A `diff_reviewer` sub-agent (agent_tool, include_contents none, temperature 0). It checks `git diff` against the issue once before submit; on a concrete FAIL the agent retries. Loads in the official compiler (CPU dry run).
  - dt save makes attempt 2 the default after attempt 1 (in ~100 runs, dt retry was used 3 times). The same fix twice reports "two attempts agree" and goes to review.
  - thinking_budget 2048 -> 3072 and max_output_tokens 4096 -> 6144 (thinking hit the cap mid-sentence in 10 steps).
- LoRA: no adapter yet. The self-play data is still being collected by the training chat. Possible crash in train_lora.py:98 (target_modules also match vision/audio layers), reported to the user.

## LoRA: E4B self-training (2026-11-29)
- Data: E4B ran v12 on the 73 train_set bugs with 3 seeds at Kaggle limits (`e4b_selfplay.sh`). It solved 8, 6 and 11 per seed. That gave 25 passing traces across 14 bugs (`make_sft_data.py`); the screen set was held out.
- Training (`train_lora.py`): QLoRA, rank 16, q/k/v/o on the language model only, 2 epochs, 8 steps, 9 min on the 16 GB GPU. Loss 0.34 -> ~0.24. Adapter is 36 MB.
- Fixes needed to fit in 16 GB:
  - No `prepare_model_for_kbit_training`, which upcast the 2.8B embedding params to fp32.
  - Per-layer embedding table kept in CPU RAM.
  - Loss computed in chunks on trained tokens only (full logits would be 8 GB).
  - sdpa attention for text, eager for audio.
  - Max length 12288.
- Home A/B (v14, screen set, llama.cpp with a GGUF LoRA, `chain_lora.sh`):

  | seed | v14 + LoRA | v14 |
  |---|---|---|
  | 1 | 6/17 | 5/17 |
  | 2 | 8/17 | 12/17 |
  | total | 14/34 | 17/34 |

  No sign of a gain. The same config swung 5 -> 12 between seeds.
- Kaggle check (v19 + adapter, run-d) is pending.
