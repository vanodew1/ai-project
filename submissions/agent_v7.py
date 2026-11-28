"""Agent v7 for the Gemma 4 Developer Agent Competition.

Same single-agent shape and budgets as v1. The guide changes: reproduce the
issue in /tmp/repro.py before editing, then rerun it to prove the fix.
Why: v1 used about 10 of 40 tool calls and 40 s of 4.5 min, and half its misses
edited the right file with the wrong behaviour.

To submit: paste alone into one Kaggle notebook cell and run it.
It writes the agent and /kaggle/working/submission.zip.
"""
import os
import shutil
from pathlib import Path

MODEL = "gemma-4-e4b-it-qat-w4a16-ct"
WORK = Path(os.environ.get("SUBMISSION_WORKDIR", "/kaggle/working"))
AGENT_DIR = WORK / "sample_submission"

AGENT_YAML = f"""\
name: swe_agent_v7
model: {MODEL}
instruction: !include prompts/system.md
tools:
  - run_command
  - read_file
  - edit_file
  - write_file
  - get_status
  - submit_patch
generate_content_config:
  temperature: 0.2
  top_p: 0.95
  seed: 42
  max_output_tokens: 4096
  thinking_config:
    thinking_budget: 2048
    include_thoughts: true
"""

EVAL_CONFIG_YAML = """\
evaluation:
  timeout_seconds: 120
  max_tool_calls: 40
  max_time_minutes: 4.5
  max_turns: 80
"""

SYSTEM_PROMPT = """\
You are fixing one issue in the repository at /workspace. You have about 4 minutes and 40 tool calls. Most fixes fail because the agent edits the wrong place or guesses the behaviour, so spend your budget proving the fix works. Keep your reasoning to a few sentences per turn.

## The issue

{problem_description}

## How to work

1. Find the code. Pick exact names from the issue: functions, classes, error messages, option names. Search for them with run_command, for example: grep -rn --include="*.py" "exact_name" . | grep -v tests/ | head -30. Look at where the name is defined, not only where it is used.
2. Read only what you need. read_file returns at most 150 lines, so always pass start_line and end_line around the line numbers grep gave you. Read the whole function you will change.
3. Reproduce. Write a short script to /tmp/repro.py that shows the problem from the issue, using the issue's own example if it has one, and run it with python /tmp/repro.py. Check that it shows the wrong behaviour. If it does not, you are probably looking at the wrong code: search again.
4. Edit by tool call 15 at the latest. Keep each edit small and never rewrite a whole file. Match the exact names, messages and behaviour the issue asks for.
5. Prove it. Run python /tmp/repro.py again and check the output is now what the issue expects. If not, fix the edit and run it again.
6. Test. Find the test file closest to the code you changed, for example: ls tests | grep -i name. Run that whole file: python -m pytest tests/test_name.py -q -x --tb=short 2>&1 | tail -30. If a failure comes from your change, fix it. Ignore failures unrelated to your change.
7. Finish. Run git diff to confirm the change, then call submit_patch.

## Rules

- Change source code only. Changes to test files, conftest.py, pytest.ini, pyproject.toml, setup.cfg or tox.ini are thrown away.
- Put scratch files in /tmp, never in /workspace.
- Everything is already installed and there is no network, so never run pip.
- Never run the whole test suite. Always name one test file.
- Make one tool call at a time.
- If a tool response includes budget_warning, stop and call submit_patch.
- Always leave a real edit behind. Never finish without changing source code.
"""

if AGENT_DIR.exists():
    shutil.rmtree(AGENT_DIR)
(AGENT_DIR / "prompts").mkdir(parents=True)
(AGENT_DIR / "agent.yaml").write_text(AGENT_YAML, encoding="utf-8")
(AGENT_DIR / "eval_config.yaml").write_text(EVAL_CONFIG_YAML, encoding="utf-8")
(AGENT_DIR / "prompts" / "system.md").write_text(SYSTEM_PROMPT, encoding="utf-8")

zip_path = shutil.make_archive(str(WORK / "submission"), "zip", root_dir=AGENT_DIR)
print(f"Agent written to {AGENT_DIR}\nCreated {zip_path}")
