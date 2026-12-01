#!/usr/bin/env python3
"""Publish one prepared fix as a NEW PR, under the 2026-11-04 quality gates (code-standard/QUALITY-GATES-2026-11-04.md,
Austin approved 2026-11-04). Publication authorized by Austin 2026-10-31 (queue confirmed bugs for fixes;
publish as they become ready). Backup of the previous version: new_pr.py.bak-20261104.

Usage: new_pr.py <folder> --gates-20261104            dry run: every gate, prints the plan
       new_pr.py <folder> --gates-20261104 --go       gates again, push the branch, gh pr create, read back, ledger,
                                                      PUSHED. CI has not run yet: nothing is reported.
       new_pr.py <folder> --gates-20261104 --ci [--wait S]   poll the PR head's check runs (default 30 min): green ->
                                                      CI-GREEN + 'PR #N ready, head <sha>' in outbox.txt; red -> CI-RED.md
                                                      (KIND: untriaged; roadmap_ci_watch.py triages it); blocked ->
                                                      CI-BLOCKED.md; required jobs missing 30 min after the push ->
                                                      CI-INCOMPLETE.md; still pending -> exit 75. (2026-11-04b)
Without --gates-20261104 it refuses: the caller is a driver started before 2026-11-04 (restart it).
Folder: STATE.json {worktree, branch, head[, base]}, review*.md (latest APPROVE on head), adversary*.md (latest
ADVERSARY: CLEAR on head, no open blocking finding), brad-adversary*.md (latest BRAD-ADVERSARY: CLEAR on head), no stop
file (STOP_FILES) and no switch file (TEXT-DEFERRED.md and LEGACY-NO-FIRST-TRY are refused in v0.9: no check is waived),
pr-title.txt, pr-body.md (no full-suite claim; "Prepared by $AGENT_NAME" line);
optional WAIT-FOR-PUSH, LOCAL-SUITE (opt-in old suite: suite.json + suite-head.txt at head). All gh/git calls are argv
lists. The in-review push guard is not needed for a new branch. Exit: 0 ok; 1 refused; 75 CI still pending.
"""
import datetime, glob, json, os, re, sys
ROOT = os.environ.get('ROOT', os.path.expanduser('~/Projects/roadmap-contributions'))   # public kit: local paths come from env
CS = os.path.join(ROOT, 'code-standard')
# Gates folder: GATES_DIR if set, else the kit layout (gates beside this folder), else the private run layout.
_KIT_GATES = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'gates')
GATES_DIR = os.environ.get('GATES_DIR') or (_KIT_GATES if os.path.exists(os.path.join(_KIT_GATES, 'gates.py'))
                                            else os.path.join(CS, 'publish-gates'))
sys.path.insert(0, GATES_DIR)
import gates as G  # noqa: E402
from gates import GateError, run  # noqa: E402
import pr_facts as PF  # noqa: E402  (2026-11-19: stale-prone facts generated at publish time)
import subprocess as sp  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PREPOST = os.path.join(GATES_DIR, 'prepost_check.py')
UP = G.UP
KNOWN = {'app/lib/matched-content.test.ts', 'tools/test-chatbot-matching.test.ts', 'ios/engine/blood-pressure.test.ts', 'app/lib/app-routes.server.test.ts'}
LEDGERS = os.environ.get('PUBLISH_LEDGER_DIR', HERE)   # where the ledgers and outbox live; default: beside this script
LEDGER = os.path.join(LEDGERS, 'published.jsonl')
CI_LEDGER = os.path.join(LEDGERS, 'ci.jsonl')
OUTBOX = os.path.join(LEDGERS, 'outbox.txt')
# A folder holding one of these is stopped (process.md 4.6 and 7; NO-TRIGGER, DUPLICATE and ALREADY-RULED are the
# Fixer's and Decider's "do not publish this" results). The file's presence is the refusal; its text is not read.
STOP_FILES = ('HOLD.md', 'PUSH-REFUSED.md', 'NOT-REPRODUCED.md', 'DECISION-NEEDED.md', 'PREREQ.md', 'SECURITY-ROUTE.md',
              'STALLED.md', 'NO-TRIGGER.md', 'DUPLICATE.md', 'ALREADY-RULED.md')
