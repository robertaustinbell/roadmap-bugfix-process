#!/usr/bin/env python3
"""Replay the posted-text check (prepost_check.py check 13: gates.verdict_lines and gates.harm_class_hits) over the
commit messages of a repository's history, to count what it would refuse before it may block.

Usage: python3 -I replay_posted_text.py <clone> [--ref upstream/main] [-n 3000]
The clone is only read (one `git log`, run with cwd=). A squash-merged pull request's title is the subject of its
commit, so the titles are in the same text. Prints the totals and up to 10 refused lines; exit 1 if any line is refused.
On the maintainer's history every refusal is a wrong one: his messages carry neither a verdict line nor the loop's class.
"""
import argparse, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # run with python3 -I
import gates as G  # noqa: E402


def replay(clone, ref, n):
    out = subprocess.run(['git', 'log', ref, '--format=%h%x01%B%x00', '-n', str(n), '--'], cwd=clone, capture_output=True,
                         text=True, check=True).stdout
    commits, lines, refused = 0, 0, []
    for chunk in out.split('\0'):
        sha, sep, msg = chunk.strip().partition('\x01')
        if not sep:
            continue
        commits += 1
        lines += len(msg.splitlines())
        refused += [(sha, 'verdict line', l) for l in G.verdict_lines(msg)]
        refused += [(sha, 'harm class', h) for h in G.harm_class_hits(msg)]
    return commits, lines, refused


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('clone')
    ap.add_argument('--ref', default='upstream/main')
    ap.add_argument('-n', type=int, default=3000)
    a = ap.parse_args(argv)
    try:
        clone, ref = G.safe_path(a.clone), G.checked(a.ref, G.REF_RE, 'ref')
        commits, lines, refused = replay(clone, ref, max(1, a.n))
    except (G.GateError, OSError, subprocess.CalledProcessError) as e:
        sys.exit(f'replay_posted_text: {e}')
    print(f'{commits} commit messages, {lines} lines, {len(refused)} refused')
    for sha, what, text in refused[:10]:
        print(f'  {sha} {what}: {text[:120]}')
    return 1 if refused else 0


if __name__ == '__main__':
    sys.exit(main())
