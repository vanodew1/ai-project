#!/usr/bin/env python3
"""dt: small, reliable code tools for fixing an issue in /workspace.

  dt find "<issue title and any names from the issue>"   rank source files and definitions
  dt show FILE NAME                                       print a whole function/class with line numbers
  dt lines FILE START END                                 print lines with numbers
  dt callers NAME                                         where NAME is defined and used (outside tests)
  dt replace FILE START END  <<'EOF' ... EOF              replace lines START..END with stdin
  dt insert FILE AFTER       <<'EOF' ... EOF              insert stdin after line AFTER (0 = top)
  dt edit FILE               <<'EOF' old lines ===== new lines EOF   replace exact old lines, no line numbers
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
DROPPED_NAMES = {"conftest.py", "pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg", ".pytest.ini",
                 "sitecustomize.py", "usercustomize.py"}
DROPPED_MSG = ("is thrown away before grading (config and test files never count). "
               "Undo it and make the fix in the library's own source code")


def is_dropped(path):
    """Files the grader removes from every patch: config files, conftest, test files."""
    parts = path.replace("\\", "/").split("/")
    name = parts[-1]
    if name in DROPPED_NAMES or name.endswith(".pth"):
        return True
    if name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py")
                                 or {"tests", "test", "testing"} & {x.lower() for x in parts[:-1]}):
        return True
    return False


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
_QUOTED = re.compile(r'"([^"\n]{3,120})"|(?<!\w)\'([^\'\n]{3,120})\'(?!\w)')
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
        if " " in q and len(q) >= 6:
            add(q, "error")
        elif q.startswith("$") or ("_" in q and q.isidentifier()):
            found.setdefault(q, "ident")
    for w in _WORD.findall(text):
        if w not in found:
            add(w.lower(), "word")
    return found


def find_in_file(path, words):
    """Numbered lines of PATH that contain any of WORDS (case-insensitive)."""
    words = [w for w in words if w.lower() not in ("in", "line_number", "line", "lines") and w.strip()]
    lines = read(path).split("\n")
    hits = [i for i, l in enumerate(lines, 1) if any(w.lower() in l.lower() for w in words)] if words else []
    if not hits:
        return False
    print(f"Lines in {path} that contain {' / '.join(words)}:")
    for i in hits[:40]:
        print(f"{i:>5}| {lines[i - 1]}")
    if len(hits) > 40:
        print(f"  ... {len(hits) - 40} more")
    print(f"Next: dt show {path} LINE to see the whole function around a line.")
    return True


def cmd_find(args):
    files_given = [a for a in args if os.path.isfile(os.path.join(ROOT, a))]
    if files_given:
        words = [a for a in args if a not in files_given]
        if any(find_in_file(rel(f), words) for f in files_given):
            return
        args = words
    text = " ".join(args)
    if not text.strip():
        print('usage: dt find "<issue title and names>"')
        sys.exit(2)
    kws = keywords(text)
    about_docs = re.search(r"(?i)\b(docs?|documentation|tutorial|example)\b", text)
    files = {p: read(p) for p in py_files()
             if about_docs or not re.match(r"(docs_src|docs|scripts|docs_src_\w+)/", p)}
    n = len(files) or 1
    scores, why = {}, {}
    pats = {}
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
        pats[term] = (pat if kind != "path" else None, WEIGHTS[kind] * idf)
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
    funcs = rank_functions({p: files[p] for p, _ in ranked}, pats)
    if funcs:
        print("Most likely functions (best first; the fix is usually in one of these, not in a caller):")
        for _, p, name, a, b in funcs[:6]:
            print(f"  {p}:{a}-{b}  {name}")
        print(f"Next: dt show {funcs[0][1]} {funcs[0][2]}  (or another function above).")
    else:
        print("Next: dt show FILE NAME on the best match.")


def rank_functions(files, pats):
    """Functions and methods scored by the issue's terms found inside their own body."""
    out = []
    for p, src in files.items():
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        lines = src.split("\n")
        owner = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        owner[sub] = node.name
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = "\n".join(lines[node.lineno - 1:node.end_lineno])[:20000]
            score = sum(w * math.log(1 + len(pat.findall(body))) for pat, w in pats.values() if pat is not None)
            if score:
                name = f"{owner[node]}.{node.name}" if node in owner else node.name
                out.append((score, p, name, node.lineno, node.end_lineno))
    out.sort(key=lambda x: -x[0])
    return out


