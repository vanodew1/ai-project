#!/usr/bin/env python3
"""dt: small, reliable code tools for fixing an issue in /workspace.

  dt find "<issue title and any names from the issue>"   rank source files and definitions
  dt show FILE NAME                                       print a whole function/class with line numbers
  dt lines FILE START END                                 print lines with numbers
  dt callers NAME                                         where NAME is defined and used (outside tests)
  dt replace FILE START END  <<'EOF' ... EOF              replace lines START..END with stdin
  dt insert FILE AFTER       <<'EOF' ... EOF              insert stdin after line AFTER (0 = top)
  dt test FILE [FILE...]                                  run the test files closest to FILE
  dt check                                                diff, compile check, stray files
  dt write PATH              <<'EOF' ... EOF              write a scratch file (e.g. /tmp/repro.py)
  dt save                                                 store this attempt, score it, keep the best one in the code
  dt retry                                                reset the code to the original for another attempt
  dt pick                                                 apply the best stored attempt
"""
import ast
import math
import os
import re
import subprocess
import sys

ROOT = "/workspace" if os.path.isdir("/workspace") else os.getcwd()
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".tox", ".venv", "venv", "build", "dist", ".mypy_cache",
             ".pytest_cache", "site-packages"}
TEST_RE = re.compile(r"(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_test\.py$|(^|/)conftest\.py$")

STOPWORDS = set("""
a about above after again against all also am an and any are as at be because been before being below between both
but by can could did do does doing down during each few for from further had has have having he her here hers him his
how however i if in into is it its itself just like me more most my no nor not now of off on once only or other our
out over own same she should so some such than that the their them then there these they this those through to too
under until up very was we were what when where which while who whom why will with would you your yours seems seem
using used use want wants work works working expected expect instead think actually still something anything problem
issue issues example following trying tried happen happens happened case cases able need needs note version versions
thanks bug fix error errors exception raise raises raised get got gets make makes way traceback recent call last line
file files most python code return returned none true false self cls def class import from print pass allow support
add added adds when new now
""".split())
WEIGHTS = {"path": 5.0, "ident": 3.0, "error": 3.0, "word": 1.0}
_PY_PATH = re.compile(r"[\w./-]+\.py\b")
_QUOTED = re.compile(r'"([^"\n]{6,120})"|(?<!\w)\'([^\'\n]{6,120})\'(?!\w)')
_BACKTICK = re.compile(r"`([^`\n]+)`")
_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")
_WORD = re.compile(r"\b[A-Za-z]{4,}\b")


def rel(path):
    path = os.path.relpath(os.path.abspath(path), ROOT)
    return path.replace(os.sep, "/")


def py_files(include_tests=False):
    out = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")]
        for f in files:
            if f.endswith(".py"):
                p = rel(os.path.join(d, f))
                if include_tests or not TEST_RE.search(p):
                    out.append(p)
    return sorted(out)


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8", errors="replace") as fh:
        return fh.read()


def numbered(lines, start):
    return "\n".join(f"{i:>5}| {line}" for i, line in enumerate(lines, start))


def keywords(text):
    found = {}

    def add(term, kind):
        term = term.strip().strip(".,:;()[]{}'\"")
        if len(term) < 3 or term.lower() in STOPWORDS:
            return
        found.setdefault(term, kind)

    for p in _PY_PATH.findall(text):
        add("/".join(p.split("/")[-2:]), "path")
    spans = _BACKTICK.findall(text)
    cands = [t for s in spans for t in _TOKEN.findall(s)]
    cands += [t for t in _TOKEN.findall(text)
              if "_" in t or "." in t or re.search(r"[a-z][A-Z]|[A-Z]{2,}[a-z]", t)]
    for t in cands:
        if t.endswith(".py"):
            continue
        for part in t.split("."):
            if part and not part.isdigit():
                add(part, "ident")
    for a, b in _QUOTED.findall(text):
        q = a or b
        if " " in q:
            add(q, "error")
    for w in _WORD.findall(text):
        if w not in found:
            add(w.lower(), "word")
    return found


