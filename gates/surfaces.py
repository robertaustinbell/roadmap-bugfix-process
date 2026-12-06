#!/usr/bin/env python3
"""List every sentence a fix ships, so round 1 checks all of them (look-back 2026-12-01, TRIAL).

Why: in the bug-property batch 8 of 15 wording blocks sat in the PR title, a commit subject, a test
describe title or a test header comment, which the adversary's clause table did not cover. Both
over-claims of one issue pair were in the first commit and were caught one copy at a time over four rounds.

Usage: python3 -I surfaces.py <fix-folder> [--out surfaces.md]
       python3 -I surfaces.py --worktree W --base REF [--head REF] [--title-file T] [--body-file B] [--out surfaces.md]
       python3 -I surfaces.py <fix-folder> --since <an earlier saved list> [--out F]
Reads <fix-folder>/STATE.json (worktree, base, head), pr-title.txt and pr-body.md. Each of --worktree, --base, --head,
--title-file and --body-file replaces the value the folder would give, so the script also runs before STATE.json
exists: then --worktree and --base are required, and --head defaults to the worktree's HEAD.
Lines with a universal word are marked [U]: each needs a claim property (generate the class the
sentence names) or a closed list. The PR title and each commit subject are marked [U] whatever their words
(Coach trial R20261204-1, 1): 3 of the 9 blocking findings of that run sat on a title or commit subject with no
universal word, which the claim-property rule then never reached. Also warns about test files git ignores (they
never get committed).
Helper only: prints, never fails a publish.

--since (2026-12-02): compare with a list this script saved earlier (the Coordinator keeps the list of the round the
checkers read as surfaces-round<k>.md when it writes REMEDY-<k>.md). Prints only the lines whose text is new or changed
since then, and under "Removed since" the lines that are gone. A line counts as the same when its surface and its text
are the same, whatever its line number. Why: in dry run R20261202-1 both fixes stalled in round 2 on words the round-1
remedy brought in, and round 2 judges what the Repair changed (agents/checker-common.md, "Round 2 judges the change").

Every path that enters from argv or STATE.json must resolve inside $ROOT, $SCRATCH or the system temp
folder (gates.safe_path); base and head must be plain refs or shas (gates.checked).
"""
import argparse, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # run with python3 -I
import gates as G  # noqa: E402  (safe_path / checked: the arguments are agent-chosen)
import netloc as NL  # noqa: E402  (header_path: the one reader of a diff header's path)

