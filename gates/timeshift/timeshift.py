#!/usr/bin/env python3
"""Find tests that will fail on a future date (look-back 2026-12-01, TRIAL).

Why: a roadmap test that read the real clock failed on 2026-12-01 and turned every open PR red;
one of our own control rows failed one day a year. Shifting Node's Date forward and bisecting to
the day finds these before they fire (a 2027-01-01 failure in a pair of lab tests was found this way).

Per-fix gate (fixer and adversary run it on new and changed test files):
  timeshift.py --worktree W [--shifts 1,31,366] [--edges] FILE...
Weekly finder (whole suite, known artifacts filtered):
  timeshift.py --worktree W --suite [--days 45] [--report out.md]
Weekly finder on a file list (where the repository runs its full suite in CI only):
  timeshift.py --worktree W --days 45 [--report out.md] FILE...
--days N is one shift of N days, with a file list as with --suite; give --days or --shifts, not both. Known
artifacts (known.json beside this script, or the file --known names) are skipped in every mode, and never
bisected. With --report the report is written after the run at shift 0 and again after every shift and edge
moment, with a "Status:" line that says what has run, so a run cut short still leaves what it measured.
(2026-12-02, dry run R20261202-1: in file mode --days was ignored, known.json was not applied, a known artifact
was bisected test by test under load, and the report was written only at the end, so the cut-short run left none.)

Another test runner (2026-12-01): give the command as a JSON list with the placeholder "{files}" as one element,
plus a probe that shows the runner's clock really moves:
  timeshift.py --worktree W --cmd '["python3","tests/run_one.py","{files}"]' \
               --probe-cmd '["python3","tests/print_now.py"]' [--clock-env FAKETIME=faketime] FILE...
The command runs once per test file and per shift, in the worktree, with SHIFT_DAYS and SHIFT_MS set (between them
the offset from now: at a shift of whole days SHIFT_DAYS holds it and SHIFT_MS is 0; at an --edges moment SHIFT_MS
holds it, to the millisecond, taken as that process starts, so each file sees the moment the report names, and
SHIFT_DAYS is 0) and each --clock-env NAME=FORMAT (formats: days, ms, seconds, faketime "+<seconds>s", epoch, iso;
days is whole days, rounded down). The runner, or a shim it loads, must read one of those and move its clock; this
script cannot do that for it. Exit status 0 of the command is a pass, anything else a failure of that file, whatever
the number: a file that fails at shift 0 is not counted at any shift, and the bisect
looks for the first day the file fails at all (the report shows the status seen where the failure was found).
The probe prints the current Unix time in seconds as the runner sees it. It is run at shift 0 and at +400 days: when
the two do not differ by about 400 days the runner cannot be clock-shifted this way, and the script says so and
exits 3. --cmd without --probe-cmd also exits 3: a run nobody showed to be shifted is not a clean run.
With --edges the probe is also run as an edge moment is (SHIFT_DAYS 0, SHIFT_MS 400 days 12 h 30 min): unless its
clock moves by that much, within 10 minutes, the runner would not reach the edge moments, and the script exits 3
before any test runs (2026-12-04, self-run R20261204-1: a runner that read only SHIFT_DAYS stayed at 0 at every
edge moment and the edges were reported clean).

Each failure that appears at a shift and not at 0 is bisected to the first failing day.
Exit status: 0 no dated failure; 1 a dated failure was found; 3 COULD-NOT-RUN (the runner did not start, wrote no
report or a report in which no test ran (report_problem), or its clock cannot be shifted; a bad argument): never a
pass and never a finding. Never prints secrets.
Limits: without --cmd only vitest runs and only Node's Date is shifted. Tests whose clock comes from outside
(openssl, file times, shell scripts) fail falsely; known.json lists those files of the first repository and the suite
mode skips them (every mode, since 2026-12-02). With --cmd: a failure is a file's exit status, not a named test; --suite is not available (name the
files); the probe shows that the probe process's clock moved, not that every code path of the tests reads that
clock (a date from a database, the network or a file time is not shifted); one process per file and shift is slow.

Settings: NODE22_BIN is the Node 22 executable (default: `node` on PATH). The worktree and the report
path must resolve inside $ROOT, $SCRATCH or the system temp folder (gates.safe_path), and each test file
inside the worktree.
"""
import argparse, datetime as dt, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))   # run with python3 -I; gates.py sits one folder up
import gates as G  # noqa: E402  (safe_path: the arguments are agent-chosen)

