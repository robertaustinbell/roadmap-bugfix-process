#!/usr/bin/env python3
"""Find tests that will fail on a future date (look-back 2026-12-01, TRIAL).

Why: a roadmap test that read the real clock failed on 2026-12-01 and turned every open PR red;
one of our own control rows failed one day a year. Shifting Node's Date forward and bisecting to
the day finds these before they fire (a 2027-01-01 failure in a pair of lab tests was found this way).

Per-fix gate (fixer and adversary run it on new and changed test files):
  timeshift.py --worktree W [--shifts 1,31,366] [--edges] FILE...
Weekly finder (whole suite, known artifacts filtered):
  timeshift.py --worktree W --suite [--days 45] [--report out.md]

Each failure that appears at a shift and not at 0 is bisected to the first failing day.
Exit 1 when a dated failure is found, else 0. Never prints secrets; runs only vitest.
Limits: only Node's Date is shifted. Tests whose clock comes from outside (openssl, file times,
shell scripts) fail falsely; known.json lists those files and the suite mode skips them.

Settings: NODE22_BIN is the Node 22 executable (default: `node` on PATH). The worktree and the report
path must resolve inside $ROOT, $SCRATCH or the system temp folder (gates.safe_path), and each test file
inside the worktree.
"""
import argparse, datetime as dt, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))   # run with python3 -I; gates.py sits one folder up
import gates as G  # noqa: E402  (safe_path: the arguments are agent-chosen)

NODE = os.environ.get("NODE22_BIN") or "node"


def node_env(shift, shift_ms):
    """Environment for one vitest run: the clock hook, UTC, CI, and NODE22_BIN's folder first on PATH."""
    path = os.environ.get("PATH", "")
    if os.path.dirname(NODE):
        path = os.path.dirname(NODE) + os.pathsep + path
    return dict(os.environ, SHIFT_DAYS=str(shift), SHIFT_MS=str(shift_ms or 0), TZ="UTC", CI="1", PATH=path,
                NODE_OPTIONS="--import " + os.path.join(HERE, "shift.mjs"))


def edge_instants(now):
    """Risky wall-clock moments in the next year: either side of year and month ends, leap day."""
    y, out = now.year, []
    for year in (y, y + 1):
        for month in range(1, 13):
            start = dt.datetime(year, month, 1, tzinfo=dt.timezone.utc)
            for at in (start - dt.timedelta(minutes=30), start + dt.timedelta(minutes=30), start - dt.timedelta(hours=13)):
                if now < at <= now + dt.timedelta(days=366):
                    out.append(at)
    return sorted(set(out))


def checked_test_files(wt, files):
    """Each test file as a path relative to the worktree; GateError if one leaves it or reads as an option."""
    out = []
    for f in files:
        if f.startswith("-"):
            raise G.GateError(f"not a test file: {f!r}")
        real = G.safe_path(os.path.join(wt, f), roots=[wt])
        out.append(os.path.relpath(real, wt))
    return out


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


def run(wt, files, shift, workers, shift_ms=None):
    """Run vitest with the clock shifted; return {(file, test): first failure line}."""
    fd, out = tempfile.mkstemp(suffix=".json", prefix="timeshift-")
    os.close(fd)
    cmd = [NODE, "node_modules/vitest/vitest.mjs", "run", "--pool=forks", f"--maxWorkers={int(workers)}",
           "--reporter=json", f"--outputFile={out}", "--exclude", "tools/loop-push.test.ts",
           "--exclude", "**/node_modules/**", *files]
    try:
        subprocess.run(cmd, cwd=wt, env=node_env(shift, shift_ms), stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=False)
        with open(out, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        sys.exit(f"vitest wrote no JSON report at shift {shift} (did it start? try one file by hand)")
    finally:
        if os.path.exists(out):
            os.unlink(out)
    return parse_report(data, wt)


def bisect(wt, key, hi, workers):
    """First shift in (0, hi] at which `key` fails, by binary search on its file alone."""
    lo = 0
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if key in run(wt, [key[0]], mid, workers):
            hi = mid
        else:
            lo = mid
    return hi


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--worktree", required=True)
    p.add_argument("--shifts", default="1,31,366")
    p.add_argument("--suite", action="store_true")
    p.add_argument("--days", type=int, default=45)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--edges", action="store_true", help="also run at each risky instant (year/month ends) in the next year")
    p.add_argument("--report")
    p.add_argument("files", nargs="*")
    a = p.parse_args()
    if not a.suite and not a.files:
        sys.exit("give test files, or --suite")
    try:
        wt = G.safe_path(a.worktree)
        files = checked_test_files(wt, a.files)
        report = G.safe_path(a.report) if a.report is not None else None
        shifts = [a.days] if a.suite else [int(s) for s in a.shifts.split(",")]
    except (G.GateError, ValueError) as e:
        sys.exit(f"timeshift.py: {e}")
    if a.workers < 1 or any(s < 1 for s in shifts):
        sys.exit("timeshift.py: --workers and every shift must be 1 or more")
    known = {}
    if a.suite:
        with open(os.path.join(HERE, "known.json"), encoding="utf-8") as f:
            known = json.load(f)["files"]
    today = dt.datetime.now(dt.timezone.utc).date()
    base = run(wt, files, 0, a.workers)
    head = subprocess.run(["git", "-C", wt, "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                          check=False).stdout.strip()
    mode = "suite" if a.suite else "gate"
    lines = [f"# timeshift {mode} report, {today}, worktree HEAD {head}", "",
             f"Failing at shift 0 (not counted): {len(base)}"]
    found, skipped = [], 0
    for s in shifts:
        new = {k: v for k, v in run(wt, files, s, a.workers).items() if k not in base}
        for key, msg in sorted(new.items()):
            if key[0] in known:
                skipped += 1
                continue
            day = bisect(wt, key, s, a.workers)
            found.append((today + dt.timedelta(days=day), day, key, msg))
        lines.append(f"Shift +{s}: {len(new)} new failures")
    if a.edges:
        now = dt.datetime.now(dt.timezone.utc)
        moments = edge_instants(now)
        hits = {}
        for at in moments:
            new = run(wt, files, 0, a.workers, int((at - now).total_seconds() * 1000))
            for key, msg in new.items():
                if key not in base and key[0] not in known:
                    hits.setdefault(key, (at, msg))
        lines.append(f"Edge instants tried: {len(moments)}; tests failing at one: {len(hits)}")
        for key, (at, msg) in sorted(hits.items()):
            found.append((at.strftime("%Y-%m-%d %H:%M UTC") + " (edge)", 0, key, msg))
    lines.append(f"Skipped as known artifacts (known.json): {skipped}")
    lines += ["", "## Dated failures" if found else "## No dated failures", ""]
    rows = sorted(set(found), key=str)
    for date, day, (f, t), msg in rows:
        when = f"(shift +{day})" if day else ""
        lines.append(f"- **{date}** {when} `{f}` > {t}: {msg}")
    text = "\n".join(lines) + "\n"
    if report is not None:
        with open(report, "w", encoding="utf-8") as f:
            f.write(text)
        with open(report + ".json", "w", encoding="utf-8") as f:
            json.dump([{"date": str(d), "file": fl, "test": t, "message": m} for d, _, (fl, t), m in rows], f, indent=1)
    print(text, end="")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
