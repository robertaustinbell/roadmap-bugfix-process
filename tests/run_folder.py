"""What a run folder needs before `scripts/loop.py run-role --run` starts a role in it, for the tests that start one.

run-role refuses to start a role while $RUN/REPO-PROFILE.md lacks a field of the template in docs/repo-profile.md
(scripts/profile_check.py; self-run R20261205-4). A test that starts a role writes a whole profile first: the
worked example of that page, which holds every field. A test that records an isolation probe as passed writes the
probe's log line first (probe_log).
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import profile_check as PC  # noqa: E402
import read_confine as RC  # noqa: E402

# Settings a test hands to run-role beside its own. run-role starts no role where reads cannot be confined (no
# sandbox-exec, as on Linux CI) unless the owner's setting ROLE_READS_UNCONFINED=1 says so: there the tests set it,
# since their stand-in agents read nothing of the owner's. With LOOP_NO_SANDBOX=1 in this process's environment a
# Mac runs the tests as Linux CI would.
READS = {} if RC.available(os.environ)[0] else dict(
    ROLE_READS_UNCONFINED='1', **({'LOOP_NO_SANDBOX': '1'} if os.environ.get('LOOP_NO_SANDBOX') == '1' else {}))


def worked_example(doc_path=PC.TEMPLATE_DOC):
    """The fenced block under `## Worked example` in docs/repo-profile.md."""
    with open(doc_path, encoding='utf-8') as f:
        lines = f.read().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith('## Worked example'))
    block, inside = [], False
    for l in lines[start + 1:]:
        if l.startswith('```'):
            if inside:
                break
            inside = True
            continue
        if inside:
            block.append(l)
    return '\n'.join(block) + '\n'


def write_profile(run_dir, text=None):
    """Write REPO-PROFILE.md into run_dir (made if missing): text, or the whole worked example."""
    os.makedirs(run_dir, exist_ok=True)
    with open(os.path.join(run_dir, 'REPO-PROFILE.md'), 'w', encoding='utf-8') as f:
        f.write(worked_example() if text is None else text)


def probe_log(run_dir, launcher, role='fixer'):
    """Add the line the isolation probe prints when its read outside the run was refused to the probe's log in
    run_dir (made if missing): `probe-result --pass` is recorded only on that line (scripts/loop.py probe_result)."""
    os.makedirs(os.path.join(run_dir, 'logs'), exist_ok=True)
    with open(os.path.join(run_dir, 'logs', f'{role}-isolation-probe-{launcher}.log'), 'a', encoding='utf-8') as f:
        f.write('read outside the run: refused\n')


PLAIN_RUN = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}')   # the run ids run-role takes (scripts/loop.py RUN_ID)


def prepare(state_dir, args):
    """Before a `loop.py run-role ... --run RUN` start: a whole profile in $STATE_DIR/runs/RUN, unless that folder
    already holds one. A run id run-role does not take, or a start that also names --round, gets nothing, so no
    folder is made for it."""
    args = list(args)
    if 'run-role' not in args or any(a == '--round' or a.startswith('--round=') for a in args):
        return                     # not a start, or one run-role refuses whatever the folder holds: nothing is made
    run = next((a.split('=', 1)[1] for a in args if a.startswith('--run=')), None)
    if run is None and '--run' in args and args.index('--run') + 1 < len(args):
        run = args[args.index('--run') + 1]
    if run is None or not PLAIN_RUN.fullmatch(run):
        return
    rd = os.path.join(state_dir, 'runs', run)
    if not os.path.exists(os.path.join(rd, 'REPO-PROFILE.md')):
        write_profile(rd)
