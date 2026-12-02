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
   The Mapper runs signed out and cannot ask GitHub for them. Then start the Mapper. If it says a list may be
   cut short, save it again and start it again fresh.
   Read the first line of `$RUN/map/MAP.md`: `MAP: BUILT` lets the plan be written. `MAP: PARTIAL` means the
   map could not be finished: read what it names, fix the input, and start a fresh Mapper. Never plan or hunt
   on a partial map.
   The safe-list script is not built: the Mapper builds the safe list by hand, by the rule in the profile's
   field 8.
   *Done when* `$RUN/map/MAP.md` starts `MAP: BUILT`.
6. **Plan the run in writing, then Hunt.** The plan comes after the map, because its areas and methods are
   read from the map. It names the run kinds; the areas, by their ids in `$RUN/map/areas.json`, with one
   reason each; the method for each area, by the shapes of its files; the budget; the most fixers at once; and
   what is left out. Every area of the map that the plan does not hunt is named as not looked at. The plan
   stays inside the session's start scope and never widens it. See [Order](coordinator.md#order-harm-first).
   Record the areas with `session.py plan-areas <area ids> [--exclude <ids>] [--agreed "<the plan in plain words>"]`,
   and put the plan in the manifest's `options`. In manual mode the owner agrees to the written plan before
   the first Hunter starts. On a relayed approval the plan is logged as a `proposal`, it keeps to the words of
   the approval, and your choice of areas goes into `QUESTIONS-FOR-OWNER.md`. In automated mode the plan
   follows [coordinator-automated.md](coordinator-automated.md).
   Why: in both dry runs this page asked for the plan before the map, and the Coordinator wrote one area,
   "the whole site", and chose the Hunters afterwards.
   Then give every Mapper lead to a Hunter ([Leads](#leads)), and start one fresh Hunter per method and area,
   each with only the areas the plan gives it, each with the `--id` `<method>-<area>` and a full task file
   ([The Hunter's task file](#the-hunters-task-file)). Hunters may run side by side. See
   [Honest coverage](coordinator.md#honest-coverage).
   Record each Hunter with `manifest.py role-start hunter --id <method>-<area>` right before it starts and
   `manifest.py role-end hunter --id <method>-<area>` when it returns: the script reads the Hunter's own
   status from `run_status` in its `run.json`. When the last Hunter has returned, run, in this order:
   1. `python3 $KIT/scripts/manifest.py coverage`. It marks the rows of `$RUN/map/coverage.json` that a full
      run covers, from each `run.json`: the files read N of M, the bounds, the pin. A run that was not full
      leaves its row as it was, and the output names it. Where a Hunter ran on an area the map gave no row for
      that method, the script adds the row and says so: copy that line into the run log. Run it again after
      the Decider's `route` pass, when a row can become `finding`.
   2. `python3 $KIT/scripts/manifest.py leads --count` ([Leads](#leads)).
   3. `python3 $KIT/scripts/save_reads.py --run <run id> --only searches --searches-for hunt`, so the Decider
      has an issue search for every candidate before its `prove` pass
      ([GitHub reads](coordinator.md#github-reads-for-signed-out-roles)).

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
`$RUN/hunt/<id>/`. So the id is always `<method>-<area>`: the card's file name without `.md`, a hyphen, and the
area id from the map. Every reader (the Decider, the next Mapper, the Coach) looks in
`$RUN/hunt/<method>-<area>/`. The launcher refuses to start a Hunter whose folder already holds output.
To start a Hunter again after a failed run, first move its folder to `$RUN/hunt-superseded/<id>-attempt<n>/`,
then start it under the same id. Nothing reads `hunt-superseded/` as a look, and the failed run keeps its own
status in the manifest.
One card has no map area. The area of clock-shift is the test suite: its `--id` is `clock-shift-test-suite`,
its `$AREA` is `test-suite`, and its file list is the test files the profile's field 5 names, not a list from
`areas.json`. The safe list does not apply to that list: the suite is run, not changed, and its coverage row
is `test-suite` under clock-shift, apart from the map's areas
([clock-shift.md](methods/clock-shift.md#what-your-task-names)).
Why: a Hunter never overwrites another run, and a folder under any other name is read by nobody. In the
2026-12-01 dry run on a static site a stopped Hunter could not be started again until its folder was moved,
and no page named where.

### The Hunter's task file

A Hunter's prompt file gives `$METHOD` (the card's file name without `.md`) and `$AREA` (the area id), and
keeps the words `$OUT` and `$KNOWN` as they are: the launcher fills those two. It also holds the slots below.
Each method card says, under "What your task names", which slots it needs. Where a card needs a slot and you
cannot fill it, do not start that Hunter: record the method as not run for that area, with the reason.

| Slot | What you write |
|---|---|
| The method card | Its path, `$KIT/agents/methods/$METHOD.md` |
| The area and its files | The area id and its file list, copied from `$RUN/map/areas.json` |
| The leads for that area | Each line of the Mapper's lead file whose file is in the area ([Leads](#leads)), or "none". A private lead is named only by its line number in `$RUN/map/private/LEADS.md` |
| The trigger | For a method that runs only on a trigger: which trigger fired, and the fact that shows it. For the unwritten-rules trigger "the file set is new" on a state folder with no sweep on record, write the trigger as `first sweep` and follow [the card](methods/unwritten-rules.md#a-first-sweep): at most the plan's areas, and say so in the plan. For siblings: the fixed item, with the copies its card asks for |
| The lens or lenses | For break-it: named by you from the shapes of the area's files, using the card's lens table |
| The tools | Each tool the card names and whether it exists here, from the profile's field 11. For a missing tool: what to do instead. Where the method cannot run without it, the Hunter is not started. A tool that has to be installed (a property-testing library) is installed by you, before the Hunter starts, under `$ROOT/tools/<name>/`, pinned to an exact version, with install scripts off, and never into the repository. Write the path and the version here, in the profile's field 11 and in `METHOD_TOOLS` |
| The budget | Wall time, and turns where the runtime counts them |

Why: in the 2026-12-01 dry run on a static site two of seven Hunter runs were shaped by a missing slot. One
stopped after a minute because no trigger was named, and two chose their own lenses.

### Leads

A lead is something a role noticed and did not prove. No lead ends without an outcome.

**A Mapper lead goes to a Hunter in the same run.** The Mapper writes one line per lead, with the file, the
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
- A private lead is passed only as its line number in the private file, and the task file says to treat it as
  private from the first line.
- A lead in a file that is off the safe list goes to no Hunter. Its outcome is `blocked`, with the safe
  list's reason.

A Hunter ends each lead as a candidate, or as a "looked wrong and is fine" line with the reason
([hunter.md](hunter.md#leads-from-the-mapper)). After Hunt and again at close (step 17), run
`manifest.py leads --count`: it counts the leads in (the lines of the two lead files) and the leads resolved
(`blocked`, or a `candidate` or `fine` outcome in a Hunter's `run.json`), lists each open public lead by its
file and line and the private ones as a count, and writes all three in the manifest. A lead with no outcome makes the run `partial`, and `left` names it, a private one by number
only.
Why: in the 2026-12-01 dry run on a static site the Mapper wrote down
a real fault it saw while mapping. No Hunter was given it, and it was a planted defect the run then missed.

**Every other lead is collected for the Sweep,** into `$RUN/sweep/LEADS.md`, at step 16 and also in a run
that ends before the Sweep ([coordinator-publish.md](coordinator-publish.md#leads-for-the-sweep)). A lead
nobody collects is a finding the loop made and then lost.
