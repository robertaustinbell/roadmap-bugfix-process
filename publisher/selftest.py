#!/usr/bin/env python3
"""Run the publisher's dry run on the kit's own fixture, so the dry run is exercised in every run (2026-12-02).

Usage: python3 -I publisher/selftest.py [--keep]

Why: in dry run R20261202-1 no fix reached Ready, the publisher may run only on a Ready folder, and so its dry run
under NO_FETCH=1 was exercised on no folder at all. The Coordinator runs this at Start where PUBLISH=off or NO_FETCH=1
(agents/coordinator.md, step 1). It never touches an item of the run: the rule that the publisher runs only on a Ready
item, never on a folder with a stop file or RELEASED-AWAITING-OWNER.md, is unchanged.

What it does:
1. Builds, in a new folder under $SCRATCH (or the system temp folder when SCRATCH is unset), a repository with no
   remote from publisher/fixture/: one base commit (fixture/base) and one fix commit on branch fix/selftest
   (fixture/head), and a fix folder (fixture/item, with "{AGENT_NAME}" in the body replaced by the setting) with
   STATE.json and the three check files on the head.
2. Runs `new_pr.py <folder> --gates-20261104` with NO_FETCH=1, PUBLISH=off, STORY_FILE=none, SCANNER_TESTS=none and
   BASE_REF=<the base commit>, every other setting as the caller has it: ROOT (so the secret scanner under
   $ROOT/tools/gitleaks is the real one) and AGENT_NAME. A `gh` that records every call and fails is first on PATH.
3. Prints the publisher's output, then one line:
   `publisher-selftest: PASS|FAIL: <the publisher's summary line>; gh calls: <n>`.
Exit 0 only when the publisher exited 0, its summary line says `0 REFUSED` and `dry run`, and gh was called 0 times.
The folder is removed at the end unless --keep is given (then its path is printed).
"""
import argparse, json, os, re, shutil, subprocess as sp, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, 'fixture')
NEW_PR = os.environ.get('NEW_PR') or os.path.join(HERE, 'new_pr.py')
RECORDING_GH = '#!/bin/sh\necho "$*" >> "{log}"\necho "publisher self-test: gh must not be called" >&2\nexit 9\n'
SUMMARY = re.compile(r'^new_pr: \d+ REFUSED, \d+ WARN, \d+ N/A; .*$', re.M)


def git(wt, *args):
    return sp.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                   '-c', 'commit.gpgsign=false', *args], cwd=wt, check=True, capture_output=True, text=True).stdout.strip()


def build(t, agent):
    """The repository, the fix folder and the recording gh, under t. Returns (folder, base sha, gh log path)."""
    wt, folder = os.path.join(t, 'repo'), os.path.join(t, 'items', 'SELFTEST')
    # shutil.copy, not copy2: a copied time stamp of the same size can make git miss the change
    shutil.copytree(os.path.join(FIXTURE, 'base'), wt, copy_function=shutil.copy)
    git(wt, 'init', '-q', '-b', 'trunk')
    git(wt, 'add', '.')
    git(wt, 'commit', '-q', '-m', 'fixture base')
    base = git(wt, 'rev-parse', 'HEAD')
    git(wt, 'checkout', '-q', '-b', 'fix/selftest')
    shutil.copytree(os.path.join(FIXTURE, 'head'), wt, dirs_exist_ok=True, copy_function=shutil.copy)
    git(wt, 'add', '-A')
    if not git(wt, 'status', '--porcelain'):
        raise RuntimeError('the fixture head changes nothing')
    with open(os.path.join(FIXTURE, 'item', 'pr-title.txt'), encoding='utf-8') as f:
        title = f.read().strip()
    git(wt, 'commit', '-q', '-m', title)
    head = git(wt, 'rev-parse', 'HEAD')
    shutil.copytree(os.path.join(FIXTURE, 'item'), folder, copy_function=shutil.copy)
    body = os.path.join(folder, 'pr-body.md')
    with open(body, encoding='utf-8') as f:
        text = f.read().replace('{AGENT_NAME}', agent)
    with open(body, 'w', encoding='utf-8') as f:
        f.write(text)
    with open(os.path.join(folder, 'STATE.json'), 'w', encoding='utf-8') as f:
        json.dump({'worktree': wt, 'branch': 'fix/selftest', 'head': head, 'base': base}, f)
    for name, line in (('review.md', 'VERDICT: APPROVE'), ('adversary.md', 'ADVERSARY: CLEAR'),
                       ('brad-adversary.md', 'BRAD-ADVERSARY: CLEAR')):
        with open(os.path.join(folder, name), 'w', encoding='utf-8') as f:
            f.write(f'{line}\nHEAD: {head}\n')
    os.makedirs(os.path.join(t, 'bin'))
    os.makedirs(os.path.join(t, 'ledger'))
    log = os.path.join(t, 'gh-calls.log')
    gh = os.path.join(t, 'bin', 'gh')
    with open(gh, 'w', encoding='utf-8') as f:
        f.write(RECORDING_GH.format(log=log))
    os.chmod(gh, 0o700)
    return folder, base, log