# Switch files of the earlier pipeline that let a failing check through. v0.9 honours neither: present = refused.
REFUSED_SWITCHES = ('TEXT-DEFERRED.md', 'LEGACY-NO-FIRST-TRY', 'LEGACY-NO-FIRST-TRY.md')
PUSHED_LEDGERS = [f'{CS}/round-{d}/pushed.jsonl' for d in ('20261031', '20261102', '20261103', '20261104')]


def ledger_rec(branch):
    if not os.path.exists(LEDGER):
        return None
    recs = [json.loads(l) for l in open(LEDGER) if l.strip()]
    recs = [r for r in recs if r['branch'] == branch]
    return recs[-1] if recs else None


def load_state(F):
    """(STATE.json, branch, head). Agents write this file, so the branch must be a plain ref name and the head a sha
    before either reaches git or gh."""
    st = json.load(open(f'{F}/STATE.json'))
    return st, G.checked(st['branch'], G.REF_RE, 'branch'), G.checked(st['head'], G.SHA_RE, 'sha')


def suite_ok(F, wt, head):
    if open(f'{F}/suite-head.txt').read().strip() != head:
        raise GateError('LOCAL-SUITE: suite not at head')
    bad = []
    for f in json.load(open(f'{F}/suite.json'))['testResults']:
        if f['status'] == 'passed':
            continue
        rel = f['name'].split(wt.rstrip('/') + '/')[-1]
        lg = f'{F}/rerun-{os.path.basename(rel)}.log'
        if not (rel in KNOWN and os.path.exists(lg) and open(lg).readline().strip() == head and re.search(r'Tests\s+(\d+) passed \(\1\)', open(lg).read())):
            bad.append(rel)
    if bad:
        raise GateError(f'LOCAL-SUITE failures: {bad}')


def maintainer_pass_ok(F, head):
    """(ok, why) for the maintainer's-reviewer pass: the newest brad-adversary*.md must read 'BRAD-ADVERSARY: CLEAR' on
    line 1 and 'HEAD: <the full head>' on line 2 (the repo's own adversary prompt, run on the fix merged onto main)."""
    ba = sorted(glob.glob(f'{F}/brad-adversary*.md'), key=lambda p: int(re.sub(r'\D', '', os.path.basename(p)) or 0))
    if not ba:
        return False, 'no brad-adversary*.md (the repo .claude/agents/adversary.md pass on the fix merged onto main)'
    lines = open(ba[-1]).read().splitlines() + ['', '']
    if lines[0].strip() != 'BRAD-ADVERSARY: CLEAR' or lines[1].strip() != f'HEAD: {head}':
        return False, f'{os.path.basename(ba[-1])} is not "BRAD-ADVERSARY: CLEAR" on HEAD {head[:12]}'
    return True, 'maintainer pass CLEAR on head'


def folder_gates(F):
    """The gates that read only the fix folder and its worktree (no fetch, no gh): not published before, no stop
    file, no switch file, worktree on the checked head and clean, and the newest file of each of the three checks
    clear on that exact head. Returns (worktree, branch, head). v0.9: nothing here can be waived by a file."""
    st, branch, head = load_state(F)
    wt = G.safe_path(st['worktree'])
    if ledger_rec(branch):
        raise GateError('already published')
    for f in STOP_FILES:
        if os.path.exists(f'{F}/{f}'):
            raise GateError(f'{f} present')
    for f in REFUSED_SWITCHES:
        if os.path.exists(f'{F}/{f}'):
            raise GateError(f'{f} present: v0.9 does not honour it (nothing publishes with a failing check); remove the file and clear the checks')
    if run(['git', 'rev-parse', 'HEAD'], wt) != head:
        raise GateError('worktree HEAD != STATE head')
    if run(['git', 'status', '--porcelain', '--untracked-files=no'], wt):
        raise GateError('worktree dirty')
    ok, why = G.latest_review_ok(F, head)
    if not ok:
        raise GateError('review check: ' + why)
    ok, why = G.latest_adversary_ok(F, head)
    if not ok:
        raise GateError('adversary check: ' + why)
    ok, why = maintainer_pass_ok(F, head)
    if not ok:
        raise GateError('maintainer pass: ' + why)
    return wt, branch, head


