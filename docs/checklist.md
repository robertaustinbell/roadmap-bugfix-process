# Run checklist

One line per step, for a dry run with publishing off: the command, or the section to open. The reasons are in
[first-run.md](first-run.md), [process.md](process.md) and [agents/coordinator.md](../agents/coordinator.md); where
this page and those differ, they rule. `<run id>` looks like `R20261201-1`. Around every role start:
`python3 scripts/manifest.py role-start <role> --id <id>` before it, `python3 scripts/manifest.py role-end <role> --id <id> --status <status>` after.

## Before the session, once per machine

- [ ] What you need: [first-run.md, section 1](first-run.md#1-what-you-need).
- [ ] The kit: `git clone https://github.com/robertaustinbell/roadmap-bugfix-process.git kit && cd kit`, then `python3 scripts/check_kit.py` prints `0 problem(s)`.
- [ ] `KIT`, `ROOT`, `SCRATCH` and `WORKDIR` set in your shell: [quick start, step 3](first-run.md#quick-start).
- [ ] Folders and the copy's install: [A local copy with no remote](first-run.md#a-local-copy-with-no-remote).
- [ ] The scanner under `$ROOT/tools/gitleaks/`: [the publisher's secret scanner](first-run.md#the-publishers-secret-scanner).
- [ ] `cp loop.env.example loop.env`, filled by [section 3](first-run.md#3-settings); `python3 scripts/loopenv.py check` prints `ok`.
- [ ] In a shell without the run's exports: `python3 -m unittest discover -s tests` prints `OK`.
- [ ] Same shell: `python3 -I gates/test_prepost_check.py`, `python3 -I gates/test_presync_check.py`, `python3 gates/run_mutants.py`. Map and Hunt may start before they end; Fix may not.

## 1 Start

- [ ] `python3 scripts/tools.py start`: a last line that starts `tools:`, no `REFUSED:` or `ERROR:`.
- [ ] `python3 scripts/loop.py preflight`: `ready`, no `MISSING:` line.
- [ ] `python3 scripts/loop.py reconcile`: under `NO_FETCH=1`, a `NOTE:` line and exit 0.
- [ ] After `eval "$(python3 scripts/loopenv.py export)"`: `python3 -I publisher/selftest.py` prints `publisher-selftest: PASS`.
- [ ] The owner's words, the session and the run: [section 5, step 2](first-run.md#5-start-the-session-the-watch-and-the-probe) (`session.py say`, `start`, `may-open-round`, `round-opened <run id>`).
- [ ] The pin and `python3 scripts/manifest.py init --run <run id> --pin <pin> --kind map --kind hunt`: section 5, step 3.
- [ ] `runs/<run id>/REPO-PROFILE.md` from [the template](repo-profile.md#the-template): section 5, step 4.
- [ ] The isolation probe, and one per launcher of `ROLE_MODELS`: section 5, step 5.
- [ ] The harness self-test, then `python3 scripts/manifest.py start --self-test "..." --probe "..." --preflight "..."`: section 5, step 6.
- [ ] Every other instrument fails once on a plant: section 5, step 7.

## 2 Map

- [ ] `python3 scripts/save_reads.py --run <run id> --pin <pin> --ledger-csv '<the ledger files>'`.
- [ ] `python3 scripts/trials.py build`.
- [ ] `python3 scripts/loop.py run-role mapper --run <run id> --prompt-file <file>`; on `MAP: PARTIAL`, a fresh one as `--id mapper-2`.
- [ ] The written plan, then `python3 scripts/coordinator/session.py plan-areas <id>,<id>`; the owner agrees: [coordinator-hunt.md, steps 5 and 6](../agents/coordinator-hunt.md#steps-5-and-6).

## 3 Hunt

- [ ] One read-only worktree at the pin for all Hunters: [One reading copy](../agents/coordinator-hunt.md#one-reading-copy-for-all-hunters).
- [ ] Per method and area: `python3 scripts/loop.py run-role hunter --run <run id> --id <method>-<area> --prompt-file <file>`.
- [ ] Then `python3 scripts/manifest.py role-end hunter --id <method>-<area> --budget-minutes <budget>`; a `WARN:` line means restart it once.
- [ ] `python3 scripts/manifest.py coverage`, `python3 scripts/manifest.py leads --count`.
- [ ] `python3 scripts/save_reads.py --run <run id> --only searches --searches-for hunt`.

## 4 Prove

- [ ] `python3 scripts/loop.py run-role decider --run <run id> --id decider-prove --prompt-file <file>`: [coordinator.md, step 7](../agents/coordinator.md#steps).

## 5 Class and route

- [ ] Per item: `python3 ledger/ledger.py rate-source "$ROOT/state/runs/<run id>/items/<id>"`, or [Raters without the script](../agents/coordinator.md#raters-without-the-script).
- [ ] The private test before any route: [process.md, section 4.5](process.md#45-class-and-route).
- [ ] `python3 scripts/loop.py run-role decider --run <run id> --id decider-route --prompt-file <file>`.

## 6 Fix and check

- [ ] `python3 scripts/save_reads.py --run <run id>`, and an empty `runs/<run id>/AC-CLAIMS.md`.
- [ ] `python3 scripts/loop.py run-role fixer --run <run id> --id fix-<item id> --prompt-file <file>`: `READY-FOR-ADVERSARY`, or one stop file.
- [ ] `python3 -I gates/presync_check.py --worktree <worktree> --state <item>/STATE.json`.
- [ ] On the exact head: `run-role adversary`, `run-role reviewer`, `run-role maintainer-pass`, each with `--run <run id>` and its own `--id`.
- [ ] A block: one `REMEDY-<k>.md`, `run-role repair`, then all three checks again: [coordinator-fix.md](../agents/coordinator-fix.md#what-starts-a-repair).
## 7 Publish: the dry run only

- [ ] After `eval "$(python3 scripts/loopenv.py export)"`: `python3 -I gates/prepost_check.py --worktree <worktree> --title-file <item>/pr-title.txt --body-file <item>/pr-body.md --github-dir <run folder>/github`.
- [ ] `python3 -I publisher/new_pr.py "$ROOT/state/runs/<run id>/items/<id>" --gates-20261104`: no `REFUSED:` line. Never `--go` or `--ci` here.

## 8 Learn, and close the run

- [ ] `python3 -I gates/papercuts.py "$ROOT/state/runs/<run id>"`, `python3 scripts/manifest.py leads --count`, `python3 scripts/manifest.py check`.
- [ ] `python3 scripts/coach/items.py open coordinator`, and a reply to each item.
- [ ] `runs/<run id>/sweep/LEADS.md`: [Leads for the Sweep](../agents/coordinator-publish.md#leads-for-the-sweep).
- [ ] `python3 scripts/coordinator/session.py pass-done <run id>`, then `python3 scripts/coach/watch.py end coordinator --id <run id>`.
- [ ] `python3 scripts/coach/watch.py status` prints `cooldown`.
- [ ] Wait for `runs/<run id>/coach/REPORT-<k>.md`, then `python3 scripts/manifest.py end --state <state> --coach-report REPORT-<k>.md`.
- [ ] The owner approves or refuses each of the Coach's proposals: [process.md, section 4.8](process.md#48-learn).

## Then publish: only on the owner's go, never in a first run

- [ ] Read [enforced.md](enforced.md) and [coordinator-publish.md](../agents/coordinator-publish.md) in full.
- [ ] The owner's go for this run is in `$STATE_DIR/owner-talk.jsonl`: [Publishing](../agents/coordinator-publish.md#publishing), point 1.
- [ ] `python3 -I publisher/new_pr.py <item folder> --gates-20261104 --go`, then `python3 scripts/loop.py record-pr <run id> <number>`: points 5 and 6.
- [ ] `python3 -I publisher/new_pr.py <item folder> --gates-20261104 --ci`, then the ready line: points 7 and 8.