NODE = os.environ.get("NODE22_BIN") or "node"
COULD_NOT_RUN = 3          # exit status: distinct from 0 (no dated failure) and 1 (a dated failure was found)
PROBE_DAYS = 400
PROBE_EDGE_MS = ((PROBE_DAYS * 24 + 12) * 60 + 30) * 60000   # --edges probe: a part-day offset, the way an edge run sets it
PROBE_EDGE_SLACK_S = 600
CLOCK_FORMATS = ("days", "ms", "seconds", "faketime", "epoch", "iso")
CMD = None                 # --cmd: the caller's test command, a list with one "{files}" element
CLOCK_ENV = []             # --clock-env: (NAME, FORMAT) pairs set for each run of CMD


def could_not_run(why):
    """Say plainly that nothing was measured, and leave with the could-not-run status."""
    print(f"COULD-NOT-RUN: {why}")
    print("timeshift: could not run; this is not a clean run and not a dated failure (exit 3)")
    sys.exit(COULD_NOT_RUN)


def shift_env(shift, shift_ms):
    """Environment for one run of a caller's command: the offset under SHIFT_DAYS and SHIFT_MS, UTC, and each
    --clock-env name in its format. shift_ms, when given, is the whole offset in milliseconds."""
    ms = int(shift_ms) if shift_ms else int(shift) * 86400000
    at = dt.datetime.now(dt.timezone.utc) + dt.timedelta(milliseconds=ms)
    env = dict(os.environ, SHIFT_DAYS=str(shift), SHIFT_MS=str(shift_ms or 0), TZ="UTC", CI="1")
    for name, fmt in CLOCK_ENV:
        env[name] = {"days": str(ms // 86400000), "ms": str(ms), "seconds": str(ms // 1000),
                     "faketime": f"+{ms // 1000}s", "epoch": str(int(at.timestamp())),
                     "iso": at.strftime("%Y-%m-%dT%H:%M:%SZ")}[fmt]
    return env


def parse_cmd(text, what):
    """A command given as a JSON list of strings; the program name may not read as an option."""
    try:
        cmd = json.loads(text)
    except ValueError:
        cmd = None
    if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) and x for x in cmd) or cmd[0].startswith("-"):
        raise G.GateError(f"{what} must be a JSON list of strings, the program first: {text!r}")
    return cmd


def offset_to(at):
    """Milliseconds from the clock now to the moment at. Taken just before each edge process starts, so a process
    that starts after earlier runs and files took their time still sees the moment the report names (self-run
    R20261205-4 D-23)."""
    return int((at - dt.datetime.now(dt.timezone.utc)).total_seconds() * 1000)


def run_cmd(wt, files, shift, at=None):
    """Run the caller's command once per test file with the clock offset in the environment; a nonzero exit status
    is that file's failure. With at (an edge moment) each file's offset is taken as it starts. Returns
    {(file, test): first line} like run()."""
    fails = {}
    for f in files:
        cmd = []
        for x in CMD:
            cmd += [f] if x == "{files}" else [x]
        try:
            env = shift_env(shift, offset_to(at) if at is not None else None)
            p = subprocess.run(cmd, cwd=wt, env=env, capture_output=True, text=True, check=False)
        except OSError as e:
            could_not_run(f"the test command did not start ({cmd[0]}: {e})")
        if p.returncode:
            last = ((p.stdout + p.stderr).strip().splitlines() or [""])[-1]
            fails[(f, f"(exit status {p.returncode})")] = last[:200]
    return fails


