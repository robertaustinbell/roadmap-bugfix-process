#!/usr/bin/env python3
"""Small edits to a run's MANIFEST.json, each one checked against the manifest's shape. Standard library only.

The Coordinator runs one command at each step, so the manifest is never typed by hand and never goes stale between
the start and the close (agents/coordinator.md, "MANIFEST.json"). Every command takes --run RUN; left out, it is the
run the session has open, and with none open the newest run the session recorded (the script then says which run
it took). Every time written is UTC, from the clock.

    manifest.py init --pin SHA [--kind K]...      write $RUN/MANIFEST.json with the keys of templates/manifest.json,
                                                  empty lists, and the start time. Refused when the file exists.
                                                  The words in angle brackets it leaves are yours to fill, by hand
    manifest.py check                             print every way the file differs from the shape; exit 1 if any
    manifest.py tools                             copy what scripts/tools.py found at Start ($STATE_DIR/tools/LAST.json:
                                                  each tool's name, version before and after, source, the files that
                                                  changed in a skill folder) into `tools` (v0.9.2)
    manifest.py role-start ROLE --id ID [--item ITEM] [--model NAME]
                                                  add one entry to `roles`, with its start time and its log path.
                                                  Refused while an entry of that role and id has no end
    manifest.py start [--preflight TEXT] [--probe TEXT] [--self-test TEXT]
                                                  fill `start.preflight`, `start.isolation_probe` and
                                                  `start.harness_self_test`, which `init` leaves as placeholders
    manifest.py role-end ROLE --id ID [--status S] [--turns N] [--budget-minutes N] [--pid-file P]
                                                  close that entry: end time, minutes, status, turns. The end time
                                                  is the `ended` of the role's pid file when that file says the role
                                                  ended, after this entry's start and not after now: P (a path
                                                  inside the run folder), else $RUN/pids/<id>.json. Else it is now,
                                                  and the line printed says why. A Hunter's
                                                  status is read from the key `run_status` at the top level of
                                                  $RUN/hunt/<id>/run.json (agents/hunter.md; the older key `status`
                                                  is read when that one is absent). --status may then only repeat
                                                  it, or be one of the Coordinator's own two, `timeout` and
                                                  `empty_invalid`. With no run.json that parses and no --status the
                                                  status is `empty_invalid`. Every other role needs --status.
                                                  Turns come from --turns, else from the launcher's line
                                                  `turns N | wall seconds S` in the role's log, else stay null.
                                                  `launcher` and `model` are copied from the newest entry of
                                                  dispatch.json for this role and id (what run-role started,
                                                  ROLE_MODELS or ROLE_CMD), with `skill` for a checklist-
                                                  audit Hunter, and `model_reported` from the launcher's line
                                                  `<launcher>.sh: model <name>` in the log.
                                                  --budget-minutes is the wall time its task file gave it: it is
                                                  kept in the entry, and a role that ended `out_of_budget` or
                                                  `truncated` on less than 80% of it gets a line that starts `WARN:`
    manifest.py item ID --route R --state S [--head SHA] [--pr N] [--stop-file NAME] [--waits-on TEXT]
                                                  add or update one entry of `items`
    manifest.py held-private N                    the count of private items held for the owner
    manifest.py released N                        the count of items the private rule released: records of the
    manifest.py released --count                  decision log with `released_from_private: true` (their cited
                                                  lines are all outside the `Boundary` range of a file that has
                                                  one; agents/decider.md, "The private check"). --count reads
                                                  them from $RUN/decider/decisions.json, and says how many of
                                                  their item folders still hold RELEASED-AWAITING-OWNER.md, the
                                                  file the publisher refuses until the owner has read the item.
                                                  The key is `released_from_private`. A manifest written before
                                                  2026-12-02 has none, and is still valid without it
    manifest.py leads --in N --resolved M [--open TEXT]...
    manifest.py leads --count                     count them from the files: leads in are the lead lines of
                                                  map/LEADS.md and map/private/LEADS.md (lines with ` | `); resolved
                                                  are those with `blocked` as their area, and the `leads` rows of
                                                  each hunt/*/run.json whose outcome starts `candidate` or `fine`.
                                                  A public lead with no such row is listed in `open` by its
                                                  file:line, a private one only as a count. More outcomes than
                                                  leads is refused: the files disagree. So is a row that names a
                                                  public lead's file:line without being its one outcome row (a
                                                  second row, a row for a blocked lead, a reworded row): it is never
                                                  counted for a private lead. A public
                                                  lead with no such row whose file:line is on a line of
                                                  sweep/LEADS.md that says `outside scope` is resolved too, and
                                                  listed in `outside_scope`: it was outside the session's start
                                                  scope and went to the Sweep
    manifest.py limit "<text>"                    add one line to `limits` (once)
    manifest.py next "<step>" ["<step>"...]       replace the `next` list
    manifest.py end --state S [--left TEXT]... [--coach-report NAME]
                                                  set `end`. `done` and `nothing_found` are refused while a role has
                                                  no end, a role's status is not `ok` (or `empty_valid` for a
                                                  Hunter), a lead is open, or no Coach report is named: partial is
                                                  never clean. NAME is a file in $RUN/coach/ and must exist
    manifest.py coverage [--id HUNTER_ID]...      mark the rows of map/coverage.json that a finished Hunter run
                                                  covers, from its run.json (default: every folder under hunt/)

An edit is written only when the whole manifest then fits the shape; otherwise every problem is printed, nothing is
written, and the exit status is 1. Bad input (a name that is not plain, a file outside the run folder) exits 2.

coverage. A run counts only when its `run_status` is `ok` or `empty_valid` and its `files` list names what it read
(agents/mapper.md, "Coverage"). Its row is the one whose `area` is the run's `area` and whose `method` is the run's
`method`: the card's file name, or the method's name in agents/methods/README.md, or the start of that name. With
no such row, one is added and the output says so. The row becomes `looked-at` with the run's bounds, pin, date and
files read (N from the entries marked `full`), or `finding` with the item ids when $RUN/decider/decisions.json
routes a candidate of that Hunter to an item that has a folder. A `hunt/leads-<area>/` run never gives `looked-at`.
A run that is not full leaves its row as it was, and the output names it. Run it after Hunt, and again after the
Decider's route pass. It reads nothing in a folder named `private`.
A run is read together with every other run of its method on its area at its pin, under hunt/ and hunt-superseded/
(2026-12-02): a run cut short and its restart on the files it did not reach, or the parts of an area the plan split.
The row is `looked-at` only when they cover the area together: every file map/areas.json gives the area (for an area
the map does not list, every file the runs list) is listed by a full run or read `full` by a run cut short. Otherwise
the row keeps its state and the output names the count missing and the first of them. A combined row says which runs
in `combined`, and a candidate of any of them can make the row a `finding`.

What it does not check: that a status, a route or a state is true. It checks that each is one of the allowed
words, and it copies a Hunter's own status. Nothing from the private route belongs in the manifest, and no harm
class: a value that looks like a class is reported by `check` as a WARN line.

Settings (loop.env, or the environment): STATE_DIR.
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from save_reads import BadInput, checked, inside  # noqa: E402
from runlog import newest_run, open_run, run_dir  # noqa: E402

NAME_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,99}')
SHA_RE = re.compile(r'[0-9a-f]{7,64}')
MODEL_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,99}')
ROLES = ('mapper', 'hunter', 'decider', 'rater', 'fixer', 'adversary', 'reviewer', 'maintainer-pass', 'repair',
         'question', 'sweep')
STATUS = ('ok', 'error', 'timeout', 'out_of_budget', 'truncated', 'killed')
HUNTER_STATUS = STATUS + ('empty_valid', 'empty_invalid')
HUNTER_OWN = ('ok', 'empty_valid', 'out_of_budget', 'truncated', 'error')      # what a Hunter writes in run.json
COORDINATOR_OWN = ('timeout', 'empty_invalid')                                  # what only the Coordinator writes
FULL = ('ok', 'empty_valid')
ROUTES = ('fix', 'question', 'security-private', 'park', 'prevent', 'drop')
STATES = ('queued', 'fixing', 'ready-for-checks', 'checking', 'repairing', 'ready', 'published', 'merged', 'held',
          'on-hold', 'stalled', 'closed')
# ready-for-checks: the Fixer or the Repair handed over (STATE.json and READY-FOR-ADVERSARY on a head) and no check
# of that head has started. `checking` begins with the first of the three checks.
EARLY_STOP = ('out_of_budget', 'truncated')      # the statuses a role gives when its budget is the reason it stopped
EARLY_SHARE = 0.8                                # under this share of the budget, the budget was not the reason
END_STATES = ('done', 'nothing_found', 'partial', 'stalled', 'out_of_budget', 'blocked', 'waiting_on_owner')
CLEAN_ENDS = ('done', 'nothing_found')
KEYS = ('run', 'kinds', 'session', 'profile', 'kit', 'pin', 'options', 'seats', 'start', 'dispatch', 'roles', 'items',
        'go', 'last_item_settled', 'held_private', 'leads', 'coach_report', 'limits', 'next', 'end', 'left')
OPTIONAL_KEYS = ('released_from_private', 'tools')   # in the template; a manifest from before a key is valid without it
TOOL_KEYS = ('name', 'before', 'after', 'source', 'changed')
RELEASED_FILE = 'RELEASED-AWAITING-OWNER.md'
DICTS = ('session', 'kit', 'options', 'seats', 'start', 'go', 'leads')
LISTS = ('kinds', 'roles', 'items', 'limits', 'next', 'left')
CLASS_RE = re.compile(r'\bHarm:|\bH[0-3]\b')
TURNS_RE = re.compile(r'turns (\d+) \| wall seconds \d+')
REPORTED_MODEL_RE = re.compile(r'(?m)^[a-z0-9-]{1,40}\.sh: model ([A-Za-z0-9][A-Za-z0-9._:-]{0,99})$')
COV_STATES = ('not-looked-at', 'looked-at', 'finding')


def _loop_settings():
    """Fill unset settings from the kit's loop.env (scripts/loopenv.py)."""
    import loopenv
    loopenv.load()


