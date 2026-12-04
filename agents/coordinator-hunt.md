# Coordinator: map and hunt

This page is part of the [Coordinator prompt](coordinator.md). Read it in full before step 5 of a run that maps
or hunts. A run that does neither (a Fix run on items already routed, follow-up on open pull requests) does
not need it. Every rule on the Coordinator page still binds here, and "What you may not do" there comes first.

It was split from the Coordinator page so that page is shorter to act from. Why: both dry-run Coordinators read
all 1,200 lines of the one page before their first step.

Repository facts come from the repo profile, `$RUN/REPO-PROFILE.md`.

## Steps 5 and 6

5. **Map** (runs that include it). Before the Mapper starts, save its reads
   ([GitHub reads for signed-out roles](coordinator.md#github-reads-for-signed-out-roles)): `open-prs.json`, and, where the
   profile's safe list is a refactor ledger, one `pr/<n>.json` for every pull request number the ledger cites.
   On the roadmap repository those are the numbers in the `pr` column of the `.csv` files under
   `docs/untangle/leads/` and `docs/untangle/state-leads/` at `$PIN`:
   `python3 $KIT/scripts/save_reads.py --run <run id> --pin $PIN --ledger-csv 'docs/untangle/leads/*.csv' --ledger-csv 'docs/untangle/state-leads/*.csv'`.
   The Mapper runs signed out and cannot ask GitHub for them. On a repository with no remote (`NO_FETCH=1`)
   the script reads nothing, `--ledger-csv` included, and no `pr/<n>.json` exists: say in the Mapper's
   prompt file that a ledger row which cites a pull request is judged from the row and the git history at
   the pin. Then start the Mapper. If it says a list may be cut short, save it again and start it again
   fresh.
   **The Mapper's prompt file** names, beside the placeholders: the session's start scope, word for word,
   with whose words they are (the plan does not exist yet, so name no areas and no methods, and say so);
   where the saved reads are; and the budget in minutes of wall time. Do not tell it to write `MAP: PARTIAL`
   when it cannot finish every file: its own page says when a map is partial, and that is at the end of
   the budget or on a missing input, never before.
   Read the first line of `$RUN/map/MAP.md`: `MAP: BUILT` lets the plan be written, after the two checks
   below. `MAP: PARTIAL` means the
   map could not be finished: read what it names in `MAP.md` and `map/NOTES.md`, fix the input (none to fix
   when the Mapper's context ran out), and start a
   fresh Mapper under the id `mapper-2` (then `mapper-3`), which starts from those notes. Record the first
   one with `manifest.py role-end mapper --id mapper --status truncated --budget-minutes <n>`. Never plan
   or hunt on a partial map.
   Why: in the third dry run the first Mapper ended `MAP: PARTIAL` after 6 of its 30 minutes. Its prompt
   file had told it to write PARTIAL rather than guess when it could not finish every file, the start scope
   named what the code does and not where it is, and the Mapper sorted 42 files out by their header
   comments. A second Mapper read the six doubtful files whole and built the map in under 4 minutes.
   **Two checks on a built map, beyond its first line.** Read its `READ:` line (`<n> of <n> safe files read
   whole`) and the `read whole <n> of <m>` at the end of each area's line.
   - Where some safe files were not read whole and the Mapper ended with more than a fifth of its budget left
     (`wall_minutes` of its manifest entry against the budget of its prompt file), the map is unfinished, by
     the Mapper's own rule ([mapper.md](mapper.md#the-budget-and-when-a-map-is-partial)): handle it as
     `MAP: PARTIAL`.
   - Plan only on an area whose safe files were all read whole (`read whole <m> of <m>`). Name any other area
     in the plan as not mapped, and start `mapper-2` on its files where the run's time allows.
   A `MAP.md` with no `READ:` line is counted from `map/NOTES.md`. Where the notes do not say which files were
   read whole, no area of it is planned on.
   Why: in cold-start run R20261203-1 the map said `MAP: BUILT` with 49 of 154 safe files read whole, at 11
   of 25 minutes, and only the first line was checked.
   The safe-list script is not built: the Mapper builds the safe list by hand, by the rule in the profile's
   field 8.
   *Done when* `$RUN/map/MAP.md` starts `MAP: BUILT`, it passed the two checks, and every area the plan will
   name was read whole.
6. **Plan the run in writing, then Hunt.** The plan comes after the map, because its areas and methods are
   read from the map. It names the run kinds; the areas, by their ids in `$RUN/map/areas.json`, with one
   reason each; the method for each area, by the shapes of its files; the budget; the most fixers at once; and
   what is left out. Every area of the map that the plan does not hunt is named as not looked at. The plan
   stays inside the session's start scope and never widens it.
   **Which areas first, when the start scope does not narrow them.** Rank by the harm a defect there can do to
   a person first, then by reach ([Order](coordinator.md#order-harm-first), where the rule is written).
   **Each Hunter gets a file list it can read.** Size every list from the card's cost per file
   ([The Hunter's task file](#the-hunters-task-file), the budget slot). An area whose files do not fit one
   Hunter's budget is split into parts, each its own Hunter, and never handed whole to one Hunter that cannot
   read it.
   **A Hunter given fewer than all of an area's files is a part**, whatever the reason: a split for the budget,
   or a subset you chose. Its id is `<method>-<area>-part<n>`, and the plan names the area's other files, as
   another part or as not looked at ([The parts of a split area](#the-hunters-id-and-folder)).
   Why: in cold-start run R20261203-1 a Hunter given 4 of an area's 6 files under the plain `<method>-<area>`
   id marked the other 2 as not read and ended `truncated` on a full job, and the run's one restart went to them.
   **The Hunt budget keeps a restart reserve: one restart for every three Hunters, rounded up** (one for 1 to
   3 Hunters, two for 4 to 6). Add the Hunters' budgets, then add the largest one once for each restart in
   the reserve, and plan the Hunt stage at that sum. A Hunter that is cut short is restarted once where the
   budget allows ([Honest coverage](coordinator.md#honest-coverage)), and a plan with no room makes "where the
   budget allows" always no. A Hunter sized to fit its budget should rarely need its restart; a reserve that is
   used up in a run says the sizing was wrong, and the report says so. Where the plan caps the Hunters, write
   whether the cap counts starts or areas, and leave the reserve's starts free under a cap on starts. Where
   the run's time cannot hold the reserve, hunt one area fewer and name it as not looked at: do not give the
   reserve away. Write the reserve in the plan as its own line, and say in the report how much of it was used
   (Austin decided 2026-12-02 that the plan keeps room for a restart; the size of the reserve is from dry run
   R20261202-1).
   Why: in the second and third dry runs four Hunters ended `truncated` or `out_of_budget` and none was
   restarted, for the time budget, and in the third two of three areas stayed not looked at. In dry run
   R20261202-1 two of five Hunters stopped themselves at 53% and 72% of their budgets with 66 and 160 files to
   read, the one restart went to the first, and the second area stayed not looked at.
   Record the areas with `session.py plan-areas <id>,<id>,<id> [--exclude <ids>] [--agreed "<the plan in plain words>"]`
   (the ids with commas between them, or with spaces),
   and put the plan in the manifest's `options`. In manual mode the owner agrees to the written plan before
   the first Hunter starts. On a relayed approval the plan is logged as a `proposal`, it keeps to the words of
   the approval, and your choice of areas goes into `QUESTIONS-FOR-OWNER.md`. In automated mode the plan
   follows [coordinator-automated.md](coordinator-automated.md).
   Why: in both dry runs this page asked for the plan before the map, and the Coordinator wrote one area,
   "the whole site", and chose the Hunters afterwards.
   **Which checklist skills.** Before the first checklist-audit Hunter, record the run's skills:
   `python3 $KIT/scripts/loop.py hunt-skills --run <run id>`, with `--skills <names>` where the owner named
   skills for this run in his words ("use FMSM instead of Trail of Bits"): his words for the run win over the
   setting `HUNT_SKILLS`. Log his words, and copy the line it prints into the plan. A `MISSING:` line names a skill
   that is not set up here: tell the owner, and plan no Hunter on it. Plan each checklist-audit Hunter on the first
   skill of the list that fits the area's shapes, and name in the plan the skills left out. The manifest's `roles`
   then say which skill each Hunter ran (`dispatch.json`, `skill`).
   Why: the owner asked on 2026-12-03 to be able to swap the Hunters' skills, and a run must say which ran.
   Then prepare the Hunters' reading copy, once for all of them
   ([One reading copy for all Hunters](#one-reading-copy-for-all-hunters)), give every Mapper lead to a
   Hunter, or a public lead outside the start scope to `$RUN/sweep/LEADS.md` ([Leads](#leads)), and start one fresh Hunter per method and area,
   each with only the areas the plan gives it, each with the `--id` `<method>-<area>` (`<method>-<area>-part<n>`
   for a part) and a full task file
   ([The Hunter's task file](#the-hunters-task-file)). Hunters may run side by side. See
   [Honest coverage](coordinator.md#honest-coverage).
   Record each Hunter with `manifest.py role-start hunter --id <method>-<area>` right before it starts and
   `manifest.py role-end hunter --id <method>-<area> --budget-minutes <the budget in its task file>` when it
   returns: the script reads the Hunter's own status from `run_status` in its `run.json`, and prints a line
   that starts `WARN:` for a Hunter that stopped early on less than 80% of its budget
   ([Honest coverage](coordinator.md#honest-coverage)). When the last Hunter has returned, run, in this order:
   1. `python3 $KIT/scripts/manifest.py coverage`. It marks the rows of `$RUN/map/coverage.json` that a full
      run covers, from each `run.json`: the files read N of M, the bounds, the pin. A run that was not full
      leaves its row as it was, and the output names it. A restart is read with the run it replaced, and the
      parts of a split area together: the row is a look only when they cover the area's files, and a line
      that names the files missing is copied into the run log. Where a Hunter ran on an area the map gave no row for
      that method, the script adds the row and says so: copy that line into the run log. Run it again after
      the Decider's `route` pass, when a row can become `finding`.
   2. `python3 $KIT/scripts/manifest.py leads --count` ([Leads](#leads)).
   3. `python3 $KIT/scripts/save_reads.py --run <run id> --only searches --searches-for hunt` (add
      `--searches-for hunt-superseded` when that folder exists), so the Decider
      has an issue search for every candidate before its `prove` pass
      ([GitHub reads](coordinator.md#github-reads-for-signed-out-roles)). A candidate it prints under
      `held for the owner:` cites a file with a `Boundary` part and gets no search while the owner's guard
      on released items runs: copy the line into the run log, tell the Decider's prompt file which ids are
      held, and do not pass phrases about them.

   Why: in the first run on the roadmap repository all 116 coverage rows still read `not-looked-at` after
   three full Hunter runs, the manifest said 0 leads in after 6 were resolved, and no search was saved.
   *Done when* the plan is in the manifest and, in manual mode, agreed; every Hunter has a recorded status;
   each `$RUN/hunt/<method>-<area>/` holds a `run.json`; the coverage table has one of the three states for
   every area and method the plan names; every Mapper lead has an outcome or is listed as open; and
   `$RUN/github/searches/INDEX.json` exists (with no remote: it does not, by fact).

## The rules

### The Hunter's id and folder

For the role `hunter` the launcher makes a private
folder outside `$STATE_DIR`, puts a copy of the known list in it, and replaces the words `$OUT` and `$KNOWN` in
the prompt file with that folder and that copy. When the Hunter exits, the launcher moves the folder to
`$RUN/hunt/<id>/` and prints that path, in its output and in the role's log. The Hunter's final reply names
the private folder, which is gone after the move: read `$RUN/hunt/<id>/`.
Why: in cold-start run R20261203-1 each Hunter's reply named a temp folder that no longer existed. So the id is always `<method>-<area>`: the card's file name without `.md`, a hyphen, and the
area id from the map. Every reader (the Decider, the next Mapper, the Coach) looks in
`$RUN/hunt/<method>-<area>/`. The launcher refuses to start a Hunter whose folder already holds output.
To start a Hunter again after a failed run, first move its folder to `$RUN/hunt-superseded/<id>-attempt<n>/`,
and move its prompt file `$RUN/prompts/<id>.md` into that folder with it. Then write the restart's prompt file
and start it under the same id. The restart appends to the same log, `$RUN/logs/hunter-<id>.log`.
Why: in cold-start run R20261203-1 the restart's prompt file overwrote the first run's, and the Coach found the
first task file lost. The failed run keeps its own status in the manifest, and it is not a look by
itself. Two things still read that folder:
- **Its candidates reach the Decider.** Name the folder in the Decider's prompt file beside `$RUN/hunt/`
  ([decider.md](decider.md#what-you-are-given)), and add `--searches-for hunt-superseded` when you save the
  searches (step 6). A candidate a Hunter wrote is never lost because its run was cut short.
  Why: in dry run R20261202-1 the only run cut short and started again had written 3 real candidates, and all 3
  became proved items only because the Coordinator named the folder by hand.
- **`manifest.py coverage` reads its `files` list with the restart's.** A run cut short and its restart on
  the files it did not reach are a look only when, together, they cover the area. The restart's task file
  says which files it takes over, and its first candidate number (the slot "Candidate ids").
**The parts of a split area** are started under `<method>-<area>-part<n>`, with `$AREA` still the map's area
id, and each part's file list is its own. `manifest.py coverage` marks the area looked at only when every
part's run is full and the parts together cover the area's files.
One card has no map area. The area of clock-shift is the test suite: its `--id` is `clock-shift-test-suite`,
its `$AREA` is `test-suite`, and its file list is the test files the profile's field 5 names, not a list from
`areas.json`. Where field 5 makes the full suite CI-only, the list is the test files of the folders that hold the
plan's areas, in harm order, cut to the budget by the card's cost per file
([clock-shift.md](methods/clock-shift.md#two-uses)). The safe list does not apply to that list: the suite is run, not changed, and its coverage row
is `test-suite` under clock-shift, apart from the map's areas
([clock-shift.md](methods/clock-shift.md#what-your-task-names)).
Why: a Hunter never overwrites another run, and a folder under any other name is read by nobody. In the
2026-12-01 dry run on a static site a stopped Hunter could not be started again until its folder was moved,
and no page named where.

### One reading copy for all Hunters

Before the first Hunter starts, you prepare one read-only worktree with the dependencies installed, and every
Hunter of the run reads from it:

1. Cut it at the pin, with an absolute path:
   `git -C <clone> worktree add --detach $ROOT/worktrees/hunt-<run id> $PIN`.
2. Install by the profile's field 6 recipe, inside it (on the roadmap repository
   `npm ci --ignore-scripts --no-audit --no-fund`, with CI's Node first on `PATH`).
3. Run the profile's one small test there, send the command and its output to
   `$RUN/logs/harness-self-test.log`, and write its line in `$RUN/instruments.md`
   ([Instruments and the harness](coordinator.md#instruments-and-the-harness)).
4. Name the path in every Hunter's task file, in the slot "The reading copy".

A Hunter reads there and changes no file in it. To run a test, and for anything that changes a file, it
makes its own scratch copy as a plain copy of this folder, installed dependencies included
([hunter.md](hunter.md#your-workspace)). No Hunter cuts a worktree or installs dependencies of its
own. When the last Hunter has returned, check `git -C <that worktree> status --porcelain` prints nothing. If
it prints a line, a Hunter wrote in the shared copy: tell the owner, and count no result of that Hunt until
you know which.
Why: in every dry run so far each Hunter cut its own worktree, and each one that ran tests installed the
repository's dependencies itself, inside its own budget. In the third dry run that install took seconds, and
it was not what cut two of three Hunters short (their budgets and their own early stops were:
[The Hunter's task file](#the-hunters-task-file)). It is still setup paid once per Hunter for nothing, it
grows with the repository, and a copy you prepared is one the harness self-test has covered.

### The Hunter's task file

A Hunter's prompt file gives `$METHOD` (the card's file name without `.md`) and `$AREA` (the area id), and
keeps the words `$OUT` and `$KNOWN` as they are: the launcher fills those two. It also holds the slots below.
Each method card says, under "What your task names", which slots it needs. Where a card needs a slot and you
cannot fill it, do not start that Hunter: record the method as not run for that area, with the reason.

| Slot | What you write |
|---|---|
| The method card | Its path, `$KIT/agents/methods/$METHOD.md` |
| The reading copy | The path of the one worktree you prepared for every Hunter of this run, with dependencies installed ([One reading copy for all Hunters](#one-reading-copy-for-all-hunters)), and the words "read here, change nothing here, copy it to run a test or change a file" |
| The area and its files | The area id and its file list, copied from `$RUN/map/areas.json`, each file with its shapes and their `lines`. For a file with a `Boundary` part, the range is what tells the Hunter which candidates are private ([hunter.md](hunter.md#private-candidates)). Where `loop.env` sets `PRIVATE_BY_FILE=1`, add the line `PRIVATE_BY_FILE=1: every candidate that cites a file with a Boundary part is private` |
| The leads for that area | Each line of the Mapper's lead file whose file is in the area ([Leads](#leads)), or "none". A private lead is named only by its line number in `$RUN/map/private/LEADS.md` |
| The trigger | For a method that runs only on a trigger: which trigger fired, and the fact that shows it. The unwritten-rules sweep may also run with no trigger on a plan area never swept, as a trial (Austin decided 2026-12-02): check that no `run.json` of that method in this state folder with the status `ok` or `empty_valid` covers the area's files, write the trigger as `none: never swept (trial)` with that fact, and say so in the plan ([the card](methods/unwritten-rules.md#a-sweep-with-no-trigger-on-an-area-never-swept)). An area swept before reruns only on a trigger. If the Coach's count puts the trial under its bar (1 proved bug of its own per 2 such sweeps), start that card on a trigger only. For siblings: the fixed item, with the copies its card asks for |
| The lens or lenses | For break-it: named by you from the shapes of the area's files, using the card's lens table |
| The skill | For the checklist-audit card only: one line `Skill: <name>`, the name from [the card's table](methods/checklist-audit.md#choosing-the-skills-one-line), one of the skills of this run's list (`$RUN/hunt-skills.json`), and the skill's source and pin. `run-role` refuses the Hunter when the line names a skill off the list or not set up here. One skill per Hunter: a second skill on the same area is a second Hunter, with the id `checklist-audit-<area>-<skill>` |
| The tools | Each tool the card names and whether it exists here, from the profile's field 11. For a missing tool: what to do instead. Where the method cannot run without it, the Hunter is not started. A tool that has to be installed (a property-testing library) is installed by you, before the Hunter starts, under `$ROOT/tools/<name>/`, pinned to an exact version, with install scripts off, and never into the repository. Write the path and the version here, in the profile's field 11 and in `METHOD_TOOLS` |
| The budget | Wall time in minutes, and turns where the runtime counts them. Size the file list and the budget together from the card's section "Cost per file", before you write either: the card's fixed part plus the files times the cost per file must fit in three quarters of the budget, which leaves a quarter as margin. For test-strength, the cost per file is the time cap of one mutation run plus the reading. A card that gives no measured cost yet: take 1.5 minutes per file, the highest measured, and say so in the plan. An area whose files do not fit: split it into parts of whole files, each part a Hunter of its own (`<method>-<area>-part<n>`), ordered by the harm rank, and give every part the same budget; or, where the plan's time cannot hold every part, hunt the first parts and name the rest as not looked at. Never hand one Hunter a list larger than its budget holds: it would stop early or end `out_of_budget`, and the area would stay not looked at all the same. Say in the same slot: "Read the clock when you start and before you stop for time. Stop for the budget only when less than a tenth of it is left" |
| Candidate ids | The prefix and the first number. Normally `<method>-<area>-1`. For a part of a split area, `<method>-<area>-part<n>-1`. For a restart, the first run's prefix and one more than the highest number the run in `hunt-superseded/` used, so no two candidates share an id ([hunter.md](hunter.md#the-output)) |

Why: in the 2026-12-01 dry run on a static site two of seven Hunter runs were shaped by a missing slot. One
stopped after a minute because no trigger was named, and two chose their own lenses. In the third dry run a
test-strength Hunter was given 7 files, a 6-minute cap per mutation run and a 20-minute budget, which no order
of work could fit. In dry run R20261202-1 an unwritten-rules Hunter was given 66 files in 30 minutes and a
break-it Hunter 160 files in 35 minutes: both stopped themselves early, and the second judged its list needed 3
to 4 hours.

### Leads

A lead is something a role noticed and did not prove. No lead ends without an outcome.

**A Mapper lead goes to a Hunter in the same run,** unless its file is outside the session's start scope
(below). The Mapper writes one line per lead, with the file, the
line and why it looks wrong, in `$RUN/map/LEADS.md` (public) or `$RUN/map/private/LEADS.md`
(security-flavoured). It proves nothing. Before the first Hunter starts:

- Copy each lead line into the task file word for word, never in your own words.
  Why: in the first run on the roadmap repository one lead was reworded on its way to the Hunter and lost one
  of its two cases.
- Add each lead to the task file of the Hunter whose area holds the file. Go by the file, not by the area the
  lead line names: where the line names an area that is not in `areas.json`, or another area than the one
  that holds the file, the file's area in `areas.json` decides, and the task file says so.
  Why: in the second dry run one lead named an area that did not exist, and its file sat in another.
- Where no Hunter is planned for that area, start one extra Hunter with the `--id` `leads-<area>`, under the
  method that fits the file's shape, with those leads in its task file. It checks the leads only, and its
  folder is `$RUN/hunt/leads-<area>/`. It is not a look at the area: coverage keeps its state.
  Where no card can run on the lead's file on this machine (a language with no runner here, a device or a
  simulator that is missing), still start it, under the card whose shape fits, with the line "no card can run
  on this file here: read the code and its tests, run nothing, and say so in bounds" in its task file.
  Why: in dry run R20261202-1 the one lead was in Swift step-order code, no card could run on Swift on that
  machine, and the page did not say what to start.
- **A public lead outside the session's start scope goes to no Hunter.** Where the area that holds its file
  (by `areas.json`) is outside the start scope, copy the lead line into `$RUN/sweep/LEADS.md` before the first
  Hunter starts, with its `file:line` and the words `outside scope`. `manifest.py leads --count` counts it as
  resolved and lists it under `outside_scope`, so it does not make the run partial. Name each one in the
  report, so the owner can aim a later run at it. A lead in an area inside the start scope that the plan does
  not hunt still gets a `leads-<area>` Hunter, and a private lead is never sent to the Sweep this way: it goes
  to a Hunter or stays open.
  Why: in cold-start run R20261203-1 a one-area start scope with a cap of three Hunters left three Mapper leads
  in other areas with no Hunter allowed, and the run closed `partial` for them.
- A private lead is passed only as its line number in the private file, and the task file says to treat it as
  private from the first line.
- A lead in a file that is off the safe list goes to no Hunter. Its outcome is `blocked`, with the safe
  list's reason.

A Hunter ends each lead as a candidate, or as a "looked wrong and is fine" line with the reason
([hunter.md](hunter.md#leads-from-the-mapper)). After Hunt and again at close (step 17), run
`manifest.py leads --count`: it counts the leads in (the lines of the two lead files) and the leads resolved
(`blocked`, a `candidate` or `fine` outcome in a Hunter's `run.json`, or an `outside scope` line in
`$RUN/sweep/LEADS.md`), lists each open public lead by its
file and line and the private ones as a count, and writes all three in the manifest. A lead with no outcome makes the run `partial`, and `left` names it, a private one by number
only.
Why: in the 2026-12-01 dry run on a static site the Mapper wrote down
a real fault it saw while mapping. No Hunter was given it, and it was a planted defect the run then missed.

**Every other lead is collected for the Sweep,** into `$RUN/sweep/LEADS.md`, at step 16 and also in a run
that ends before the Sweep ([coordinator-publish.md](coordinator-publish.md#leads-for-the-sweep)). A lead
nobody collects is a finding the loop made and then lost.
