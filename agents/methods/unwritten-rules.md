# Method: unwritten rules, the whole sweep

Read with [hunter.md](../hunter.md). Standing: **member, only on a trigger, or on an area never swept**.

## What it checks the code against

A rule the code relies on and never checks. An unwritten rule is something a function needs or promises that no
type, assert or test title states: the list is sorted, the day string is a real calendar day, the save never
returns before the value is stored, the two copies of a list match. You write down every such rule in your
files, then give each one a verdict a second person can rerun.

This is the whole sweep. The per-fix part (name the one rule the bug broke, and who else relies on it) is the
Fixer's, in [fixer.md](../fixer.md#the-broken-rule).

## Trigger

The sweep runs only when one of these holds, and your task says which:

- the file set is new;
- the file set has changed a lot since the pin of its last sweep;
- two fixes in one batch name the same broken rule.

Why: about 1 rule in 100 became a finding, so the sweep is too dear to run every pass. If your task names no
trigger and does not name the trial below, stop and say so in your final reply.

### A sweep with no trigger, on an area never swept

Trial (keep if the sweeps started this way give at least 1 proved bug of their own per 2 area sweeps; if they do not, the method is back to trigger-only): the sweep may run on any area of the plan that was never swept, with no trigger.
Austin decided 2026-12-02.

- **Never swept** means: no `run.json` of this method, in this state folder, with the status `ok` or
  `empty_valid`, covers the area's files. The Coordinator checks that fact and writes it in your task.
- **Only areas the written plan names.** The trial lifts the trigger, not the plan or the start scope.
- **Your task names the trigger as `none: never swept (trial)`,** with the fact behind it, and you copy both
  into `bounds`, so the next map and the Coach can count these sweeps apart from triggered ones.
- **A bug of its own** is a candidate of this sweep that the Decider proved and that no other method found
  in the same run. A lead you were handed and confirmed does not count.
- **The Coach counts** the area sweeps started this way and their proved bugs of their own, across runs, and
  reports the count from the second such sweep on. Below 1 per 2 sweeps, the Coordinator starts this card
  on a trigger only, from the next run, until the owner decides again.