def stamp(now):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now))


def seconds(text):
    """Unix seconds of a time stamp() wrote, or None."""
    try:
        import calendar
        return calendar.timegm(time.strptime(text, '%Y-%m-%dT%H:%M:%SZ'))
    except (TypeError, ValueError):
        return None


def read_json(path):
    """(data, problem): the parsed file, or None and why it could not be read."""
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f), ''
    except OSError:
        return None, 'is missing or cannot be read'
    except ValueError:
        return None, 'does not parse'


def write_json(path, data):
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=1)
        f.write('\n')
    os.replace(path + '.tmp', path)


# ---------------------------------------------------------------- the shape

def role_problems(i, r):
    out, where = [], f'roles[{i}]'
    if not isinstance(r, dict):
        return [f'{where} is not an object']
    role, status = r.get('role'), r.get('status')
    if role not in ROLES:
        out.append(f'{where}.role {role!r} is not one of {", ".join(ROLES)}')
    if not isinstance(r.get('id'), str) or not NAME_RE.fullmatch(r.get('id') or ''):
        out.append(f'{where}.id is not a plain name')
    if seconds(r.get('started')) is None:
        out.append(f'{where}.started is not a UTC time like 2026-12-02T05:09:59Z')
    if r.get('ended') is None:
        if status is not None:
            out.append(f'{where} has a status and no end time')
    else:
        if seconds(r.get('ended')) is None:
            out.append(f'{where}.ended is not a UTC time, or null')
        allowed = HUNTER_STATUS if role == 'hunter' else STATUS
        if status not in allowed:
            out.append(f'{where}.status {status!r} is not one of {", ".join(allowed)}')
    return out


def item_problems(i, it):
    out, where = [], f'items[{i}]'
    if not isinstance(it, dict):
        return [f'{where} is not an object']
    if not isinstance(it.get('id'), str) or not NAME_RE.fullmatch(it.get('id') or ''):
        out.append(f'{where}.id is not a plain name')
    if it.get('route') not in ROUTES:
        out.append(f'{where}.route {it.get("route")!r} is not one of {", ".join(ROUTES)}')
    if it.get('state') not in STATES:
        out.append(f'{where}.state {it.get("state")!r} is not one of {", ".join(STATES)}')
    return out


