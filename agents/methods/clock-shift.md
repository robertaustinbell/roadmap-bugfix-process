# Method: clock-shift

Read with [hunter.md](../hunter.md). Standing: **member (script, weekly)**.

## What it checks the code against

The same tests on a later date. A test or the code under it that reads the real clock can pass today and fail
on a later day, at a month end or at a year end. The script moves Node's clock forward, reruns the tests, and
finds the first day each new failure appears.

## Shapes it fits

Dated. The weekly scan runs over the whole test suite, so its area is the suite, not one map area. The
Coordinator starts it under the id `clock-shift-test-suite`, with `$AREA` set to `test-suite`.

## Two uses

| Use | Who runs it | Command |
|---|---|---|
| Per fix | The Fixer and the Adversary, on new and changed test files ([fixer.md](../fixer.md#clock-shift)). Not a Hunter | `python3 -I $KIT/gates/timeshift/timeshift.py --worktree <worktree> --edges <test files>` |
| Weekly scan | You | `python3 -I $KIT/gates/timeshift/timeshift.py --worktree <scratch copy> --suite --days 45 --report $OUT/timeshift.md` |
| Weekly scan on a file list | You, where the repository runs its full suite in CI only | `python3 -I $KIT/gates/timeshift/timeshift.py --worktree <scratch copy> --days 45 --report $OUT/timeshift.md <the files of your task>` |

This card is the weekly scan. A schedule only queues it: it runs when the owner's session allows (process rule 4).

**Where the full suite is CI-only** (the profile's field 5 says a role never runs it, as on the roadmap
repository), the Coordinator gives you a file list and you run the file-list form above, never `--suite`. The
list is the test files of the folders that hold the plan's areas, in the plan's harm order, the dated files the
map marks first, cut to what the card's cost per file lets your budget hold; a file the profile says is not a
local gate is left out. Both forms skip the known artifacts in `known.json` and write the report after every
pass, so a run you have to stop still leaves what it measured.
Why: in dry run R20261202-1 the card named only `--suite`, the repository makes the full suite CI-only, and no
page said which files to give; with a file list the script then ignored `--days` and `known.json` and wrote no
report before the run was stopped. The script was changed the same day.

## What your task names

Every task file gives the method card, the area and its files, the leads for the area (or "none"), the tools and whether each exists here, and the budget ([the slots](../coordinator-hunt.md#the-hunters-task-file)). The area is the test suite: the file list in
your task is the test files the profile's field 5 names, with the dated files the map points at marked. No
test file is on the map's safe list, because tests are not production code, and that is not a map error for
this card: you run the suite and change nothing. Your coverage row is `test-suite` under clock-shift, and
`files_read` counts test files. A dated failure you trace into production code is written with that file's
map area, and the Decider checks that file against the safe list.
Why: in the second dry run the Hunter reported the missing safe-list entries as a map error, and the
Coordinator had no area id to give.
This card also needs to know **which test runner the repository uses**, from the profile's fields 5 and 11. `timeshift.py` runs vitest and shifts Node's clock,
and nothing else. On a repository with another runner it stops with "vitest wrote no JSON report at shift 0".
There your task says one of two things up front: the clock shifter to use for that runner, which you prove on
a planted dated test and a frozen control before you count anything; or that the method is not started.
Why: in the 2026-12-01 dry run on a static site the script could not run on a Python test suite and said so
only by failing. The Hunter built its own shifter and proved it on a plant.

## Tools and pins

- The script is `$KIT/gates/timeshift/timeshift.py`, with `shift.mjs` and `known.json` beside it. Its pin is the
  kit's commit: record it.
- `NODE22_BIN` is the Node 22 executable (default: `node` on `PATH`).
- The worktree and the report path must be inside `$ROOT`, `$SCRATCH` or the system temp folder, or the script
  refuses. Use a scratch copy with `npm ci --ignore-scripts` done.
- It runs only the repo's test runner. It shifts only Node's `Date`.

## Procedure

1. Plant the violation (below).
2. Run the weekly command your task names (the suite, or the file list). `--days` is how far forward the tests
   are shifted; the script's default is 45.
   If your budget allows, run it again with `--edges` added, which also tries the moments either side of each
   month and year end in the next year. `--edges` runs the files once per moment: give it the dated test
   files only, and a time limit that fits your budget. A pass you cut short is `truncated`, with the moments
   not tried named.
   A test that reads the clock twice can also fail in the second a day, a month or a year turns. `--edges`
   tries the moments either side of a turn, not the turn itself: where a test reads the clock more than once,
   say so as a candidate from reading the code, or prove it with a shifter of your own that straddles the
   turn.
   Why: a whole-day shift lands on the same time of day as now. A control row in one batch failed from 10:00 UTC
   every 31 December, which only a run at that moment shows.
3. Read the report. It gives the count failing with no shift (not counted), new failures per shift, how many
   were skipped as known artifacts, and each dated failure with the first day it fails.
4. For each dated failure, open the test and the code and **say which one is dated**: the test (it builds its
   expected value from a fixed date, or reads the real clock where it should freeze it) or the code (it
   computes something wrong after that day). Retell it in the code's words before you write it down.
5. Check each against the known list by test name (hunter.md, step 6). A dated test that an open fix already
   repairs is known, not new.

## What counts as a candidate, and what never does

Counts: a dated failure you have traced to a line. If the test is dated, it is a tests-only candidate
(`bug_class`: `dated test`), and `smallest_test` says how the test should fix its clock. If the code is dated,
it is an ordinary candidate with the story line that states the right behaviour. Say the first failing day in
`trigger`: "runs on or after <date>".

Never counts:

- A test already failing with no shift. That is a state of the suite: report the count and the names in
  `run.json`, as a lead. The script's report lists each one on a line that starts `- shift 0:`.
- A failure in a file listed in `known.json`. Those tests keep real time from outside Node's `Date` (test
  certificates made by a command-line tool, file modification times, a shell script, process ids), so they fail
  falsely under a shifted clock.
- "The run wrote no report." That is `could_not_run`, and the run's status is `error`.

## Planting a violation

In the scratch copy add two small test files. One asserts that the current year equals this year, read from the
real clock: the script must report it as dated, with the first failing day on 1 January. One freezes its clock
and asserts the same: the script must not report it. Run the per-fix command on those two files, record both
results, then delete them before the suite run.

## Cost per file

About 0.04 minutes per test file for the two passes (no shift, then the shift), plus about 15 minutes for the
plant, a look at each new failure and a capped `--edges` pass. The Coordinator sizes your file list from it
([the budget slot](../coordinator-hunt.md#the-hunters-task-file)).
Where the numbers come from: dry run R20261202-1 on the roadmap repository. 438 test files, two passes of about
8 minutes each with 7 workers while other roles held the machine (load average 90 to 120), and 31 minutes for
the whole run. On a quiet machine a pass is faster; the figure is the slow case.

## Bounds and coverage

Record in `run.json`: the shift in days; whether `--edges` ran and how many moments it tried; the count failing
at no shift; the count skipped as known artifacts; the test files in the suite run.

State these limits in `not_assessed` every time:

- Only Node's `Date` is shifted. A clock read any other way is not moved. With a shifter of your own for
  another runner, name each clock call it moves: in Python `date.today()` and `datetime.now()` are replaced
  one by one, because the built-in types do not follow a patched `time.time()`.
- `known.json` matches by file, so a real dated failure inside one of those files is not reported.
- Swift tests are not run.
- A pass covers the shifts tried, from the day of the run. It says nothing about dates beyond them.

## Evidence so far

Two lab tests that fail from 2027-01-01. Built after a dated test turned every open PR red. Source:
[process.md, section 4.3](../../docs/process.md#43-hunt). The per-fix use is on trial in the Fixer's prompt, and
the publisher does not yet require its log ([enforced.md](../../docs/enforced.md#fix-and-check)).
