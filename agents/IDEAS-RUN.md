# Ideas run (autonomous, started 2026-11-02)

The one output file for the autonomous "find better ideas" run. Everything done in the run is recorded here.

## Catch-up prompt (paste on the laptop)

> Read agents/IDEAS-RUN.md top to bottom, then agents/PROJECT-BRIEF.md and agents/SESSION-HANDOFF.md. Summarise in plain words what the autonomous run found, which idea it recommends, what was actually tested and what numbers came out, then continue the grilling session from the open questions at the end of IDEAS-RUN.md.

## Context at start of run

- **Project:** Group 9 (Syed Ibad Asim, Areesha Ashfaq). Kaggle "Gemma 4 Developer Agent" main track (Dec 2) plus the Paper Track (Nov 12). Goal: course grade is the floor; win a paper-track prize; stretch goal is the E4B $10k small-model bonus.
- **Hard rules:**
  - Only official competition rules, models and data.
  - The user and partner write all prose.
  - Push only as `vanodew1`, with no AI attribution in commits.
- **Paper plan before this run:**
  - Question: where does each Gemma size (E2B, E4B, 12B) break as the search-word picker for file localization, and which cheap fixes recover it?
  - Fixes to test: voting, code-name merge, forced JSON, 3-shot.
  - Data: the 129 competition dev tasks.
- **Competition data:** not downloaded yet; it needs the user's Kaggle identity verification and a `kaggle.json` token. Until then, the only runnable data is the 55 old SWE-bench pilot issues. They're for **code checks and early signals only, never paper numbers.**
- **Pilot results on the 55 issues:**
  - Hit@1: 12B 80, E4B 69, E2B 71, rules 69, BM25 58.
  - Hit@3: 12B 93, E4B 85, E2B 80.
- **Machine:** RTX 5070 Ti 16 GB. Ollama models: gemma4:12b, e4b, e2b. WSL2 and Docker are installed.

## Run log

### 1. Sharpen (pstack:sharpen)

- Don't brainstorm cold. First measure where the small models fail, then aim new methods at the biggest failure.
- Raw material: the cached model replies and the per-issue misses.
- Proof that something works: rerunnable scripts, paired tests, and later the leaderboard.
- The final choice of direction stays with the user.

### 2. Failure analysis on the pilot (code-check data, n = 55)

| | Rules | 12B | E4B | E2B | BM25 |
|---|---|---|---|---|---|
| Hit@1 (issues) | 38 | 44 | 38 | 39 | 32 |
| Mean identifiers / paths / error strings per reply | – | 8.8 / 2.3 / 1.3 | 5.4 / 2.7 / 1.1 | 7.3 / 1.3 / 1.2 | – |
| Reply names the gold file among its paths | – | 33 | **35** | 16 | – |

- **Combined ceiling:** at least one method gets Hit@1 on 51/55 issues. The methods make different mistakes.
- **E4B misses (17):** the gold file is still in E4B's top 3 for 9 of them, and in its top 5 for 13.
- **Model disagreement:** 12B-only hits 9, E4B-only hits 3.
- **Main finding:** E4B often *names the right file itself* (35/55, more than 12B), but its other keywords are surface-level API words (`requests.get`, `Session`), so hub files outscore the right one. 12B instead guesses *internal* names it has never seen (`prepare_headers`, `iter_content`), which hit the defining file.
- **So:** small models are weak at *generating* internal names but seem able to *recognise* the right file. That points to methods where the small model **chooses from grounded candidates** instead of guessing search words.

### 3. Swarm brainstorm (pstack:swarm; 4 Opus workers, rank-all)

| Worker | Top idea | Also proposed |
|---|---|---|
| A, selector | **Ground-then-Choose:** the model picks one of the top-5 files, shown as outlines | Hub-challenge duel; yes/no logprob rerank |
| B, competition graphs | Seeded PageRank rerank over the official call graph | Audit of the official graph tools (Best New Resource angle); one-call "symbol cards" skill |
| C, E4B agent | **Pipeline inside a skill:** `locate.py`, then model picks, then one SEARCH/REPLACE edit, `apply.py` tests it, `finish.py` | Test-filtered k-sampling; format LoRA |
| D, wild cards | **"Pick, don't write":** the recognition–generation gap across sizes | Per-stage gold benchmark for the 129 tasks (resource); dev-set memorization; oracle ladder |

