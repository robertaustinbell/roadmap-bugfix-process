#!/usr/bin/env python3
"""Regenerate data/pr-outcomes.csv from public GitHub data.

Needs the GitHub CLI (`gh`) logged in. Read-only: it never comments, labels or merges.

Usage:
  python3 scripts/data/pr_outcomes.py --author robertaustinbell --maintainer DrBradStanfield \
      --ledger-map ledger-map.json --out data/pr-outcomes.csv

--out writes the table through a temporary file and a rename once every row is built, so a run that stops or is
refused leaves the file as it was. It must name a file inside the folder the command runs from, and --repo must be a
plain owner/name: anything else stops the run before gh starts. Without --out the table goes to stdout, also only once every row is built.

--ledger-map is optional JSON {"<pr number>": "<finder>"}. Without it, finder is guessed from the
branch name (branches containing "ocr" are Open Code Review) and everything else is "unattributed".

`addressed` is a maintainer action only: a merge, a maintainer comment or review, or a close by the maintainer.
A PR closed by anyone else with no maintainer comment or review is `no`; when the closer, or the PR's comments and
reviews, cannot be read it is `unknown`, never `yes`, with a line on stderr. Logins are compared without letter case,
as GitHub compares them; --author and --maintainer must be plain GitHub logins.

The list read asks for at most LIMIT pull requests. A read that returns that many may be cut short, so it is refused
and nothing is written, as scripts/save_reads.py refuses such a read (self-run R20261205-4 D-36).
"""
import argparse, csv, datetime, io, json, os, re, subprocess, sys

REPO = 'DrBradStanfield/roadmap'


def gh(*args):
    r = subprocess.run(['gh', *args], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


REPO_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}')
LOGIN_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}')   # a GitHub login, as gates/gates.py checks GH_FORK_OWNER
LIMIT = 1000


def checked_repo(repo):
    """repo when it is a plain owner/name; anything else stops the run before gh starts."""
    if not REPO_RE.fullmatch(repo) or '..' in repo:
        raise SystemExit(f'pr_outcomes.py: --repo must be owner/name, got {repo!r}')
    return repo


def out_path(out):
    """The real path of --out when it is inside the folder the command runs from; anything else stops the run
    before anything is read or written."""
    base = os.path.realpath(os.getcwd())
    path = os.path.realpath(out)
    if not path.startswith(base + os.sep):
        raise SystemExit(f'pr_outcomes.py: --out must be a file inside the folder you run this from ({base}), '
                         f'got {out!r}')
    return path


def login_of(entry):
    """The lower-cased login of a comment's or review's author; '' when there is none (a deleted account)."""
    author = entry.get('author') if isinstance(entry, dict) else None
    login = author.get('login') if isinstance(author, dict) else None
    return login.lower() if isinstance(login, str) else ''


def view(repo, n):
    """{'comments': [...], 'reviews': [...]} for PR n, or None when the read failed or did not print that shape
    (unknown is not "no comment"; self-run R20261205-4 D-37)."""
    repo, n = checked_repo(repo), int(n)
    r = subprocess.run(['gh', 'pr', 'view', str(n), '--repo', repo, '--json', 'comments,reviews'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return None
    if not isinstance(d, dict) or not isinstance(d.get('comments'), list) or not isinstance(d.get('reviews', []), list):
        return None
    return {'comments': d['comments'], 'reviews': d.get('reviews', [])}


def closer(repo, n):
    """The login that last closed PR n, or None when it could not be read (unknown is not "nobody"). The repository
    must be a plain owner/name and n a positive whole number; anything else is refused before gh runs."""
    repo, n = checked_repo(repo), int(n)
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
    ap.add_argument('--out', help='write the table here, whole, through a temporary file and a rename')
    a = ap.parse_args()
    for flag, value in (('--author', a.author), ('--maintainer', a.maintainer)):
        if not LOGIN_RE.fullmatch(value):
            ap.exit(2, f'pr_outcomes.py: {flag} must be a plain GitHub login, got {value!r}\n')
    a.repo = checked_repo(a.repo)
    out = out_path(a.out) if a.out else None
    maintainer = a.maintainer.lower()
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
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=['number', 'url', 'title', 'finder', 'state', 'created', 'decided',
                                        'days_to_decision', 'addressed', 'maintainer_note'])
    w.writeheader()
    for p in sorted(prs, key=lambda p: p['number']):
        finder = ledger.get(str(p['number'])) or ('open-code-review' if 'ocr' in p['headRefName'].lower() else 'unattributed')
        note, addressed = '', 'yes'
        if p['state'] != 'MERGED':
            d = view(a.repo, p['number'])
            if d is None:
                print(f"pr_outcomes: #{p['number']}: could not read its comments and reviews; addressed = unknown",
                      file=sys.stderr)
                addressed = 'unknown'
            else:
                mine = [c for c in d['comments'] + d['reviews'] if login_of(c) == maintainer and c.get('body')]
                note = mine[-1]['body'].replace('\n', ' ')[:260] if mine else ''
                # Addressed = any maintainer action. CI, bot comments and a close by anyone else never count.
                if mine or any(login_of(r) == maintainer for r in d['reviews']):
                    addressed = 'yes (comment)'
                elif p['state'] == 'OPEN':
                    addressed = 'no'
                else:
                    who = closer(a.repo, p['number'])
                    if who is None:
                        print(f"pr_outcomes: #{p['number']}: could not read who closed it; addressed = unknown",
                              file=sys.stderr)
                    addressed = 'unknown' if who is None else 'yes (closed)' if who.lower() == maintainer else 'no'
        decided = p['mergedAt'] or p['closedAt']
        w.writerow(dict(number=p['number'], url=p['url'], title=p['title'], finder=finder, state=p['state'].lower(),
                        created=p['createdAt'][:10], decided=(decided or '')[:10],
                        days_to_decision=days(p['createdAt'], decided), addressed=addressed, maintainer_note=note))
    if out:
        tmp = out + '.tmp'
        with open(tmp, 'w', newline='') as f:
            f.write(buf.getvalue())
        os.replace(tmp, out)
    else:
        sys.stdout.write(buf.getvalue())


if __name__ == '__main__':
    main()