def clean_end_problems(m):
    """Why this manifest may not end `done` or `nothing_found`: partial is never clean."""
    out = []
    for r in m.get('roles') or []:
        if not isinstance(r, dict):
            continue
        name = f'{r.get("role")} {r.get("id")}'
        if r.get('ended') is None:
            out.append(f'{name} has no end')
        elif r.get('status') != 'ok' and not (r.get('role') == 'hunter' and r.get('status') == 'empty_valid'):
            out.append(f'{name} ended {r.get("status")}')
    leads = m.get('leads') if isinstance(m.get('leads'), dict) else {}
    if leads.get('open') or (isinstance(leads.get('in'), int) and isinstance(leads.get('resolved'), int)
                             and leads['resolved'] < leads['in']):
        out.append('a Mapper lead has no outcome')
    if not m.get('coach_report'):
        out.append('no Coach report is named')
    return out


def problems(m, run):
    """Every way the manifest differs from the shape of templates/manifest.json, as text."""
    if not isinstance(m, dict):
        return ['the manifest is not a JSON object']
    out = [f'the key `{k}` is missing' for k in KEYS if k not in m]
    out += [f'`{k}` is not an object' for k in DICTS if k in m and not isinstance(m[k], dict)
            and not (k == 'go' and m[k] is None)]
    out += [f'`{k}` is not a list' for k in LISTS if k in m and not isinstance(m[k], list)]
    if 'run' in m and m['run'] != run:
        out.append(f'`run` is {m["run"]!r}, and the folder is {run!r}')
    if 'pin' in m and (not isinstance(m['pin'], str) or not SHA_RE.fullmatch(m['pin'])):
        out.append('`pin` is not a commit sha')
    for i, r in enumerate(m['roles'] if isinstance(m.get('roles'), list) else []):
        out += role_problems(i, r)
    for i, it in enumerate(m['items'] if isinstance(m.get('items'), list) else []):
        out += item_problems(i, it)
    hp = m.get('held_private')
    if 'held_private' in m and (not isinstance(hp, int) or isinstance(hp, bool) or hp < 0):
        out.append('`held_private` is not a count')
    rp = m.get('released_from_private')
    if 'released_from_private' in m and (not isinstance(rp, int) or isinstance(rp, bool) or rp < 0):
        out.append('`released_from_private` is not a count')
    if 'tools' in m:
        out += tools_problems(m['tools'])
    leads = m.get('leads')
    if isinstance(leads, dict):
        n, k = leads.get('in'), leads.get('resolved')
        if not all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in (n, k)):
            out.append('`leads.in` and `leads.resolved` are not both counts')
        elif k > n:
            out.append('`leads.resolved` is more than `leads.in`')
        if not isinstance(leads.get('open'), list):
            out.append('`leads.open` is not a list')
        if 'outside_scope' in leads and not isinstance(leads['outside_scope'], list):
            out.append('`leads.outside_scope` is not a list')
    end = m.get('end')
    if end is not None:
        if not isinstance(end, dict) or end.get('state') not in END_STATES or seconds(end.get('at')) is None:
            out.append(f'`end` is not null and not {{"at": <UTC time>, "state": one of {", ".join(END_STATES)}}}')
        elif end['state'] in CLEAN_ENDS:
            out += [f'`end` is {end["state"]}, but {why}' for why in clean_end_problems(m)]
    return out


def tools_problems(tools):
    """The shape of `tools`: a list of objects, each with a name, before, after, source and the files that changed."""
    if not isinstance(tools, list):
        return ['`tools` is not a list']
    out = []
    for i, t in enumerate(tools):
        if not isinstance(t, dict) or not isinstance(t.get('name'), str) or any(k not in t for k in TOOL_KEYS):
            out.append(f'tools[{i}] is not an object with {", ".join(TOOL_KEYS)}')
        elif not isinstance(t.get('changed'), list):
            out.append(f'tools[{i}].changed is not a list')
    return out


def class_warnings(m):
    """Values that look like a harm class. The manifest carries none."""
    return [f'WARN: a value in `{k}` looks like a harm class; the manifest carries none'
            for k, v in (m.items() if isinstance(m, dict) else []) if CLASS_RE.search(json.dumps(v))]


# ---------------------------------------------------------------- one run

class Run:
    def __init__(self, env, run, now):
        self.id = checked(run, NAME_RE, 'the run id')
        self.dir = run_dir(env, self.id)
        self.now = now

    def path(self, *parts):
        """A path inside the run folder, checked to lie there (links followed)."""
        return inside(os.path.join(self.dir, *parts), self.dir)

    def missing(self, *parts):
        """Whether nothing is at this path inside the run folder: no file, no folder, no link (os.lstat says
        FileNotFoundError). A folder on the way that cannot be searched, a part of the path that is not a folder, or
        a link to nothing is not missing: what is there is unknown, and reading it then fails by name (self-run
        R20261205-4 D-11 and D-12, review repair; os.path.lexists reads all three as "not there")."""
        self.path(*parts)
        try:
            os.lstat(os.path.join(self.dir, *parts))
        except FileNotFoundError:
            return True
        except OSError:
            return False
        return False

    def load(self):
        m, why = read_json(self.path('MANIFEST.json'))
        if m is None:
            raise BadInput(f'{self.id}/MANIFEST.json {why} (`manifest.py init` writes the first one)')
        if not isinstance(m, dict):
            raise BadInput(f'{self.id}/MANIFEST.json is not a JSON object')
        return m

    def save(self, m):
        """Write the manifest when it fits the shape. Returns the exit status."""
        bad = problems(m, self.id)
        if bad:
            for b in bad:
                print('PROBLEM: ' + b)
            print(f'manifest: {len(bad)} problem(s); nothing was written')
            return 1
        write_json(self.path('MANIFEST.json'), m)
        return 0

    def hunter_status(self, hid):
        """(status, note). The Hunter's own status from its run.json, or '' and why there is none."""
        data, why = read_json(self.path('hunt', hid, 'run.json'))
        if not isinstance(data, dict):
            return '', f'hunt/{hid}/run.json {why or "is not an object"}'
        got = data.get('run_status', data.get('status'))
        if got not in HUNTER_OWN:
            return '', f'hunt/{hid}/run.json has no `run_status` a Hunter may write (found {got!r})'
        return got, ''

    def pid_end(self, rid, given, began):
        """(unix seconds, where they came from): the role's end from its pid file, else now. A detached role is often
        read after it ended: in cold-start run R20261203-1 a Hunter that ran 9.4 minutes was recorded at 18.7."""
        rel = given or os.path.join('pids', f'{rid}.json')
        try:
            path = inside(os.path.join(self.dir, rel), self.dir)
        except BadInput as e:
            raise BadInput(f'--pid-file: {e}; give a path inside the run folder')
        if not os.path.exists(path):
            if given:
                raise BadInput(f'--pid-file {given!r} does not exist')
            return self.now, f'now: no pid file at {rel}'
        data, why = read_json(path)
        if not isinstance(data, dict):
            return self.now, f'now: the pid file {rel} {why or "is not a JSON object"}'
        if data.get('id') not in (None, rid) or data.get('run') not in (None, self.id):
            return self.now, f'now: the pid file {rel} is of another role or run'
        if data.get('state') != 'ended':
            return self.now, f'now: the pid file {rel} does not say the role ended'
        at = seconds(data.get('ended'))
        if at is None:
            return self.now, f'now: the pid file {rel} has no end time'
        if began is not None and at < began:
            return self.now, f'now: the pid file {rel} ended before this start, so it is of an earlier run of the role'
        if at > self.now:
            return self.now, f'now: the pid file {rel} ends after now'
        return at, f'from the pid file {rel}'

    def dispatched(self, role, rid):
        """The newest entry of dispatch.json for this role and id (what run-role started), or {}."""
        data, _ = read_json(self.path('dispatch.json'))
        agents = data.get('agents') if isinstance(data, dict) else None
        return next((d for d in reversed(agents or []) if isinstance(d, dict) and d.get('role') == role
                     and d.get('id') == rid), {})

    def log_model(self, role, rid):
        """The model the launcher's summary names in the role's log (`<launcher>.sh: model <name>`), or None."""
        try:
            with open(self.path('logs', f'{role}-{rid}.log'), encoding='utf-8', errors='replace') as f:
                found = REPORTED_MODEL_RE.findall(f.read())
        except OSError:
            return None
        return found[-1] if found else None

    def log_turns(self, role, rid):
        try:
            with open(self.path('logs', f'{role}-{rid}.log'), encoding='utf-8', errors='replace') as f:
                found = TURNS_RE.findall(f.read())
        except OSError:
            return None
        return int(found[-1]) if found else None


