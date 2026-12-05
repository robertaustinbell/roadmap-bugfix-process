#!/usr/bin/env python3
"""Gate bypass check: remove each publish gate in turn and confirm tests/test_driver.py notices.

A gate whose removal changes no test outcome is either untested or ceremony. Each mutation below is
an exact text replacement in a temporary copy of scripts/publish/driver.py; the real file is never
touched. A mutation whose text no longer exists in the driver is an error (the list has drifted).
A removal counts as caught only when the tests pass on an unmutated copy in the same layout (the control): a copy
that cannot even be imported would fail every test whatever was removed.

Run from the repo root:  python3 scripts/mutation_check.py
Exit 0 = every mutation was caught by at least one test.
"""
import os
import shutil
import subprocess as sp
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (gate, exact text in driver.py, replacement that disables it)
MUTATIONS = [
    ('duplicate JSON keys', 'object_pairs_hook=_no_dupes, ', ''),
    ('full 40-char head', "    elif h != head:", "    elif not head.startswith(h[:7]):"),
    ('head must be a full SHA', "if not (isinstance(h, str) and SHA40.fullmatch(h)):", "if not isinstance(h, str):"),
    ('approve needs the five checks yes', "            if c.get(k) != 'yes':", "            if False:"),
    ('blocking findings', "if cls not in ('nit', 'pre_existing') and not", "if False and not"),
    ('still_open empty', "    if r.get('still_open'):", "    if False:"),
    ('reviewer did not write the fix', "if rv.get('wrote_fix') is not False:", "if False:"),
    ('fresh context', "and rv.get('fresh_context') is not True:", "and False:"),
    ('unknown fields', "    p = _unknown(r, s['properties'], 'verdict')", "    p = []"),
    ('verdict is approve', "    if r.get('verdict') != 'approve':", "    if False:"),
    ('posted text matches review', "if os.path.exists(fp) and not (isinstance(dig, dict)", "if False and not (isinstance(dig, dict)"),
    ('VERDICT token normalization', "t = unicodedata.normalize('NFKC', text).translate(ZERO_WIDTH)", "t = text"),
    ('VERDICT token spacing', r"VERDICT_RE = re.compile(r'verdict\s*:', re.I)", "VERDICT_RE = re.compile(r'verdict:', re.I)"),
    ('untracked files', "'--untracked-files=all'", "'--untracked-files=no'"),
    ('fix commits survive rebase', "need(ahead > 0 and diff,", "need(True,"),
    ('markers in the diff', "p = artifact_problems(added, 'the diff')", "p = []"),
    ('PR body sections', "        p = body_problems(body)\n        need(not p, 'PR body: ' + '; '.join(p))\n    text_checks({'comment'",
     "        pass\n    text_checks({'comment'"),
    ('PR body sections (new PR)', "    p = body_problems(body)\n    need(not p, 'PR body: ' + '; '.join(p))\n    text_checks({'title'",
     "    text_checks({'title'"),
    ('adopt an existing PR', '    prior = existing_pr(branch)', '    prior = None'),
    ('gh printing nothing is not "no PR"', "    need(out, f'gh pr list printed nothing for {branch}", "    need(True, f'gh pr list printed nothing for {branch}"),
    ('attempted before writing', "    ledger_append(ledger, dict(rec, status='attempted'))", '    pass'),
    ('already published', "need(not ledger_has(ledger, 'branch', branch),", "need(True,"),
    ('suite keeps only listed variables', 'env = {k: base[k] for k in SUITE_KEEP if k in base}', 'env = dict(base)'),
    ('suite gets a throwaway HOME', "               HOME=home, TMPDIR", "               TMPDIR"),
    ('stop files stop a folder', '        if os.path.exists(os.path.join(d, x)):\n            return x', '        if False:\n            return x'),
    ('HELD-FOR-HUMAN is a stop file', "STOP_FILES = ('HOLD.md', 'HELD-FOR-HUMAN.md', ", "STOP_FILES = ('HOLD.md', "),
    ('maintainer logins required', "    need(maint, 'MAINTAINER_LOGINS is not set", "    need(True, 'MAINTAINER_LOGINS is not set"),
    ('only listed maintainers count', '        return login in maint\n', '        return True\n'),
    ('who closed it must count', '            if counts(who):\n', '            if True:\n'),
    ('placeholders in the body', '    if holes:\n', '    if False:\n'),
    ('suite report holds a test result', "need(isinstance(res, list) and res and", "need(True or isinstance(res, list) and res and"),
    ('suite report holds a test that passed', "    need(sj.get('numTotalTests', 1) != 0 and", "    need(True or sj.get('numTotalTests', 1) != 0 and"),
    # self-run R20261204-3 D-23: the three clauses of "a known one rerun green", each removed or loosened alone
    ('a failed file passes only when it is known flaky', 'ok = (rel in KNOWN and ', 'ok = ('),
    ('the rerun log is at the head', 'os.path.exists(lg) and open(lg).readline().strip() == head\n', 'os.path.exists(lg)\n'),
    ('the rerun log says every test passed', r"r'Tests\s+(\d+) passed \(\1\)'", r"r'Tests\s+(\d+) passed'"),
    ('a title of 1 to 199 characters', 'need(0 < len(title) < 200,', 'need(0 < len(title) <= 200,'),
    ('a title that is not empty', 'need(0 < len(title) < 200,', 'need(len(title) < 200,'),
    # self-run R20261204-3 D-36: each field of the read-back after gh pr create, its comparison removed alone
    ('read-back: author', "ok = (v['author']['login'] == FORK_OWNER and ", 'ok = ('),
    ('read-back: base branch', "and v['baseRefName'] == 'main' and", 'and'),
    ('read-back: head', "and v['headRefOid'] == head\n          and not v['isDraft']", "\n          and not v['isDraft']"),
    ('read-back: not a draft', "and not v['isDraft'] and", 'and'),
    ('read-back: title', "and v['title'] == title and v['body']", "and v['body']"),
    ('read-back: body', "and v['body'].strip() == body.strip() and v['state'] == 'OPEN')", "and v['state'] == 'OPEN')"),
    ('read-back: open', " and v['state'] == 'OPEN')", ')'),
]