def find_block(path, name):
    src = read(path)
    lines = src.split("\n")
    try:
        tree = ast.parse(src)
    except SyntaxError:
        tree = None
    hits = []
    parts = name.split(".")
    if tree:
        kinds = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        if len(parts) >= 2:  # Class.method: look inside that class first
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name == parts[-2]:
                    for sub in ast.walk(node):
                        if isinstance(sub, kinds) and sub is not node and sub.name == parts[-1]:
                            start = min([d.lineno for d in sub.decorator_list] + [sub.lineno])
                            hits.append((start, sub.end_lineno))
        if not hits:
            for node in ast.walk(tree):
                if isinstance(node, kinds) and node.name == parts[-1]:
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


_RANGE = re.compile(r"^(\d+)\s*(?:-|:|,|\.\.)\s*(\d+)$")


_WORD_NUM = re.compile(r"(?i)^(start|begin|top|first|from|end|last|bottom|to|line|lines|after|after_line|afterline"
                       r"|before|before_line)[-_:=]?(\d+)?$")


def word_numbers(tokens, total):
    """Leading line-number tokens written with words turned into plain numbers: START-100 -> 1 100,
    START-1 END-20 -> 1 20, START 1 -> 1, END -> last line, AFTER_LINE 5 -> 5. The rest is left as it is."""
    out, i = [], 0
    while i < len(tokens):
        t = tokens[i]
        if t.isdigit() or _RANGE.match(t):
            out.append(t)
            i += 1
            continue
        m = _WORD_NUM.match(t)
        if not m:
            break
        w, n = m.group(1).lower(), m.group(2)
        later = [x for x in tokens[i + 1:] if x.isdigit() or _RANGE.match(x) or _WORD_NUM.match(x)]
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        if n:
            out += ["1", n] if w in ("start", "begin", "top", "first", "from") and int(n) > 1 and not later else [n]
        elif nxt.isdigit() or _RANGE.match(nxt):
            pass  # a label in front of a number: START 1, AFTER_LINE 5
        elif w in ("start", "begin", "top", "first"):
            out.append("1")
        elif w in ("end", "last", "bottom"):
            out.append(str(total))
        i += 1
    return out + tokens[i:]


def numbers(tokens):
    """Line numbers from loose arguments: 12, 12-40, 12:40 and 12..40 all work."""
    out = []
    for t in tokens:
        m = _RANGE.match(t)
        if m:
            out += [int(m.group(1)), int(m.group(2))]
        elif t.isdigit():
            out.append(int(t))
    return out


def remember_shown(path, a, b):
    try:
        os.makedirs(TASK_DIR, exist_ok=True)
        with open(os.path.join(TASK_DIR, "shown"), "w") as fh:
            fh.write(f"{path}\n{a}\n{b}\n")
    except OSError:
        pass


def last_shown():
    try:
        with open(os.path.join(TASK_DIR, "shown")) as fh:
            path, a, b = fh.read().split("\n")[:3]
        return path, int(a), int(b)
    except (OSError, ValueError):
        return None


def show_lines(path, a, b, cap=250):
    lines = read(path).split("\n")
    if b < a:
        a, b = b, a
    a, b = max(1, a), min(len(lines), b)
    remember_shown(path, a, b)
    more = ""
    if b - a + 1 > cap:
        more = f"(showing {a}-{a + cap - 1}; run dt lines {path} {a + cap} {b} for the rest)"
        b = a + cap - 1
    fit = fit_lines(lines, a, b, 4300)
    if fit < b:
        more = f"(cut at line {fit} to fit the output; dt show {path} {fit + 1}-{b} for the rest)"
        b = fit
    print(f"== {path} lines {a}-{b} of {len(lines)}")
    print(numbered(lines[a - 1:b], a))
    if more:
        print(more)


