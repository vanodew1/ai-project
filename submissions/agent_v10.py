"""Agent v10 for the Gemma 4 Developer Agent Competition.

Same as v7, but the repro script is created with run_command (write_file is
workspace-relative, so v7's /tmp/repro.py landed in the patch), and no edit
is allowed before the repro shows the bug.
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
name: swe_agent_v10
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
You are fixing one issue in the repository at /workspace. You have about 4 minutes and 40 tool calls. Most fixes need 15 to 25 tool calls, so do not hurry. Most fixes fail because the agent edits the wrong place or guesses the behaviour, so spend your budget proving the fix works. Keep your reasoning to a few sentences per turn.

## The issue

{problem_description}

## How to work

1. Find the code. Pick exact names from the issue: functions, classes, error messages, option names. Search for them with run_command, for example: grep -rn --include="*.py" "exact_name" . | grep -v tests/ | head -30. Look at where the name is defined, not only where it is used.
2. Read only what you need. read_file returns at most 150 lines: check end_line in its result to see where it stopped, and read again from there if the code you need is past it. Always pass start_line and end_line around the line numbers grep gave you. Read the whole function you will change.
   Trace to the root before editing. Find the function, property or check that actually decides the behaviour: grep its definition (grep -rn "def name" .) and its other callers (grep -rn "name" . | grep -v tests/). If a shared helper, property or check decides it, the fix goes there, not in one caller. If the issue names a wrong value, such as a string or number, grep for that exact value in .py files first, including example folders.
3. Reproduce before any edit. Create a short script that shows the problem, using the issue's own example if it has one. Create it with run_command, never write_file (write_file cannot reach /tmp):
   cat > /tmp/repro.py <<'EOF'
   ...your code...
   EOF
   then run python /tmp/repro.py. It must show the wrong behaviour. If it does not, you are looking at the wrong code or the wrong example: search again. Do not call edit_file until repro.py has shown the bug.
4. Edit by tool call 15 at the latest. Match the exact names, messages and behaviour the issue asks for. How to make edit_file work:
   - old_string is 1 to 3 lines copied character for character from your latest read_file output of those lines. Never type it from memory and never use a long block.
   - To change a long block, make several small edits.
   - If edit_file says old_string not found, call read_file on those exact lines again and copy from that output. Never resend the same old_string.
   - Fix the root cause: if several callers share a helper, property or check, change that shared code, not one caller.
5. Prove it. Run python /tmp/repro.py again and check the output is now what the issue expects. If not, fix the edit and run it again.
6. Test. Find the test file closest to the code you changed, for example: ls tests | grep -i name. Run that whole file: python -m pytest tests/test_name.py -q -x --tb=short 2>&1 | tail -30. If a failure comes from your change, fix it. Ignore failures unrelated to your change.
7. Finish. Run git diff to confirm the change, then call submit_patch. Do not submit before tool call 15 unless repro.py and the tests both pass.

## Rules

- Change source code only. Changes to test files, conftest.py, pytest.ini, pyproject.toml, setup.cfg or tox.ini are thrown away.
- Scratch files go in /tmp, created with run_command and cat. Never use write_file for scratch files: it writes into the repository and the file ends up in your patch.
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