def cmd_find(args):
    text = " ".join(args)
    if not text.strip():
        sys.exit('usage: dt find "<issue title and names>"')
    kws = keywords(text)
    files = {p: read(p) for p in py_files()}
    n = len(files) or 1
    scores, why = {}, {}
    for term, kind in kws.items():
        if kind == "path":
            per = {p: 1 for p in files if p == term or p.endswith("/" + term)}
        else:
            pat = re.compile(re.escape(term)) if " " in term else re.compile(
                r"(?<!\w)" + re.escape(term) + r"(?!\w)", 0 if kind == "ident" else re.I)
            per = {p: c for p, t in files.items() if (c := len(pat.findall(t)))}
        if not per:
            continue
        idf = math.log(1 + n / len(per))
        dpat = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+" + re.escape(term) + r"\b", re.M)
        for p, c in per.items():
            bonus = 2.0 if kind == "ident" and dpat.search(files[p]) else 0.0
            scores[p] = scores.get(p, 0.0) + WEIGHTS[kind] * (math.log(1 + c) + bonus) * idf
            why.setdefault(p, []).append(term)
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])[:8]
    if not ranked:
        print("No matches. Try other names from the issue.")
        return
    idents = [t for t, k in kws.items() if k == "ident"]
    print("Most likely files (best first):")
    for p, s in ranked:
        terms = sorted(set(why[p]), key=lambda t: (kws[t] != "ident", t))[:6]
        print(f"  {p}  score={s:.1f}  matches: {', '.join(terms)}")
    defs = []
    for p, _ in ranked[:5]:
        for i, line in enumerate(files[p].split("\n"), 1):
            m = re.match(r"\s*(?:async\s+)?(?:def|class)\s+(\w+)", line)
            if m and m.group(1) in idents:
                defs.append(f"  {p}:{i}  {line.strip()[:100]}")
    if defs:
        print("Definitions of names from the issue:")
        print("\n".join(defs[:15]))
    print("Next: dt show FILE NAME on the best match.")


def find_block(path, name):
    src = read(path)
    lines = src.split("\n")
    try:
        tree = ast.parse(src)
    except SyntaxError:
        tree = None
    hits = []
    if tree:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name.split(".")[-1]:
                start = min([d.lineno for d in node.decorator_list] + [node.lineno])
                hits.append((start, node.end_lineno))
    if not hits:
        for i, line in enumerate(lines, 1):
            if re.search(r"(?<!\w)" + re.escape(name.split(".")[-1]) + r"(?!\w)", line):
                hits.append((max(1, i - 10), min(len(lines), i + 30)))
                break
    return lines, hits


def outline(path):
    src = read(path)
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        print(f"{path} does not parse: {e}")
        return
    print(f"== outline of {path} ({len(src.splitlines())} lines). Use dt show {path} NAME")
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            kind = "class" if isinstance(node, ast.ClassDef) else "def"
            print(f"  {node.lineno:>5}-{node.end_lineno:<5} {kind} {node.name}")


def enclosing(path, line):
    """(start, end) of the innermost function or class containing line."""
    try:
        tree = ast.parse(read(path))
    except SyntaxError:
        return None
    best = None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = min([d.lineno for d in node.decorator_list] + [node.lineno])
            if start <= line <= node.end_lineno and (best is None or start >= best[0]):
                best = (start, node.end_lineno)
    return best


_DEF_INDEX = None


def def_index():
    global _DEF_INDEX
    if _DEF_INDEX is None:
        _DEF_INDEX = {}
        for p in py_files():
            if re.match(r"(docs_src|docs|examples?|benchmarks?|scripts)/", p):
                continue
            for i, line in enumerate(read(p).split("\n"), 1):
                m = re.match(r"\s*(?:async\s+)?(?:def|class)\s+(\w+)", line)
                if m and not m.group(1).startswith("__"):
                    _DEF_INDEX.setdefault(m.group(1), []).append(f"{p}:{i}")
    return _DEF_INDEX


