#!/usr/bin/env python3
"""netloc.py: net production lines of code for a fix, counted the way the maintainer's CLAUDE.md counts them (2026-11-29).

CLAUDE.md "Code entropy": every change states its net prod-LOC; production code only, tests and comments never count.
Why a script: the maintainer sent back four PRs (#2235, #2244, #2255, #2257) for a wrong or missing net prod-LOC, and in
three of the four none of our three checkers had raised it. Counting by hand kept folding comment lines in.
pr_facts.py prints this count in the generated block, and prepost_check.py check 12 compares it with every net prod-LOC
number stated by hand.

Counted: added and removed lines in production files that hold code, workflow YAML included, deleted files included.
Not counted: test files (since 2026-12-04 a Python test_*.py file in any folder too, not only under tests/), Markdown and other docs, *.golden.json, built HTML under public/ or dist/, blank lines, and
lines that are only a comment (// ..., a line inside or closing a /* ... */ block, {/* ... */}, <!-- ... -->, and
# ... in shell, Python and YAML). A line with code and a trailing comment counts. Each changed line is classified
against the WHOLE old or new file, so a block comment opened above a hunk is still seen. Data files (.json other than
golden, .csv, lock files, other YAML) are listed as `data_files` and not counted; say in the body if they should be.

Known limits (2026-11-29 review): a YAML block-scalar line starting with '#' reads as a comment; wrapping or
unwrapping existing code in /* */ counts 0, not -N or +N; moving a code file into tests/ counts 0; a Python file named test_*.py that is not a test is not counted. A string or regex
literal that spans lines, or a regex literal holding /*, can hide or fake the start of a block comment. For these the
commit message keeps its own number and adds '(netloc.py +M: why)', which check 12 reports as a WARN.
Agreement on the 200 newest upstream commits that state a number: 159/200; all 9 of our mismatches were our own
statements counting comments, and the sampled maintainer mismatches were hand counts or whole-PR numbers.

Usage: netloc.py --worktree W [--base upstream/main] [--head HEAD]     (--base defaults to the BASE_REF setting)
"""
import argparse, os, re, subprocess as sp

TEST = re.compile(r'(\.(test|spec)\.[cm]?[jt]sx?$)|(^|/)(tests?|__tests__|__fixtures__|e2e|testing)/|Tests?\.swift$'
                  r'|\.test-helpers?\.[cm]?[jt]sx?$|\.fixtures?\.[cm]?[jt]sx?$|(^|/)ios/[^/]*Tests/|\.test\.sh$|^prototype/'
                  r'|(^|/)test_[^/]*\.py$')   # a Python test file wherever it sits (Coach trial R20261204-1, 3)
PROMPT = re.compile(r'-prompt\.md$')   # runtime prompt text the app ships (app/lib/*-prompt.md): the maintainer counts it
DOC = re.compile(r'\.(md|mdx|txt|rst)$|^docs/')
WORKFLOW = re.compile(r'^\.github/workflows/[^/]+\.ya?ml$')
DATA = re.compile(r'\.(json|csv|tsv|ya?ml|lock|toml)$')
HASH = re.compile(r'\.(sh|bash|py|rb|toml|ya?ml)$|(^|/)Dockerfile$')
CODE = re.compile(r'\.([cm]?[jt]sx?|css|scss|swift|kt|java|go|rs|py|sh|bash|html|vue|svelte)$|(^|/)Dockerfile$')
HUNK = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@')
REV_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,254}(?:[~^][0-9]{0,3}){0,4}')


def _rev(value):
    """A git revision an agent may pass (a sha, a ref, HEAD~1, sha^): never an option, never a range."""
    m = REV_RE.fullmatch(value) if isinstance(value, str) else None
    if m is None or '..' in value:
        raise ValueError(f'not a valid revision: {value!r}')
    return m.group(0)   # the text the pattern matched


