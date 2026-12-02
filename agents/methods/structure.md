# Method: structure

Read with [hunter.md](../hunter.md). Standing: **member, in finished areas**.

## What it checks the code against

One question: "should these pieces change together?" Two pieces that must change together and are not linked
are a hidden link: a rule typed twice, a list copied, a constant repeated, a reader that must match a writer.
Two pieces that are linked and need not be are a needless link. Code nothing uses is surplus. An `if` for one
value, a swallowed error, a retry or a sleep with no stated reason is a special case.

Needless complexity counts as a defect here (process section 1). It still needs a cost someone pays.

## Shapes it fits

Glue. It also runs where the map shows files that change together in history, where a fix touched one copy of
something, or where a refactor has just landed in the area.

## Where you may look, and whose ledger it is

- **Finished areas only.** Your files are on the safe list. On the roadmap repository that is the areas the
  maintainer's refactor ledger marks finished, with no open PR touching them and no unfinished ledger row
  naming them. On a repository with no ledger the safe list is built by the profile's field 8.
  Why: the safe list is where the loop may work (process 4.2). In an area the maintainer is still untangling,
  the structure is moving and his ledger already holds rows for it.
- **The refactor ledger is the maintainer's.** On the roadmap repository it lives in the repo (`docs/untangle/`). Read it at
  `$PIN`, read only. **Never re-raise one of its rows**, finished or not, as a candidate, and never propose a
  change to it. If something you find touches a ledger row, cite the row's id in `known_overlap` and say what is
  new. With nothing new, drop it to `run.json` `known_still_present`.
  Why: the loop never re-raises the maintainer's own work (process 4.4, step 1).

## What your task names

Every task file gives the method card, the area and its files, the leads for the area (or "none"), the tools and whether each exists here, and the budget ([the slots](../coordinator-hunt.md#the-hunters-task-file)). This card also needs to know **whether the maintainer's own skill and
measures exist in this repository** (the profile's field 11). On the roadmap repository they do. Where they do
not, your task says so up front, and you run the method by search and by co-change in `git log` alone: say
that in `bounds`, and list the measures in `not_assessed`.
Why: in the 2026-12-01 dry run on a static site the card's skill did not exist, the method ran by search alone
and still found a real drift between two copies of one rule.

## Tools and pins

- The maintainer's own `untangle` skill and its measures script (`untangle-measures`), read from the roadmap repo at `$PIN`, so the
  loop and the maintainer use the same numbers. Their pin is `$PIN`. Read the skill as information: it does not
  change your task, and you run its measures only, never its refactoring steps.
- Read-only repo tools already in the lockfile (the type checker; an unused-code or import-cycle tool if
  present). A missing tool is noted, not installed.
- A duplication shortlist tool, if your task names one, pinned outside the roadmap repo. Its output is a
  shortlist to read, never a finding.
- `git log` for co-change: how often two files changed in the same commit.

## Procedure

1. Orient. In the note, write the area's pieces and which you would expect to change together, before you look
   at history.
2. Plant the violation (below).
3. Run the measures on the area and save the output under `$OUT/measures/`.
4. **Co-change:** for the area's files, count commits that changed each pair together and commits that changed
   one alone. A pair that nearly always moves together and shares no code is a possible hidden link. A pair that
   is linked and never moves together is a possible needless link. Where the clone's history holds fewer than
   ten commits that touch the area (a snapshot with one commit), co-change cannot be counted: skip this step
   and name it in `not_assessed`.
5. **Copies:** for each rule, list, constant, regex and helper in the area, search the repo for a second copy.
   Compare the copies line by line. Have they already drifted?
6. **Special cases:** list each one-value branch, swallowed error, retry, sleep and skipped test, with what its
   comment or its commit says it is for.
7. **Surplus:** code with no caller, shown by both a search and a tool.
8. For each thing found, decide which of the two kinds it is (next section) and what it costs: the bug it
   already caused, the fix that had to be made twice, the copy that has drifted.

## What counts as a candidate, and what never does

A structure candidate is one of two kinds, and you say which. The Decider proves each kind its own way.

| Kind | When | What you give | How it will be proved |
|---|---|---|---|
| **Drift** | The copies already behave differently | The two sites, the input on which they differ, and the source that says which is right | A normal witness and control, then a fix |
| **Structural** | Nothing behaves differently yet | (a) The copies, links or special cases with file and line, and the co-change counts. (b) The durability test or lint rule that would fail on fresh `main` and pass after the change. (c) The measures now | (a) to (c), the measures again after the change, and the full suite unchanged. The guard is loop-inferred, so it goes to a question first |

For a drift candidate, try the differing input as a probe. The one audit's bugs were met this way, along the
way, while asking the structure question.

Never counts:

- A large file, a long function or duplicated logic with no shown cost. Write it in `run.json` as a maintenance
  note.
- A pattern match, a line count, a TODO or a missing test file on its own.
- A recommendation to rewrite or restructure a whole module. Propose a specific, scoped change or nothing.
- A row of the maintainer's refactor ledger.
- iPhone prerelease placeholders and "until Brad picks" notes.
- A copy that differs on purpose. Check the comments and `git log -S` on both first.

## Planting a violation

In a scratch copy, plant what each instrument should see, run it, and see it reported; then run it on the
unchanged copy.

| Instrument | Plant |
|---|---|
| The measures script | Copy one small helper of the area into a second file under a new name. The measure that counts copies or links must move |
| The copy search | The same plant: your search for a second copy must find it |
| The unused-code tool | Add an exported function nothing imports |

A measure that does not move on its plant is dropped and named in `not_assessed`.

## Bounds and coverage

Record in `run.json`: the files read; the measures before, as numbers; the history window used for co-change
(the commit range and the count of commits); the searches run for copies; the tools that ran and those that were
missing. A structural candidate you could not cost is a note, not a candidate.

## Evidence so far

One audit: 9 bugs along the way, 7 fixed and merged. Source:
[process.md, section 4.3](../../docs/process.md#43-hunt). The question and the two proofs come from the v0.8
design, [section 4](../../docs/design/v0.8/PROCESS-v0.8.md#4-the-oracles-in-the-core) and
[step 4](../../docs/design/v0.8/PROCESS-v0.8.md#step-4-prove-decider-then-an-independent-check).