# ---------------------------------------------------------------- commands

def cmd_init(run, a):
    path = run.path('MANIFEST.json')
    if os.path.exists(path):
        raise BadInput('MANIFEST.json exists already; it is edited, never written again')
    os.makedirs(run.dir, exist_ok=True)
    m = {'run': run.id, 'kinds': list(a.kind),
         'session': {'mode': '<manual | automated>', 'request': "<the owner's words at start>", 'approval': '<live | relayed>'},
         'profile': 'REPO-PROFILE.md',
         'kit': {'commit': '<full sha>', 'approved': '<tag or sha the owner approved>'},
         'pin': checked(a.pin, SHA_RE, '--pin'),
         'options': {'areas': [], 'methods': [], 'max_fixers': 0, 'publish': False, 'budget': {'wall_clock_hours': 0},
                     'left_out': []},
         'seats': {'coordinator': '<agent, model>', 'coach': '<agent, model>', 'coordinator_inside_launcher': False},
         'start': {'at': stamp(run.now), 'preflight': '<ready, or what it printed>', 'isolation_probe': 'pending',
                   'harness_self_test': 'pending', 'instruments': 'instruments.md'},
         'dispatch': 'dispatch.json', 'roles': [], 'items': [], 'go': {'words': None, 'at': None},
         'last_item_settled': None, 'held_private': 0, 'released_from_private': 0, 'tools': [],
         'leads': {'in': 0, 'resolved': 0, 'open': []},
         'coach_report': None, 'limits': [], 'next': [], 'end': None, 'left': []}
    rc = run.save(m)
    if not rc:
        print(f'manifest: {run.id}/MANIFEST.json written; fill in session, kit, options and seats')
    return rc


def cmd_check(run, a):
    m = run.load()
    bad = problems(m, run.id)
    for b in bad:
        print('PROBLEM: ' + b)
    for w in class_warnings(m):
        print(w)
    open_roles = [f'{r.get("role")} {r.get("id")}' for r in m.get('roles') or [] if isinstance(r, dict) and r.get('ended') is None]
    print(f'manifest: {len(bad)} problem(s); {len(m.get("roles") or [])} role start(s), {len(open_roles)} with no end'
          + (f' ({", ".join(open_roles)})' if open_roles else ''))
    return 1 if bad else 0


def cmd_role_start(run, a):
    m = run.load()
    role = next((r for r in ROLES if r == a.role), '')     # the name from the list, never the argument itself
    if not role:
        raise BadInput(f'role {a.role!r} is not one of {", ".join(ROLES)}')
    rid = checked(a.id, NAME_RE, '--id')
    if any(isinstance(r, dict) and r.get('role') == role and r.get('id') == rid and r.get('ended') is None
           for r in m.get('roles') or []):
        raise BadInput(f'{role} {rid} is already started and has no end: never two copies of one role')
    entry = {'role': role, 'id': rid, 'item': checked(a.item, NAME_RE, '--item') if a.item else None,
             'model': checked(a.model, MODEL_RE, '--model') if a.model else None, 'started': stamp(run.now),
             'ended': None, 'status': None, 'turns': None, 'wall_minutes': None, 'log': f'logs/{role}-{rid}.log'}
    m.setdefault('roles', []).append(entry)
    rc = run.save(m)
    if not rc:
        print(f'manifest: {role} {rid} started {entry["started"]}')
    return rc