# The one start of every git read in gates/ and publisher/ whose output a gate parses (self-run R20261205-4 D-1). The
# user's git config does not change what is read: names come back as written, not in git's quoted form
# (core.quotePath=false), and whether a file is binary comes from git's own look at it and the repository's attributes,
# not from the user's own attributes file (core.attributesFile).
GIT_READ = ('git', '-c', 'core.quotePath=false', '-c', f'core.attributesFile={os.devnull}')


def numstat_rows(out):
    """[(added, deleted, path, old path or None)] from `git diff --numstat -z` (self-run R20261205-4 D-2). With -z
    every name is written as it is, a space, a tab or a quote mark included. A renamed or copied file is one row with
    its new path and its old one; a binary file's counts are '-'. ValueError for output git does not write."""
    rows, parts, i = [], out.split('\0'), 0
    while i < len(parts):
        if not parts[i]:
            i += 1
            continue
        add, dele, path = parts[i].split('\t', 2)
        old = None
        if not path:   # renamed or copied: the old and the new name follow, each ended by a NUL
            if i + 2 >= len(parts) or not parts[i + 1] or not parts[i + 2]:
                raise ValueError(f'a numstat rename row without both names: {parts[i][:120]!r}')
            old, path = parts[i + 1], parts[i + 2]
            i += 3
        else:
            i += 1
        rows.append((add, dele, path, old))
    return rows

# The user's git config does not change what is counted: --inter-hunk-context=0 keeps two nearby edits two hunks with
# no context line between them (count_revs stops reading a hunk at the first line that is not '-', '+' or '\\'),
# whatever diff.interHunkContext says, and --no-textconv counts the file's own lines, not a diff driver's conversion.
# --text: a code file git would call binary (a NUL byte in it) is counted line by line, not skipped.
GIT_DIFF = ['diff', '--no-color', '--no-ext-diff', '--no-textconv', '--text',   # after GIT_READ
            '--src-prefix=a/', '--dst-prefix=b/', '-M', '-U0', '--inter-hunk-context=0']


C_ESCAPES = {'a': 7, 'b': 8, 't': 9, 'n': 10, 'v': 11, 'f': 12, 'r': 13, '"': 34, '\\': 92}


def _unquote(q):
    """The name a C-style quoted git path holds ("b/caf\\303\\251.ts" -> b/café.ts). ValueError if it is not one."""
    if len(q) < 2 or not q.endswith('"'):
        raise ValueError(f'a quoted path that does not close: {q[:120]!r}')
    body, out, i = q[1:-1], bytearray(), 0
    while i < len(body):
        c = body[i]
        if c != '\\':
            out += c.encode('utf-8')
            i += 1
        elif body[i + 1:i + 2] in C_ESCAPES:   # '' (a backslash at the end) is no key
            out.append(C_ESCAPES[body[i + 1]])
            i += 2
        elif len(body[i + 1:i + 4]) == 3 and all(d in '01234567' for d in body[i + 1:i + 4]):
            out.append(int(body[i + 1:i + 4], 8))
            i += 4
        else:
            raise ValueError(f'a quoted path with an escape git does not write: {q[:120]!r}')
    return out.decode('utf-8', 'replace')


_C_LETTERS = {v: k for k, v in C_ESCAPES.items() if k.isalpha()}   # 7 -> 'a' ... 13 -> 'r'


def _breaks(c):
    """A character a printed name never holds as it is: a control character (C0, DEL, C1) or a line or paragraph
    separator, any of which can end the line the name is printed on."""
    o = ord(c)
    return o < 0x20 or 0x7f <= o <= 0x9f or o in (0x2028, 0x2029)


