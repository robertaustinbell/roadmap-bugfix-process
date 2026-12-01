#!/usr/bin/env python3
"""List every sentence a fix ships, so round 1 checks all of them (look-back 2026-12-01, TRIAL).

Why: in the bug-property batch 8 of 15 wording blocks sat in the PR title, a commit subject, a test
describe title or a test header comment, which the adversary's clause table did not cover. Both
over-claims of one issue pair were in the first commit and were caught one copy at a time over four rounds.

Usage: python3 -I surfaces.py <fix-folder> [--out surfaces.md]
Reads <fix-folder>/STATE.json (worktree, base, head), pr-title.txt and pr-body.md.
Lines with a universal word are marked [U]: each needs a claim property (generate the class the
sentence names) or a closed list. Also warns about test files git ignores (they never get committed).
Helper only: prints, never fails a publish.

Every path that enters from argv or STATE.json must resolve inside $ROOT, $SCRATCH or the system temp
folder (gates.safe_path); base and head must be plain refs or shas (gates.checked).
"""
import argparse, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # run with python3 -I
import gates as G  # noqa: E402  (safe_path / checked: the arguments are agent-chosen)

UNIVERSAL = re.compile(r"\b(any|every|each|all|always|never|cannot|can't|no|none|nothing|only|whole|as on main)\b", re.I)
TITLE_CALL = re.compile(r"""\b(?:describe|it|test)(?:\.each\([^)]*\))?\s*\(\s*(['"`])(.+?)\1""")
TEST_FILE = re.compile(r"\.test\.[cm]?[jt]sx?$")
HUNK_START = re.compile(r"\+(\d+)")
CODE_EXT = (".ts", ".tsx", ".js", ".mjs", ".cjs", ".swift", ".py")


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


def git(wt, *args):
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM")}
    return subprocess.run(["git", "-C", wt, *args], capture_output=True, text=True, env=env, check=True).stdout


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def added_lines(diff_text):
    """Yield (path, line_no, text) for every added line of a -U0 diff."""
    path, n = None, 0
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            m = HUNK_START.search(line)
            n = int(m.group(1)) if m else 0
        elif line.startswith("+") and path:
            yield path, n, line[1:]
            n += 1


def mark(text):
    return "[U] " if UNIVERSAL.search(text) else ""


def diff_rows(diff_text):
    """Story lines, test titles and comments from the added lines of a diff, as (surface, where, text)."""
    rows = []
    for path, n, text in added_lines(diff_text):
        is_test = TEST_FILE.search(path) is not None
        if path.endswith("user-stories.md") and text.strip():
            rows.append(("story line", f"{path}:{n}", text.strip()))
            continue
        if not path.endswith(CODE_EXT):
            continue
        if is_test:
            for m in TITLE_CALL.finditer(text):
                rows.append(("test title", f"{path}:{n}", m.group(2)))
        c = comment_text(text)
        if c and c.strip():
            rows.append(("test comment" if is_test else "code comment", f"{path}:{n}", c.strip()))
    return rows


def body_rows(body_text):
    """Every visible line of a PR body, with its section heading."""
    rows, section = [], ""
    for i, line in enumerate(body_text.splitlines(), 1):
        s = line.strip()
        if s.startswith("#"):
            section = s.lstrip("# ")
        elif s and not s.startswith(("<!--", "|---", "```")):
            rows.append(("PR body", f"pr-body.md:{i} ({section})", s))
    return rows


def collect(folder):
    folder = G.safe_path(folder)
    st = json.loads(read(os.path.join(folder, "STATE.json")))
    wt = G.safe_path(st["worktree"])
    base = G.checked(st["base"], G.REF_RE, "base ref")
    head = G.checked(st.get("head") or "HEAD", G.REF_RE, "head ref")
    rows = []  # (surface, where, text)
    title = os.path.join(folder, "pr-title.txt")
    if os.path.exists(title):
        rows.append(("PR title", "pr-title.txt", read(title).strip()))
    for sha_subj in git(wt, "log", "--format=%h %s", f"{base}..{head}", "--").splitlines():
        sha, _, subj = sha_subj.partition(" ")
        rows.append(("commit subject", sha, subj))
    rows += diff_rows(git(wt, "diff", "-U0", "--no-color", f"{base}..{head}", "--"))
    body = os.path.join(folder, "pr-body.md")
    if os.path.exists(body):
        rows += body_rows(read(body))
    ignored = [p for p in git(wt, "ls-files", "--others", "--ignored", "--exclude-standard").splitlines()
               if TEST_FILE.search(p) and "node_modules/" not in p]
    return rows, ignored


def render(rows, ignored):
    out = ["# Shipped surfaces (surfaces.py)", "",
           "Every line below ships. Each needs a clause-table row: the test row or labelled probe that",
           "fails if it is false. [U] = universal word: needs a claim property or a closed list.", ""]
    last = None
    for surface, where, text in rows:
        if surface != last:
            out += ["", f"## {surface}", ""]
            last = surface
        out.append(f"- {mark(text)}`{where}`: {text}")
    if ignored:
        out += ["", "## WARN: test files git ignores (they are not in the commit)", ""]
        out += [f"- {p}" for p in ignored]
    u = sum(1 for _, _, t in rows if UNIVERSAL.search(t))
    out += ["", f"{len(rows)} surface lines, {u} with a universal word, {len(ignored)} ignored test files."]
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder")
    p.add_argument("--out")
    a = p.parse_args(argv)
    try:
        rows, ignored = collect(a.folder)
        out = G.safe_path(a.out) if a.out is not None else None
    except (G.GateError, OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        sys.exit(f"surfaces.py: {e}")
    text = render(rows, ignored)
    if out is not None:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