def cmd_role_end(run, a):
    m = run.load()
    rid = checked(a.id, NAME_RE, '--id')
    role = next((r for r in ROLES if r == a.role), '')     # the name from the list, never the argument itself
    if not role:
        raise BadInput(f'role {a.role!r} is not one of {", ".join(ROLES)}')
    entry = next((r for r in reversed(m.get('roles') or []) if isinstance(r, dict) and r.get('role') == role
                  and r.get('id') == rid and r.get('ended') is None), None)
    if entry is None:
        raise BadInput(f'no started {role} {rid} without an end is in the manifest (`role-start` comes first)')
    status, note = a.status, ''
    if role == 'hunter':
        own, why = run.hunter_status(rid)
        if status in COORDINATOR_OWN:
            note = f'the Coordinator\'s own status; the Hunter wrote {own or "none"}'
        elif own and status and status != own:
            raise BadInput(f'--status {status} is not what the Hunter wrote ({own}): its status is copied, and only '
                           f'{" and ".join(COORDINATOR_OWN)} are yours to give')
        elif own:
            status, note = own, f'read from hunt/{rid}/run.json'
        elif status:
            raise BadInput(f'{why}, so the only statuses to give are {" and ".join(COORDINATOR_OWN)}')
        else:
            status, note = 'empty_invalid', why
    elif status not in STATUS:
        raise BadInput(f'--status for a {role} is one of {", ".join(STATUS)}')
    if a.budget_minutes is not None and a.budget_minutes <= 0:
        raise BadInput('--budget-minutes is the wall time the task file gave the role, in minutes, more than 0')
    began = seconds(entry.get('started'))
    end_at, end_note = run.pid_end(rid, a.pid_file, began)
    ended = stamp(end_at)
    wall = round((end_at - began) / 60, 1) if began is not None else None
    entry.update(ended=ended, status=status, turns=a.turns if a.turns is not None else run.log_turns(role, rid),
                 wall_minutes=wall)
    # The launcher and the model the role was started with, from run-role's record (v0.9.2: the owner asked on
    # 2026-12-03 for a model per role, and a run must say which model did what).
    started = run.dispatched(role, rid)
    if started.get('launcher'):
        entry['launcher'] = str(started['launcher'])[:60]
    if started.get('model'):
        entry['model'] = str(started['model'])[:100]
    if started.get('skill'):
        entry['skill'] = str(started['skill'])[:60]      # a checklist-audit Hunter's skill (HUNT_SKILLS, v0.9.2)
    reported = run.log_model(role, rid)
    if reported:
        entry['model_reported'] = reported
    if a.budget_minutes is not None:
        entry['budget_minutes'] = a.budget_minutes
    rc = run.save(m)
    if not rc:
        print(f'manifest: {role} {rid} ended {ended} ({end_note}), status {status}' + (f' ({note})' if note else ''))
        early = early_stop(status, wall, a.budget_minutes)
        if early:
            print(f'WARN: {role} {rid} {early}')
    return rc


def early_stop(status, wall, budget):
    """'' or what to say about a role that ended `out_of_budget` or `truncated` with most of its budget unused: the
    budget was then not what stopped it. In the third dry run two Hunters and a Mapper stopped at 21%, 69% and 21%
    of the budgets their task files gave, one writing "stopped at the 20-minute budget" after 256 seconds, and none
    was restarted for it."""
    if status not in EARLY_STOP or wall is None or not budget or wall >= EARLY_SHARE * budget:
        return ''
    return (f'ended {status} after {wall} of its {budget:g} budget minutes ({round(100 * wall / budget)}%): the budget was '
            'not what stopped it. Restart it once, fresh, where the plan allows, with the time it did not use and what '
            'it did not reach named in its task file (agents/coordinator.md, "Honest coverage")')


def cmd_start(run, a):
    m = run.load()
    given = {'preflight': a.preflight, 'isolation_probe': a.probe, 'harness_self_test': a.self_test}
    given = {k: ' '.join(v.split()) for k, v in given.items() if v and v.strip()}
    if not given:
        raise BadInput('give at least one of --preflight, --probe and --self-test, each with what the step showed')
    start = m.setdefault('start', {})
    if not isinstance(start, dict):
        raise BadInput('`start` is not an object')
    start.update(given)
    rc = run.save(m)
    if not rc:
        print('manifest: start: ' + ', '.join(sorted(given)) + ' written')
    return rc


def cmd_item(run, a):
    m = run.load()
    iid = checked(a.item_id, NAME_RE, 'the item id')
    if a.route not in ROUTES or a.state not in STATES:
        raise BadInput(f'--route is one of {", ".join(ROUTES)}, and --state one of {", ".join(STATES)}')
    items = m.setdefault('items', [])
    entry = next((it for it in items if isinstance(it, dict) and it.get('id') == iid), None)
    if entry is None:
        entry = {'id': iid, 'route': a.route, 'state': a.state, 'head': None, 'pr': None, 'stop_file': None, 'waits_on': None}
        items.append(entry)
    entry.update(route=a.route, state=a.state)
    if a.head:
        entry['head'] = checked(a.head, SHA_RE, '--head')
    if a.pr is not None:
        entry['pr'] = a.pr
    if a.stop_file:
        entry['stop_file'] = checked(a.stop_file, NAME_RE, '--stop-file')
    if a.waits_on:
        entry['waits_on'] = ' '.join(a.waits_on.split())
    rc = run.save(m)
    if not rc:
        print(f'manifest: item {iid}: route {a.route}, state {a.state}')
    return rc


def cmd_tools(run, a):
    """Copy what scripts/tools.py found at Start ($STATE_DIR/tools/LAST.json) into `tools`."""
    m = run.load()
    src = os.path.join(os.path.dirname(os.path.dirname(run.dir)), 'tools', 'LAST.json')
    data, why = read_json(src)
    if not isinstance(data, dict) or not isinstance(data.get('tools'), list):
        raise BadInput(f'$STATE_DIR/tools/LAST.json {why or "is not what tools.py writes"}: run `tools.py start` first')
    keep = ('name', 'before', 'after', 'latest', 'source', 'kind', 'action', 'changed', 'note')
    m['tools'] = [{k: t.get(k) if k != 'changed' else list(t.get('changed') or []) for k in keep}
                  for t in data['tools'] if isinstance(t, dict)]
    rc = run.save(m)
    if not rc:
        changed = [t['name'] for t in m['tools'] if t.get('action') == 'updated']
        print(f'manifest: tools from {data.get("command")} at {data.get("at")} (TOOL_UPDATE={data.get("tool_update")}): '
              f'{len(m["tools"])} tool(s), changed: {", ".join(changed) or "none"}')
    return rc


def cmd_held_private(run, a):
    m = run.load()
    m['held_private'] = a.n
    rc = run.save(m)
    if not rc:
        print(f'manifest: held_private {a.n}')
    return rc


def released_records(run):
    """The ids of the decision records marked `released_from_private: true`. Nothing else of a record is read."""
    log, why = read_json(run.path('decider', 'decisions.json'))
    if not isinstance(log, list):
        raise BadInput(f'decider/decisions.json {why or "is not a list"}: nothing was counted')
    out = []
    for rec in log:
        if isinstance(rec, dict) and rec.get('released_from_private') is True:
            if not NAME_RE.fullmatch(str(rec.get('id', ''))):
                raise BadInput('a released record has an id that is not a plain name: nothing was counted')
            out.append(rec['id'])
    return out