def quoted(name):
    """name as one printed line (self-run R20261205-4 D-2, review repair). A name that holds a control character or a
    line or paragraph separator, or that starts with a quote mark, is written as git quotes a name: in double quotes,
    \\a \\b \\t \\n \\v \\f \\r for those characters, octal for each UTF-8 byte of the others, and the quote mark and the
    backslash escaped. Every other name is written as it is, as git writes it under core.quotePath=false."""
    if not name.startswith('"') and not any(_breaks(c) for c in name):
        return name
    out = []
    for c in name:
        if c in '"\\':
            out.append('\\' + c)
        elif _breaks(c):
            out += ['\\' + _C_LETTERS[b] if b in _C_LETTERS else f'\\{b:03o}' for b in c.encode('utf-8')]
        else:
            out.append(c)
    return '"' + ''.join(out) + '"'


def header_path(line):
    """The path a '--- a/...' or '+++ b/...' diff header line names, without the prefix; None for /dev/null. git ends a
    name that holds a space with a tab, and writes a name holding a quote mark, a backslash, a control character or
    (under core.quotePath) a non-ASCII letter in double quotes with C escapes; both are read back (self-run R20261204-2
    D-5). ValueError for any other form: a path is never guessed."""
    p = line[4:]
    if p.endswith('\t'):
        p = p[:-1]
    if p == '/dev/null':
        return None
    if p.startswith('"'):
        p = _unquote(p)
    want = 'a/' if line.startswith('--- ') else 'b/'
    if not p.startswith(want):
        raise ValueError(f'a diff header without its {want} prefix: {line[:120]!r}')
    return p[2:]


def hunk_body(diff):
    """(sign, old line number, new line number, text) for each removed ('-') and added ('+') line of a -U0 diff, numbered
    from its @@ header (self-run R20261205-4 D-45). The header's counts say how many lines are the hunk's own, so a line
    whose text starts with '--' or '++' is one of them, not a '---' or '+++' file header, and a line after them is
    not. Lines are split at '\\n' only, as git counts them; a '\\ No newline' marker is skipped."""
    o = n = left_o = left_n = 0
    for line in diff.split('\n'):
        if left_o or left_n:
            if line.startswith('-') and left_o:
                yield '-', o, n, line[1:]
                o, left_o = o + 1, left_o - 1
                continue
            if line.startswith('+') and left_n:
                yield '+', o, n, line[1:]
                n, left_n = n + 1, left_n - 1
                continue
            if line.startswith('\\'):
                continue
            left_o = left_n = 0
        m = HUNK.match(line)
        if m:
            o, left_o = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            n, left_n = int(m.group(3)), int(m.group(4) if m.group(4) is not None else 1)


def kind(path):
    if TEST.search(path):
        return 'test'
    if PROMPT.search(path) and not path.startswith('docs/'):
        return 'code'
    if DOC.search(path) or path.endswith('.golden.json'):
        return 'doc'
    if path.endswith('.html') and '/' not in path:   # roadmap_text.html and other root exports: the maintainer never counts them
        return 'doc'
    if path.endswith('.html') and path.startswith(('public/', 'dist/')):
        return 'doc'
    if WORKFLOW.search(path):
        return 'code'
    if DATA.search(path):
        return 'data'
    return 'code' if CODE.search(path) else 'data'


def _after_close(s):
    """A further /* ... */ or {/* ... */}, or a /* left open, is not code."""
    rest = s.split('*/', 1)[1].strip().lstrip('}').strip()
    while rest.startswith(('/*', '{/*')):
        brace, inside = rest.startswith('{'), rest.split('/*', 1)[1]
        if '*/' not in inside:
            return False
        rest = inside.split('*/', 1)[1].strip()
        rest = rest[1:].strip() if brace and rest.startswith('}') else rest
    return bool(rest) and not rest.startswith('//')


def _opens_block(s):
    """True when s, read as code, leaves a /* comment open at its end (2026-12-04: a block opened after code on a line
    makes the lines inside it, and the line closing it, comment lines). Text in '...', "..." or `...` on the line is
    a string, so a /* inside it opens nothing; // ends the scan."""
    i, quote = 0, None
    while i < len(s):
        c = s[i]
        if quote:
            if c == '\\':
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in '\'"`':
            quote = c
        elif s.startswith('//', i):
            return False
        elif s.startswith('/*', i):
            end = s.find('*/', i + 2)
            if end < 0:
                return True
            i = end + 2
            continue
        i += 1
    return False


