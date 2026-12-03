# Method: test strength

Read with [hunter.md](../hunter.md). Standing: **member for test gaps, not bugs**.

## What it checks the code against

Mutants the tests should kill. A mutant is the real code with one small change: a flipped condition, a dropped
clause, a changed constant. If every test still passes on the mutant, no test would notice that mistake. Coverage
shows that code ran. A killed mutant shows a test would fail if the code were wrong.

What this method finds is **test gaps**. In its one hunt no surviving mutant showed that today's code is wrong.
So a survivor is a gap in the tests until you show otherwise.

## Shapes it fits

Glue, and any file whose tests the plan wants measured. It is most useful where the map's harm reach is high and
the file has tests that look thorough.

## What your task names

Every task file gives the method card, the area and its files, the leads for the area (or "none"), the tools and whether each exists here, and the budget ([the slots](../coordinator-hunt.md#the-hunters-task-file)). This card also needs **the mutation tool for this repository's language**
(the profile's field 11) and the time cap for each run. The tool the code standard names reads the roadmap
repository's languages. Where no tool reads the files in your area, your task says so up front, and every
mutant is a hand mutant by steps 5 and 6: say that in `bounds`.

## Tools and pins

- The mutation tool the code standard names ([code-standard.md, section 4](../../docs/code-standard.md#4-per-pr-gates);
  how to run it is in [quality-gates.md](../../docs/quality-gates.md#gate-3-mutation-ratchet)), pinned to an
  exact version and installed outside the roadmap repo. Record the pin.
- Where the maintainer's own mutation config covers a file, record its result too, so the numbers match his
  tooling. Do not add a second mutation tool to his repo.
- The repo's test runner, in a scratch copy with its own `git init` and one commit if the copy has no `.git`.
  Why: tests that shell out to `git` fail on every tree without it.

## Procedure

1. **Find every test file that imports each target file,** not only its namesake test. Check the list is not
   empty before you pass it to the runner. Direct importers go into the tool's test command. Tests that reach
   the file through another module (a component test that renders what the file feeds) are too many for
   that command on most files: list them, by the runner's related-files mode or an import search one level
   up, and keep the list for step 7.
   Why: an empty file list runs the whole suite. In the one hunt, widening the test command to every importing
   test killed more mutants that the first run had left alive. In the third dry run one file had 4 direct
   importers and 48 tests that reached it another way.
2. **Run the unmutated tests first.** They must pass. If they fail, every mutant looks killed.
3. Plant the violation (below).
4. **Run the tool on each file,** all mutation sites, with that test command, one file at a time, highest
   harm first. Keep each run under the time cap in your task, and have the tool write its report as it goes
   (an incremental or per-mutant report) where it can. After each file, write that file's survivors into
   `$OUT/survivors.json` and its candidates into `candidates.json` before you start the next. A run that hits
   the cap and leaves no report gave no result for that file: hand-mutate its highest-harm clauses by steps
   5 and 6, or mark the file `not` with the reason. Do not spend a second cap on the same command.
   Why: in the third dry run two capped runs of 6 minutes each left no report, in a 20-minute budget, and
   three of seven files got no result at all.
5. **Hand-mutate where the tool has no operator:** regex literals, ternary arms, plain truthiness checks,
   assignments, markup attributes, and anything in YAML, shell or JSON config. Zero sites on a line is not a
   pass. One clause per mutant: a mutant that drops two clauses hides a survivor in the one the tests miss.
6. **Keep hand mutants clean.** Write each as an exact replacement that matches once. Restore the file from
   git before each one, and confirm the copy is unchanged at the end. Never copy a tree while a mutant is
   applied. A mutant that makes the tests hang is "detected by timeout", not killed.
7. **Rerun each survivor by hand before you sort it.** Apply that one mutant in your scratch copy, as the
   tool's report gives it (file, line and column, old text to new text), and run the tests of your command
   plus the tests of step 1 that reach the file another way and any test file named after the mutated file.
   Put the command and its pass or fail line in the candidate's `trace`. A survivor the rerun kills is not a
   survivor. A survivor you did not rerun is a line in `not_assessed`, never a candidate.
   Why: in the third dry run one candidate came from the tool's report alone, in a run where two mutants had
   timed out. The Decider reran that mutant with the Hunter's own test files and four tests failed.
   Then **sort every survivor** into one of three:
   - *Equivalent:* the mutant cannot change behaviour. Give the one-line reason.
   - *No effect on a person:* behaviour changes, and nothing a person or caller sees does (a log line, an
     internal label). Give the reason.
   - *Real gap:* a wrong version of the code that a person or caller would notice and no test catches.
8. **For each real gap, ask whether today's code is right.** Read the story line for the mutated clause. If the
   mutant's behaviour is what the story asks and the real code's is not, you have a bug candidate, not a gap:
   write it as an ordinary candidate and note that it came from a survivor.

## What counts as a candidate, and what never does

A **real gap** is a candidate with `bug_class`: `test gap`. It becomes a tests-only item for the Fixer
([fixer.md](../fixer.md#kinds-of-item)), whose tests must pass on `$PIN`, fail on the recorded mutant applied at
its byte, and not duplicate an existing test. So record the mutant exactly:

- `locations`: the file and line of the mutated clause.
- `claim`: the mutant as `old text` to `new text`, exact, and the byte offset or the unique match it replaces.
- `actual`: the test command that passed on the mutant, with the count of tests run.
- `expected`: `[source: story US-nn ACn]`, the existing criterion the missing test would pin. A tests-only item
  adds no new criterion, so a gap with no existing criterion says `[source: loop-inferred ...]` and is a
  question.
- `smallest_test`: the input and the assertion that would fail on the mutant and pass on the real code.
- `severity_claimed`: `low`, or `medium` when the unguarded clause decides what a person is told or what is
  stored.

Group gaps that one test would close into one candidate. Save the full survivor table as `$OUT/survivors.json`.

Never counts:

- An equivalent mutant, or one with no effect on a person. They stay in the survivor table with their reasons.
- A survivor you have not sorted.
- A mutation score on its own. A low score is a signal to read the survivors.

You do not write the missing tests. Sketch them in `smallest_test`.

## Planting a violation

Two plants, both required:

1. **The tool can kill.** Pick one clause a named test plainly asserts, mutate it by hand, and confirm that test
   fails. Then confirm the tool reports that same site as killed.
2. **The tool can report a survivor.** In the scratch copy, add a small function with one branch and no test,
   run the tool on it, and confirm it reports survivors there.

**Zero killed overall is a setup signal first:** fix the harness before you read any result. A run where every
mutant is killed and plant 2 was not tried proves nothing about the tests.

## Cost per file

About 5 minutes per file, mutation runs and reading together: 343 mutation sites in 4 files took about 20
minutes. The Coordinator still sizes your list by the budget slot's rule for this card, the time cap of one
mutation run plus the reading ([the budget slot](../coordinator-hunt.md#the-hunters-task-file)).
Where the number comes from: cold-start run R20261203-1, on the roadmap repository, one Hunter, one model.
Why: that run's Coordinator found no measured cost on this card and took the 1.5-minute fallback.

## Bounds and coverage

Record in `run.json`: per file, the mutation sites, killed, survived, and timed out; the test files in the
command and how many importing tests were left out for time, with the reason; the lines hand-mutated; files with
zero sites, named; the count of survivors per sort. A file whose widest test command was cut down for time is
`partial`, and it stays `partial` when the narrowed command killed every mutant: a mutant that the tests left
out might have missed is not shown killed. One `partial` file makes the run `truncated`.

## Evidence so far

In the 2026-11-26 hunt: 664 mutation sites in 18 files, 52 real test gaps, no survivor that showed wrong code.
Source: [process.md, section 4.3](../../docs/process.md#43-hunt).