def cmd_released(run, a):
    m = run.load()
    if a.count == (a.n is not None):
        raise BadInput('give a count, or --count to read it from the decision log (one of the two)')
    waiting = None
    if a.count:
        ids = released_records(run)
        n = len(ids)
        waiting = [i for i in ids if os.path.exists(run.path('items', i, RELEASED_FILE))]
    else:
        n = a.n
    m['released_from_private'] = n
    rc = run.save(m)
    if not rc:
        print(f'manifest: released_from_private {n}' + ('' if waiting is None else
              f'; {len(waiting)} still hold {RELEASED_FILE}' + (': ' + ', '.join(waiting) if waiting else '')))
    return rc


def lead_lines(run, *parts):
    """The lead lines of one lead file (parts: its path in the run folder): every line with ` | ` in it. A file that
    is not there (Run.missing) has none; one that is there and cannot be read, or that cannot be told to be there or
    not, is unknown, never none (BadInput, self-run R20261205-4 D-12 and its review repair)."""
    if run.missing(*parts):
        return []
    try:
        with open(run.path(*parts), encoding='utf-8', errors='replace') as f:
            return [ln.strip() for ln in f if ' | ' in ln]
    except OSError:
        raise BadInput(f'{"/".join(parts)} cannot be read')


OUTSIDE_SCOPE = re.compile(r'outside scope', re.I)


def outside_scope_lines(run):
    """The lines of sweep/LEADS.md that mark a lead as outside the session's start scope. Cold-start run R20261203-1:
    a one-area scope left three Mapper leads in other areas with no Hunter allowed, and the run closed partial."""
    try:
        with open(run.path('sweep', 'LEADS.md'), encoding='utf-8', errors='replace') as f:
            return [ln for ln in f if OUTSIDE_SCOPE.search(ln)]
    except OSError:
        return []


def names_site(line, site):
    """Whether line names file:line `site` exactly: `a.ts:1` is not named by `a.ts:12` or `xa.ts:1`."""
    return bool(site) and re.search(r'(?<![\w./-])' + re.escape(site) + r'(?![\w])', line) is not None


def row_site(row):
    """The file:line a Hunter's lead outcome row names: the text before its first ` | `, as in the lead line it copies.
    A row pairs with a lead only when this equals the lead's site exactly, so `a.ts:12` never answers for `a.ts:1`."""
    return row.split(' | ')[0].lstrip('-* ').strip()


def count_leads(run, kinds):
    """(leads in, leads resolved, open, outside scope). Counted from the lead files, each Hunter's run.json, and the
    lines of sweep/LEADS.md marked `outside scope`. An outside-scope lead is counted as resolved.
    In a run whose kinds include map, map/LEADS.md must be there: the Mapper always writes it, one line per lead or
    the line `none` (agents/mapper.md). One that is not there is never read as no leads (self-run R20261205-4 D-12).
    map/private/LEADS.md is written only for a private lead, so its absence is none. "Not there" is Run.missing: a
    folder on the way that cannot be searched is never "not there" (D-12, review repair)."""
    if 'map' in kinds and run.missing('map', 'LEADS.md'):
        raise BadInput('map/LEADS.md is not there, and this run\'s kinds include map (the Mapper always writes it)')
    public = lead_lines(run, 'map', 'LEADS.md')
    private = len(lead_lines(run, 'map', 'private', 'LEADS.md'))  # counted, never copied
    rows = []
    hunt = run.path('hunt')
    for hid in sorted(os.listdir(hunt)) if os.path.isdir(hunt) else []:
        if not NAME_RE.fullmatch(hid):
            continue
        data, _ = read_json(run.path('hunt', hid, 'run.json'))
        for row in (data.get('leads') if isinstance(data, dict) and isinstance(data.get('leads'), list) else []):
            if isinstance(row, dict) and str(row.get('outcome', '')).startswith(('candidate', 'fine')):
                rows.append(str(row.get('lead', '')))
    open_, used, outside = [], 0, []
    sweep = outside_scope_lines(run)
    for line in public:
        site, area = (line.split(' | ') + [''])[:2]
        site = site.lstrip('-* ').strip()
        hit = next((r for r in rows if row_site(r) == site), None)
        if area.strip() == 'blocked':
            continue
        if hit is None and any(names_site(ln, site) for ln in sweep):
            outside.append(site)
        elif hit is None:
            open_.append(site)
        else:
            rows.remove(hit)
            used += 1
    blocked = sum(1 for line in public if (line.split(' | ') + [''])[1].strip() == 'blocked')
    sites = [line.split(' | ')[0].lstrip('-* ').strip() for line in public]
    spare = [r for r in rows if any(names_site(r, site) for site in sites)]
    if spare:   # a private lead's row is its number only, so a row naming a public lead's file:line is never one
        raise BadInput(f'{len(spare)} lead outcome(s) name a public lead\'s file:line without being its one outcome row '
                       '(a second row, a row for a blocked lead, or a reworded one): the files disagree, so nothing '
                       'was counted')
    if len(rows) > private:
        raise BadInput(f'{len(rows)} lead outcome(s) in the run.json files match no lead line, and there are {private} '
                       'private lead(s): the files disagree, so nothing was counted')
    if private - len(rows):
        open_.append(f'private: {private - len(rows)} without an outcome')
    return len(public) + private, used + blocked + len(rows) + len(outside), open_, outside


def cmd_leads(run, a):
    m = run.load()
    outside = []
    if a.count:
        n, k, open_, outside = count_leads(run, m.get('kinds') if isinstance(m.get('kinds'), list) else [])
    elif a.leads_in is None or a.resolved is None:
        raise BadInput('give --count, or both --in and --resolved')
    else:
        n, k, open_ = a.leads_in, a.resolved, [' '.join(t.split()) for t in a.open]
    m['leads'] = {'in': n, 'resolved': k, 'open': open_}
    if outside:
        m['leads']['outside_scope'] = outside
    rc = run.save(m)
    if not rc:
        print(f'manifest: leads in {n}, resolved {k}' + (f' ({len(outside)} outside scope, in sweep/LEADS.md)'
                                                          if outside else '') + f', open {len(open_)}')
    return rc


def cmd_limit(run, a):
    m = run.load()
    text = ' '.join(a.text.split())
    if not text:
        raise BadInput('the text is empty')
    if text not in m.setdefault('limits', []):
        m['limits'].append(text)
    rc = run.save(m)
    if not rc:
        print(f'manifest: {len(m["limits"])} limit(s)')
    return rc


def cmd_next(run, a):
    m = run.load()
    m['next'] = [' '.join(t.split()) for t in a.steps if t.strip()]
    rc = run.save(m)
    if not rc:
        print(f'manifest: next has {len(m["next"])} step(s)')
    return rc