def code_lines(text, path):
    """1-based numbers of the lines of a whole file that count as code."""
    out, in_block = set(), False
    hashy = bool(HASH.search(path)) or bool(WORKFLOW.search(path))
    cstyle = not hashy and not PROMPT.search(path)
    for n, raw in enumerate(text.split('\n'), 1):   # git numbers lines by '\n' only; splitlines() also splits at \f, U+2028
        s = raw.strip()
        if in_block:
            if '*/' in s:
                in_block = _opens_block(s.split('*/', 1)[1])
                if _after_close(s):
                    out.add(n)
            continue
        if not s:
            continue
        if hashy and s.startswith('#') and not s.startswith('#!'):
            continue
        if cstyle:
            if s.startswith('//') or (s.startswith('<!--') and s.endswith('-->')):
                continue
            if s.startswith(('/*', '{/*')):
                inside = s.split('/*', 1)[1]
                if '*/' in inside:
                    in_block = _opens_block(inside.split('*/', 1)[1])
                    if _after_close(s):
                        out.add(n)
                else:
                    in_block = True
                continue
            in_block = _opens_block(s)
        out.add(n)
    return out


def _show(wt, rev, path):
    p = sp.run([*GIT_READ, 'show', '--end-of-options', f'{_rev(rev)}:{path}'], cwd=wt, capture_output=True)
    return p.stdout.decode('utf-8', 'replace') if p.returncode == 0 else ''


def count_revs(wt, old, new):
    """Net code lines between two revisions, each changed line judged against its whole file."""
    diff = sp.run([*GIT_READ, *GIT_DIFF, '--end-of-options', _rev(old), _rev(new)], cwd=wt, capture_output=True,
                  check=True).stdout.decode('utf-8', 'replace')
    files, data_files = {}, set()
    old_path = new_path = path = None
    old_code = new_code = None
    o = nw = left_o = left_n = 0
    for line in diff.split('\n'):   # not splitlines(): a \f or U+2028 inside a line would end it early
        if left_o or left_n:   # inside a hunk: the @@ counts say which lines are content, so '-- x' is not a header
            if line.startswith('-') and left_o:
                left_o -= 1
                if old_code is not None and o in old_code:
                    a, d = files.get(path, (0, 0))
                    files[path] = (a, d + 1)
                o += 1
                continue
            if line.startswith('+') and left_n:
                left_n -= 1
                if new_code is not None and nw in new_code:
                    a, d = files.get(path, (0, 0))
                    files[path] = (a + 1, d)
                nw += 1
                continue
            if line.startswith('\\'):
                continue
            left_o = left_n = 0
        if line.startswith('diff --git'):
            old_path = new_path = path = None
            old_code = new_code = None
        elif line.startswith('--- '):
            old_path = header_path(line)
        elif line.startswith('+++ '):
            new_path = header_path(line)
            path = new_path or old_path   # a deleted file keeps its old path
            k = kind(path) if path else 'data'
            if k == 'data' and path:
                data_files.add(path)
            if k == 'code':
                old_code = code_lines(_show(wt, old, old_path), old_path) if old_path else set()
                new_code = code_lines(_show(wt, new, new_path), new_path) if new_path else set()
            else:
                old_code = new_code = None
        else:
            m = HUNK.match(line)
            if m:
                o, left_o = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
                nw, left_n = int(m.group(3)), int(m.group(4) if m.group(4) is not None else 1)
    add = sum(a for a, _ in files.values())
    dele = sum(d for _, d in files.values())
    return {'add': add, 'dele': dele, 'net': add - dele, 'files': files, 'data_files': sorted(data_files)}