def relied_on(code, own_name):
    """Project functions, methods and properties referenced in a block of code."""
    try:
        tree = ast.parse(textwrap_dedent(code))
    except SyntaxError:
        return []
    attrs, names = [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            attrs.append(node.attr)
        elif isinstance(node, ast.Name):
            names.append(node.id)
    seen = []
    for name in attrs + names:  # methods and properties first: root causes hide there most often
        if name != own_name and name not in seen and len(name) > 3 and not name[0].isupper():
            seen.append(name)
    index = def_index()
    out = []
    for name in seen:
        locs = index.get(name)
        if locs and len(locs) <= 3:
            out.append(f"  {name}: {', '.join(locs)}")
    return out[:12]


def textwrap_dedent(code):
    import textwrap
    return textwrap.dedent(code)


def cmd_show(args):
    if len(args) == 1:
        outline(rel(args[0]))
        return
    if len(args) != 2:
        sys.exit("usage: dt show FILE NAME   (or dt show FILE LINE, or dt show FILE for an outline)")
    path, name = rel(args[0]), args[1]
    if name.isdigit():
        lines = read(path).split("\n")
        span = enclosing(path, int(name))
        hits = [span] if span else [(max(1, int(name) - 15), min(len(lines), int(name) + 25))]
    else:
        lines, hits = find_block(path, name)
    if not hits:
        print(f"{name} not found in {path}. Try: dt callers {name}, or dt show {path} for an outline")
        return
    for a, b in hits[:3]:
        if b - a > 220:
            print(f"(block {a}-{b} is long; showing {a}-{a + 220}. Use dt lines {path} {a + 221} {b} for the rest)")
            b = a + 220
        print(f"== {path} lines {a}-{b}")
        print(numbered(lines[a - 1:b], a))
        uses = relied_on("\n".join(lines[a - 1:b]), name)
        if uses:
            print("This code relies on these project definitions (the root cause may be in one of them):")
            print("\n".join(uses))


def cmd_lines(args):
    if len(args) != 3:
        sys.exit("usage: dt lines FILE START END")
    path, a, b = rel(args[0]), int(args[1]), int(args[2])
    lines = read(path).split("\n")
    a, b = max(1, a), min(len(lines), b)
    print(f"== {path} lines {a}-{b} of {len(lines)}")
    print(numbered(lines[a - 1:b], a))


def cmd_callers(args):
    if len(args) != 1:
        sys.exit("usage: dt callers NAME")
    name = args[0].split(".")[-1]
    pat = re.compile(r"(?<!\w)" + re.escape(name) + r"(?!\w)")
    dpat = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+" + re.escape(name) + r"\b")
    defs, uses = [], []
    for p in py_files():
        for i, line in enumerate(read(p).split("\n"), 1):
            if pat.search(line):
                (defs if dpat.match(line) else uses).append(f"  {p}:{i}  {line.strip()[:110]}")
    print(f"Definitions of {name}:")
    print("\n".join(defs) or "  (none outside tests)")
    print(f"Uses of {name} ({len(uses)}):")
    print("\n".join(uses[:30]))
    if len(uses) > 30:
        print(f"  ... {len(uses) - 30} more")


def compile_check(path):
    if not path.endswith(".py"):
        return True, ""
    try:
        ast.parse(read(path))
        return True, ""
    except SyntaxError as e:
        return False, f"SyntaxError line {e.lineno}: {e.msg}"


def write_lines(path, new_lines):
    with open(os.path.join(ROOT, path), "w", encoding="utf-8") as fh:
        fh.write("\n".join(new_lines))


_BAD_EOF = re.compile(r"\s*['\"`]?EOF\W*")


def clean_heredoc(text):
    """Lines of a heredoc body. A mistyped end marker (EOF', 'EOF', EOF:) is not seen by bash as the end, so it
    and any command typed after it arrive as part of the text: cut them off."""
    lines = text.rstrip("\n").split("\n") if text.strip() else []
    for i, line in enumerate(lines):
        if _BAD_EOF.fullmatch(line):
            return lines[:i]
    return lines


def cmd_write(args):
    if len(args) < 1:
        sys.exit("usage: dt write PATH <<'EOF' ...content... EOF")
    path = args[0] if os.path.isabs(args[0]) else os.path.join(ROOT, args[0])
    body = clean_heredoc(new_text(args[1:]))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(body) + "\n")
    print(f"Wrote {len(body)} lines to {path}. Run it with: python {path}")