def copy_folder(t):
    """Lay out a folder `t` for copies of the driver as the kit holds it: scripts/publish/driver.py (the returned
    path), scripts/loopenv.py beside scripts/ (the driver reads it at import and exits without it while LOOP_CONFIG
    is set, which tests/test_driver.py sets), and templates/. The folder holds no loop.env, so no setting is read
    from a file."""
    os.makedirs(os.path.join(t, 'scripts', 'publish'))
    shutil.copy(os.path.join(ROOT, 'scripts', 'loopenv.py'), os.path.join(t, 'scripts', 'loopenv.py'))
    os.symlink(os.path.join(ROOT, 'templates'), os.path.join(t, 'templates'))
    return os.path.join(t, 'scripts', 'publish', 'driver.py')


def main():
    src = open(os.path.join(ROOT, 'scripts', 'publish', 'driver.py')).read()
    drift = [g for g, old, _ in MUTATIONS if src.count(old) != 1]
    if drift:
        sys.exit(f'mutation text not found exactly once (update MUTATIONS): {drift}')
    base = sp.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_driver.py', '-q'], cwd=ROOT,
                  capture_output=True, text=True)
    if base.returncode:
        sys.exit('tests fail on the unmutated driver; fix that first\n' + base.stderr[-2000:])
    survived = []
    with tempfile.TemporaryDirectory() as t:
        path = copy_folder(t)

        def run(text):
            with open(path, 'w') as f:
                f.write(text)
            return sp.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_driver.py', '-q'],
                          cwd=ROOT, env=dict(os.environ, DRIVER_PATH=path), capture_output=True, text=True)
        control = run(src)
        if control.returncode:
            sys.exit('tests fail on an unmutated copy of the driver, so a failure would not mean a gate was removed; '
                     'fix the copy\'s layout first\n' + (control.stderr + control.stdout)[-2000:])
        for gate, old, new in MUTATIONS:
            caught = run(src.replace(old, new)).returncode != 0
            print(f"{'caught  ' if caught else 'SURVIVED'} {gate}")
            if not caught:
                survived.append(gate)
    print(f'{len(MUTATIONS) - len(survived)}/{len(MUTATIONS)} gate removals caught')
    sys.exit(1 if survived else 0)


if __name__ == '__main__':
    main()