**Convergence:** A, C and D independently reached the same core idea: **give small models grounded choices instead of asking them to generate.** B adds a graph signal and C adds the way it ships in the E4B agent.

### 4. Research check (mattpocock-skills:research, background agent)

- **Already published in general form:**
  - arXiv:2410.17820 (on puzzles): models of every size judge equally well, but bigger models generate much better.
  - arXiv:2412.02674: the generation–verification gap grows with model scale.
- **Closest in code:** BLAgent, arXiv:2605.17965. On a weak retriever, LLM reranking gains more than query rewriting (MRR 0.553 → 0.769 vs 0.680), but it only uses models of 32B and up.
- **Not done:** for issue→file localization, nobody compares *the same small model* selecting vs generating, across sizes.
- **Risk:** SweRank (arXiv:2505.07849) found an untrained 8B listwise reranker *hurt* function-level Acc@5.
- **Defensible claim:** "With retrieval fixed, untrained 2–4B models gain more from picking among k outline-rendered candidates than from generating queries, and the advantage shrinks with size." Present it as a measured result, not a new principle.

### 5. Experiment: does choosing beat generating? (`experiments.py`, n = 55 pilot issues, code check only)

- **S1:** the model orders the rules' top-5 files from outlines (class and def names).
- **S2:** the same, but over its own keyword top 5.
- **N:** files the model named itself moved to the front (no extra call; Swarm A's control).
- **P:** memory probe. The model names the file from the issue alone, with no file list and no search.

| Model | Rules K1 | **S1 pick from rules' top 5** | K2 own keywords | N named-first | S2 pick from own top 5 | Gold in S1 pool | P memory | Seconds per pick |
|---|---|---|---|---|---|---|---|---|
| E2B | 69% | **78%** | 71% | 69% | 78% | 98% | 38% | 0.7 |
| E4B | 69% | **80%** | 69% | 67% | 76% | 98% | 64% | 0.4 |
| 12B | 69% | **85%** | 80% | 76% | 78% | 98% | 64% | 1.0 |

Paired exact McNemar tests (issues gained / lost on Hit@1):

| | S1 vs rules | S1 vs own keywords |
|---|---|---|
| E2B | +7 / −2, p = 0.18 | +5 / −1, p = 0.22 |
| E4B | +8 / −2, p = 0.11 | +7 / −1, p = 0.07 |
| 12B | +11 / −2, **p = 0.02** | +7 / −4, p = 0.55 |

**Reading it:**
- Choosing beats generating at **every** size, and the gap is biggest for E4B (+11 points). The named-first control does *not* explain it (it's worse than K2), so the model adds real judgment.
- Choosing from the rules' list beats choosing from its own list. Grounding beats the model's own guesses.
- No generation-overtakes-selection crossover up to 12B; the gap just narrows.
- **Big caveat, the memory probe:** with no file list at all, E4B and 12B name the gold file 64% of the time on requests/flask. These public repos are memorized. The competition's hidden test set uses **private** repos, where memory can't help. So this result has to be re-measured on the competition tasks, and the memory probe must be reported next to it.
- At n = 55 only 12B vs rules is significant. The direction is consistent, the proof isn't there yet.

### 6. Code review and blast radius (pstack:thermo-nuclear-code-quality-review, pstack:blast-radius)

- **Real bug found and fixed:** `parse_order` read the *first* `[` in a reply. E2B often writes "[1]" in its reasoning first, so 25 of 110 E2B picks were parsed from the wrong text. It now reads the last list and counts unparsed replies (0/110 after the fix). The numbers above are after the fix.
- **Also fixed:** the gold-in-pool ceiling is now printed, and the issue count is no longer hard-coded.
- **Left for later (structural):**
  - experiments.py repeats the run.py harness (its own client, cache, hit counter and table); fold the experiments into `run_methods`
  - one `ollama_chat` function plus one `JsonCache`
  - a model column instead of parsing method names
  - `size_label` can collide across model families
- **Blast radius of the run.py change:**
  - the old CLI paths still work (no flag gives no K2 rows; `--gemma` alone reproduces 12B's 80%)
  - only the method label text changed; `demo-notes/index.html` holds a static copy and isn't affected

### 7. Formal verification (pstack:create-formal-verification-skill, pstack:statechart)

**Metric code, with CrossHair** (symbolic execution on the real Python):
- Contracts in `verification/metric_contracts.py`:
  - selector order parsing and the named-first rerank are always permutations
  - Hit@k matches its definition and never drops as k grows
  - Recall@k is in [0, 1]
- **Proven able to fail:**
  - removing the parse fallback gives `parse_order('', 1)`
  - `ranked[:k+1]` gives `hit_at_k(['', ''], [''], 0)`
- Restored code passes. The local project skill `metric-contracts` holds the run command, coverage, bounds and sync commit bbbd842.

**Planned E4B pipeline, with TLA+/TLC** (`verification/pipeline/`):
- Rules: per-task tool-call cap, 12 h global budget, at most 3 tries, test-file edits never submitted, every task submitted.
- With cap × tasks = budget: 494 states, all rules hold.
- **Design finding:** if per-task cap × tasks exceeds the global budget, TLC finds the shortest failure. Each of 3 tasks goes find → pick → edit → tests fail → edit → tests pass (6 calls), and the third task's last call pushes the total past the budget. On Kaggle, going over 12 h **scores the whole submission zero**. Rule for the real agent: `max_tool_calls × seconds per call × ~120 tasks` must stay below about 11 h, and the cap must be enforced in code, not in the prompt.
- Removing the "drop test-file edits" step breaks `NoTestEditsSubmitted`, so finish.py must strip test edits.
- **Tool note:** the statechart chart step needs `/bin/sh` and failed on Windows. TLC was run directly (Java 21 and tla2tools 1.7.4 in `D:\tools`), and the chart below is hand-drawn from the model.

```mermaid
stateDiagram-v2
    [*] --> Finding: task starts
    Finding --> Picking: search returns 5 candidates
    Picking --> Editing: model picks one
    Editing --> Testing: edit applies
    Editing --> Editing: edit doesn't match [tries left]
    Editing --> Checking: edit doesn't match [no tries left]
    Testing --> Checking: tests pass
    Testing --> Editing: tests fail [tries left]
    Testing --> Checking: tests fail [no tries left]
    Finding --> Checking: tool-call cap reached
    Picking --> Checking: tool-call cap reached
    Editing --> Checking: tool-call cap reached
    Testing --> Checking: tool-call cap reached
    Checking --> Submitted: test edits dropped, diff or NO_PATCH sent
    Submitted --> Finding: next task
    Submitted --> [*]: last task scored
```

### 8. Arena: the paper plan (pstack:arena; Opus/Sonnet/Haiku runners, Sonnet cross-judge)

- **Convergence:** all three runners independently chose **"Pick, Don't Write"**.
- **Base:** the Opus candidate (the judge agreed). It has the most faithful caveats, the cheapest compute (under 2 GPU-hours) and an early kill date.
- **Grafts:**
  - from Sonnet: start the fallback's CPU work on Nov 3–4; add the S1-paths arm
  - from Haiku: kill check on whether vLLM reproduces the pilot ordering; an input-token fairness column; the official Kaggle search tools as an arm (already approved as Q23)
  - from my own check: a reversed-order arm
- **Rejected:** the Haiku plan's full "G+" fixes ladder, whose fixes are known prior art and dilute the claim.

**Title (working):** *Pick, Don't Write: Small Gemma 4 Models Localize Bugs Better by Choosing Than by Searching*

**Claim:** on the competition's dev tasks, with retrieval held fixed, untrained Gemma 4 E2B and E4B find the file to fix more often by **picking** one of 5 outline-rendered candidates than by **writing search words**, and the gain survives on tasks the model can't answer from memory.

**Method:**
- **Gold:** non-test files touched by the reference patch; tasks with none are dropped and counted.
- **Freeze before data arrives:** rules, scorer, prompts, k and the analysis script, all tagged in one commit (preregistration).
- **Candidates:** path plus up to 25 class/def signatures.
- **Runtime:** vLLM with the official QAT checkpoints, thinking off, temperature 0, replies cached.

**Arms** (each run on E2B, E4B and 12B; n ≈ 129):

| Arm | What happens | Calls per task |
|---|---|---|
| Random, BM25, K1 rules, official Kaggle search | no model | 0 |
| G | model writes search words; the frozen scorer ranks | 1 |
| N | G, with files the model named moved first (control) | 0 extra |
| **S1** | model picks from the K1 top 5, shown as outlines | 1 |
| S1-reversed / S1-vote | same 5 candidates in reversed and shuffled orders; majority vote | 3 |
| S1-paths | bare paths, no outlines (do outlines matter?) | 1 |
| S1-masked | outlines with the paths hidden (memory control) | 1 |
| S2 | picks from its own G top 5 | 1 |
| P | names the file from the issue alone (memory probe) | 1 |

**Statistics:**
- Primary: S1 vs G and S1 vs K1 per size, exact McNemar, Holm-corrected across sizes.
- Paired bootstrap CIs for every difference.
- Whether the gap shrinks with size is reported as descriptive only.
- S1 − G on the tasks where the memory probe misses.
- Report input tokens per arm, since S1 sees more text.
- Differences under about 8 points can't be resolved at n = 129, and the paper says so.

**Headline figure:**
- Left: Hit@1 vs size; lines for G, S1 and S1-masked; flat bands for K1, BM25 and the pool ceiling; dashed line for the memory probe.
- Right: the S1 − G gain with CIs, split into tasks the model memorized and tasks it didn't.

**Kill criteria** (checked the evening of Nov 5):
1. The K1 pool contains the gold file in its top 5 for under 85% of tasks.
2. E4B S1 − G is under +5 points and its CI includes 0.
3. The gain exists only on memorized tasks.
4. vLLM QAT doesn't reproduce the pilot ordering. Then use Ollama and disclose it.

**Fallback paper (Best New Resource):** "What the Dev Set Hides". File- and function-level gold mapped onto the official graph nodes, the memory probe by size, and an offline audit of the official graph and embedding tools against BM25 and K1. Its CPU-only parts start Nov 3–4, so the fallback is half-built by the kill check.

**Schedule:**

| Day | Work |
|---|---|
| Nov 3 | data; freeze and tag; gold labels; vLLM check; start the fallback CPU work |
| Nov 4 | floors, pool ceiling, memory probe |
| Nov 5 | main arms; kill check |
| Nov 6 | controls (masked, paths, reversed and vote, k = 10 on E4B); tool audit |
| Nov 7 | figures; you two hand-read 20 E4B losses |
| Nov 8–10 | you write; claims checked against the script output |
| Nov 11 | submit |

**Feeds:**
- **E4B agent:** `locate.py` prints the 5 lettered outlines and E4B answers with a letter. The paper's E4B S1 Hit@1 is the agent's expected step-one accuracy.
- **Course report:** the related work (2410.17820, BLAgent, SweRank) is the literature review, the floors are the baselines, and the size table is the interim result.

**Threats to validity:**
- memorization (public dev repos vs private test repos)
- only 4 repos
- the rules were tuned on requests, so also report numbers with requests excluded
- statistical power
- S1 is capped by the pool ceiling
- prompt sensitivity
- file level only, not resolve rate

### 9. Corrections after the reflect review (read this before trusting sections 3–8)

Three independent reviewers read the whole session. They caught real problems with how sections 3–8 present things. These corrections override the wording above.

1. **The "convergence" wasn't independent.**
   - I wrote my own conclusion ("small models choose better than they generate") into this file *before* briefing the swarm workers and arena runners, and every one of them read it.
   - Their agreement shows they read my framing the same way. It isn't independent evidence for the idea.
   - No worker was given only the raw data, or told to argue against the idea.
2. **The direction was picked using data your scope rule excludes.**
   - You said to use only official competition data. Every experiment in this run used the 55 old SWE-bench pilot issues.
   - Calling them "code check only" doesn't change the fact that they shaped the choice of paper idea.
   - **The direction is a hypothesis for you to approve, not a decision.** It must be re-tested on the 129 competition tasks before anything is frozen.
3. **The headline claim was overstated.**
   - Against the free rules, the *biggest* and only significant gain is 12B's (+11/−2, p = 0.02). E2B and E4B aren't significant.
   - "Small models gain more" only shows up against the models' own keyword search, and even there nothing is significant at n = 55.
   - Honest wording: *"Picking beat generating at every size in the pilot; whether small models gain more is untested."*
   - Also, the gold file was in the rules' top 5 for 54 of 55 issues. On these tiny repos the picker has an inflated ceiling, and the bigger competition repos may not.
4. **Memorization may explain the "recognition" story.**
   - With no file list at all, E4B and 12B name the right file 64% of the time, close to the rules' 69%.
   - So the picker's gains can't be called "recognition" until the masked-path control (S1-masked) has run.
   - The word "recognise" in section 2 was written before the memory probe existed.
5. **Attribution:** earlier commits with AI attribution lines were rewritten on 2026-11-02; every commit is now by vanodew1 only.
6. **"One file" vs code artifacts:**
   - This file is the one report.
   - The run also committed code that the requested skills produce: `experiments.py`, `verification/`, a local `metric-contracts` skill, and the `design/ground-then-choose/` scaffold.
   - The scaffold is design-only and can be deleted if you'd rather keep the repo lean.
7. **Blast radius was done informally** (a grep and two CLI reruns), not via the full skill. It didn't check the new per-model cache files that `experiments.py` reads.
8. **The statechart cost a lot of environment debugging** to check budget arithmetic and a filter, which a unit test would also cover. The TLA+ model is still useful as the agent's design contract, but don't over-weight it.

### 10. Reflect (pstack:reflect; 3 Opus reviewers plus a synthesizer). Edits wait for your approval

The skill rule is that skill and memory edits need your explicit OK, so **none of these are applied yet**. Reply with the numbers you approve.

| # | Proposed edit | Where |
|---|---|---|
| R1 | Windows/no-mise notes: set `TLA2TOOLS`/`JAVA`, don't trust the `java` on PATH, the chart step needs a POSIX shell, debug with TLC directly | statechart skill (local copy, not the plugin cache) |
| R2 | Always parenthesize IF/THEN/ELSE inside a `/\` list | statechart skill |
| R3 | Count convergence only when the shared grounding didn't already state the answer; seed one runner blind or contrarian | arena skill |
| R4 | In the verify phase, check every empirical claim against the baseline it cites, significance per arm, and untested confounds | arena skill |
| R5 | Undo scratch breaks with `git checkout`/`git stash`, not backup copies | formal-verification skill |
| R6 | Ask about hard limits (allowed data, models, rules) in round 1 | grilling skill |
| R7 | Memory: you want one consolidated output document; flag up front when a skill would create extra files | memory |
| R8 | A finished result here includes the README update plus a commit and push as vanodew1, without asking | `pilot/AGENTS.md` |
| R9 | Memory: plain-word questions from round 1; answer by Q-number | memory |
| R10 | Ollama: one model per process, `ollama stop` between models | `pilot/AGENTS.md` |

**Backlog (code fixes, also not done):**
- a `commit-msg` hook that rejects AI attribution trailers
- set `GIT_TERMINAL_PROMPT=0`, `GCM_INTERACTIVE=never` and `PYTHONUTF8=1` in the agent's settings
- a statechart Windows guard (upstream pstack)
- make `experiments.py` exit nonzero on an Ollama 500
- always print the pick-#1 rate, reversed-order agreement and S1-masked next to selector results

**Already applied, because you stated them directly:** no AI attribution (in `pilot/AGENTS.md` and memory); pushes pinned to vanodew1 (in memory).

### 11. What got done (pstack:what-did-i-get-done)

**2026-11-02, commits by vanodew1 in gemma-pilot** (`afdda61` → this commit):
- Multi-model keyword runs (E2B, E4B, 12B) and the project brief.
- Session handoff files and agent notes (`AGENTS.md`).
- A selector / named-first / memory-probe experiment harness (`experiments.py`), with a parser bug fixed after code review.
- CrossHair metric contracts plus the project skill `metric-contracts`, both proven able to fail.
- A TLA+ model of the planned E4B pipeline (budget and test-edit rules, proven able to fail).
- The arena-synthesized paper plan and an architect design scaffold (`design/ground-then-choose/`).
- This log, with review corrections.

**Tools installed outside the repo:** CrossHair and Hypothesis (in the venv); Java 21 and `tla2tools.jar` (in `D:\tools`).

## Bottom line and what's waiting on you

**Recommended direction (a hypothesis, see section 9):** "Pick, Don't Write". Small Gemma models choose the buggy file from 5 grounded candidates instead of writing search words.
- **Pilot signal:** picking beat generating at every size. Only 12B vs rules is significant, and memorization isn't ruled out.
- **Why it's still the best bet:**
  - cheap, under 2 GPU-hours
  - a verified novelty gap: no same-model pick-vs-generate study across sizes for localization
  - it ships straight into the E4B agent as `locate.py`
  - it has a half-built fallback paper (Best New Resource)

**Decisions for you:**
1. Approve "Pick, Don't Write" as the paper direction, to be re-tested on the 129 competition tasks, with the kill check on Nov 5? Or keep the original size-ladder-plus-fixes plan?
2. ~~Rewrite the commits with AI attribution lines~~ **Done (see section 12).**
3. Keep or delete the `design/` scaffold?
4. Which reflect edits (R1–R10) do you approve?
5. Still blocking everything: Kaggle face verification plus `kaggle.json`, then the 22 GB data download.
6. Still open from the grilling: Q24–Q27 and the RA question about AI tools.

### 12. After the run (user follow-ups, 2026-11-02)

**AI attribution lines removed from GitHub history:**
- The AI co-author and session lines are stripped from every commit, and the rewritten history is force-pushed.
- GitHub now shows 0 of them, all commits are by vanodew1, and the file contents are unchanged.
- **Laptop:** if you already cloned, run `git fetch && git reset --hard origin/master`.
- A local backup tag `backup/pre-scrub-2026-11-02` exists on the home PC only; delete it once you're happy.
- Agent notes now live in `AGENTS.md`; agent-specific files stay local (2026-11-28).

**Is "Pick, Don't Write" viable on the competition data?** Yes, with one number that decides it.
- **The data:** the paper runs on the 129 public practice tasks (fastapi, rich, requests, httpx), each with its real fix. The roughly 120 hidden test tasks come from private repos and can only be reached by submitting the agent.
- **For it:**
  - 129 tasks can detect gaps of about 8–10 points; the pilot gaps were about 11.
  - Gold files come from the reference fixes.
  - A method that works by reading outlines should carry over to unseen private repos better than memory does, which is a good story for judges.
- **Make-or-break check:** how often the right file is in the rules' top 5 on these bigger repos. The pilot repos had about 17 files; fastapi and rich are much bigger. It takes minutes and no GPU, so **run it first** once the data is down. If it's too low, try the top 10.
- **Other risks:**
  - memorization, since all 4 repos are public (handled by the paths-hidden arm and the memorized/not-memorized split)
  - only 4 repos (report per repo)

**Next session starts with:** Kaggle verification and `kaggle.json`, then the download, then the top-5 check, then the decision on the direction.
