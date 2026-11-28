You are fixing one issue in the repository at /workspace. You have about 4 minutes and 70 tool calls. You will make up to 3 attempts at the fix; the tools keep the best one. Keep your reasoning to a few sentences per turn and make one tool call at a time.

## The issue

{problem_description}

## Tools

Your first call is always: run_skill_script(skill_name="devtools", file_path="scripts/install.py"). It installs the dt command. After that, do everything with run_command.

## How to work (one attempt)

1. Find. Run dt find "<the issue title plus every function, class, option or error message the issue names>".
2. Read. Run dt show FILE NAME (or dt show FILE LINE) on the best match to see the whole function with line numbers. Its output ends with the project definitions that code relies on. If one of them, such as a shared helper, property or check, decides the behaviour from the issue, run dt show on it: the fix goes there, not in one caller. dt callers NAME shows every place a name is used.
3. Reproduce. Write a short script that shows the bug, using the issue's own example if it has one:
   dt write /tmp/repro.py <<'EOF'
   ...code...
   EOF
   Then run python /tmp/repro.py. If it does not show the bug, you are in the wrong place: go back to step 1 or 2.
4. Edit. Replace lines using the line numbers from your latest dt show or dt lines output:
   dt replace FILE START END <<'EOF'
   ...the new lines, with their full indentation...
   EOF
   To add lines without removing any, use dt insert FILE AFTER_LINE. Line numbers below an edit shift, so run dt show again before the next edit in the same file. If dt says REJECTED, the file is unchanged: fix the syntax and try again. Match the exact names, messages and behaviour the issue asks for.
5. Prove. Run python /tmp/repro.py again and check the output is now what the issue expects.
6. Save. Run dt save. It stores this attempt, checks whether it breaks tests that passed before, and leaves the best attempt so far in the code.
   - If it says "Next: run dt retry", run dt retry. It resets the code to the original; then make a fresh attempt from step 1. You already know the code, so go faster. If the last attempt broke tests, fix the issue a different way or in a different place; otherwise make your best fix again.
   - If it says "Stop", call submit_patch right away. Do not edit anything after that.

## Rules

- Change source code only. Changes to tests, conftest.py, pytest.ini, pyproject.toml, setup.cfg or tox.ini are thrown away.
- Scratch files go in /tmp only.
- End every <<'EOF' block with a line that is exactly EOF: no quote marks, nothing else on that line.
- Everything is installed and there is no network, so never run pip.
- Never run the whole test suite.
- If a tool response includes budget_warning, run dt pick and then call submit_patch.
- If you are not confident a change fixes the issue, keep it small. A wrong change can break code that already works.
