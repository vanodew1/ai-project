# Learning Path: Our Gemma Agent, Project-Specific

**Goal:** explain how *our* project works, in plain words, one box at a time. Aim for a clear
general picture of each piece, not research-level depth.

**Scope rule (prof, 2026-11-28):** project-specific only. If a topic doesn't explain something in
our pipeline, skip it. No outside courses (CS329A/CS329Z dropped), no deep theory.

**Study material = our own files.** Every rung points at something in `D:\AI Project`. The only
papers are the three already in our proposal (SWE-bench, SWE-agent, Reflexion), one line each.

Old version (with Stanford lectures, 3B1B, extra papers) saved as `learning-path.old-2026-11-23.md`.

---

## The map

```
 ┌─────────────────────────────────────────────────────────────┐
 │ 0. THE TASK + GRADING  (Kaggle harness)                ✅   │
 │    bug report + broken repo ──► our agent ──► patch ──►     │
 │    hidden tests ──► score                                   │
 │        ┌──────────────── our agent ─────────────────┐       │
 │        │ 1. the loop: model writes action ─► harness │       │
 │        │    runs it ─► result back ─► repeat         │       │
 │        │ 2. the model: Gemma 4 E4B (4-bit)           │       │
 │        │ 3. what we put around it: prompt, tools,    │       │
 │        │    devtools skill (v1 → v11)                │       │
 │        │ 5. changing the model itself: LoRA adapter  │       │
 │        │    trained on 12B teacher runs              │       │
 │        └─────────────────────────────────────────────┘       │
 │ 4. how we measure it at home (Docker harness, screen set)   │
 └─────────────────────────────────────────────────────────────┘
 6. capstone: draw all of this from memory
```

---

## Rung 0: The task and how it's graded ✅ done

Your hand-drawn diagram. Kaggle takes a real GitHub bug, hides the fix and the tests, gives our
agent the broken repo (at `/workspace`) plus the bug report. The agent edits code and calls
`submit_patch`. Kaggle applies the patch (a `git diff`) to a fresh copy, runs the hidden tests,
and the bug counts as resolved only if they pass.

**Numbers to know:**
- Dev set: 129 bugs from 4 repos (fastapi 67, rich 48, requests 13, httpx 1). Hidden set: ~120 bugs.
- Public leaderboard uses 58 of them, so 1 bug ≈ 0.017.
- Whole run: 12 hours on 4× L4 GPUs for all bugs; going over = 0. One submission per day.

**Files:** `demo-cheat-sheet.md` sections 1–2 and 4; `gemma-4-developer-agent/HARNESS_README.md` §8 (how the patch is graded).
**Paper (one line):** SWE-bench defines exactly this task and pass/fail scoring.

---

## Rung 1: The agent loop

**Idea:** the "agent" is the model plus a loop. The model reads text and writes text. Some of what
it writes is a tool call, like `run_command("grep -rn parse_date")`. The harness runs it and pastes
the result back. The model writes its next step. This repeats until it calls `submit_patch` or
hits a limit.

**What's in our loop:**
- **Tools the harness gives (9 total):** `run_command`, `read_file`, `edit_file`, `write_file`,
  `get_status`, `submit_patch`, and 3 code-graph tools. We can only pick from these; no custom Python tools.
- **Which ones v11 uses:** `run_command`, `edit_file`, `get_status`, `submit_patch`, plus our
  `devtools` skill (see Rung 3).
- **Our limits per bug** (`eval_config.yaml`): 40 tool calls, 4.5 minutes, 80 turns, 120 s per command.
- Tool output is cut at 5,000 characters, `read_file` at 150 lines.

**Exercise (the whole rung):** open one real run and mark which lines the *model* wrote and which
the *harness* pasted back. Use a bug v11 solved:
`harness_runs/real-v11-screen-s42/traces/trace_requests_7205.json`.

**Explainer you make:** your step ③ redrawn as the loop above, labelled with our real tool names.

**Files:** `pilot/submissions/agent_v11/agent.yaml`, `eval_config.yaml`; `HARNESS_README.md` §6 (tools) and §7 (limits).

---

## Rung 2: The model: Gemma 4 E4B

**Idea, just enough:** the model predicts the next piece of text (a **token**) over and over.
Everything it sees in one go (instructions, bug report, every tool result so far) is its
**context**, capped at 32,768 tokens on Kaggle. Before answering it can "think" in hidden text
first; we give it a **thinking budget** of 2,048 tokens and 4,096 output tokens per step.

**Which model and why:**
- Allowed: Gemma 4 31B, 12B, E4B, E2B (all `-it-qat-w4a16-ct`), same model for every agent.
- We use **E4B** (`gemma-4-e4b-it-qat-w4a16-ct`): small and fast, and it's eligible for the
  **$10k small-model bonus**.
- **QAT w4a16** = weights stored in 4 bits (trained to tolerate that), so it's light enough to run.
- Trade-off: small = weaker. That's why the rest of the project exists.

**Note for the prof:** our proposal said 31B was the only allowed model. That was wrong; the
rules allow all four sizes, so we switched to E4B.

**Explainer you make:** a small card: 12B vs E4B (what each is used for in our project, which one Kaggle scores).

**Files:** `demo-cheat-sheet.md` §5; `HARNESS_README.md` §2.4 and §3.

---

## Rung 3: What we built around the model (prompt, tools, skill)

