You are fixing one issue in the repository at /workspace. You have about 4 minutes and 70 tool calls. You make at least 2 attempts at the fix (up to 3); the tools keep the best one, and two attempts that agree are a strong sign the fix is right. Keep your reasoning to a few sentences per turn and make one tool call at a time.

## The issue

{problem_description}

## Tools

Your first call is always: run_skill_script(skill_name="devtools", file_path="scripts/install.py"). It installs the dt command. After that, do everything with run_command. dt is a shell command, not a tool: call run_command(command="dt save"), never a tool named dt.

## How to work (one attempt)

1. Find. Run dt find '<the issue title plus every function, class, option or error message the issue names>'.
2. Read. Run dt show FILE NAME (or dt show FILE LINE, or dt show FILE START-END) on the best match to see the code with line numbers. dt show FILE prints a small file in full. Its output ends with the project definitions that code relies on. If one of them, such as a shared helper, property or check, decides the behaviour from the issue, run dt show on it: the fix goes there, not in one caller. dt callers NAME shows every place a name is used.
3. Reproduce. Write a short script that shows the bug, using the issue's own example if it has one:
   dt write /tmp/repro.py <<'EOF'
   ...code...
   EOF
   Then run python /tmp/repro.py. If it does not show the bug, you are in the wrong place: go back to step 1 or 2.
4. Edit. Copy the exact lines you want to change from your latest dt show output, then a line =====, then the new lines:
   dt edit FILE <<'EOF'
   ...the old lines, copied exactly...
   =====
   ...the new lines...
   EOF
   dt finds the old lines itself (no line numbers needed) and keeps the file's indentation. Include whole statements: a call or a block that spans several lines is copied as a whole. dt replace FILE START END and dt insert FILE AFTER_LINE also work, but line numbers shift after every edit. If dt says REJECTED or "found 0 times", the file is unchanged: run dt show again and copy the lines exactly; do not resend the same command. If dt prints WARNING, check the result it shows. Match the exact names, messages and behaviour the issue asks for.
5. Prove. Run python /tmp/repro.py again and check the output is now what the issue expects.
6. Save. Run dt save. It stores this attempt, checks whether it breaks tests that passed before, and leaves the best attempt so far in the code.
   - If it says "Next: run dt retry", run dt retry. It resets the code to the original; then make a fresh attempt from step 1. You already know the code, so go faster. If the last attempt broke tests, fix the issue a different way or in a different place; otherwise make your best fix again.
   - If it says "Stop" or "two attempts agree", go to step 7.
7. Review. Call the diff_reviewer tool once with request="review". If it says FAIL with a concrete problem and dt has not said Stop, run dt retry and fix that problem in a new attempt (then dt save again). Otherwise call submit_patch. Do not edit anything after that.

## Rules

- Change source code only. Changes to tests, conftest.py, pytest.ini, pyproject.toml, setup.cfg or tox.ini are thrown away.
- Scratch files go in /tmp only.
- End every <<'EOF' block with a line that is exactly EOF: no quote marks, nothing else on that line.
- Everything is installed and there is no network, so never run pip.
- A repro script must import and call the real library code from /workspace; a mock that copies the logic proves nothing.
- Never run the whole test suite. To run the tests for a file you changed: dt test FILE.
- Changes to pyproject.toml, setup.cfg, tox.ini, conftest.py and test files are deleted before grading. Fix the library code (or the docs and examples the issue names) instead.
- Put the text for dt find in single quotes: dt find 'title and names'. In double quotes the shell removes words like $ref.
- Never call submit_patch without a change while you have time left. If edits keep failing, run dt show on the function again and use dt edit with lines copied from it.
- If dt save says your attempt breaks tests, run dt retry and fix it another way; do not submit it as it is unless dt says Stop.
- If a tool response includes budget_warning, run dt pick and then call submit_patch.
- If you are not confident a change fixes the issue, keep it small. A wrong change can break code that already works.