def cmd_end(run, a):
    m = run.load()
    if a.state not in END_STATES:
        raise BadInput(f'--state is one of {", ".join(END_STATES)}')
    if a.coach_report:
        name = checked(a.coach_report, NAME_RE, '--coach-report')
        if not os.path.isfile(run.path('coach', name)):
            raise BadInput(f'coach/{name} is not a file in the run folder')
        m['coach_report'] = f'coach/{name}'
    m['end'] = {'at': stamp(run.now), 'state': a.state}
    m['left'] = [' '.join(t.split()) for t in a.left]
    rc = run.save(m)
    if not rc:
        print(f'manifest: end {a.state} at {m["end"]["at"]}; {len(m["left"])} left')
    return rc


# ---------------------------------------------------------------- coverage

def method_names(kit=KIT):
    """{card file name without .md: [the method's names in agents/methods/README.md]}."""
    names = {}
    try:
        with open(os.path.join(kit, 'agents', 'methods', 'README.md'), encoding='utf-8') as f:
            for line in f:
                cells = [c.strip() for c in line.split('|')]   # split, not one pattern: no backtracking
                if len(cells) < 3 or cells[0] or not cells[1]:
                    continue
                m = re.match(r'\[([a-z0-9-]+)\.md\]', cells[2])
                if m:
                    names.setdefault(m.group(1), []).append(cells[1])
    except OSError:
        pass
    return names


def same_method(row_method, card, names):
    """True when a coverage row's method is this card: its file name, its name, or the start of its name."""
    got = str(row_method).strip().lower()
    if not got:
        return False
    return got == card or any(n.lower() == got or n.lower().startswith(got) or got.startswith(n.lower()) for n in names)


def item_ids(run, hid):
    """The ids of items with a folder that the decision log builds on a candidate of this Hunter."""
    log, _ = read_json(run.path('decider', 'decisions.json'))
    out = []
    for rec in log if isinstance(log, list) else []:
        if not isinstance(rec, dict) or rec.get('route') == 'drop' or not NAME_RE.fullmatch(str(rec.get('id', ''))):
            continue
        mine = any(str(c).startswith((hid + '-', 'P-' + hid + '-')) for c in rec.get('merged_from') or [])
        if mine and os.path.isdir(run.path('items', rec['id'])):
            out.append(rec['id'])
    return out


def area_files(run, area):
    """The paths map/areas.json lists for this area, or None when the map does not list it: there is no
    map/areas.json (the test suite), or it is an object with an `areas` list and no entry for this area. A map that is
    there and cannot be read, does not parse, or has another shape is unknown, never "not listed": it raises
    BadInput, so the coverage step writes nothing (self-run R20261205-4 D-11; TRUTH-1, as save_reads.py since
    self-run R20261204-3 D-27)."""
    if run.missing('map', 'areas.json'):   # nothing there; a map folder not searchable is unknown (review repair)
        return None
    data, why = read_json(run.path('map', 'areas.json'))
    if why:
        raise BadInput(f'map/areas.json {"cannot be read" if why.startswith("is missing") else why}')
    if not isinstance(data, dict) or not isinstance(data.get('areas'), list):
        raise BadInput('map/areas.json has no `areas` list')
    if not all(isinstance(a, dict) for a in data['areas']):
        raise BadInput('map/areas.json has an area that is not an object')
    for a in data['areas']:
        if a.get('area') == area:
            if not isinstance(a.get('files'), list):
                raise BadInput(f'map/areas.json gives the area {area[:80]} no `files` list')
            return {f['path'] for f in a['files'] if isinstance(f, dict) and isinstance(f.get('path'), str)}
    return None


def same_look(run, area, card, pin):
    """Every run of this method on this area at this pin: hunt/ (not leads-) and hunt-superseded/, as
    (folder name, run.json). A restart's cut-short run and the parts of a split area are read together."""
    out = []
    for sub in ('hunt', 'hunt-superseded'):
        d = run.path(sub)
        for name in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if not NAME_RE.fullmatch(name) or name.startswith('leads-'):
                continue
            data, _ = read_json(os.path.join(d, name, 'run.json'))
            if (isinstance(data, dict) and str(data.get('area', '')) == area and str(data.get('method', '')) == card
                    and (data.get('pin') or pin) == pin):
                out.append((name, data))
    return out


def listed(data, full_only):
    return {f['path'] for f in data.get('files') or []
            if isinstance(f, dict) and isinstance(f.get('path'), str) and (not full_only or f.get('read') == 'full')}


def cover_one(run, hid, cov, names):
    """Mark the row one Hunter run covers. Returns one line that says what was done.

    The run is read together with every other run of its method on its area at its pin (same_look): a run cut short
    and its restart on the rest, or the parts of an area the plan split. The row becomes `looked-at` only when one of
    them is a full run and, together, they cover the area: the files a full run lists, and the files a run cut short
    read `full`, hold every file map/areas.json gives the area (or, for an area the map does not list, every file the
    runs list). 2026-12-02, dry run R20261202-1: a restart's 11 files alone marked an area of 66 looked at."""
    data, why = read_json(run.path('hunt', hid, 'run.json'))
    if not isinstance(data, dict):
        return f'{hid}: run.json {why or "is not an object"}; no row changed'
    status = data.get('run_status', data.get('status'))
    area, card = str(data.get('area', '')), str(data.get('method', ''))
    files = [f for f in data.get('files') or [] if isinstance(f, dict) and f.get('path')]
    leads_only = hid.startswith('leads-')
    pin = data.get('pin') or cov.get('pin')
    group = [(hid, data)] if leads_only else same_look(run, area, card, pin)
    if all(n != hid for n, _ in group):
        group.append((hid, data))
    found = sorted({i for n, _ in group for i in item_ids(run, n)})
    if status not in FULL and not found:
        return f'{hid}: run_status {status!r} is not a full run; its row keeps its state'
    if not found and (leads_only or not files):
        return f'{hid}: ' + ('a leads-only run is not a look' if leads_only else 'run.json names no files read') + '; no row changed'
    looked = set().union(*[listed(d, d.get('run_status', d.get('status')) not in FULL) for _, d in group])
    wanted = area_files(run, area)
    wanted = set().union(*[listed(d, False) for _, d in group]) if wanted is None else wanted
    missing = sorted(wanted - looked)
    others = [n for n, _ in group if n != hid]
    if not found and missing:
        return (f'{hid}: {area}: {len(missing)} of its {len(wanted)} files are in no full run of {card}'
                + (f' (read with {", ".join(others)})' if others else '') + f', first {missing[0]}; its row keeps its state')
    rows = cov.setdefault('rows', [])
    row = next((r for r in rows if isinstance(r, dict) and r.get('area') == area and same_method(r.get('method'), card, names.get(card, []))), None)
    added = row is None
    if added:
        row = {'area': area, 'method': (names.get(card) or [card])[0]}
        rows.append(row)
    day = str(data.get('ended') or '')[:10] if re.match(r'\d{4}-\d\d-\d\d', str(data.get('ended') or '')) else stamp(run.now)[:10]
    for k in ('bounds', 'files_read', 'files_not_read', 'changed_since_pin', 'item_ids', 'combined'):
        row.pop(k, None)
    if found:
        row.update(state='finding', item_ids=found, pin=pin, date=day, run=run.id)
    else:
        read_full = set().union(*[listed(d, True) for _, d in group]) & wanted
        bounds = data.get('bounds', '')
        if others:
            bounds = ' | '.join(f'{n}: {d.get("bounds", "")}' for n, d in group)
            row['combined'] = [n for n, _ in group]
        row.update(state='looked-at', bounds=bounds, pin=pin, date=day,
                   files_read={'n': len(read_full), 'of': len(wanted)},
                   files_not_read=sorted(wanted - read_full), run=run.id)
        if pin == cov.get('pin'):
            row['changed_since_pin'] = 0
    return (f'{hid}: {area} / {row["method"]} is {row["state"]}' + (' (row added: the map had none)' if added else '')
            + (f' (read with {", ".join(others)})' if others else ''))