**Idea:** the competition fixes the model, so the first lever is everything *around* it: the
instructions (prompt), which tools it gets, and helper scripts (a **skill**). Each version
v1 → v11 changed one of these.

**What to know:**
- **Proposal plan:** (A) a code search tool and (B) test-and-retry, compared in a 4-way table
  (baseline, +search, +retry, both). Built as v1 (search + test-then-fix) and v6 (separate checker agent).
- **v7–v10:** prompt changes (copy a small exact `old_string`, write repro scripts in `/tmp`, trace to the root cause, use the budget).
- **v11:** one agent + our `devtools` skill (`dt find/show/callers/replace/insert/test/check`).
- **What we learned:** ~1/3 of E4B's `edit_file` calls fail ("old_string not found"); it uses
  only ~10 of its 40 calls; it ignores step order in prompts. All versions plateau around 7 of 17 bugs.

**Papers (one line each, from our proposal):** SWE-agent says well-designed tools help the model
navigate code. Reflexion says feeding back failure (e.g. test errors) improves the next try.

**Explainer you make:** a table: version → what changed → result.

**Files:** `pilot/submissions/SUBMISSIONS.md`, `pilot/submissions/agent_v11/` (prompt + `skills/devtools/SKILL.md`), `demo-cheat-sheet.md` §3.

---

## Rung 4: How we measure at home

**Idea:** Kaggle allows one submission a day, so we score agents at home first.

**What to know:**
- The real Kaggle harness runs at home inside **Docker** (a sealed Linux box), with E4B served by llama-server on our GPU.
- Its built-in grading breaks with the public package versions, so we grade patches with
  `harness_runs/grade_patches.py` (checked: an empty "dummy" patch fails on every bug).
- **Screen set:** 17 fixed bugs (`bench_runs/screen_set.json`), run with 3 **seeds** (random starts),
  because one run is noisy. v1, v10 and v11 all average ~7/17.
- **Where failures come from** (152 attempts): 40% fixed, 31% right file but wrong fix, 22% wrong file, 7% empty patch.

**Explainer you make:** one bar chart: fixed / right-file-wrong-fix / wrong-file / empty.

**Files:** `harness_runs/grade_patches.py`, `harness_runs/real-v11-screen-s42/home_grades.json`, `harness_runs/regress_filter.json`.

---

## Rung 5: Changing the model itself: LoRA + 12B teacher

**Idea:** prompts plateaued, and the failures are habits (bad edits, quitting early). So we
change the model's habits by training it, and the competition allows this through **LoRA adapters**.

**How it works:**
- **LoRA:** the E4B weights stay frozen. We train a small add-on (an **adapter**) that nudges its
  behaviour. Small enough to train on our RTX 5070 Ti (16 GB). Kaggle rules: rank ≤ 128, whole zip < 3 GiB,
  file at `adapters/<name>/adapter_model.safetensors`, named in `agent.yaml` with `adapter:`.
- **Teacher → student:** the bigger 12B model (also a competition model) runs the dev bugs in our
  harness. We keep only the runs whose patch passes the tests, plus E4B's own successful runs.
  E4B is then trained to imitate those good runs step by step.
- In plain terms: we're **training on the teacher's successful examples**. We are not copying its
  internal probabilities (that's the classic "soft targets" version, which we don't use).
- **Fair test:** the 17 screen-set bugs are never used for training, so the before/after comparison is honest.
  Train list: `bench_runs/train_set.json` (73 bugs).

**Status:** plan approved 2026-11-19; teacher script `harness_runs/teacher12b.sh` is ready. Check
where the runs stand before presenting.

**Explainer you make:** a flow: `12B runs bugs → keep passing runs → train E4B adapter → test on held-out 17`.

**Files:** `harness_runs/teacher12b.sh`, `bench_runs/train_set.json`, `bench_runs/train_heldout_test.json`, `HARNESS_README.md` §3 (adapters).

---

## Rung 6: Capstone: the whole picture

**Idea:** one master diagram: your Rung 0 grading loop, with the "our agent" box filled in
(loop + E4B + prompt/skill + LoRA adapter), plus how we measure it at home. If you can draw it from
memory and walk through it, you've hit the bar.

No new material. Built from rungs 0–5.

---

## Quick glossary (only words our project uses)

- **Harness:** the competition code that runs our agent on a bug and grades the patch.
- **Tool call:** text the model writes that the harness runs (e.g. `run_command`).
- **Patch / diff:** the code change the agent submits.
- **Token / context:** a chunk of text / everything the model can see at once (32,768 tokens max).
- **Thinking budget:** how many hidden "thinking" tokens the model may use before answering.
- **QAT w4a16:** model weights stored in 4 bits, calculations in 16 bits.
- **Skill:** our helper scripts the agent can call (`devtools`).
- **Seed:** a random starting point; we run 3 because results vary run to run.
- **Screen set / held-out:** the 17 bugs we test on and never train on.
- **LoRA adapter:** small trained add-on to a frozen model.
- **Teacher / student:** 12B (shows good runs) / E4B (learns to imitate them).
- **Docker:** a sealed Linux box we run the harness inside.

---

## Checklist

One rung per sitting: read the files → I explain → build the small explainer → tick it.

- [x] Rung 0: task + grading
- [ ] Rung 1: the agent loop
- [ ] Rung 2: the model (E4B)
- [ ] Rung 3: prompt, tools, skill (v1 → v11)
- [ ] Rung 4: measuring at home
- [ ] Rung 5: LoRA + 12B teacher
- [ ] Rung 6: capstone diagram