def parses(path):
    if not path.endswith(".py"):
        return False
    try:
        ast.parse(read(path))
        return True
    except SyntaxError:
        return False


def cmd_show(args):
    if not args:
        print("usage: dt show FILE NAME   (or dt show FILE LINE, dt show FILE START-END, or dt show FILE)")
        sys.exit(2)
    path, rest = rel(args[0]), [a for a in args[1:] if a.lower() not in ("in", "at", "line", "lines")]
    total = len(read(path).split("\n"))
    rest = word_numbers(rest, total)
    nums = numbers(rest)
    if len(nums) >= 2:  # a line range, in any spelling
        show_lines(path, nums[0], nums[1])
        return
    if not rest:
        if total <= 160 or not parses(path):  # small or non-Python file: just show the text
            show_lines(path, 1, total)
        else:
            outline(path)
            print(f"Next: dt show {path} NAME, or dt show {path} START-END for any lines.")
        return
    if not parses(path):  # text file: show the given line, or the first line that mentions the word
        lines = read(path).split("\n")
        if nums:
            show_lines(path, nums[0] - 15, nums[0] + 25)
            return
        hit = next((i for i, l in enumerate(lines, 1) if rest[0] in l), None)
        if hit is None:
            print(f"{rest[0]} not found in {path}.")
        else:
            show_lines(path, hit - 15, hit + 25)
        return
    name = rest[0]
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
        body = body_start(path, a)
        whole = sum(len(x) + 8 for x in lines[a - 1:b])
        if body and body - a > 12 and whole > 4200:
            uses = relied_on("\n".join(lines[body - 1:b]), name)
            if uses:
                print("This code relies on these project definitions (the root cause may be in one of them):")
                print("\n".join(uses[:8]))
            budget = 4000 - sum(len(u) + 1 for u in uses[:8])
            head = fit_lines(lines, a, min(a + 5, body - 1), 600)
            end = fit_lines(lines, body, b, budget - sum(len(x) + 8 for x in lines[a - 1:head]))
            print(f"== {path} lines {a}-{head}, then the body {body}-{end}")
            print(numbered(lines[a - 1:head], a))
            print(f"      ... (lines {head + 1}-{body - 1}: rest of the signature and docstring; "
                  f"dt show {path} {head + 1}-{body - 1} to read them)")
            print(numbered(lines[body - 1:end], body))
            remember_shown(path, body, end)
            if end < b:
                print(f"(cut here to fit; dt show {path} {end + 1}-{b} for the rest)")
            continue
        if b - a > 220:
            print(f"(block {a}-{b} is long; showing {a}-{a + 220}. Use dt lines {path} {a + 221} {b} for the rest)")
            b = a + 220
        uses = relied_on("\n".join(lines[a - 1:b]), name)
        if uses:
            print("This code relies on these project definitions (the root cause may be in one of them):")
            print("\n".join(uses[:8]))
        end = b
        b = fit_lines(lines, a, b, 4200 - sum(len(u) + 1 for u in uses[:8]))
        print(f"== {path} lines {a}-{b}")
        print(numbered(lines[a - 1:b], a))
        remember_shown(path, a, b)
        if b < end:
            print(f"(cut here to fit; dt show {path} {b + 1}-{end} for the rest)")


def body_start(path, start):
    """First line of the body (after the docstring) of the function starting at line START, or None."""
    try:
        tree = ast.parse(read(path))
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            first = min([d.lineno for d in node.decorator_list] + [node.lineno])
            if first == start and node.body:
                stmts = node.body
                if (len(stmts) > 1 and isinstance(stmts[0], ast.Expr)
                        and isinstance(getattr(stmts[0], "value", None), ast.Constant)
                        and isinstance(stmts[0].value.value, str)):
                    stmts = stmts[1:]
                return stmts[0].lineno
    return None