UNIVERSAL = re.compile(r"\b(any|every|each|all|always|never|cannot|can't|no|none|nothing|only|whole|as on main)\b", re.I)
TITLE_CALL = re.compile(r"""\b(?:describe|it|test)(?:\.each\([^)]*\))?\s*\(\s*(['"`])(.+?)\1""")
TEST_FILE = re.compile(r"\.test\.[cm]?[jt]sx?$")
HUNK = re.compile(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
CODE_EXT = (".ts", ".tsx", ".js", ".mjs", ".cjs", ".swift", ".py")
PY_TEST_FILE = re.compile(r"(^|/)test_[^/]*\.py$")   # as netloc.TEST: its titles, comments and docstrings are written by hand
PY_PREFIX = set("rRbBuUfFtT")                         # letters that may stand before a Python string's quote
PY_HEADER = re.compile(r"\s*(?:async\s+def|def|class)\b")  # a line that opens a def, async def or class header
PY_LAMBDA = re.compile(r"lambda\b")


def comment_text(line):
    """Text of a comment line ('//', '/*', or a '*' continuation), else None.

    A plain string parser, not a regex: Sonar rule S8786 flagged the regex form as super-linear.
    Same results as the old r"^\\s*(//+|/\\*+|\\*(?!/))\\s?(.*)$" on 200,000 random lines and
    203,944 real added lines (2026-12-01).
    """
    s = line.lstrip()
    if s.startswith("//"):
        body = s.lstrip("/")
    elif s.startswith("/*"):
        body = s[1:].lstrip("*")
    elif s.startswith("*") and not s.startswith("*/"):
        body = s[1:]
    else:
        return None
    if body[:1].isspace():
        body = body[1:]
    return body


def slash_comment(line):
    """Text of the first '//' or '/*' comment on a line of a '//' language, after code too (`n = 2; // never zero`),
    else None. A '//' or '/*' inside a '...', "..." or `...` string on the line is not one. A regex literal that holds
    '//' reads as a comment start (listed, not dropped)."""
    q, i = None, 0
    while i < len(line):
        c = line[i]
        if q:
            if c == "\\":
                i += 1
            elif c == q:
                q = None
        elif c in "'\"`":
            q = c
        elif line.startswith(("//", "/*"), i):
            return comment_text(line[i:])
        i += 1
    return None


def _py_close(line, i, q):
    """Index just past the quote q that closes a string at or after i, else -1. A backslash escapes the next char."""
    while i < len(line):
        if line[i] == "\\":
            i += 2
        elif line.startswith(q, i):
            return i + len(q)
        else:
            i += 1
    return -1


def _py_word(c):
    """True when c is a character of a Python name."""
    return c.isalnum() or c == "_"


def _doc_ends(rest):
    """True when what follows a closed string leaves it a statement by itself: nothing, a comment or ';'."""
    rest = rest.strip()
    return not rest or rest[0] in "#;"


def python_notes(lines, first=1):
    """{line number: [text, ...]} of the '#' comments and docstring lines in Python source lines numbered from first
    (self-run R20261204-2 D-4). A '#' comment is read alone on its line or after code; a '#' inside a string is not
    one. A docstring is a string that stands as a statement by itself, outside any bracket, with nothing but a comment
    or ';' after it, and before it on the line only its prefix letters, or those right after the ':' that ends a def /
    async def / class header (opened on this line or an earlier one), as in `def f(): 'Never empty.'`. That ':' is the
    header's first one at bracket depth 0 that is not a lambda's; a string after a later ':' on the line
    (`def f(): x: 'a'`) is not a docstring, nor is a string on a line that a backslash joins to code before it.
    Each docstring line is listed at its own number.
    The scan starts outside any string: given lines from the middle of a file, it reads them from their first line,
    and a string still open at the end is listed, not dropped. A first line that starts '#!' is not a comment."""
    notes = {}

    def add(n, text):
        if text.strip():
            notes.setdefault(n, []).append(text.strip())

    quote, doc, depth, joined, carry = None, None, 0, False, False
    header, lambdas, colon = False, 0, None        # a header still before its ':', its open lambdas, where ':' was
    for n, line in enumerate(lines, first):
        i = 0
        if n == 1 and line.startswith("#!"):
            continue
        if not quote and not depth and not joined:  # a new statement starts on this line
            header, lambdas, colon, opens = bool(PY_HEADER.match(line)), 0, None, True
        else:                                      # the line goes on with a statement: only what the last
            opens = joined and carry               # line carried (its start, or a header's ':') may begin it
        joined = False
        if quote:                                  # inside a string opened on an earlier line
            end = _py_close(line, 0, quote)
            if end < 0:
                if doc is not None:
                    doc.append((n, line))
                continue
            if doc is not None:
                doc.append((n, line[:end - len(quote)]))
                for m, t in (doc if _doc_ends(line[end:]) else []):
                    add(m, t)
                doc = None
            quote, i = None, end
        while i < len(line):
            c = line[i]
            if c == "#":
                add(n, line[i + 1:])
                break
            if c in "'\"":
                q = c * 3 if line.startswith(c * 3, i) else c
                k = i                              # back over the prefix letters, at most two
                while k > 0 and i - k < 2 and line[k - 1] in PY_PREFIX:
                    k -= 1
                lead = line[:k].rstrip()
                bare = not _py_word(line[k - 1:k])  # the prefix letters are not the end of a longer name
                stmt = depth == 0 and bare and ((opens and not lead.strip()) or colon == (n, len(lead) - 1))
                end = _py_close(line, i + len(q), q)
                if end < 0:                        # open at the end of the line
                    if len(q) == 3 or line.endswith("\\"):
                        quote, doc = q, ([(n, line[i + len(q):])] if stmt else None)
                    break
                if stmt and _doc_ends(line[end:]):
                    add(n, line[i + len(q):end - len(q)])
                i = end
                continue
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth = max(0, depth - 1)
            elif header and not depth and c == ":":
                if lambdas:
                    lambdas -= 1
                else:
                    header, colon = False, (n, i)
            elif header and not depth and PY_LAMBDA.match(line, i) and not _py_word(line[i - 1:i]):
                lambdas += 1
            i += 1
        else:
            joined = not quote and line.endswith("\\")  # a backslash at the end joins the next line to this one
            code = line[:-1].rstrip()
            carry = joined and ((opens and not code.strip()) or colon == (n, len(code) - 1))
    for m, t in doc or []:
        add(m, t)
    return notes


def git(wt, *args):
    """stdout of one git call in the checked worktree (cwd=, never -C). args: fixed words and checked refs only.
    Read as bytes and decoded here: text mode would turn a '\r' inside a line into a line break, and the diff's hunk
    counts would no longer match its lines."""
    wt = G.safe_path(wt)
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM")}
    out = subprocess.run([*NL.GIT_READ, *args], cwd=wt, capture_output=True, env=env, check=True).stdout
    return out.decode("utf-8", "replace")


def read(path):
    """Text of a file that lies inside an allowed folder (checked again here, where it is opened)."""
    with open(G.safe_path(path), encoding="utf-8") as f:
        return f.read()


def added_lines(diff_text):
    """Yield (path, line_no, text) for every added line of a -U0 diff (self-run R20261204-2 D-5).
    Inside a hunk every line is content, counted by the hunk header's line counts, so an added line that starts with
    '++ ' is text, not a header (as netloc.count_revs and gates.kit_shape_hits read it). The path comes from the '+++ '
    header by netloc.header_path: a name with a space, a non-ASCII letter or a quote mark is read back, not dropped.
    Lines are split at '\n' only, as git counts them. ValueError for a diff git does not write (a hunk header it
    cannot read, a line the counts do not allow, an added line outside a hunk, a hunk cut short): never a guess."""
    path, n, left_o, left_n = None, 0, 0, 0
    for line in diff_text.split("\n"):
        if left_o or left_n:
            if line.startswith("+") and left_n:
                yield path, n, line[1:]
                n, left_n = n + 1, left_n - 1
            elif line.startswith("-") and left_o:
                left_o -= 1
            elif line.startswith(" ") and left_o and left_n:   # a context line: one of each count
                n, left_o, left_n = n + 1, left_o - 1, left_n - 1
            elif not line.startswith("\\"):                   # '\ No newline at end of file' is no line
                raise ValueError(f"a diff line its hunk's counts do not allow: {line[:80]!r}")
        elif line.startswith("diff --git "):
            path = None
        elif line.startswith("+++ "):
            path = NL.header_path(line)
        elif line.startswith("@@"):
            m = HUNK.match(line)
            if not m:
                raise ValueError(f"a hunk header surfaces.py cannot read: {line[:80]!r}")
            left_o, n, left_n = int(m.group(1) or 1), int(m.group(2)), int(m.group(3) or 1)
        elif line.startswith("+"):
            raise ValueError(f"an added line outside a hunk: {line[:80]!r}")
    if left_o or left_n:
        raise ValueError("the diff ends inside a hunk (cut short)")


WHOLE_CLAIM = ("PR title", "commit subject")   # each states the whole fix in one line: always marked


def mark(text, surface=None):
    """'[U] ' for a line with a universal word, and for the PR title and each commit subject whatever their words."""
    return "[U] " if surface in WHOLE_CLAIM or UNIVERSAL.search(text) else ""


def python_file_notes(added, path, source):
    """python_notes for the added lines of one .py file: read over the whole file at the head when source(path) gives
    it, so a line added inside an older docstring is seen as one; else over each run of added lines from its start."""
    whole = source(path) if source else None
    if whole is not None:
        return python_notes(whole.split("\n"))
    notes, run = {}, []
    for p, n, text in added + [(None, 0, "")]:
        if run and (p != path or n != run[-1][0] + 1):
            notes.update(python_notes([t for _, t in run], run[0][0]))
            run = []
        if p == path:
            run.append((n, text))
    return notes


def diff_rows(diff_text, source=None):
    """Story lines, test titles and comments from the added lines of a diff, as (surface, where, text).
    In the '//' languages: a comment line ('//', '/*', a '*' line) and a '//' or '/*' comment after code. In a .py file
    that is not a test_*.py file: every '#' comment, alone or after code, and every docstring line (python_notes).
    source(path), when given, is the file's text at the head (see python_file_notes)."""
    added, rows, py = list(added_lines(diff_text)), [], {}
    for path, n, text in added:
        is_test = TEST_FILE.search(path) is not None
        # The story file is the STORY_FILE setting (G.MD; self-run R20261205-4 D-22); a file named user-stories.md is
        # listed as before.
        if (path == G.MD or path.endswith("user-stories.md")) and text.strip():
            rows.append(("story line", f"{path}:{n}", text.strip()))
            continue
        if not path.endswith(CODE_EXT) or PY_TEST_FILE.search(path):
            continue
        if path.endswith(".py"):
            if path not in py:
                py[path] = python_file_notes(added, path, source)
            rows += [("code comment", f"{path}:{n}", c) for c in py[path].get(n, [])]
            continue
        if is_test:
            for m in TITLE_CALL.finditer(text):
                rows.append(("test title", f"{path}:{n}", m.group(2)))
        c = comment_text(text)
        if c is None:
            c = slash_comment(text)
        if c and c.strip():
            rows.append(("test comment" if is_test else "code comment", f"{path}:{n}", c.strip()))
    return rows


HEADING = re.compile(r" {0,3}#{1,6}(?:[ \t]|$)")   # a heading on GitHub: up to 3 spaces, 1 to 6 '#', a space or the end
LIST_MARKER = re.compile(r"(?:[-*+]|[0-9]{1,9}[.)])[ \t]+")


def fence(line):
    """(char, length, info) when the line opens or closes a ``` or ~~~ code block, after any '>' or list markers in
    front of it, else None. A ``` run whose text after it holds a backtick is inline code, not a block. A string parser
    with one anchored pattern for a list marker (see comment_text on S8786)."""
    s = line.lstrip(" \t")
    while True:
        if s.startswith(">"):
            s = s[1:].lstrip(" \t")
            continue
        m = LIST_MARKER.match(s)
        if not m:
            break
        s = s[m.end():].lstrip(" \t")
    ch = s[:1]
    if ch not in ("`", "~"):
        return None
    run = len(s) - len(s.lstrip(ch))
    info = s[run:].strip()
    if run < 3 or (ch == "`" and "`" in info):
        return None
    return ch, run, info


def without_comments(s):
    """s with each <!-- ... --> on it taken out (text after an unclosed <!-- is kept)."""
    while True:
        start = s.find("<!--")
        end = s.find("-->", start + 4) if start >= 0 else -1
        if end < 0:
            return s.strip()
        s = (s[:start].rstrip() + " " + s[end + 3:].lstrip()).strip()


def body_rows(body_text, name="pr-body.md"):
    """The lines of a PR body, with their section heading (2026-12-04). A line names the section only when GitHub shows
    it as a heading: outside a code block, up to 3 spaces, 1 to 6 '#' and a space or the end. Every other line with
    text is listed as written: '#2262 ...', every line inside a ``` or ~~~ block, and a line that holds text once its
    <!-- ... --> comments are taken out. Not listed: headings, the lines that open and close a block, table rules,
    the first line of a comment that spans lines and a line that is only its closing -->. Where the reading is unsure
    a line is listed, not dropped: a fence opened after '>' or a list marker counts, a fence never closed runs to the
    end, and the lines inside a comment that spans lines are listed. Not seen (each shifts which lines read as inside
    a block): a ``` line inside a block indented four spaces, and a block a list ends without closing it."""
    rows, section, block, comment = [], "", None, False
    for i, line in enumerate(body_text.splitlines(), 1):
        s = line.strip()
        where = f"{name}:{i} ({section})"
        if comment:
            comment = "-->" not in s
            if s and s != "-->":
                rows.append(("PR body", where, s))
            continue
        f = fence(line)
        if block:
            if f and f[0] == block[0] and f[1] >= block[1] and not f[2]:
                block = None
            elif s:
                rows.append(("PR body", where, s))
            continue
        if f:
            block = f[:2]
        elif HEADING.match(line):
            section = s.lstrip("# ")
        elif s.startswith("<!--") and "-->" not in s[4:]:
            comment = True
        elif without_comments(s) and not s.startswith("|---"):
            rows.append(("PR body", where, s))
    return rows


def sources(folder=None, worktree=None, base=None, head=None, title_file=None, body_file=None):
    """(worktree, base, head, title file, body file), each checked where it enters. STATE.json in the folder is the
    default source; a value given on the command line replaces the folder's. Without a folder, or with a folder that
    has no STATE.json yet, --worktree and --base must be given."""
    st = {}
    if folder is not None:
        folder = G.safe_path(folder)
        state = G.safe_path(os.path.join(folder, "STATE.json"), [folder])   # joined, then checked to lie in the folder
        if os.path.exists(state):
            st = json.loads(read(state))
            if not isinstance(st, dict):
                raise G.GateError("STATE.json is not an object")
        elif worktree is None or base is None:
            raise G.GateError(f"no STATE.json in {folder}: give --worktree and --base")
    elif worktree is None or base is None:
        raise G.GateError("give a fix folder, or --worktree and --base")
    wt = G.safe_path(worktree if worktree is not None else st["worktree"])
    # base and head are the text REF_RE matched (a plain name, never an option), not the argument passed through
    base = G.REF_RE.fullmatch(G.checked(base if base is not None else st["base"], G.REF_RE, "base ref")).group(0)
    head = G.REF_RE.fullmatch(G.checked(head if head is not None else (st.get("head") or "HEAD"), G.REF_RE, "head ref")).group(0)
    title, body = (os.path.join(folder, "pr-title.txt"), os.path.join(folder, "pr-body.md")) if folder else (None, None)
    title = G.safe_path(title_file) if title_file is not None else (G.safe_path(title, [folder]) if title else None)
    body = G.safe_path(body_file) if body_file is not None else (G.safe_path(body, [folder]) if body else None)
    for given, path in ((title_file, title), (body_file, body)):
        if given is not None and not os.path.isfile(path):
            raise G.GateError(f"no such file: {given!r}")
    return wt, base, head, title, body


def collect(folder=None, worktree=None, base=None, head=None, title_file=None, body_file=None):
    wt, base, head, title, body = sources(folder, worktree, base, head, title_file, body_file)
    rows = []  # (surface, where, text)
    if title and os.path.exists(title):
        rows.append(("PR title", os.path.basename(title), read(title).strip()))
    for sha_subj in git(wt, "log", "--format=%h %s", f"{base}..{head}", "--").splitlines():
        sha, _, subj = sha_subj.partition(" ")
        rows.append(("commit subject", sha, subj))
    # The prefixes are given, not left to diff.noPrefix or diff.mnemonicPrefix; no external diff or textconv rewrites a
    # line, and --text reads a file git would call binary (added_lines reads the a/ b/ headers and every hunk line).
    # --inter-hunk-context=0: no context lines between two nearby edits, whatever diff.interHunkContext says.
    def at_head(path):
        try:
            return git(wt, "show", f"{head}:{path}")
        except subprocess.CalledProcessError:
            return None
    rows += diff_rows(git(wt, "diff", "-U0", "--inter-hunk-context=0", "--no-color", "--no-ext-diff", "--no-textconv",
                          "--text", "--src-prefix=a/", "--dst-prefix=b/", f"{base}..{head}", "--"), at_head)
    if body and os.path.exists(body):
        rows += body_rows(read(body), os.path.basename(body))
    ignored = [p for p in git(wt, "ls-files", "--others", "--ignored", "--exclude-standard").splitlines()
               if TEST_FILE.search(p) and "node_modules/" not in p]
    return rows, ignored


def render(rows, ignored):
    out = ["# Shipped surfaces (surfaces.py)", "",
           "Every line below ships. Each needs a clause-table row: the test row or labelled probe that",
           "fails if it is false. [U] = universal word, or the PR title or a commit subject (marked whatever",
           "their words): needs a claim property or a closed list.", ""]
    last = None
    for surface, where, text in rows:
        if surface != last:
            out += ["", f"## {surface}", ""]
            last = surface
        out.append(f"- {mark(text, surface)}`{where}`: {text}")
    if ignored:
        out += ["", "## WARN: test files git ignores (they are not in the commit)", ""]
        out += [f"- {p}" for p in ignored]
    u = sum(1 for s, _, t in rows if mark(t, s))
    w = sum(1 for _, _, t in rows if UNIVERSAL.search(t))
    out += ["", f"{len(rows)} surface lines, {u} marked [U] ({w} with a universal word), {len(ignored)} ignored test files."]
    return "\n".join(out) + "\n"


def saved_row(line):
    """(where, text) of one listed line render() wrote, or None. Split by hand, not a backtracking pattern."""
    if not line.startswith("- "):
        return None
    rest = line[2:]
    if rest.startswith("[U] "):
        rest = rest[4:]
    if not rest.startswith("`"):
        return None
    end = rest.find("`: ", 1)
    if end < 0:
        return None
    return rest[1:end], rest[end + 3:]


def saved_rows(text):
    """(surface, where, text) for every listed line of a file render() wrote. The WARN section is not a surface."""
    rows, surface = [], None
    for line in text.splitlines():
        if line.startswith("## "):
            surface = None if line.startswith("## WARN") else line[3:].strip()
        elif surface is not None:
            row = saved_row(line)
            if row:
                rows.append((surface, row[0], row[1]))
    return rows


def since(rows, earlier):
    """(new or changed rows, removed rows): a row is kept when its surface and text are the same, wherever it sits."""
    old = {(s, t) for s, _, t in earlier}
    now = {(s, t) for s, _, t in rows}
    return [r for r in rows if (r[0], r[2]) not in old], [r for r in earlier if (r[0], r[2]) not in now]


def render_since(new, removed, name):
    out = [f"# Surfaces changed or added since {name} (surfaces.py --since)", "",
           "Round 2 and later judge these lines for wording (checker-common.md, \"Round 2 judges the change\").",
           "Each needs a clause-table row. [U] = universal word, or the PR title or a commit subject.", ""]
    last = None
    for surface, where, text in new:
        if surface != last:
            out += ["", f"## {surface}", ""]
            last = surface
        out.append(f"- {mark(text, surface)}`{where}`: {text}")
    if removed:
        out += ["", "## Removed since (not a surface any more)", ""]
        out += [f"- {surface}, `{where}`: {text}" for surface, where, text in removed]
    out += ["", f"{len(new)} changed or added surface lines, {len(removed)} removed."]
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", nargs="?", help="fix folder with STATE.json, pr-title.txt and pr-body.md")
    p.add_argument("--worktree", help="the fix worktree (default: STATE.json worktree)")
    p.add_argument("--base", help="base ref or sha (default: STATE.json base)")
    p.add_argument("--head", help="head ref or sha (default: STATE.json head, else HEAD)")
    p.add_argument("--title-file", help="PR title file (default: pr-title.txt in the folder)")
    p.add_argument("--body-file", help="PR body file (default: pr-body.md in the folder)")
    p.add_argument("--since", help="an earlier list this script saved: print only what changed since")
    p.add_argument("--out")
    a = p.parse_args(argv)
    try:
        rows, ignored = collect(a.folder, a.worktree, a.base, a.head, a.title_file, a.body_file)
        out = G.safe_path(a.out) if a.out is not None else None
        earlier = saved_rows(read(a.since)) if a.since is not None else None
    except (G.GateError, OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        sys.exit(f"surfaces.py: {e}")
    if earlier is not None and not earlier:
        sys.exit(f"surfaces.py: {a.since} lists no surface line: give a list this script saved")
    text = render(rows, ignored) if earlier is None else render_since(*since(rows, earlier), os.path.basename(a.since))
    if out is not None:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