def gates_before_publish(F):
    wt, branch, head = folder_gates(F)
    if G.local_suite_on(F):
        suite_ok(F, wt, head)
    if os.path.exists(f'{F}/WAIT-FOR-PUSH'):  # PR numbers whose round-repair push this body's wording depends on
        pushed = {json.loads(l)['pr'] for p in PUSHED_LEDGERS if os.path.exists(p) for l in open(p) if l.strip()}
        missing = [n for n in open(f'{F}/WAIT-FOR-PUSH').read().split() if int(n) not in pushed]
        if missing:
            raise GateError(f'waiting for round pushes of {missing} (body wording depends on them)')
    run(['git', 'fetch', '-q', 'upstream', 'main'], wt)
    if int(run(['git', 'rev-list', '--count', f'upstream/main..{head}'], wt) or 0) == 0:
        raise GateError('head has no commits above upstream/main')
    behind = int(run(['git', 'rev-list', '--count', f'{head}..upstream/main'], wt) or 0)
    mt = sp.run(['git', 'merge-tree', '--write-tree', '--name-only', 'upstream/main', head], cwd=wt, capture_output=True, text=True)
    if mt.returncode:
        raise GateError('conflicts with current upstream/main:\n' + mt.stdout[-1500:])
    # 2026-11-28 (Austin approved): repo-wide scanner tests at head (#2262 went red in CI on
    # tests/declared-dependencies.test.ts after three clean checks); failures that also fail on main are KNOWN.
    ps = sp.run([sys.executable, '-I', os.path.join(os.path.dirname(PREPOST), 'presync_check.py'), '--worktree', wt,
                 '--state', f'{F}/STATE.json'], capture_output=True, text=True)
    open(f'{F}/presync-check.log', 'w').write(ps.stdout + ps.stderr)
    if ps.returncode:
        raise GateError('presync_check failed:\n' + ps.stdout[-1500:])
    sec = G.secret_check(wt, head)
    G.story_checks(wt, head)                       # HTML not in the diff, no dropped story, next free AC on main
    if not G.gitleaks_if_present(wt):
        raise GateError('local gitleaks flags this tree')
    title = open(f'{F}/pr-title.txt').read().strip(); body = open(f'{F}/pr-body.md').read()
    if not G.AGENT_NAME or G.AGENT_NAME not in body or not title or len(title) >= 200:
        raise GateError('pr-body.md needs the "Prepared by $AGENT_NAME" line (AGENT_NAME must be set); title 1..199 chars')
    G.no_suite_claim(body, 'pr-body.md')
    # Facts that go stale (overlap with open PRs, behind-count, file list, test counts) are generated now, in place of
    # the <!-- generated-facts --> marker, into pr-body.final.md; that file is what prepost checks and what is posted.
    body_file = f'{F}/pr-body.md'
    if PF.MARKER in body or PF.START in body:
        try:
            body = PF.render(body, PF.build(wt, head, F))
        except (RuntimeError, OSError) as e:
            raise GateError(f'generated facts: {e}')
        body_file = f'{F}/pr-body.final.md'
        open(body_file, 'w').write(body)
    # The mechanical text check (claims, story ids, size, stated counts, house prose, and no 'VERDICT:' line or harm
    # class in the title, body or commit messages) runs on every publish, on the file that will be posted. v0.9
    # removed the LEGACY-NO-FIRST-TRY opt-out, so no folder skips it.
    pc = sp.run([sys.executable, '-I', PREPOST, '--worktree', wt, '--title-file', f'{F}/pr-title.txt',
                 '--body-file', body_file], capture_output=True, text=True)
    open(f'{F}/prepost-check.log', 'w').write(pc.stdout + pc.stderr)
    if pc.returncode:
        raise GateError('prepost_check failed:\n' + pc.stdout[-1500:])
    remote = run(['git', 'ls-remote', 'origin', f'refs/heads/{branch}'], wt).split()
    if remote and remote[0] != head:
        raise GateError(f'origin already has {branch} at {remote[0][:12]}')
    return dict(wt=wt, branch=branch, head=head, title=title, body=body, body_file=body_file, behind=behind,
                secret=sec.splitlines()[-1])