def fit_lines(lines, a, b, budget):
    """Last line number from a that keeps the numbered text under budget characters."""
    used = 0
    for i in range(a, b + 1):
        used += len(lines[i - 1]) + 8
        if used > budget:
            return max(a, i - 1)
    return b


def cmd_lines(args):
    nums = numbers(word_numbers(args[1:], len(read(rel(args[0])).split("\n")))) if args else []
    if not args or not nums:
        print("usage: dt lines FILE START END")
        sys.exit(2)
    show_lines(rel(args[0]), nums[0], nums[1] if len(nums) > 1 else nums[0] + 40)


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
    try:  # compile, not just parse: it also catches 'return' or 'break' left outside their block
        compile(read(path), path, "exec", dont_inherit=True)
        return True, ""
    except SyntaxError as e:
        return False, f"SyntaxError line {e.lineno}: {e.msg}"
    except ValueError as e:  # e.g. null bytes
        return False, str(e)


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
        print(f"bad line range {a}-{b}; the file has {len(lines)} lines. Run dt show {path} NAME for line numbers.")
        sys.exit(1)
    orig = list(lines)
    new = clean_heredoc(text)
    note = ""
    ok, msg = try_lines(path, orig, a, b, new)
    if not ok and path.endswith(".py") and any("\\" in l for l in new):
        plain = unescape(new)
        for cand in [plain] + indent_candidates(orig, a, b, plain):
            if try_lines(path, orig, a, b, cand)[0]:
                new, ok = cand, True
                note = " (escaped quotes or \\n in your text were turned into plain code)"
                break
    if not ok and path.endswith(".py"):
        for cand in indent_candidates(orig, a, b, new):  # same code, shifted to the indentation around it
            if try_lines(path, orig, a, b, cand)[0]:
                new, ok = cand, True
                note = " (indentation adjusted to fit the code around it)"
                break
    if not ok:
        with open(os.path.join(ROOT, path), "w", encoding="utf-8") as fh:
            fh.write(old_src)
        print(f"REJECTED, file unchanged: the new code does not parse ({msg}).")
        lo, hi = max(1, a - 4), min(len(orig), max(b, a) + 4)
        print(f"The file around lines {a}-{b} is below. START..END must cover whole statements "
              "(a call or a block that spans several lines must be replaced as a whole):")
        print(numbered(orig[lo - 1:hi], lo))
        print("Change the line range or the text; do not resend the same command. "
              "Or use dt edit FILE, which needs no line numbers.")
        sys.exit(1)
    if [l.rstrip() for l in new] == [l.rstrip() for l in orig[a - 1:b]]:
        write_lines(path, orig)
        print(f"NO CHANGE: the new lines are the same as lines {a}-{b}, so the file is unchanged. "
              "Write the lines as they should be after the fix.")
        sys.exit(1)
    lines = orig[:a - 1] + new + orig[b:]
    warn = []
    if new and a >= 2 and new[0].strip() and new[0].strip() == orig[a - 2].strip():
        warn.append(f"your first new line repeats line {a - 1} (now it is there twice)")
    if new and b < len(orig) and new[-1].strip() and new[-1].strip() == orig[b].strip():
        warn.append(f"your last new line repeats line {b + 1} (now it is there twice)")
    gone = [l.strip() for l in orig[a - 1:b]
            if re.match(r"\s*(@|def |async def |class )", l) and l.strip() not in [n.strip() for n in new]]
    if gone:
        warn.append(f"this removed: {gone[0][:80]}")
    for w in warn:
        print(f"WARNING: {w}. Check the result below; dt show the function again and fix it if that was a mistake.")
    lo, hi = max(1, a - 3), min(len(lines), a + len(new) + 2)
    print(f"OK: {path} lines {a}-{b} now hold {len(new)} new line(s){note}. Result:")
    print(numbered(lines[lo - 1:hi], lo))
    removed = orig[a - 1:b]
    if removed and [l.strip() for l in removed] != [l.strip() for l in new][:len(removed)]:
        print("Replaced these old lines:" + ("".join("\n  - " + l.strip()[:100] for l in removed[:6]))
              + ("\n  ..." if len(removed) > 6 else ""))