def splice(path, a, b, text):
    """Replace lines a..b (1-based, inclusive; b = a - 1 means pure insert)."""
    old_src = read(path)
    lines = old_src.split("\n")
    if not (1 <= a <= len(lines) + 1) or b < a - 1 or b > len(lines):
        sys.exit(f"bad line range {a}-{b}; file has {len(lines)} lines")
    new = clean_heredoc(text)
    lines[a - 1:b] = new
    write_lines(path, lines)
    ok, msg = compile_check(path)
    if not ok:
        with open(os.path.join(ROOT, path), "w", encoding="utf-8") as fh:
            fh.write(old_src)
        print(f"REJECTED, file unchanged: the new code does not parse ({msg}).")
        print("Fix the indentation or syntax and run the same command again.")
        sys.exit(1)
    lo, hi = max(1, a - 3), min(len(lines), a + len(new) + 2)
    print(f"OK: {path} lines {a}-{b} now hold {len(new)} new line(s). Result:")
    print(numbered(lines[lo - 1:hi], lo))


def new_text(extra):
    """New lines from stdin (heredoc), or from a trailing quoted argument if the model passed them that way."""
    if extra:
        return "\n".join(extra) + "\n"
    return sys.stdin.read()


def cmd_replace(args):
    if len(args) < 3:
        sys.exit("usage: dt replace FILE START END <<'EOF' ...new lines... EOF")
    splice(rel(args[0]), int(args[1]), int(args[2]), new_text(args[3:]))


def cmd_insert(args):
    if len(args) < 2:
        sys.exit("usage: dt insert FILE AFTER_LINE <<'EOF' ...new lines... EOF")
    after = int(args[1])
    splice(rel(args[0]), after + 1, after, new_text(args[2:]))


def git(*a):
    return subprocess.run(["git", "-c", "safe.directory=*", *a], cwd=ROOT, capture_output=True, text=True).stdout


def changed_names(src):
    """Function/class names touched by the current diff of src (from hunk headers and changed lines)."""
    names = set()
    for line in git("diff", "-U0", "--", src).split("\n"):
        for m in re.finditer(r"(?:def|class)\s+(\w+)", line):
            names.add(m.group(1))
    return {n for n in names if len(n) > 3 and not n.startswith("__")}


def nearest_tests(src):
    stem = os.path.splitext(os.path.basename(src))[0].lstrip("_")
    dirs = [x for x in src.split("/")[:-1] if len(x) > 3]
    tests = [p for p in py_files(include_tests=True) if os.path.basename(p).startswith("test") and p.endswith(".py")]
    names = changed_names(src)
    pats = [re.compile(r"(?<!\w)" + re.escape(n) + r"(?!\w)") for n in names]
    scored = []
    for t in tests:
        base = os.path.basename(t)[:-3]
        s = 0.0
        if base in (f"test_{stem}", f"test{stem}"):
            s += 6
        s += sum(1.5 for d in dirs if d.rstrip("s")[:8] in base)
        if pats:
            text = read(t)
            s += sum(min(4.0, len(p.findall(text))) for p in pats)
        if s:
            scored.append((s, t))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [t for _, t in scored[:2]]


def cmd_test(args):
    targets = []
    for a in args:
        a = rel(a)
        targets += [a] if TEST_RE.search(a) else nearest_tests(a)
    if not args:
        for c in git("diff", "--name-only").split():
            targets += nearest_tests(c)
    targets = list(dict.fromkeys(t for t in targets if os.path.exists(os.path.join(ROOT, t))))
    if not targets:
        print("No close test file found. Check the fix with a short python script instead.")
        return
    print("Running:", " ".join(targets))
    r = subprocess.run([sys.executable, "-m", "pytest", *targets, "-q", "-x", "--tb=short", "-p", "no:cacheprovider"],
                       cwd=ROOT, capture_output=True, text=True, timeout=110)
    out = (r.stdout + r.stderr).strip().split("\n")
    print("\n".join(out[-35:]))
    print("RESULT:", "all passed" if r.returncode == 0 else f"failures (exit {r.returncode})")


