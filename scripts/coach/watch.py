#!/usr/bin/env python3
"""Coach watch: keep the Coach running whenever any loop agent is working, and for a while after.

No AI and no network. It only records who is working and starts the Coach command. The Coach
itself is read-only on loop state (agents/coach.md); this script never changes loop state either.

How activity is recorded (all files under $STATE_DIR/activity/):
  watch.py run ROLE -- CMD...   run CMD; ROLE counts as working until CMD exits. A ROLE that is
                                not a good name is refused before CMD starts.
                                For launchers that start a process (OCR scans, scripted agents).
  watch.py begin ROLE [--id X]  ROLE is working. For agents started inside an agent runtime,
                                which have no process id. Expires after ACTIVITY_TTL_MIN unless
                                begun again; call `end` when the agent returns.
  watch.py begin ROLE [--id X] --pid N
                                ROLE is working while process N lives (loop.py run-role gives its
                                own): a role whose process was killed stops counting at the next
                                read, with no wait for ACTIVITY_TTL_MIN.
  watch.py end ROLE [--id X]    ROLE stopped.
  watch.py renew ROLE           every `begin` of ROLE that still counts gets a fresh start time.
                                It begins nothing: a begin that expired stays expired. loop.py
                                run-role calls it for the Coordinator when a role starts and ends.
  watch.py pulse ROLE           something happened just now (a publish, a maintainer action).
  WATCH_FILES                   files whose change counts as a pulse (publish ledger,
                                scorecard.csv, outcomes.jsonl). Checked on every `tick`.

Deciding:
  watch.py status [--json]      active   - an agent other than the Coach is working
                                cooldown - nobody is working, the last activity was less than
                                           COOLDOWN_MIN minutes ago
                                idle     - neither
  watch.py [tick]               (no arguments means tick, for schedulers)
                                if status is active or cooldown and the Coach is not running,
                                start COACH_CMD. Run it from every scheduler tick and every time
                                a launcher starts an agent. Safe to run often: one Coach at a time.

The Coach polls `watch.py status` and writes its feedback and exits once it reads `idle`.

Configuration (env vars):
  STATE_DIR        required. The loop state folder.
  COACH_CMD        command that starts one Coach run (argv split with shlex). Without it, `tick`
                   only reports what it would do.
  ROLE_MODELS      where it names coach=<launcher>:<model>, the Coach starts as the kit's
                   launchers/<launcher>.sh <model> "Read and follow <kit>/agents/coach.md exactly."
                   instead of COACH_CMD (scripts/loopenv.py).
  COOLDOWN_MIN     default 30.
  ACTIVITY_TTL_MIN default 120. A `begin` older than this with no `end` stops counting.
  WATCH_FILES      paths separated by os.pathsep; relative paths are under STATE_DIR.
                   Default: scorecard.csv, outcomes.jsonl.

The Coach command is started with COACH_TRIGGER (the status) and COACH_START (the path of a one-time
start record under $STATE_DIR/activity/coach-start/). The kit's launchers run their Coach branch only
for a start that names a fresh record of this kind, and remove it; any other start that sets
COACH_TRIGGER is refused.
"""
import fcntl
import json
import os
import re
import secrets
import shlex
import subprocess as sp
import sys
import time


