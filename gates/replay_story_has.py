#!/usr/bin/env python3
"""Replay the 'AC already exists on main' check of prepost_check.py over merged history (2026-12-01).

For each first-parent commit on upstream/main that adds an AC label line to docs/user-stories.md, take the
story on its first parent as "main", the commit's story diff as the fix's diff, and the first US id in the
commit subject as the title's story. Every one of these commits was merged by the maintainer, so a FAIL here
is a refusal of a change he accepted. Prints counts for the old and the new check and lists each new FAIL.

Usage: replay_story_has.py <repo clone> [max commits, default 250]
"""
import os
import re
import subprocess
import sys

STORY = "docs/user-stories.md"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)   # callers run python3 -I: netloc.py beside this file
import netloc  # noqa: E402  (GIT_READ and hunk_body: the readers prepost_check.py uses)


def load_new():
    """taken_labels exactly as it stands in prepost_check.py beside this file."""
    src = open(f"{HERE}/prepost_check.py").read()
    start = src.index("_STORY_HEAD = re.compile(")
    end = src.index('# --- end of the story-label helpers')
    scope = {"re": re, "hunk_body": netloc.hunk_body}   # as prepost_check.py names it (self-run R20261205-4 D-45)
    exec(src[start:end], scope)  # noqa: S102  (our own file, read from a fixed path)
    return scope["taken_labels"]


def old_story_has(ref_text, us, ac):
    m = re.search(rf"^#+ .*\bUS-{us}\b.*$(.*?)(?=^#+ .*\bUS-\d+\b|\Z)", ref_text, re.M | re.S)
    block = m.group(1) if m else ref_text
    return re.search(rf"^\s*[-*]?\s*\**AC{ac}\b", block, re.M) is not None


_SHA = re.compile(r"[0-9a-f]{40}")


def repo_dir(arg):
    """The clone as a real path inside an allowed folder (gates.safe_path) that holds a .git entry; anything else
    stops the run. It becomes git's working folder (cwd), never an argument."""
    sys.path.insert(0, HERE)   # callers run python3 -I
    import gates as G
    try:
        path = G.safe_path(arg)
    except G.GateError as e:
        sys.exit(f"replay_story_has: {e}")
    if not os.path.isdir(path) or not os.path.exists(os.path.join(path, ".git")):
        sys.exit("not a git clone: " + path)
    return path


def git(repo, *args):
    """git in the clone. A call that fails stops the replay: a ref it cannot read is not an empty history, and a
    count of refusals over nothing is not 0 refusals."""
    r = subprocess.run([*netloc.GIT_READ, *args], cwd=repo, capture_output=True, text=True)
    if r.returncode != 0:
        why = (r.stderr.strip().splitlines() or [""])[0]
        sys.exit(f"replay_story_has: git {args[0]} failed (exit {r.returncode}): {why}")
    return r.stdout


def labels(lines):
    return set(re.findall(r"\bAC(\d+[a-z]?)\b", " ".join(l.split(":")[0] for l in lines)))


def main():
    repo = repo_dir(sys.argv[1])
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 250
    taken = load_new()
    commits = git(repo, "log", "--first-parent", "--format=%H%x09%s", "upstream/main", "--", STORY).splitlines()
    seen = old_fail = new_fail = no_us = 0
    for row in commits:
        if seen >= limit:
            break
        sha, subject = row.split("\t", 1)
        if not _SHA.fullmatch(sha):
            continue
        if len(git(repo, "rev-list", "--parents", "-n", "1", sha).split()) < 2:
            continue  # the first commit: no first parent to stand for main
        # As prepost_check.DIFF_U0: no colour, no external diff tool, no textconv driver, a text diff even for a file
        # the attributes call binary, no context lines between nearby edits.
        diff = git(repo, "diff", "-U0", "--no-color", "--no-ext-diff", "--no-textconv", "--text",
                   "--inter-hunk-context=0", f"{sha}^1", sha, "--", STORY).splitlines()
        added = [l[1:] for l in diff if l.startswith("+") and not l.startswith("+++") and re.search(r"\bAC\d+[a-z]?\b", l)]
        ids = sorted(labels(added))
        if not ids:
            continue
        us = re.findall(r"\bUS-(\d+)\b", subject)
        if not us:
            no_us += 1
            continue
        seen += 1
        had_story = git(repo, "ls-tree", "--name-only", f"{sha}^1", "--", STORY).strip()
        parent_story = git(repo, "show", f"{sha}^1:{STORY}") if had_story else ""
        head_story = git(repo, "show", f"{sha}:{STORY}")
        old_hits = [ac for ac in ids if old_story_has(parent_story, us[0], ac)]
        new_hits = [f"US-{u} AC{a}" for u, a in taken("\n".join(diff), head_story, parent_story, parent_story)]
        old_fail += bool(old_hits)
        new_fail += bool(new_hits)
        if new_hits:
            print(f"NEW FAIL {sha[:10]} {', '.join(new_hits)} | {subject[:80]}")
    print(f"\ncommits replayed: {seen} (skipped {no_us} with no US id in the subject)")
    print(f"old check refuses: {old_fail}   new check refuses: {new_fail}")


if __name__ == "__main__":
    main()