def cmd_check(args):
    changed = git("diff", "--name-only").split()
    untracked = git("ls-files", "--others", "--exclude-standard").split()
    if not changed and not untracked:
        print("NO CHANGES. You have not edited any source file yet.")
        return
    for c in changed:
        ok, msg = compile_check(c)
        print(f"  {'ok ' if ok else 'BAD'} {c} {msg}")
    stray = [u for u in untracked if not TEST_RE.search(u)]
    if stray:
        print("New untracked files (they will be in your patch; delete them with rm if they are scratch):")
        print("\n".join("  " + s for s in stray))
    diff = git("diff")
    print(diff[:3500] + ("\n... (diff truncated)" if len(diff) > 3500 else ""))


# Per-task state. On Kaggle's subprocess sandbox every task shares the real /tmp, so key the
# folder on this task's workspace path; in a fresh Docker container this is still one folder.
import hashlib
TASK_DIR = os.path.join("/tmp/dt", "task-" + hashlib.sha1(os.path.realpath(ROOT).encode()).hexdigest()[:12])
STATE = os.path.join(TASK_DIR, "attempts")
START = os.path.join(TASK_DIR, "start")
MAX_ATTEMPTS = 3
NEW_ATTEMPT_CUTOFF_S = 130  # no new attempt after this many seconds since install; pick instead
PYTEST_CAP_S = 45


def elapsed():
    """Seconds since this task's first dt command (the clock for the retry time guard)."""
    import time
    try:
        with open(START) as fh:
            return time.time() - float(fh.read().strip())
    except (OSError, ValueError):
        try:
            os.makedirs(TASK_DIR, exist_ok=True)
            with open(START, "w") as fh:
                fh.write(str(time.time()))
        except OSError:
            pass
        return 0.0


def failing_tests(targets):
    """Set of failing test ids (FAILED/ERROR lines) for the given test files, or None on timeout."""
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", *targets, "-q", "-rfE", "--tb=no", "-p", "no:cacheprovider"],
                           cwd=ROOT, capture_output=True, text=True, timeout=PYTEST_CAP_S)
    except subprocess.TimeoutExpired:
        return None
    out = r.stdout + r.stderr
    return {m.group(2).split(" - ")[0].strip() for m in re.finditer(r"^(FAILED|ERROR) (\S+.*)$", out, re.M)}


def attempts():
    import json
    rows = []
    if os.path.isdir(STATE):
        for f in sorted(os.listdir(STATE)):
            if f.endswith(".json"):
                with open(os.path.join(STATE, f)) as fh:
                    rows.append(json.load(fh))
    return rows


def norm_patch(diff):
    """Changed lines only, whitespace-collapsed, so equal fixes vote together."""
    keep = [re.sub(r"\s+", " ", l[1:]).strip() for l in diff.split("\n")
            if l[:1] in "+-" and not l.startswith(("+++", "---"))]
    return "\n".join(x for x in keep if x)


def reset_tree():
    git("reset", "-q")  # drop intent-to-add entries so new files get cleaned too
    git("checkout", "--", ".")
    git("clean", "-fdq")


def best_attempt(rows):
    """Fewest new test failures among non-empty attempts; then the most common fix; then the latest."""
    rows = [r for r in rows if r["diff"].strip()]
    if not rows:
        return None

    def rank(r):  # unknown (tests could not run) sits between clean and breaking
        return 0.5 if r["new_failures"] is None else r["new_failures"]
    floor = min(rank(r) for r in rows)
    pool = [r for r in rows if rank(r) == floor]
    votes = {}
    for r in pool:
        votes.setdefault(norm_patch(r["diff"]), []).append(r)
    group = max(votes.values(), key=lambda g: (len(g), max(x["n"] for x in g)))
    return max(group, key=lambda x: x["n"])


def apply_attempt(row):
    reset_tree()
    path = os.path.join(STATE, f"{row['n']}.patch")
    r = subprocess.run(["git", "-c", "safe.directory=*", "apply", "--whitespace=nowarn", path],
                       cwd=ROOT, capture_output=True, text=True)
    return r.returncode == 0, r.stderr.strip()