def count(wt, base=None, head='HEAD'):
    base = base or os.environ.get('BASE_REF') or 'upstream/main'   # the BASE_REF setting (GATES.md, "On another repository")
    mb = sp.run(['git', 'merge-base', '--end-of-options', _rev(base), _rev(head)], cwd=wt, capture_output=True, text=True,
                check=True).stdout.strip()
    return count_revs(wt, mb, head)


def fmt(r):
    return f'+{r["add"]} / -{r["dele"]} = net {r["net"]:+d}'


# A number a person wrote for the net prod-LOC: the phrase, then only spaces, ':', '=', '(' or 'is', then the number.
# Brad's form "Net production code: +5/-10 lines" and this script's "+3 / -1 = net +2" both give the net.
_PHRASE = re.compile(r'net\s+prod(?:uction)?[- ]?(?:LOCs?|lines?(?:\s+of\s+code)?|code)\b(?:\s+(?:for|of|across)\s+the\s+(?:whole\s+)?(?:PR|branch|change))?(?:\s+(?:is|was))?[ \t:=(]*'
                     r'([+\-\u2212]?\d+)(?:\s*/\s*([\-\u2212]\d+)(?:(?:\s*lines?)?\s*=\s*net\s*([+\-\u2212]?\d+))?)?', re.I)
_PER_COMMIT = re.compile(r'^\W{0,3}(?:lines?\s+)?(?:in|for|of)\s+this\s+(?:commit|round|repair)', re.I)


def _int(s):
    return int(s.replace('\u2212', '-'))


_BRANCH = re.compile(r'(?:for|of|across)\s+the\s+(?:whole\s+)?(?:branch|PR|change)[\s:=(]{0,3}([+\-\u2212]?\d+)'
                     r'|([+\-\u2212]?\d+)\s+(?:for|of|across)\s+the\s+(?:whole\s+)?(?:branch|PR|change)\b', re.I)
_OVERRIDE = re.compile(r'netloc(?:\.py)?\s+([+\-\u2212]?\d+)\s*:\s*\S', re.I)


def branch_number(msg):
    """The whole-change number in ONE commit message, or None. A number tied to 'the branch/PR/change' wins; otherwise
    the first net prod-LOC number that is not marked as this commit's own delta."""
    if not re.search(r'net\s+prod', msg, re.I):
        return None
    m = _BRANCH.search(msg)
    if m:
        return _int(m.group(1) or m.group(2))
    nums = stated_numbers(msg)
    return nums[0] if nums else None


def override(msg):
    """'(netloc.py +3: reason)' in a message: the author saw the script's count and explains a difference."""
    m = _OVERRIDE.search(msg)
    return _int(m.group(1)) if m else None


def stated_numbers(text):
    """Every whole-change net prod-LOC number a person wrote. A number qualified as 'this commit', 'this round' or
    'this repair' is skipped (a revision commit may give its own delta)."""
    out = []
    for m in _PHRASE.finditer(text):
        if _PER_COMMIT.search(text[m.end():m.end() + 40]):
            continue
        if m.group(3):
            out.append(_int(m.group(3)))
        elif m.group(2):
            out.append(_int(m.group(1)) + _int(m.group(2)))
        else:
            out.append(_int(m.group(1)))
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--worktree', required=True)
    ap.add_argument('--base', default=os.environ.get('BASE_REF') or 'upstream/main')
    ap.add_argument('--head', default='HEAD')
    a = ap.parse_args()
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # run with python3 -I
    import gates as G
    try:
        wt, base, head = G.safe_path(a.worktree), _rev(a.base), _rev(a.head)
    except (G.GateError, ValueError) as e:
        raise SystemExit(f'netloc: {e}')
    r = count(wt, base, head)
    print(fmt(r))
    for p, (ad, dl) in sorted(r['files'].items()):
        print(f'  {quoted(p)}: +{ad} / -{dl}')
    if r['data_files']:
        print('  data files changed, not counted: ' + ', '.join(quoted(d) for d in r['data_files']))