def probe(wt, cmd, edges=False):
    """Run the probe at shift 0 and at +PROBE_DAYS days; could-not-run unless its printed Unix time moved by about
    that much. With edges, also run it as an edge moment is run (the offset in SHIFT_MS, SHIFT_DAYS 0); could-not-run
    unless its clock moved by PROBE_EDGE_MS within PROBE_EDGE_SLACK_S. Returns (days moved, edge days moved or None)."""
    seen = []
    runs = [(0, None, "shift +0"), (PROBE_DAYS, None, f"shift +{PROBE_DAYS}")]
    if edges:
        runs.append((0, PROBE_EDGE_MS, f"SHIFT_MS {PROBE_EDGE_MS}"))
    for days, ms, label in runs:
        try:
            p = subprocess.run(cmd, cwd=wt, env=shift_env(days, ms), capture_output=True, text=True, check=False)
        except OSError as e:
            could_not_run(f"the probe did not start ({cmd[0]}: {e})")
        last = (p.stdout.strip().splitlines() or [""])[-1].strip()
        if p.returncode or not last.replace(".", "", 1).isdigit():
            could_not_run(f"the probe did not print a Unix time at {label} (exit {p.returncode}, last line {last[:80]!r})")
        seen.append(float(last))
    moved = (seen[1] - seen[0]) / 86400
    if abs(moved - PROBE_DAYS) > 2:
        could_not_run(f"this runner cannot be clock-shifted this way: the probe's clock moved {moved:.1f} days under a "
                      f"+{PROBE_DAYS} day shift. The runner (or a shim it loads) must read SHIFT_DAYS/SHIFT_MS or a "
                      "--clock-env variable; until it does, no dated failure can be found here")
    if not edges:
        return moved, None
    edge_moved = seen[2] - seen[0]
    if abs(edge_moved - PROBE_EDGE_MS / 1000) > PROBE_EDGE_SLACK_S:
        could_not_run(f"--edges: this runner does not reach the edge moments: probe clock moved {moved:.1f} days under "
                      f"+{PROBE_DAYS}, but {edge_moved / 86400:.3f} days under SHIFT_MS={PROBE_EDGE_MS} with SHIFT_DAYS=0 (want "
                      f"{PROBE_EDGE_MS / 86400000:.3f}, within {PROBE_EDGE_SLACK_S // 60} minutes). An edge moment is "
                      "given in SHIFT_MS, to the millisecond; a runner that reads only SHIFT_DAYS or a --clock-env "
                      "NAME=days stays short of it. Make the runner read SHIFT_MS (or a --clock-env in ms, seconds, "
                      "faketime, epoch or iso), or run without --edges")
    return moved, edge_moved / 86400


def node_env(shift, shift_ms):
    """Environment for one vitest run: the clock hook, UTC, CI, and NODE22_BIN's folder first on PATH."""
    path = os.environ.get("PATH", "")
    if os.path.dirname(NODE):
        path = os.path.dirname(NODE) + os.pathsep + path
    return dict(os.environ, SHIFT_DAYS=str(shift), SHIFT_MS=str(shift_ms or 0), TZ="UTC", CI="1", PATH=path,
                NODE_OPTIONS="--import " + os.path.join(HERE, "shift.mjs"))


EDGE_WINDOW = dt.timedelta(days=366)
EDGE_OFFSETS = (dt.timedelta(hours=-13), dt.timedelta(minutes=-30), dt.timedelta(minutes=30))   # from a month start


def edge_instants(now):
    """Risky wall-clock moments in the next year: either side of year and month ends, leap day.
    Each moment is a month start (UTC) plus one of EDGE_OFFSETS, kept when it lies in (now, now + EDGE_WINDOW]. The
    month starts are walked from the one of now's month until a start's earliest moment is past the window, so a run
    late in December still reaches the year end the window holds (self-run R20261204-2 D-12)."""
    end, out = now + EDGE_WINDOW, []
    year, month = now.year, now.month
    while True:
        start = dt.datetime(year, month, 1, tzinfo=dt.timezone.utc)
        if start + min(EDGE_OFFSETS) > end:
            return sorted(set(out))
        out += [start + off for off in EDGE_OFFSETS if now < start + off <= end]
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)


