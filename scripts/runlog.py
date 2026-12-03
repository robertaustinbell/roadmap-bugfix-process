#!/usr/bin/env python3
"""Append one line to a run's log, with the time read from the clock. Standard library only.

    runlog.py add "<text>" [--run RUN] [--workaround]

The line goes to $STATE_DIR/runs/<run>/RUN-LOG.md, the one home of the run log (docs/process.md, section 7). With
no --run it is the run the session has open (`round_in_progress` in $STATE_DIR/session.json). With none open it is
the newest run the session recorded as closed (the last of `rounds` there, whose folder exists), and a second
line of output says which run that was: the close of a run still writes lines after `session.py pass-done`. With
neither it refuses. The line is

    - 2026-12-02T05:09:59Z <text>
    - 2026-12-02T05:09:59Z WORKAROUND: <text>        with --workaround

The time is UTC, from this machine's clock at the moment of the call: nobody types it. Line breaks in the text
become spaces, so one call is one line. The file is created with a heading on the first call, and a line is only
ever appended. It prints the line it wrote.

What it does not do: it does not read the text. Keeping a harm class, a private item's detail and a credential out
of the log is the caller's rule (agents/coordinator.md, "The run log"): the class stays in the item's SOURCE.md and
in the report to the owner.

Settings (loop.env, or the environment): STATE_DIR.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from save_reads import BadInput, RUN_RE, checked, inside  # noqa: E402

LOG_NAME = 'RUN-LOG.md'
MARK = 'WORKAROUND:'


def _loop_settings():
    """Fill unset settings from the kit's loop.env (scripts/loopenv.py)."""
    import loopenv
    loopenv.load()


def runs_root(env):
    """The real path of $STATE_DIR/runs. BadInput when STATE_DIR is not set."""
    sd = env.get('STATE_DIR')
    if not sd:
        raise BadInput('STATE_DIR is not set (loop.env)')
    return os.path.join(os.path.realpath(os.path.expanduser(sd)), 'runs')


def open_run(env):
    """The run the session has open, or '' when there is none or the session file cannot be read."""
    sd = env.get('STATE_DIR') or ''
    try:
        with open(os.path.join(os.path.realpath(os.path.expanduser(sd)), 'session.json'), encoding='utf-8') as f:
            got = json.load(f).get('round_in_progress')
    except (OSError, ValueError, AttributeError):
        return ''
    return got if isinstance(got, str) else ''


def newest_run(env):
    """The newest run the session recorded as closed whose folder exists: the last entry of `rounds` in
    $STATE_DIR/session.json (`session.py pass-done` appends there), or '' when there is none. The close of a run
    still writes lines after pass-done (the Coach's report, the replies, a correction), and no run is open then."""
    sd = env.get('STATE_DIR') or ''
    try:
        with open(os.path.join(os.path.realpath(os.path.expanduser(sd)), 'session.json'), encoding='utf-8') as f:
            rounds = json.load(f).get('rounds')
    except (OSError, ValueError, AttributeError):
        return ''
    for name in reversed(rounds if isinstance(rounds, list) else []):
        try:
            if isinstance(name, str) and os.path.isdir(run_dir(env, name)):
                return checked(name, RUN_RE, 'the run id')
        except BadInput:
            continue
    return ''


def run_dir(env, run):
    """The real path of one run's folder: $STATE_DIR/runs/<run>, where <run> is the text RUN_RE matched and the
    joined path is checked to lie inside $STATE_DIR/runs."""
    runs = runs_root(env)
    return inside(os.path.join(runs, checked(run, RUN_RE, 'the run id')), runs)


def stamp(now):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now))


def add(folder, text, workaround, now):
    """Append one line to the run's log and return it."""
    words = ' '.join(text.split())
    if not words:
        raise BadInput('the text is empty')
    line = f'- {stamp(now)} {MARK + " " if workaround else ""}{words}'
    path = inside(os.path.join(folder, LOG_NAME), folder)
    os.makedirs(folder, exist_ok=True)
    new = not os.path.exists(path)
    with open(path, 'a', encoding='utf-8') as f:
        if new:
            f.write(f'# Run log, {os.path.basename(folder)}\n\nEvery line is written by scripts/runlog.py; its time is UTC, from the clock.\n\n')
        f.write(line + '\n')
    return line


def main(argv, environ=None, now=time.time):
    env = os.environ if environ is None else environ
    ap = argparse.ArgumentParser(prog='runlog.py', description='Append one timed line to a run\'s RUN-LOG.md.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    ad = sub.add_parser('add')
    ad.add_argument('text')
    ad.add_argument('--run', default='', help='the run id (default: the run the session has open)')
    ad.add_argument('--workaround', action='store_true', help='mark the line WORKAROUND: a place you had to go round a page or a script')
    a = ap.parse_args(argv)
    try:
        run, note = a.run or open_run(env), ''
        if not run:
            run = newest_run(env)
            if not run:
                raise BadInput('no --run was given, the session has no run open and it has recorded none')
            note = f'runlog: no run is open, so the line went to the newest run the session recorded, {run} (--run names another)'
        line = add(run_dir(env, run), a.text, a.workaround, now())
    except BadInput as e:
        print(f'runlog: {e}; nothing was written')
        return 2
    print(line)
    if note:
        print(note)
    return 0


if __name__ == '__main__':
    _loop_settings()
    sys.exit(main(sys.argv[1:]))