def cmd_save(args):
    import json
    os.makedirs(STATE, exist_ok=True)
    rows = attempts()
    n = len(rows) + 1
    git("add", "-N", ".")
    diff = git("diff")
    changed = [c for c in git("diff", "--name-only").split() if not TEST_RE.search(c)]
    targets = list(dict.fromkeys(t for c in changed for t in nearest_tests(c)
                                 if os.path.exists(os.path.join(ROOT, t))))[:3]
    patch_path = os.path.join(STATE, f"{n}.patch")
    with open(patch_path, "w") as fh:
        fh.write(diff)
    new_fail = None
    if diff.strip() and targets:
        after = failing_tests(targets)
        if after is not None:
            reset_tree()
            before = failing_tests(targets)
            subprocess.run(["git", "-c", "safe.directory=*", "apply", "--whitespace=nowarn", patch_path],
                           cwd=ROOT, capture_output=True)
            if before is not None:
                new_fail = len(after - before)
    row = {"n": n, "diff": diff, "new_failures": new_fail, "tests": targets}
    with open(os.path.join(STATE, f"{n:02d}.json"), "w") as fh:
        json.dump(row, fh)
    if not diff.strip():
        print(f"Attempt {n} saved: NO CHANGES (empty attempts never win).")
    elif new_fail is None:
        print(f"Attempt {n} saved. Tests could not be compared for this change.")
    elif new_fail:
        print(f"Attempt {n} saved. It breaks {new_fail} test(s) that passed before the change.")
    else:
        print(f"Attempt {n} saved. It breaks no test that passed before.")
    # Leave the best attempt so far in the code, so a submit_patch at any moment sends the best fix.
    best = best_attempt(attempts())
    if best and best["n"] != n:
        ok, _ = apply_attempt(best)
        if ok:
            print(f"The best attempt so far (attempt {best['n']}) is now in the code.")
    if not can_retry(n):
        why = "all attempts are used" if n >= MAX_ATTEMPTS else "time is running short"
        print(f"Stop: {why}. Now call submit_patch. Do not edit anything else.")
        return
    if diff.strip() and new_fail == 0:
        print(f"Next: run dt retry to make attempt {n + 1} of {MAX_ATTEMPTS} from the original code (recommended), "
              "or call submit_patch to finish with the best attempt.")
    else:
        print(f"Next: run dt retry to make attempt {n + 1} of {MAX_ATTEMPTS} from the original code. "
              "Fix the issue a different way or in a different place this time.")


def can_retry(n_saved):
    return n_saved < MAX_ATTEMPTS and elapsed() <= NEW_ATTEMPT_CUTOFF_S


def cmd_retry(args):
    n = len(attempts())
    if n == 0:
        print("Nothing saved yet. Run dt save first when you have a fix.")
        return
    if not can_retry(n):
        print("No more attempts (attempt limit or time). The best attempt is in the code: call submit_patch now.")
        return
    reset_tree()
    print(f"The code is reset to the original. Start attempt {n + 1} of {MAX_ATTEMPTS}: find, read, reproduce, "
          "edit, then dt save. You already know the code, so go faster.")


def cmd_pick(args):
    best = best_attempt(attempts())
    if best is None:
        print("No saved attempt has changes. Keep the current code and call submit_patch.")
        return
    ok, err = apply_attempt(best)
    if not ok:
        print(f"Could not apply attempt {best['n']} ({err}). Keep the current code and call submit_patch.")
        return
    print(f"Applied attempt {best['n']} (breaks {best['new_failures']} previously passing tests). Now call submit_patch.")


COMMANDS = {"find": cmd_find, "show": cmd_show, "lines": cmd_lines, "callers": cmd_callers,
            "replace": cmd_replace, "insert": cmd_insert, "test": cmd_test, "check": cmd_check,
            "save": cmd_save, "retry": cmd_retry, "pick": cmd_pick, "write": cmd_write}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(2)
    elapsed()  # start this task's clock on its first dt command
    try:
        COMMANDS[sys.argv[1]](sys.argv[2:])
    except FileNotFoundError as e:
        print(f"File not found: {e.filename}. Paths are relative to /workspace.")
        sys.exit(1)
