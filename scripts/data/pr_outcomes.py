#!/usr/bin/env python3
"""Regenerate data/pr-outcomes.csv from public GitHub data.

Needs the GitHub CLI (`gh`) logged in. Read-only: it never comments, labels or merges.

Usage:
  python3 scripts/data/pr_outcomes.py --author robertaustinbell --maintainer DrBradStanfield \
      --ledger-map ledger-map.json > data/pr-outcomes.csv

--ledger-map is optional JSON {"<pr number>": "<finder>"}. Without it, finder is guessed from the
branch name (branches containing "ocr" are Open Code Review) and everything else is "unattributed".

`addressed` is a maintainer action only: a merge, a maintainer comment or review, or a close by the maintainer.
A PR closed by anyone else with no maintainer comment or review is `no`; when the closer cannot be read it is
`unknown`, never `yes`.

The list read asks for at most LIMIT pull requests. A read that returns that many may be cut short, so it is refused
and nothing is written, as scripts/save_reads.py refuses such a read (self-run R20261205-4 D-36).
"""
import argparse, csv, datetime, json, re, subprocess, sys

REPO = 'DrBradStanfield/roadmap'


def gh(*args):
    r = subprocess.run(['gh', *args], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


REPO_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}')
LIMIT = 1000


def closer(repo, n):
    """The login that last closed PR n, or None when it could not be read (unknown is not "nobody"). The repository
    must be a plain owner/name and n a positive whole number; anything else is refused before gh runs."""
    if not REPO_RE.fullmatch(repo) or '..' in repo:
        raise SystemExit(f'pr_outcomes.py: --repo must be owner/name, got {repo!r}')
    n = int(n)
    if n <= 0:
        raise SystemExit(f'pr_outcomes.py: a pull request number must be positive, got {n}')
    r = subprocess.run(['gh', 'api', f'repos/{repo}/issues/{n}/events', '--paginate', '-q',
                        '.[] | select(.event == "closed") | .actor.login'], capture_output=True, text=True)
    logins = r.stdout.split() if r.returncode == 0 else []
    return logins[-1] if logins else None


def days(a, b):
    if not a or not b:
        return ''
    f = lambda s: datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
    return round((f(b) - f(a)).total_seconds() / 86400, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=REPO)
    ap.add_argument('--author', required=True)
    ap.add_argument('--maintainer', required=True)
    ap.add_argument('--ledger-map')
    a = ap.parse_args()
    ledger = json.load(open(a.ledger_map)) if a.ledger_map else {}
    try:
        prs = gh('pr', 'list', '--repo', a.repo, '--author', a.author, '--state', 'all', '--limit', str(LIMIT),
                 '--json', 'number,state,createdAt,mergedAt,closedAt,headRefName,title,url')
    except (subprocess.CalledProcessError, ValueError) as error:
        sys.exit(f'pr_outcomes.py: the pull request list could not be read ({type(error).__name__}); nothing written')
    if not isinstance(prs, list) or any(not isinstance(p, dict) or type(p.get('number')) is not int
                                        or not all(isinstance(p.get(k), str) for k in ('state', 'createdAt', 'headRefName'))
                                        for p in prs):
        sys.exit('pr_outcomes.py: gh did not print a list of pull requests; nothing written')
    if len(prs) >= LIMIT:
        sys.exit(f'pr_outcomes.py: {len(prs)} pull requests, the number one read asks for, so the list may be cut '
                 'short; nothing written')
    w = csv.DictWriter(sys.stdout, fieldnames=['number', 'url', 'title', 'finder', 'state', 'created', 'decided',
                                               'days_to_decision', 'addressed', 'maintainer_note'])
    w.writeheader()
    for p in sorted(prs, key=lambda p: p['number']):
        finder = ledger.get(str(p['number'])) or ('open-code-review' if 'ocr' in p['headRefName'].lower() else 'unattributed')
        note, addressed = '', 'yes'
        if p['state'] != 'MERGED':
            d = gh('pr', 'view', str(p['number']), '--repo', a.repo, '--json', 'comments,reviews')
            mine = [c for c in d['comments'] + d.get('reviews', []) if c['author']['login'] == a.maintainer and c.get('body')]
            note = mine[-1]['body'].replace('\n', ' ')[:260] if mine else ''
            # Addressed = any maintainer action. CI, bot comments and a close by anyone else never count.
            if mine or any(r['author']['login'] == a.maintainer for r in d.get('reviews', [])):
                addressed = 'yes (comment)'
            elif p['state'] == 'OPEN':
                addressed = 'no'
            else:
                who = closer(a.repo, p['number'])
                if who is None:
                    print(f"pr_outcomes: #{p['number']}: could not read who closed it; addressed = unknown",
                          file=sys.stderr)
                addressed = 'unknown' if who is None else 'yes (closed)' if who == a.maintainer else 'no'
        decided = p['mergedAt'] or p['closedAt']
        w.writerow(dict(number=p['number'], url=p['url'], title=p['title'], finder=finder, state=p['state'].lower(),
                        created=p['createdAt'][:10], decided=(decided or '')[:10],
                        days_to_decision=days(p['createdAt'], decided), addressed=addressed, maintainer_note=note))


if __name__ == '__main__':
    main()
