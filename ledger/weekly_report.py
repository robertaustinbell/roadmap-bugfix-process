#!/usr/bin/env python3
"""Weekly high-harm list for the roadmap fix pipeline (no_agent cron job).

Runs ledger.py refresh, then ledger.py report, and prints only what report prints: changes in the
open H3/H2 rows since the last report. Empty stdout sends nothing. A refresh that fails is logged
locally and reported only once the ledger is more than 8 days old. A report that fails (a status other than 0) is
said every week it fails, with the last line of its error, after anything it printed: a failed report is not sent as
silence, which means "no change" (self-run R20261205-4 D-20). Always exits 0.

ROOT is the contributions folder (default ~/Projects/roadmap-contributions). The ledger state folder is found the way
ledger.py finds it, so both use one folder: LEDGER_STATE when set, else local-audits/problem-ledger under
ROADMAP_CONTRIB, else under ROOT (the old way, still the default).
"""
import datetime as dt
import json
import os
import subprocess
import sys

ROOT = os.environ.get("ROOT", os.path.expanduser("~/Projects/roadmap-contributions"))
_HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.environ.get("LEDGER_TOOL") or next(
    (p for p in (os.path.join(_HERE, "ledger.py"), os.path.join(ROOT, "code-standard", "problem-ledger", "ledger.py"))
     if os.path.exists(p)), "")
STATE = os.environ.get("LEDGER_STATE") or os.path.join(os.environ.get("ROADMAP_CONTRIB") or ROOT, "local-audits", "problem-ledger")
HOME_BIN = os.path.expanduser("~/.local/bin")
ENV = dict(os.environ, PATH=os.pathsep.join([HOME_BIN, "/opt/homebrew/bin", "/usr/bin", "/bin", os.environ.get("PATH", "")]))
PY = "/opt/homebrew/bin/python3" if os.path.exists("/opt/homebrew/bin/python3") else sys.executable


def run(command, timeout):
    try:
        return subprocess.run([PY, "-I", TOOL, command], capture_output=True, text=True, timeout=timeout, env=ENV)
    except (OSError, subprocess.TimeoutExpired) as error:
        return subprocess.CompletedProcess([], 1, "", str(error))


def stale():
    """True when the last refresh ended more than 8 days ago, and when status.json does not say when it ended: missing,
    not JSON, not an object, its `ended` not a time that names its zone (one with no zone cannot be compared), or a
    time after now (a refresh cannot end in the future)."""
    try:
        with open(os.path.join(STATE, "status.json")) as f:
            ended = dt.datetime.fromisoformat(json.load(f)["ended"])
    except (OSError, ValueError, KeyError, TypeError):
        return True
    if ended.tzinfo is None:
        return True
    age = dt.datetime.now(dt.timezone.utc) - ended
    return age < dt.timedelta(0) or age > dt.timedelta(days=8)


def main():
    os.makedirs(STATE, exist_ok=True)
    refresh = run("refresh", 3000)
    with open(os.path.join(STATE, "refresh.log"), "a") as log:
        log.write(f"{dt.datetime.now(dt.timezone.utc).isoformat()} rc={refresh.returncode} "
                  f"{(refresh.stdout or refresh.stderr).strip()[-400:]}\n")
    if refresh.returncode and stale():
        print("Roadmap high-harm list: the weekly refresh has failed for more than 8 days. "
              "Log: local-audits/problem-ledger/refresh.log")
        return
    report = run("report", 120)
    if report.stdout.strip():
        print(report.stdout.strip())
    if report.returncode:
        why = ((report.stderr or "").strip().splitlines() or ["no error text"])[-1][:300]
        print(f"Roadmap high-harm list: the weekly report failed (exit {report.returncode}): {why}. "
              "The list above, if any, may not be whole. Run ledger.py report by hand to see why.")


if __name__ == "__main__":
    main()
