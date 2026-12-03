# Method: step-order model

Read with [hunter.md](../hunter.md). Standing: **trial. One run so far.**

## What it checks the code against

Every order the steps can happen in. Code that takes a lock, stamps a day, retries or saves after a delay is
correct only if its promise holds whichever process runs next, wherever one stalls, and whichever call fails.
Tests try a few orders. A model checker tries all of them, inside stated bounds. You write a small model of the
code's steps, state the promises it must keep, and let the checker look for an order that breaks one.

The model is not the code. A pass covers the model at its bounds. A failure is a claim about the code only
after you have checked it against the code.

## Shapes it fits

Step-order: locks, leases, day stamps, claims, retries, debounced saves, page-leave handlers. Functions that
only compute a value belong to property tests, not to a model checker.

## What your task names

Every task file gives the method card, the area and its files, the leads for the area (or "none"), the tools and whether each exists here, and the budget ([the slots](../coordinator-hunt.md#the-hunters-task-file)). This card also needs to know that the model checker can be installed
here (the profile's field 11) and the time cap for each checker run. If the tool cannot be installed, the
method is not started: a model nobody could check is not a look.

## Tools and pins

The tool is a public TLA+ model checker published on npm, `everystate`.

- **Check the package first.** `npm view everystate repository.url maintainers` must match the project's public
  repository.
- **Pin the exact version.** `npm i --ignore-scripts --save-exact everystate@<version>` in a tool folder under
  `$SCRATCH`, outside the roadmap repo. The one run so far used 0.4.6. Record the version you used.
- **Install scripts stay off.** If the package's launcher needs a newer Node than the one on `PATH`, call the
  native binary inside the package directly.
- Wrap every run in `timeout`. If you start runs from a loop, stop the loop as well as the checker when you stop
  a run, or it starts the next config.

## Procedure

1. **Pick only step-order files, and only from the safe list.** Read the callers for context. Count only files
   in `$AREA` as targets.
2. **Canary the tool.** Write a tiny spec with one promise and one planted violation, and confirm the checker
   reports it with its violation exit code, and passes without the plant.
3. **Model every database call as its own step:** the update, the read that verifies it, each stamp read, write
   and read-back, the check before the action, the action itself, the closing write. Between any two steps let
   time advance freely (a stall), let any call return an error, let a process crash anywhere, and let the
   closing write fail. Bound the faults with one constant. Comment each step with the function it stands for.
   Give filters the database's own treatment of a missing value: a comparison with a missing value is not true.
4. **State the promises** as invariants, each tied to its source (a story line where one exists). Write them
   before the first run.
5. **Drop invariants that cannot fail.** If a promise is true by the way the model is built (two winners differ
   in a value that is unique by construction), it checks nothing. Remove it and name it in `not_assessed`.
6. **Run the code as written** at small bounds first (two processes).
7. **Read the first violation as a suspected model bug.** Retell the trace in the code's words, step by step,
   and check each step against the code. If the trace does something the code cannot do, or the promise was
   stated too widely, fix the model and keep a note of the miss.
   Why: the one run's first violation was a model artefact. A stalled machine "closed" a day that was already
   over, and the promise had to exclude days already ended.
8. **One mutation config per guard.** Give each guard in the code a switch constant in the spec (all off is the
   code as written). For each guard, one config turns that guard off and nothing else. Run each.
9. **Before you call a guard redundant, size the bounds so its scenario exists.** A guard whose mutant passes is
   either redundant for the promises checked, or the bounds cannot reach the case it is for. Work out what that
   case needs (a takeover inside one day needs a day longer than the target hour plus the stuck limit; a guard
   keyed on a per-process value needs a config where two processes share one machine id) and add a config that
   has it.
10. **Write the guard map:** `$OUT/guard-map.md`, one row per guard with the config, the result, and for a
    failing mutant the promise broken and the trace retold in the code's words.
11. **Keep runs small.** In the one run, two processes over two days finished in under a minute, and three
    processes over two days was stopped unfinished after nine minutes. Run a three-process config over one day.

Save the specs and configs under `$OUT/specs/`, and one line per run (config, what it changes, result, distinct
states, seconds) in `$OUT/runs.md`.

## What counts as a candidate, and what never does

Counts: a violation with the code as written, whose trace you have retold in the code's words and checked step by
step against the code, with a trigger that can really happen (a stall, a crash, a failed write, two processes
at once). The trace goes in `trace`. `smallest_test` says how to reproduce the order with controlled delays or
fake timers, because the Decider must prove a timing bug deterministically (process 4.4, step 7).

Never counts:

- A violation you have not checked against the code.
- A violation that needs a fault outside what can happen (name the assumption it breaks in `fine.md`).
- **A guard whose mutant passes.** Write it in the guard map as "redundant at these bounds for these promises".
  Never write "removable", and never propose removing it. It may protect something the model leaves out. It is
  a question for the maintainer at most, and you say which bounds and which promises.
- A promise the model cannot express. It is `not_assessed`.

A run with no violation and a full guard map is a full run with a result: the guard map.

## Planting a violation

Three layers, and each must be seen to fail:

1. **The tool:** the canary of step 2.
2. **Each promise:** some mutation config must break it. A promise that no config can break is either true by
   construction (step 5) or guarded by something you have not modelled. It is not counted until you know which.
3. **Each guard:** its own config (step 8), with bounds that reach its scenario (step 9).

## Bounds and coverage

Record in `run.json`: the files modelled and the files read only as callers; per config, the processes, the
time horizon, the fault bound, the result, the distinct states and the seconds; runs that did not finish, with
the time and memory at which they were stopped; invariants dropped. State these limits in `not_assessed` every
time: it is a model, not the code; what was not modelled (other jobs that share the code, other promises); no
"eventually" promise was checked unless you checked one; the model was not checked against real logs.

## Evidence so far

One run on the daily cron lock: no bug, and a map of what each guard protects. Source:
[process.md, section 4.3](../../docs/process.md#43-hunt). In that run each guard but one had a mutant that broke
a promise, which showed what it protects. One check changed no checked promise and was reported as redundant at
those bounds for those promises. The Fixer uses a guard map the same way for a step-order fix
([fixer.md](../fixer.md#step-order-fixes)).

## The bar

Two more step-order areas that write health data. It stays if it yields one proved bug or one guard map that
changes a decision. (process.md, section 4.3)