An area that was swept before reruns only on one of the three triggers above.
What makes a file set "new" for the first trigger is still not decided
([open question 15](../../docs/open-questions.md#running-a-run)). On an area never swept the question does
not arise: name the trial, not "the file set is new".

Why: in the first run on the roadmap repository both sweeps were started on "the file set is new", read as
"never swept in this state folder", and the Coordinator logged that the trigger gated nothing. Those two
sweeps wrote 72 rules in 23 minutes of Hunter time and gave 4 candidates: 3 proved, each found by no other
method.

## What your task names

Every task file gives the method card, the area and its files, the leads for the area (or "none"), the tools and whether each exists here, and the budget ([the slots](../coordinator-hunt.md#the-hunters-task-file)). This card also needs:

- **The trigger:** which of the three above fired, and the fact that shows it (the file set's first commit,
  the count of commits since the last sweep's pin, or the two fixes), or `none: never swept (trial)`
  ([A sweep with no trigger](#a-sweep-with-no-trigger-on-an-area-never-swept)).
  Why: in the 2026-12-01 dry run on a static site the first unwritten-rules Hunter stopped after one minute
  because its task named no trigger, and no page told the Coordinator to name one.
- **The test runner and a property-testing library for this repository's language,** from the profile's
  fields 5 and 11. The library named below is the roadmap repository's.

## Shapes it fits

Value first. The pure core of a Step-order or Seen file (a reducer, a state machine, a parser, a guard) can be
swept too. Effect timing, the network, the DOM and the file system mostly do not fit: mark those rules open.

## Tools and pins

- The repo's own test runner, in a scratch copy.
- A property-testing library (fast-check) from an install outside the roadmap repo, pinned to an exact version.
  It is not a dependency of the repo and is never added to it. You do not install it. The Coordinator does,
  before it starts you, under `$ROOT/tools/fast-check/` with install scripts off, and your task names the path
  and the version. If your task names neither, the tool is missing: follow
  [hunter.md](../hunter.md#the-run-status).
  Why: in the first setup on the roadmap repository no page said where the install goes or who makes it.
- Optionally a proof assistant for integer, bit, boolean, enum or small-string logic, pinned, with no extra
  libraries downloaded. Prefer the cheapest tool that gives a real guarantee: not everything needs a proof.

Record every pin in `run.json`.

## Procedure

1. **Read every file in the area fully,** and the callers and tests you need to judge what is relied on.
2. **Write the rule ledger before you try to prove anything:** `$OUT/rules.md`, one line per rule with an id,
   the file and lines, the rule in one plain sentence, and its source. Rewrite it as you go. Look for:
   - what a function assumes about its inputs without checking (sorted, non-empty, finite, same day, trimmed,
     unique ids);
   - what callers rely on in its output (never throws, never returns NaN, idempotent, order kept, round-trips,
     bounded);
   - state rules (a state is never reached from another, a lock has at most one holder, a counter never goes
     down);
   - agreement rules (two constants or two copies of a list that must match, an encoder and its decoder, a
     server shape and its reader);
   - time and number rules (day boundaries, time zones, integer ranges, rounding, unit conversion);
   - what the code takes from the machine it runs on and never checks: the letter case of paths on the file
     system, the locale, the time zone, the shell, the version of a tool it calls. (In the second dry run the
     one break that could be reached in principle was path letter case on macOS.)
   - a comment that says "always", "never", "must", "only", "at most" or "exactly" where nothing enforces it.
3. **Every rule names what shows the code relies on it:** the comment, the caller, the test or the structure.
   Do not invent a rule the code has no stake in.
4. **Do not reword a rule to fit its result.** If it needed a narrower form, the original stays as its own row
   with its own verdict.
   Why: a rule reworded after the check always passes.
5. **Work the rules harm first:** lost or wrong data a person saved, erase and privacy, money and
   subscriptions, time and day boundaries, dedup and locks, then the rest. Write each rule's row, and each
   broken rule's candidate, as you settle it, not at the end. Where the budget cannot hold a check for every
   rule, the rules highest on that list get their property or their exhaustive run first. A rule left Argued
   or Open for time is a line in `not_assessed` with what would settle it, a function you read and wrote no
   rule for is a line there too, and the run is then `truncated`: the ledger is complete only when every
   function of every file has its rules.
   Why: in the third dry run one sweep read all three files, checked the first rules and stopped with two
   files' comparator paths holding no rule at all, with most of its budget left.
6. **Give each rule one verdict:**

   | Verdict | What it needs |
   |---|---|
   | Proved, exhaustive | The real code run on every member of a finite input domain. State the domain, why it is the whole domain, and the count. A bounded domain proves that bound only |
   | Proved, by model | A machine-checked proof about a model that copies the code branch by branch, plus a bridge test that runs the real function and the model on the same inputs and finds no difference |
   | Tested | A property over generated inputs, with the seeds and the run count recorded. Evidence, not proof |
   | Argued | A short written proof from cited lines. Ranks below the three above |
   | Broken | A test that runs the real code and shows the rule broken, written to pass while the break exists, plus a control input that behaves correctly |
   | Open | Neither proved nor broken. Say what was tried and what would settle it |

7. **Sort every broken rule:** *reachable* (a real caller can deliver that input: name the route, the caller,
   the line); *not reachable today* (name the guard that stops it); *rule guessed wrong* (a comment, test, story
   or dated maintainer decision shows the behaviour is intended: cite it).
8. **For a security guard,** check only that the guard matches its stated rule
   ([hunter.md](../hunter.md#private-candidates)).

## What counts as a candidate, and what never does

Counts: a broken rule that is reachable. The expectation is yours, so the source tag is
`[source: loop-inferred, relied on at <file>:<line>]`, and the Decider routes it to a question first unless a
maintainer-written source also states the rule. If one does, name it too.

Never counts:

- A rule broken only by an input no caller can deliver. It goes in `run.json` `not_reachable_today`.
- A rule guessed wrong. It goes in `fine.md`.
- An open rule. It stays in the ledger, and its count goes in `run.json`.
- A rule about a clinical value that you inferred. Tag it and leave it to a question (process rule 10).

## Planting a violation

Every check that passes gets its own plant: change the real function in the scratch copy so the rule is broken,
rerun the check, and see it fail. Record the plant beside the rule in the ledger. Then restore the file and
confirm the scratch copy is byte-equal to the reading worktree again. For a proof by model, plant the bug in the
model and see the proof fail, and keep the bridge test: a proof covers the model, and only the bridge covers the
gap to the real code. Never write "proved" for the real code on a model result alone.

For a property about a narrow band of numbers, draw the inputs from inside the band (an integer mapped onto
it), and put the plant inside the band before you count the property's result.
Why: in the first run on the roadmap repository a default number generator rarely drew a value inside the band
one rule was about, and that property missed its plant until the generator was changed (1 of 23 instruments).

## Cost per file

About 0.3 to 0.5 minutes per file read whole, with its properties run, plus about 2 minutes to copy the reading
copy and plant the violation. The Coordinator sizes your file list at 0.5
([the budget slot](../coordinator-hunt.md#the-hunters-task-file)).
Where the number comes from: dry run R20261202-1, on the roadmap repository, one model. One Hunter read 55 files
whole in 15 minutes (0.28 a file), another 25 in 7 minutes (0.27), and a restart read 11 in 9 minutes (0.8, the
copy and the plant spread over fewer files). Both first runs stopped themselves early, so the figure is from what
they read, not from what they were given.

## Bounds and coverage

Record in `run.json`: files read fully and files not; the count of rules per verdict; for broken rules, the
count per sort; the checks whose plant was caught and those whose plant was not tried; domains and bounds for
every exhaustive check; seeds and run counts for every property. Say plainly which results another agent has
rerun and which only you have run.
Why: in the one sweep the parent reran the tests and did not re-plant the bugs, and the report had to say so.

A broken rule goes stale fast: of the 64 reachable breaks of the one sweep, 8 were left after checking against
current `main`. Give the pin with every count.

## Evidence so far

One sweep of 83 files: 689 rules, 64 reachable breaks, 8 left after checking against current `main`, 5 filed.
None had been found by the audit skills. Source: [process.md, section 4.3](../../docs/process.md#43-hunt).