def try_lines(path, orig, a, b, new):
    write_lines(path, orig[:a - 1] + new + orig[b:])
    return compile_check(path)


def indent_of(line):
    return len(line) - len(line.lstrip(" "))


def indent_candidates(orig, a, b, new):
    """The new block re-indented (relative indentation kept) to each indentation that fits at this spot."""
    body = [l for l in new if l.strip()]
    if not body:
        return []
    base = min(indent_of(l) for l in body)
    targets = []
    if b >= a and a - 1 < len(orig) and orig[a - 1].strip():
        targets.append(indent_of(orig[a - 1]))  # the first line being replaced
    prev = next((orig[i] for i in range(a - 2, -1, -1) if orig[i].strip()), None)
    nxt = next((orig[i] for i in range(b, len(orig)) if orig[i].strip()), None)
    if prev is not None:
        targets.append(indent_of(prev) + (4 if prev.rstrip().endswith(":") else 0))
        targets.append(indent_of(prev))
    if nxt is not None:
        targets.append(indent_of(nxt))
    out = []
    for t in dict.fromkeys(targets):
        if t != base:
            shift = t - base
            out.append([(" " * max(0, indent_of(l) + shift) + l.lstrip(" ")) if l.strip() else l for l in new])
    return out


def new_text(extra):
    """New lines from stdin (heredoc), or from a trailing quoted argument if the model passed them that way."""
    if extra:
        if len(extra) > 1 and not any(" " in e or "\n" in e for e in extra):
            return " ".join(extra) + "\n"  # dt insert FILE 1 import inspect: the words form one line
        return "\n".join(extra) + "\n"
    return sys.stdin.read()


def split_args(args, want):
    """(numbers, text arguments). Words before the first number (AFTER_LINE, the file path again) are skipped;
    a range like 10-12 counts as two numbers; whatever follows the numbers is the new text."""
    nums, i = [], 0
    while i < len(args) and len(nums) < want:
        t = args[i]
        m = _RANGE.match(t)
        if m:
            nums += [int(m.group(1)), int(m.group(2))]
        elif t.isdigit():
            nums.append(int(t))
        elif nums:  # the text starts after the first number
            break
        i += 1
    return nums[:want], args[i:]


_NUMPREFIX = re.compile(r"^\s*\d+\| ?")


def strip_numbers(lines):
    """Drop the 'NNN| ' prefixes of lines pasted from dt show output (only when every line has one)."""
    body = [l for l in lines if l.strip()]
    if body and all(_NUMPREFIX.match(l) for l in body):
        return [_NUMPREFIX.sub("", l) for l in lines]
    return lines


def unescape(lines):
    """Lines written with JSON-style escapes (\" and literal \n) turned back into plain code."""
    out = []
    for l in lines:
        l = l.replace('\\"', '"').replace("\\'", "'")
        if l.endswith("\\n"):
            l = l[:-2]
        out += l.split("\\n") if "\\n" in l else [l]
    return out


def edit_key(line):
    return re.sub(r"\s+", "", line)


def find_block_at(lines, old, hint):
    """Start indexes where OLD matches (spacing inside lines ignored). With several matches, the one nearest HINT."""
    k = len(old)
    keys = [edit_key(x) for x in old]
    starts = [i for i in range(len(lines) - k + 1) if all(edit_key(lines[i + j]) == keys[j] for j in range(k))]
    if len(starts) > 1 and hint:
        starts = [min(starts, key=lambda i: abs(i + 1 - hint))]
    return starts


def edit_variants(file_first, old_first, new):
    """Ways to indent the new block: shifted like the old block, as written, first line fixed only."""
    shift = indent_of(file_first) - indent_of(old_first)
    shifted = [(" " * max(0, indent_of(l) + shift) + l.lstrip(" ")) if l.strip() else l for l in new]
    first_fixed = ([" " * indent_of(file_first) + new[0].lstrip(" ")] + new[1:]) if new else new
    return list({tuple(v): v for v in (shifted, new, first_fixed)}.values())


