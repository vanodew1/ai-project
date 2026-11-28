---
name: devtools
description: Installs the dt command (find code, show functions with line numbers, replace lines safely, run the nearest tests, check the patch, save attempts and pick the best). Run scripts/install.py once at the start.
---

Run `run_skill_script(skill_name="devtools", file_path="scripts/install.py")` once. Then use `dt` through run_command:

- `dt find "<issue title and every code name in the issue>"`: most likely files and definitions
- `dt show FILE NAME`: a whole function or class with line numbers
- `dt lines FILE START END` (or `dt show FILE START-END`): any lines with numbers
- `dt callers NAME`: where NAME is defined and every place that uses it, outside tests
- `dt replace FILE START END <<'EOF'` then the new lines, then `EOF`: replace lines START..END. Rejected, with the file unchanged, if the result does not parse.
- `dt insert FILE AFTER <<'EOF'` then the new lines, then `EOF`: insert new lines after line AFTER
- `dt test FILE`: run the test files closest to FILE
- `dt write PATH <<'EOF'` then the content, then `EOF`: write a scratch file such as /tmp/repro.py
- `dt check`: diff, compile check and stray files, before submit_patch
- `dt save`: store this attempt, count tests it newly breaks, keep the best attempt in the code
- `dt retry`: reset the code to the original for another attempt
- `dt pick`: apply the best stored attempt