def _loop_settings():
    """Fill unset settings from the kit's loop.env (scripts/loopenv.py), so cron jobs and
    subagents get the same values without exporting them."""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'loopenv.py')
    if os.path.exists(p):
        import importlib.util
        spec = importlib.util.spec_from_file_location('loopenv', p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.load()
        return mod
    if os.environ.get('LOOP_CONFIG'):
        sys.exit('LOOP_CONFIG is set but scripts/loopenv.py is not next to this script')
    return None


LE = _loop_settings()


def coach_argv():
    """(argv, why): the Coach's command. Where ROLE_MODELS names coach=<launcher>:<model>, the kit's
    launchers/<launcher>.sh, the model, and the Coach's page as the prompt. Else COACH_CMD split with shlex. An empty
    argv comes with the reason."""
    if LE is not None and os.environ.get('ROLE_MODELS'):
        pairs, probs = LE.role_models(os.environ['ROLE_MODELS'])
        if probs:
            return [], 'ROLE_MODELS is written wrong (python3 scripts/loopenv.py check names how)'
        pair = pairs.get('coach')
        if pair:
            page = os.path.join(LE.ROOT, 'agents', 'coach.md')
            return [pair.path, pair.model, f'Read and follow {page} exactly.'], ''
    cmd = os.environ.get('COACH_CMD', '')
    return (shlex.split(cmd), '') if cmd else ([], 'COACH_CMD not set')

COACH = 'coach'


def cfg():
    sd = os.environ.get('STATE_DIR')
    if not sd:
        sys.exit('watch.py: STATE_DIR is not set')
    sd = os.path.abspath(os.path.expanduser(sd))
    files = os.environ.get('WATCH_FILES', os.pathsep.join(['scorecard.csv', 'outcomes.jsonl']))
    return {
        'state': sd,
        'dir': os.path.join(sd, 'activity'),
        'cooldown': float(os.environ.get('COOLDOWN_MIN', '30')) * 60,
        'ttl': float(os.environ.get('ACTIVITY_TTL_MIN', '120')) * 60,
        'cmd': os.environ.get('COACH_CMD', ''),
        'argv': coach_argv(),
        'files': [f if os.path.isabs(f) else os.path.join(sd, f) for f in files.split(os.pathsep) if f],
    }


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except PermissionError:
        return True
    except (OSError, ValueError, TypeError):
        return False


def safe(name):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', name or ''):
        sys.exit(f'watch.py: bad name {name!r} (letters, digits, . _ - only)')
    return name


def write_json(path, data):
    tmp = f'{path}.{os.getpid()}.tmp'
    with open(tmp, 'w') as f:
        json.dump(data, f)
    os.replace(tmp, path)


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def marker(c, role, mid):
    return os.path.join(c['dir'], f'{safe(role)}--{safe(mid)}.json')


def last_activity(c, now):
    p = os.path.join(c['dir'], 'last.json')
    t = (read_json(p) or {}).get('t', 0)
    if t > now:
        # a clock jump or a bad write: correct it once, so it cannot hold the cool-down open
        write_json(p, {'t': now})
        return now
    return t


def touch_last(c, t, now=None):
    """Activity at time t, seen at time now (default t: it happened just now). The stored time only moves forward;
    the clock-jump correction in last_activity is asked with the real now, never with an older event's time."""
    os.makedirs(c['dir'], exist_ok=True)
    p = os.path.join(c['dir'], 'last.json')
    if t > last_activity(c, t if now is None else max(now, t)):
        write_json(p, {'t': t})


def pulse_from_files(c, now):
    """A changed watched file counts as activity at the time it changed."""
    seen_p = os.path.join(c['dir'], 'files.json')
    seen = read_json(seen_p) or {}
    changed = False
    for f in c['files']:
        try:
            st = os.stat(f)
        except OSError:
            continue
        sig = [st.st_mtime_ns, st.st_size]
        if seen.get(f) != sig:
            if f in seen:  # the first sighting is a baseline, not an event
                touch_last(c, min(st.st_mtime, now), now)
            seen[f] = sig
            changed = True
    if changed:
        os.makedirs(c['dir'], exist_ok=True)
        write_json(seen_p, seen)


def working(c, now):
    """Roles currently working, Coach excluded. Dead or expired markers are closed out."""
    out = []
    if not os.path.isdir(c['dir']):
        return out
    for name in sorted(os.listdir(c['dir'])):
        if '--' not in name or not name.endswith('.json'):
            continue
        p = os.path.join(c['dir'], name)
        m = read_json(p)
        if not m:
            continue
        if m.get('pid') is not None:
            live = alive(m['pid'])
        else:
            live = now - m.get('t', 0) < c['ttl']
        if live:
            if m.get('role') != COACH:
                out.append(m.get('role'))
        else:
            # it stopped without saying so: count it as having stopped now, then forget it
            touch_last(c, now)
            try:
                os.remove(p)
            except OSError:
                pass
    return out


def status(c, now=None):
    now = time.time() if now is None else now
    pulse_from_files(c, now)
    roles = working(c, now)
    last = last_activity(c, now)
    if roles:
        state = 'active'
    elif last and now - last < c['cooldown']:
        state = 'cooldown'
    else:
        state = 'idle'
    return {'status': state, 'working': roles, 'last_activity': last or None,
            'cooldown_ends': (last + c['cooldown']) if state == 'cooldown' else None}


def begin(c, role, mid, pid=None):
    os.makedirs(c['dir'], exist_ok=True)
    now = time.time()
    write_json(marker(c, role, mid), {'role': role, 'id': mid, 'pid': pid, 't': now})
    touch_last(c, now)


def end(c, role, mid):
    try:
        os.remove(marker(c, role, mid))
    except FileNotFoundError:
        pass
    touch_last(c, time.time())


def renew(c, role):
    """Give every unexpired pid-less marker of `role` the time now. Returns how many were renewed."""
    now, n = time.time(), 0
    if not os.path.isdir(c['dir']):
        return 0
    for name in sorted(os.listdir(c['dir'])):
        if not name.startswith(role + '--') or not name.endswith('.json'):
            continue
        p = os.path.join(c['dir'], name)
        m = read_json(p)
        if m and m.get('role') == role and m.get('pid') is None and now - m.get('t', 0) < c['ttl']:
            write_json(p, dict(m, t=now))
            n += 1
    if n:
        touch_last(c, now)
    return n


def coach_running(c):
    m = read_json(os.path.join(c['dir'], 'coach.pid.json'))
    return bool(m and alive(m.get('pid')))


START_RECORD_TTL = 600   # seconds a Coach start record stays valid (the launchers hold the same limit: -mmin -10)


def coach_start_record(c):
    """Write a one-time start record for the Coach about to start and return its path, for COACH_START. The kit's
    launchers run their Coach branch only for a start that names such a record: a fresh file of this user's in
    <activity>/coach-start (a folder only this user can open), readable by nobody else, holding its own random name.
    The launcher removes it, so one record starts one Coach. Records older than START_RECORD_TTL (a COACH_CMD that
    is not a kit launcher never removes its record) are removed here."""
    d = os.path.join(c['dir'], 'coach-start')
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(d, 0o700)
    now = time.time()
    for name in os.listdir(d):
        p = os.path.join(d, name)
        try:
            if now - os.lstat(p).st_mtime > START_RECORD_TTL:
                os.unlink(p)
        except OSError:
            pass
    name = secrets.token_hex(16)
    p = os.path.join(d, name)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    with os.fdopen(fd, 'w') as f:
        f.write(name)
    return p


def tick(c):
    os.makedirs(c['dir'], exist_ok=True)
    with open(os.path.join(c['dir'], '.tick.lock'), 'w') as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 'busy'
        s = status(c)
        if s['status'] == 'idle':
            return 'idle'
        if coach_running(c):
            return 'coach running'
        argv, why = c['argv'] if 'argv' in c else coach_argv()
        if not argv:
            return f'would start coach ({why})'
        log = open(os.path.join(c['dir'], 'coach.out'), 'a')
        env = dict(os.environ, COACH_TRIGGER=s['status'], COACH_START=coach_start_record(c))
        pr = sp.Popen(argv, stdout=log, stderr=sp.STDOUT, env=env,
                      start_new_session=True)
        write_json(os.path.join(c['dir'], 'coach.pid.json'), {'pid': pr.pid, 't': time.time(),
                                                              'trigger': s['status']})
        return f'started coach pid {pr.pid} ({s["status"]})'


def main(argv):
    if argv and argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    c = cfg()
    if not argv:
        argv = ['tick']
    verb, rest = argv[0], argv[1:]

    def opt_id():
        if '--id' in rest:
            i = rest.index('--id')
            if i + 1 >= len(rest) or not rest[i + 1] or rest[i + 1].startswith('-'):
                sys.exit('watch.py: --id needs a value')
            return rest[i + 1]
        return 'main'

    if verb == 'run':
        if '--' not in rest or rest.index('--') != 1:
            sys.exit('usage: watch.py run ROLE -- CMD...')
        role, cmd = rest[0], rest[2:]
        if not cmd:
            sys.exit('usage: watch.py run ROLE -- CMD...')
        safe(role)                          # a refused name can never count as working, so CMD never starts
        pr = sp.Popen(cmd)
        mid = f'pid{pr.pid}'
        begin(c, role, mid, pid=pr.pid)
        tick(c)
        try:
            rc = pr.wait()
        finally:
            end(c, role, mid)
        return rc
    def opt_pid():
        # the process that runs ROLE: a plain number above 1 (process 1 never ends, so it would count for ever)
        if '--pid' not in rest:
            return None
        i = rest.index('--pid')
        v = rest[i + 1] if i + 1 < len(rest) else ''
        if not re.fullmatch(r'[0-9]+', v) or not 1 < int(v) < 2 ** 31:
            sys.exit(f'watch.py: --pid needs the process id of the process that runs the role, not {v[:20]!r}')
        return int(v)

    if verb == 'begin' and rest:
        begin(c, rest[0], opt_id(), pid=opt_pid())
        print(tick(c))
        return 0
    if verb == 'end' and rest:
        end(c, rest[0], opt_id())
        return 0
    if verb == 'renew' and rest:
        print(f'renewed {renew(c, safe(rest[0]))} begin(s) of {rest[0]}')
        return 0
    if verb == 'pulse' and rest:
        safe(rest[0])
        touch_last(c, time.time())
        print(tick(c))
        return 0
    if verb == 'status':
        s = status(c)
        print(json.dumps(s) if '--json' in rest else s['status'])
        return 0
    if verb == 'tick':
        out = tick(c)
        if out.startswith('started') or verb != 'tick' or os.environ.get('WATCH_VERBOSE'):
            print(out)  # a scheduler delivers stdout: stay quiet unless a Coach started
        return 0
    sys.exit(__doc__)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