def checked_test_files(wt, files):
    """Each test file as a path relative to the worktree; GateError if one leaves it or reads as an option."""
    out = []
    for f in files:
        if f.startswith("-"):
            raise G.GateError(f"not a test file: {f!r}")
        real = G.safe_path(os.path.join(wt, f), roots=[wt])
        out.append(os.path.relpath(real, wt))
    return out


def report_problem(data, wt, files):
    """Why a vitest JSON report shows no test that ran, else None; a clean report of nothing is not a clean run (the
    rule of presync_check.vitest, self-run R20261204-2 D-1): no test result (testResults empty, missing or not a list of
    results); no file failed and numTotalTests or numPassedTests is 0; a file given that the report does not list; or a
    file listed with a status other than failed and no test that passed (vitest lists a file whose tests were all
    skipped as passed)."""
    results = data.get("testResults") if isinstance(data, dict) else None
    if (not isinstance(results, list) or not results
            or not all(isinstance(r, dict) and isinstance(r.get("name"), str) for r in results)):
        return "the report holds no test result (testResults empty, missing or not a list of results)"
    failed, ran = set(), set()
    for r in results:
        rel, tests = os.path.relpath(os.path.join(wt, r["name"]), wt), r.get("assertionResults")
        if r.get("status") == "failed":
            failed.add(rel)
        elif r.get("status") == "passed" and (not isinstance(tests, list) or any(
                isinstance(t, dict) and t.get("status") == "passed" for t in tests)):
            ran.add(rel)
    if not failed and (data.get("numTotalTests", 1) == 0 or data.get("numPassedTests", 1) == 0):
        return "the report counts no test that passed (numTotalTests or numPassedTests is 0)"
    not_run = [f for f in files if os.path.normpath(f) not in failed | ran]
    if not_run:
        return f"no test ran in {', '.join(not_run)} (not in the report, or no test in it passed)"
    return None


def parse_report(data, wt):
    """{(file, test): first failure line} from a vitest JSON report."""
    fails = {}
    for f in data.get("testResults", []):
        rel = os.path.relpath(f["name"], wt)
        for a in f.get("assertionResults", []):
            if a.get("status") == "failed":
                msg = (a.get("failureMessages") or [""])[0].strip().splitlines()
                fails[(rel, a.get("fullName", a.get("title", "")))] = msg[0][:200] if msg else ""
        if f.get("status") == "failed" and not f.get("assertionResults"):
            fails[(rel, "(file did not load)")] = (f.get("message") or "")[:200]
    return fails