def apply_edit(path, a, b, variants):
    """Splice the first variant that compiles at lines a..b; otherwise let splice report the first one."""
    orig = read(path).split("\n")
    for v in variants:
        ok = try_lines(path, orig, a, b, v)[0]
        write_lines(path, orig)
        if ok:
            splice(path, a, b, "\n".join(v) + "\n")
            return
    splice(path, a, b, "\n".join(variants[0]) + "\n")


def cmd_edit(args):
    """Old lines, a line of =====, new lines. The old lines are found in FILE; spacing inside lines may differ.
    Also accepted: dt edit FILE START-END with only new lines (same as dt replace), and dt edit FILE "old" "new"."""
    if not args:
        print("usage: dt edit FILE <<'EOF'\n...old lines, copied from dt show...\n=====\n...new lines...\nEOF")
        sys.exit(2)
    path = rel(args[0])
    insert_after = any(t.lower().startswith("after") for t in args[1:3])
    nums, words = [], []
    for t in word_numbers(args[1:], len(read(path).split("\n"))):
        m = _RANGE.match(t)
        if m:
            nums += [int(m.group(1)), int(m.group(2))]
        elif t.isdigit():
            nums.append(int(t))
        else:
            words.append(t)
    if len(words) == 2 and "=====" not in "".join(words):  # dt edit FILE "old text" "new text"
        body = words[0].split("\n") + ["====="] + words[1].split("\n")
    else:
        body = clean_heredoc(new_text(words))
    sep = next((i for i, l in enumerate(body) if re.fullmatch(r"\s*={4,}\s*", l)), None)
    lines = read(path).split("\n")
    if sep is None:
        if nums:  # no old lines but line numbers: replace those lines with the text
            new = strip_numbers(body)
            a = nums[0]
            b = nums[1] if len(nums) > 1 else a
            if not any(l.strip() for l in new):
                print(f"dt edit got line numbers but no new lines (the <<'EOF' block is missing or empty), "
                      f"so nothing was changed. Lines {a}-{b} now:")
                print(numbered(lines[a - 1:b], a))
                print(f"Use: dt edit {path} <<'EOF'  then the old lines, a line =====, the new lines, then EOF.")
                sys.exit(1)
            if insert_after:  # dt edit FILE AFTER_LINE 5 <<'EOF' ...: add lines after line 5
                splice(path, a + 1, a, "\n".join(new) + "\n")
                return
            file_first = lines[a - 1] if 0 < a <= len(lines) else ""
            first = next((l for l in new if l.strip()), "")
            apply_edit(path, a, b, edit_variants(file_first, first, new) if new else [new])
            return
        print("dt edit needs the old lines, then a line =====, then the new lines.")
        sys.exit(2)
    old = strip_numbers(body[:sep])
    new = strip_numbers(body[sep + 1:])
    while old and not old[0].strip():
        old.pop(0)
    while old and not old[-1].strip():
        old.pop()
    if not old:
        print("dt edit: the old lines are empty. Put the exact lines to change above =====.")
        sys.exit(2)
    hint = nums[0] if nums else None
    if hint is None:  # several copies of a block: the one in the lines last shown is the one meant
        shown = last_shown()
        if shown and shown[0] == path:
            hint = (shown[1] + shown[2]) // 2
    starts = find_block_at(lines, old, hint)
    if not starts and any(("\\" in l) for l in old):  # written with escapes like \" or \n
        old, new = unescape(old), unescape(new)
        starts = find_block_at(lines, old, hint)
    if len(starts) != 1:
        first = edit_key(old[0])
        near = [i for i, l in enumerate(lines, 1) if first and first in edit_key(l)][:5]
        if starts:
            msg = (f"dt edit: the old lines were found {len(starts)} times in {path}, at lines "
                   f"{[i + 1 for i in starts][:5]}. Add the line number to pick one: dt edit {path} LINE <<'EOF' ...")
        else:
            msg = (f"dt edit: the old lines were not found in {path}."
                   + (f" The first old line is at line(s) {near}; run dt show {path} {near[0]} and copy the lines "
                      "exactly as they are (dt edit needs real lines from the file, not a summary)."
                      if near else " Run dt show on the function and copy real lines from it."))
        print(msg)
        sys.exit(1)
    i = starts[0]
    apply_edit(path, i + 1, i + len(old), edit_variants(lines[i], old[0], new))


