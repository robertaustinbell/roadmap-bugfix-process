# Trial rows the owner approved

Rows for `$STATE_DIR/memory/trials.md` that the owner approved from a Coach proposal. They are not built by
`scripts/trials.py`, which builds a row only for a mark in a role prompt or a method card. The Coordinator copies
each block below that the state folder's file does not hold yet, by hand, word for word, heading included, and
logs the owner's approval ([coordinator.md](../agents/coordinator.md), step 2). `trials.py check` counts them as
rows by hand. A result is written on a row only on the owner's word.

Every count behind these bars had fewer than 10 cases when the bar was written.

## Approved 2026-12-02 by Austin: the bars the Coach proposed for the new scripts, as written

From the Coach's `TRIALS-PROPOSED.md` of the first run on the roadmap repository (its proposals 1, 2, 3, 4
and 7):

### Approved: papercuts.py collects every papercut
- approved: Austin, 2026-12-02
- script: gates/papercuts.py
- bar: the collected papercuts equal the Coach's count over the next 2 runs
- result: none yet

### Approved: the Coordinator is watched from its first step
- approved: Austin, 2026-12-02
- script: scripts/coordinator/session.py and scripts/coach/watch.py
- bar: the Coordinator's watch marker is within 5 seconds of `round-opened` in each of the next 3 runs
- result: none yet

### Approved: trials.py builds a row for every trial mark
- approved: Austin, 2026-12-02
- script: scripts/trials.py
- bar: 0 trial marks lack a row on the next 2 fresh state folders
- result: none yet

### Approved: a question item gets its issue draft
- approved: Austin, 2026-12-02
- script: scripts/save_reads.py (the saved searches a Question writer needs) and the Question writer's page
- bar: every question item's issue draft is built over the next 2 runs that route a question
- result: none yet

### Approved: run-log lines are timed by the clock
- approved: Austin, 2026-12-02
- script: scripts/runlog.py
- bar: 0 run-log lines are more than 2 minutes from the launcher's time over the next 2 runs
- result: none yet

From the Coach's `TRIALS-PROPOSED.md` of the third dry run (its proposals 1 to 4):

### Approved: no forbidden identity line in a commit
- approved: Austin, 2026-12-02
- script: gates/prepost_check.py check 14 and the launcher's attribution setting
- bar: over the next 10 fixes, 0 blocks and 0 holds for a forbidden identity line
- result: none yet

### Approved: a dry run with no remote needs no hand-written read
- approved: Austin, 2026-12-02
- script: scripts/save_reads.py, the gates and the publisher under NO_FETCH=1
- bar: on the next no-remote dry run, 0 holds or FAILs from a missing saved read, 0 `gh` calls and 1 item through the publisher's dry run
- result: none yet

### Approved: a missing Fixer file is seen before the checks
- approved: Austin, 2026-12-02
- script: gates/prepost_check.py (the WARN for a Fixer file the item folder lacks)
- bar: over the next 10 fixes, 0 checker notes on a missing Fixer file
- result: none yet

### Approved: an early stop is flagged and restarted
- approved: Austin, 2026-12-02
- script: scripts/manifest.py role-end --budget-minutes
- bar: over the next 2 runs, every early stop under 80% of budget flagged and restarted once where the plan allows
- result: none yet

## Approved 2026-12-04 by Austin: round 1 of the kit's self-run (R20261204-1)

Austin approved auto-apply for Coach proposals that add or tighten a check ("Yes auto apply") and approved
proposal 3 by name ("Ok do your recommendation"). From the Coach's `TRIALS-PROPOSED.md` of `R20261204-1`:

### Approved: surfaces.py marks title and commit subject [U]
- approved: Austin, 2026-12-04
- script: gates/surfaces.py
- bar: over 10 fixes, >=1 title or subject clause changed before round 1, and <1 in 5 fixes with a blocking title or subject finding; <=10 added minutes per fix
- result: none yet

### Approved: base-test removed-line WARN
- approved: Austin, 2026-12-04
- script: gates/prepost_check.py (check 15, WARN only)
- bar: over 10 fixes, 0 first-round blocks for an unannounced removed base-test line; <1 added minute
- result: none yet

### Approved: netloc.py test_*.py form
- approved: Austin, 2026-12-04
- script: gates/netloc.py
- bar: over 10 Python fixes, 0 blocks or papercuts for test lines counted as production; 0 worse calibration cases
- result: none yet

### Approved: kit-contracts test copies without .git
- approved: Austin, 2026-12-04
- script: tests/test_kit_contracts.py
- bar: over 5 fixes, 0 index changes after the full local check
- result: none yet