def cmd_coverage(run, a):
    path = run.path('map', 'coverage.json')
    cov, why = read_json(path)
    if not isinstance(cov, dict) or not isinstance(cov.get('rows'), list):
        raise BadInput(f'map/coverage.json {why or "has no `rows` list"}')
    hunt = run.path('hunt')
    ids = [checked(i, NAME_RE, '--id') for i in a.id] or sorted(
        d for d in (os.listdir(hunt) if os.path.isdir(hunt) else []) if NAME_RE.fullmatch(d) and os.path.isdir(os.path.join(hunt, d)))
    names = method_names()
    for hid in ids:
        print(cover_one(run, hid, cov, names))
    bad = [r for r in cov['rows'] if not isinstance(r, dict) or r.get('state') not in COV_STATES]
    if bad:
        print(f'PROBLEM: {len(bad)} row(s) have a state outside {", ".join(COV_STATES)}; nothing was written')
        return 1
    write_json(path, cov)
    counts = {s: sum(1 for r in cov['rows'] if r.get('state') == s) for s in COV_STATES}
    print('coverage: ' + ', '.join(f'{counts[s]} {s}' for s in COV_STATES))
    return 0


# ---------------------------------------------------------------- main

def parser():
    ap = argparse.ArgumentParser(prog='manifest.py', description='Small checked edits to a run\'s MANIFEST.json.')
    sub = ap.add_subparsers(dest='cmd', required=True)

    def add(name, fn):
        p = sub.add_parser(name)
        p.add_argument('--run', default='', help='the run id (default: the run the session has open)')
        p.set_defaults(fn=fn)
        return p
    p = add('init', cmd_init)
    p.add_argument('--pin', required=True)
    p.add_argument('--kind', action='append', default=[])
    add('check', cmd_check)
    add('tools', cmd_tools)
    p = add('role-start', cmd_role_start)
    p.add_argument('role')
    p.add_argument('--id', required=True)
    p.add_argument('--item', default='')
    p.add_argument('--model', default='')
    p = add('role-end', cmd_role_end)
    p.add_argument('role')
    p.add_argument('--id', required=True)
    p.add_argument('--status', default='')
    p.add_argument('--turns', type=int, default=None)
    p.add_argument('--budget-minutes', type=float, default=None,
                   help='the wall time the task file gave the role; a WARN when it stopped early on most of it unused')
    p.add_argument('--pid-file', default='',
                   help='the role\'s pid file, inside the run folder (default pids/<id>.json); its end time is used')
    p = add('start', cmd_start)
    p.add_argument('--preflight', default='', help='what preflight printed last: ready, and the count of NOTE lines')
    p.add_argument('--probe', default='', help='what the isolation probe showed')
    p.add_argument('--self-test', default='', help='what the harness self-test showed, in and outside a role')
    p = add('item', cmd_item)
    p.add_argument('item_id')
    p.add_argument('--route', required=True)
    p.add_argument('--state', required=True)
    p.add_argument('--head', default='')
    p.add_argument('--pr', type=int, default=None)
    p.add_argument('--stop-file', default='')
    p.add_argument('--waits-on', default='')
    p = add('held-private', cmd_held_private)
    p.add_argument('n', type=int)
    p = add('released', cmd_released)
    p.add_argument('n', type=int, nargs='?', default=None)
    p.add_argument('--count', action='store_true', help='count the released records of decider/decisions.json')
    p = add('leads', cmd_leads)
    p.add_argument('--in', dest='leads_in', type=int, default=None)
    p.add_argument('--resolved', type=int, default=None)
    p.add_argument('--open', action='append', default=[])
    p.add_argument('--count', action='store_true')
    p = add('limit', cmd_limit)
    p.add_argument('text')
    p = add('next', cmd_next)
    p.add_argument('steps', nargs='+')
    p = add('end', cmd_end)
    p.add_argument('--state', required=True)
    p.add_argument('--left', action='append', default=[])
    p.add_argument('--coach-report', default='')
    p = add('coverage', cmd_coverage)
    p.add_argument('--id', action='append', default=[])
    return ap


def main(argv, environ=None, now=time.time):
    env = os.environ if environ is None else environ
    a = parser().parse_args(argv)
    try:
        name = a.run or open_run(env)
        if not name:
            name = newest_run(env)
            if not name:
                raise BadInput('no --run was given, the session has no run open and it has recorded none')
            print(f'manifest: no run is open, so this is the newest run the session recorded, {name} (--run names another)')
        return a.fn(Run(env, name, now()), a)
    except BadInput as e:
        print(f'manifest: {e}; nothing was written')
        return 2


if __name__ == '__main__':
    _loop_settings()
    sys.exit(main(sys.argv[1:]))