def cmd_replace(args):
    nums, extra = split_args(word_numbers(args[1:], len(read(rel(args[0])).split("\n"))), 2) if args else ([], [])
    if not nums:
        print("usage: dt replace FILE START END <<'EOF' ...new lines... EOF")
        sys.exit(2)
    a = nums[0]
    b = nums[1] if len(nums) > 1 else a  # a missing END means one line
    splice(rel(args[0]), a, b, new_text(extra))


def cmd_insert(args):
    nums, extra = split_args(word_numbers(args[1:], len(read(rel(args[0])).split("\n"))), 1) if args else ([], [])
    if not nums:
        print("usage: dt insert FILE AFTER_LINE <<'EOF' ...new lines... EOF")
        sys.exit(2)
    splice(rel(args[0]), nums[0] + 1, nums[0], new_text(extra))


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
    parts = [x for x in src.split("/")[:-1] if x != "src"]
    dirs = [x for x in parts[1:] if len(x) > 3]  # the top package folder says nothing about which test file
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
PYTEST_CAP_S = 30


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


NO_TESTS = "no tests selected"
LAST_MSGS = {}


def failing_tests(targets, kexpr=None):
    """Set of failing test ids (FAILED/ERROR lines) for the given test files, None on timeout, or NO_TESTS when
    the -k filter selects nothing."""
    cmd = [sys.executable, "-m", "pytest", *targets, "-q", "-rfE", "--tb=no", "-p", "no:cacheprovider"]
    if kexpr:
        cmd += ["-k", kexpr]
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=PYTEST_CAP_S,
                           env={**os.environ, "COLUMNS": "300"})
    except subprocess.TimeoutExpired:
        return None
    if kexpr and r.returncode == 5:
        return NO_TESTS
    out = r.stdout + r.stderr
    found = {}
    for m in re.finditer(r"^(FAILED|ERROR) (\S+.*)$", out, re.M):
        tid, _, msg = m.group(2).partition(" - ")
        found[tid.strip()] = msg.strip()[:200]
    LAST_MSGS.update(found)
    return set(found)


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
    for junk in git("ls-files", "--others", "--exclude-standard").split("\n"):
        if junk and not re.fullmatch(r"[\w./-]+\.\w+", junk):
            try:
                os.remove(os.path.join(ROOT, junk))
                print(f"Removed {junk!r}: a stray file a shell redirect (> or |) created by mistake.")
            except OSError:
                pass
    git("add", "-N", ".")
    all_changed = git("diff", "--name-only").split()
    dropped = [c for c in all_changed if is_dropped(c)]
    kept = [c for c in all_changed if not is_dropped(c)]
    diff = git("diff", "--", *kept) if kept else ""
    if dropped:
        print(f"Note: the change to {', '.join(dropped)} {DROPPED_MSG}.")
        if not kept:
            print("Nothing was saved (no attempt used). Edit the source code, then run dt save again.")
            return
    changed = [c for c in kept if not TEST_RE.search(c)]
    targets = list(dict.fromkeys(t for c in changed for t in nearest_tests(c)
                                 if os.path.exists(os.path.join(ROOT, t))))[:3]
    patch_path = os.path.join(STATE, f"{n}.patch")
    with open(patch_path, "w") as fh:
        fh.write(diff)
    earlier = [r for r in rows if r["diff"].strip() and r["new_failures"]
               and norm_patch(r["diff"]) == norm_patch(diff)]
    if diff.strip() and earlier:
        print(f"Not saved: this is the same change as attempt {earlier[0]['n']}, which broke "
              f"{earlier[0]['new_failures']} test(s). Change the logic, not just the wording.")
        return
    new_fail = None
    after = None
    if diff.strip() and targets:
        # Whole test files first, as the grader runs them; if that is too slow, only tests named after the change.
        kexpr = None
        after = failing_tests(targets)
        if after is None:
            names = sorted({n for c in changed for n in changed_names(c)})
            kexpr = " or ".join(dict.fromkeys(x for n in names for x in (n, n.replace("_", "")) if len(x) > 3)) or None
            after = failing_tests(targets, kexpr) if kexpr else None
            if after == NO_TESTS:
                after = None
        if after is not None:
            reset_tree()
            before = failing_tests(targets, kexpr)
            subprocess.run(["git", "-c", "safe.directory=*", "apply", "--whitespace=nowarn", patch_path],
                           cwd=ROOT, capture_output=True)
            if isinstance(before, set) and isinstance(after, set):
                new_fail = len(after - before)
    row = {"n": n, "diff": diff, "new_failures": new_fail, "tests": targets}
    with open(os.path.join(STATE, f"{n:02d}.json"), "w") as fh:
        json.dump(row, fh)
    if not diff.strip():
        print(f"Attempt {n} saved: NO CHANGES (empty attempts never win).")
    elif new_fail is None:
        print(f"Attempt {n} saved. Tests could not be compared for this change.")
    elif new_fail:
        print(f"Attempt {n} saved. It breaks {new_fail} test(s) that passed before the change:")
        for t in sorted(after - before)[:3]:
            print(f"  {t}: {LAST_MSGS.get(t) or 'failed'}")
        print("Read the error above: it tells you what your change got wrong.")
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
    same = [r for r in rows if r["diff"].strip() and not r["new_failures"]
            and norm_patch(r["diff"]) == norm_patch(diff)]
    if diff.strip() and not new_fail and same:
        print(f"Attempt {n} is the same fix as attempt {same[0]['n']}: two attempts agree. "
              "Go to the review step, then submit_patch.")
        return
    if diff.strip() and new_fail is None and n >= 2:
        print(f"The tests were too slow or missing, so this was not a judgment of your fix. If your repro script "
              f"shows the fix works, go to the review step; otherwise run dt retry for attempt {n + 1} of {MAX_ATTEMPTS}.")
        return
    if diff.strip() and not new_fail:
        print(f"Next: run dt retry to make attempt {n + 1} of {MAX_ATTEMPTS} from the original code. You now know "
              "the code: read the issue again and make the fix you think is most correct. If you make the same fix "
              "again, that confirms it.")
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
            "save": cmd_save, "retry": cmd_retry, "pick": cmd_pick, "write": cmd_write, "edit": cmd_edit}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(2)
    import warnings
    warnings.filterwarnings("ignore")
    sys.stderr = sys.stdout  # the harness shows only stderr when a command fails: keep dt's advice visible
    elapsed()  # start this task's clock on its first dt command
    target, before = None, None
    if sys.argv[1] in ("edit", "replace", "insert") and len(sys.argv) > 2:
        target = os.path.join(ROOT, rel(sys.argv[2]))
        try:
            before = read(rel(sys.argv[2]))
        except OSError:
            target = None
    try:
        try:
            COMMANDS[sys.argv[1]](sys.argv[2:])
        except SystemExit as e:
            if target and e.code not in (0, None) and read(rel(sys.argv[2])) != before:
                with open(target, "w", encoding="utf-8") as fh:
                    fh.write(before)
            raise
        except Exception as e:  # noqa: BLE001
            if target:
                with open(target, "w", encoding="utf-8") as fh:
                    fh.write(before)
            print(f"dt {sys.argv[1]} failed ({type(e).__name__}: {e}); the file is unchanged.")
            sys.exit(1)
        if sys.argv[1] in ("edit", "replace", "insert") and len(sys.argv) > 2 and is_dropped(rel(sys.argv[2])):
            print(f"WARNING: a change to {rel(sys.argv[2])} {DROPPED_MSG} (or the docs/examples the issue names).")
    except FileNotFoundError as e:
        print(f"File not found: {e.filename}. Paths are relative to /workspace.")
        sys.exit(1)