def main(argv=None, environ=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--keep', action='store_true', help='keep the folder it built, and print its path')
    a = ap.parse_args(argv)
    environ = dict(os.environ if environ is None else environ)
    parent = environ.get('SCRATCH') or None
    if parent:
        os.makedirs(parent, exist_ok=True)
    t = os.path.realpath(tempfile.mkdtemp(prefix='publisher-selftest-', dir=parent))
    try:
        folder, base, log = build(t, environ.get('AGENT_NAME', ''))
        env = {k: v for k, v in environ.items() if k not in ('GH_FORK_OWNER', 'UPSTREAM_REPO')}
        env.update(NO_FETCH='1', PUBLISH='off', STORY_FILE='none', SCANNER_TESTS='none', BASE_REF=base,
                   PUBLISH_LEDGER_DIR=os.path.join(t, 'ledger'), PATH=os.path.join(t, 'bin') + os.pathsep + environ.get('PATH', ''))
        p = sp.run([sys.executable, '-I', NEW_PR, folder, '--gates-20261104'], capture_output=True, text=True,
                   env=env, timeout=600)
        out = p.stdout + p.stderr
        print(out, end='' if out.endswith('\n') else '\n')
        calls = 0
        if os.path.exists(log):
            with open(log, encoding='utf-8') as f:
                calls = sum(1 for line in f if line.strip())
        m = SUMMARY.findall(out)
        summary = m[-1] if m else 'no summary line'
        ok = p.returncode == 0 and bool(m) and ' 0 REFUSED,' in ' ' + summary.split(':', 1)[1] and 'dry run' in summary \
            and calls == 0 and not os.path.exists(os.path.join(folder, 'PUSHED'))
        print(f'publisher-selftest: {"PASS" if ok else "FAIL"}: {summary}; gh calls: {calls}')
        if a.keep:
            print(f'publisher-selftest: kept {t}')
        return 0 if ok else 1
    finally:
        if not a.keep:
            shutil.rmtree(t, ignore_errors=True)


if __name__ == '__main__':
    # Run as a command, read the kit's loop.env first, as new_pr.py and the gates do: a setting set in the environment
    # wins, an unset one comes from the file. Why: on 2026-12-03 the selftest in a set-up kit wrote the fixture body
    # with an empty AGENT_NAME from its own environment while the gates it started read AGENT_NAME from loop.env, so
    # it failed on a kit that was set up correctly. Importing this module (the tests do) reads no file.
    sys.path[:0] = [os.path.join(os.path.dirname(HERE), 'scripts'), HERE]
    import loopenv  # noqa: E402
    loopenv.load()
    sys.exit(main())