def run(wt, files, shift, workers, at=None):
    """Run the tests with the clock shifted, or set to the moment at (an edge moment); return {(file, test): first
    failure line}. vitest unless --cmd."""
    if CMD is not None:
        return run_cmd(wt, files, shift, at)
    fd, out = tempfile.mkstemp(suffix=".json", prefix="timeshift-")
    os.close(fd)
    cmd = [NODE, "node_modules/vitest/vitest.mjs", "run", "--pool=forks", f"--maxWorkers={int(workers)}",
           "--reporter=json", f"--outputFile={out}", "--exclude", "tools/loop-push.test.ts",
           "--exclude", "**/node_modules/**", *files]
    shift_ms = offset_to(at) if at is not None else None
    try:
        subprocess.run(cmd, cwd=wt, env=node_env(shift, shift_ms), stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=False)
        with open(out, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        could_not_run(f"vitest wrote no JSON report at shift {shift} (did it start? try one file by hand; for another "
                      "test runner give --cmd and --probe-cmd)")
    finally:
        if os.path.exists(out):
            os.unlink(out)
    why = report_problem(data, wt, files)
    if why:
        could_not_run(f"vitest at shift {shift}{f' ({shift_ms} ms)' if shift_ms else ''}: {why}")
    return parse_report(data, wt)


def failure_id(key):
    """What makes two failures the same one. Under --cmd a failure is its file's, whatever exit status the command
    gave (a runner may exit with its count of failing tests, so the status changes from day to day); under vitest it
    is the named test. Used at every comparison: shift 0, the bisect, the edge moments (self-run R20261204-2 D-11)."""
    return key[0] if CMD is not None else key


def bisect(wt, key, hi, workers):
    """First shift in (0, hi] at which `key` fails (failure_id), by binary search on its file alone."""
    lo = 0
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if failure_id(key) in {failure_id(k) for k in run(wt, [key[0]], mid, workers)}:
            hi = mid
        else:
            lo = mid
    return hi


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--worktree", required=True)
    p.add_argument("--shifts", default=None, help="comma-separated shifts in days (default 1,31,366)")
    p.add_argument("--suite", action="store_true")
    p.add_argument("--days", type=int, default=None, help="one shift of this many days (default 45 with --suite)")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--edges", action="store_true", help="also run at each risky instant (year/month ends) in the next year")
    p.add_argument("--report")
    p.add_argument("--known", help="the known-artifact list to skip (default: known.json beside this script)")
    p.add_argument("--cmd", help='test command for a runner other than vitest: a JSON list with one "{files}" element')
    p.add_argument("--probe-cmd", help="with --cmd: a JSON list; the command prints the Unix time the runner sees")
    p.add_argument("--clock-env", action="append", default=[], metavar="NAME=FORMAT",
                   help="with --cmd: also set NAME to the shift, FORMAT one of " + ", ".join(CLOCK_FORMATS))
    p.add_argument("files", nargs="*")
    a = p.parse_args()
    global CMD
    if not a.suite and not a.files:
        could_not_run("give test files, or --suite")
    try:
        wt = G.safe_path(a.worktree)
        files = checked_test_files(wt, a.files)
        report = G.safe_path(a.report) if a.report is not None else None
        known_path = G.safe_path(a.known) if a.known is not None else os.path.join(HERE, "known.json")
        if a.days is not None and a.shifts is not None:
            raise G.GateError("give --days or --shifts, not both")
        if a.suite or a.days is not None:
            shifts = [a.days if a.days is not None else 45]
        else:
            shifts = [int(s) for s in (a.shifts or "1,31,366").split(",")]
        probe_cmd = None
        if a.cmd is not None:
            CMD = parse_cmd(a.cmd, "--cmd")
            if CMD.count("{files}") != 1:
                raise G.GateError('--cmd needs exactly one "{files}" element, where the test file goes')
            for pair in a.clock_env:
                name, _, fmt = pair.partition("=")
                if not name.replace("_", "").isalnum() or name[:1].isdigit() or fmt not in CLOCK_FORMATS:
                    raise G.GateError(f"--clock-env {pair!r} is not NAME=FORMAT with FORMAT one of {CLOCK_FORMATS}")
                CLOCK_ENV.append((name, fmt))
            probe_cmd = parse_cmd(a.probe_cmd, "--probe-cmd") if a.probe_cmd is not None else None
        elif a.probe_cmd is not None or a.clock_env:
            raise G.GateError("--probe-cmd and --clock-env go with --cmd")
    except (G.GateError, ValueError) as e:
        could_not_run(f"timeshift.py: {e}")
    if a.workers < 1 or any(s < 1 for s in shifts):
        could_not_run("timeshift.py: --workers and every shift must be 1 or more")
    if CMD is not None:
        if a.suite or not files:
            could_not_run("--suite is not available with --cmd: name the test files")
        if probe_cmd is None:
            could_not_run("--cmd was given without --probe-cmd, so nothing shows that this runner's clock moves under "
                          "the shift; a run that was never shown to be shifted is not a clean run")
        moved, edge_moved = probe(wt, probe_cmd, a.edges)
    try:
        with open(known_path, encoding="utf-8") as f:
            known = json.load(f)["files"]
        if not isinstance(known, dict):
            raise ValueError("its files key is not an object")
    except (OSError, ValueError, KeyError, TypeError) as e:
        could_not_run(f"timeshift.py: the known-artifact list {known_path} cannot be read ({e})")
    today = dt.datetime.now(dt.timezone.utc).date()

    def save(lines, found, skipped, status):
        """The report as it stands: written after every pass, so a run cut short still leaves what it measured."""
        rows = sorted(set(found), key=str)
        out = lines[:1] + [f"Status: {status}"] + lines[1:] + [f"Skipped as known artifacts ({os.path.basename(known_path)}): {skipped}"]
        out += ["", "## Dated failures" if rows else "## No dated failures", ""]
        for date, day, (f, t), msg in rows:
            when = f"(shift +{day})" if day else ""
            out.append(f"- **{date}** {when} `{f}` > {t}: {msg}")
        text = "\n".join(out) + "\n"
        if report is not None:
            with open(report, "w", encoding="utf-8") as f:
                f.write(text)
            with open(report + ".json", "w", encoding="utf-8") as f:
                json.dump([{"date": str(d), "file": fl, "test": t, "message": m} for d, _, (fl, t), m in rows], f, indent=1)
        return text, rows

    base = run(wt, files, 0, a.workers)
    base_ids = {failure_id(k) for k in base}
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=wt, capture_output=True, text=True,
                          check=False).stdout.strip()
    mode = "suite" if a.suite else "gate"
    lines = [f"# timeshift {mode} report, {today}, worktree HEAD {head}", "",
             f"Failing at shift 0 (not counted): {len(base)}"]
    lines += [f"- shift 0: `{f}` > {t}" for f, t in sorted(base)]     # by name: the state of the suite, a lead
    if CMD is not None:
        lines.insert(2, f"Runner: {CMD[0]} (--cmd, one run per file); probe clock moved {moved:.1f} days under +{PROBE_DAYS}"
                     + (f"; {edge_moved:.3f} days under SHIFT_MS={PROBE_EDGE_MS} (as at an edge moment)"
                        if edge_moved is not None else ""))
    found, skipped, bisected = [], 0, set()
    todo = [f"+{s}" for s in shifts] + (["the edge moments"] if a.edges else [])
    save(lines, found, skipped, f"not finished: shift 0 has run; still to run: {', '.join(todo)}")
    for i, s in enumerate(shifts):
        new = {k: v for k, v in run(wt, files, s, a.workers).items() if failure_id(k) not in base_ids}
        for key, msg in sorted(new.items()):
            if key[0] in known:
                skipped += 1
                continue
            if failure_id(key) in bisected:   # found at an earlier shift already: its first day is in the report
                continue
            bisected.add(failure_id(key))
            day = bisect(wt, key, s, a.workers)
            found.append((today + dt.timedelta(days=day), day, key, msg))
        lines.append(f"Shift +{s}: {len(new)} new failures")
        save(lines, found, skipped, f"not finished: shift +{s} has run; still to run: {', '.join(todo[i + 1:])}"
             if todo[i + 1:] else "running")
    if a.edges:
        now = dt.datetime.now(dt.timezone.utc)
        moments = edge_instants(now)
        hits = {}
        for n, at in enumerate(moments, 1):
            new = run(wt, files, 0, a.workers, at)
            for key, msg in sorted(new.items()):
                if failure_id(key) not in base_ids and key[0] not in known:
                    hits.setdefault(failure_id(key), (key, at, msg))
            edge_found = found + [(h_at.strftime("%Y-%m-%d %H:%M UTC") + " (edge)", 0, key, msg)
                                  for key, h_at, msg in hits.values()]
            save(lines + [f"Edge instants tried: {n} of {len(moments)}; tests failing at one: {len(hits)}"], edge_found,
                 skipped, f"not finished: {n} of {len(moments)} edge moments have run")
        lines.append(f"Edge instants tried: {len(moments)}; tests failing at one: {len(hits)}")
        for key, at, msg in sorted(hits.values(), key=lambda h: h[0]):
            found.append((at.strftime("%Y-%m-%d %H:%M UTC") + " (edge)", 0, key, msg))
    text, rows = save(lines, found, skipped, "complete")
    print(text, end="")
    sys.exit(1 if rows else 0)


if __name__ == "__main__":
    main()