def ci_step(F, argv):
    _, branch, head = load_state(F)
    rec = ledger_rec(branch)
    pushed = open(f'{F}/PUSHED').read().split()[0] if os.path.exists(f'{F}/PUSHED') else None
    if not rec or pushed != head:
        raise GateError('not published by the 2026-11-04 publisher at this head (no PUSHED)')
    if G.ci_state(F, head):
        print(f'CI already recorded for {head[:12]}: {G.ci_state(F, head)}'); return 0 if G.ci_state(F, head) == 'green' else 1
    v = G.gh_json(['pr', 'view', str(rec['number']), '-R', UP, '--json', 'headRefOid,state'])
    if v['headRefOid'] != head:
        raise GateError(f"PR head {v['headRefOid'][:12]} != published {head[:12]}")
    wait = int(argv[argv.index('--wait') + 1]) if '--wait' in argv else G.CI_TIMEOUT_S
    verdict, detail = G.wait_ci(head, timeout_s=wait)
    verdict = G.write_ci_result(F, head, verdict, detail, CI_LEDGER, pushed_at=os.path.getmtime(f'{F}/PUSHED'))
    print(f"CI {verdict} for PR #{rec['number']} at {head[:12]}: {json.dumps(detail)[:400]}")
    if verdict == 'pending':
        return 75
    if verdict != 'green':
        return 1
    print('outbox:', G.append_outbox(OUTBOX, rec['number'], head))
    return 0


def main(argv):
    if '--gates-20261104' not in argv:
        print('REFUSED: called without --gates-20261104 by a driver started before the 2026-11-04 quality gates '
              '(it would publish on a local full suite with no adversary pass, secret check or CI gate). '
              'Restart the publish driver from round-20261104/driver.py (or the updated round-20261102/driver.py); '
              'then delete this folder\'s PUSH-REFUSED.md.')
        return 1
    go, ci = '--go' in argv, '--ci' in argv
    try:
        F = G.safe_path(argv[1])   # the fix folder: inside $ROOT (or scratch/temp), never an arbitrary path
        if ci:
            return ci_step(F, argv)
        p = gates_before_publish(F)
        print(f"{p['branch']} @{p['head'][:8]} ({p['behind']} commits behind upstream/main; merge clean): {p['title']}; {p['secret']}")
        if not go:
            return 0
        owner = G.checked(G.AUSTIN, G.LOGIN_RE, 'GH_FORK_OWNER')   # the fork owner: setting GH_FORK_OWNER, else the default
        run(['git', 'push', 'origin', f"{p['head']}:refs/heads/{p['branch']}"], p['wt'])
        url = run(['gh', 'pr', 'create', '--repo', UP, '--base', 'main', '--head', f"{owner}:{p['branch']}", '--title', p['title'], '--body-file', p['body_file']])
        v = G.gh_json(['pr', 'view', url, '--json', 'number,url,author,baseRefName,headRefOid,isDraft,title,body,state'])
        ok = (v['author']['login'] == owner and v['baseRefName'] == 'main' and v['headRefOid'] == p['head'] and not v['isDraft']
              and v['title'] == p['title'] and v['body'].strip() == p['body'].strip() and v['state'] == 'OPEN')
        rec = dict(folder=os.path.basename(F), branch=p['branch'], number=v['number'], url=v['url'], head=p['head'], verified=ok,
                   ci='pending', at=datetime.datetime.now().isoformat(timespec='seconds'))
        open(LEDGER, 'a').write(json.dumps(rec) + '\n'); print('PUBLISHED', json.dumps(rec))
        if not ok:
            raise GateError('READBACK MISMATCH')
        open(f'{F}/PUSHED', 'w').write(p['head'] + '\n')
        return 0
    except (GateError, OSError, KeyError, ValueError) as e:
        print(f'REFUSED: {e}')
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
