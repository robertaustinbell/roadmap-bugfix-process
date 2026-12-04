# Hunting methods

One card per method. A Hunter is given [hunter.md](../hunter.md), which holds the rules every Hunter keeps, plus
exactly one card from this folder. The card says what the method checks the code against and how. The stage
these cards serve is [process.md, section 4.3](../../docs/process.md#43-hunt).

**New in v0.9.** The cards are written from the hunts and trials named on each one. Five have been run from
their cards, in two dry runs on a static site: break-it, unwritten-rules, clock-shift and structure in both,
test-strength in the second. None has been run from its card on the roadmap repository.

## The methods

Standing and evidence are copied from the table in process.md, section 4.3. That table is the source: when it
changes, this one follows. Both are about the roadmap repository. On any other repository every standing is
unknown until the method has been run there, and the profile's field 11 says which cards have their tools.

| Method | Card | Checks the code against | Standing | What it has found here |
|---|---|---|---|---|
| Break-it personas | [break-it.md](break-it.md) | The running app, used several ways (chaos and timing, odd input, small device, keyboard only, newcomer) | Member | 6 of the 15 findings of the 2026-11-26 hunt on 83 settled files, 5 of them found by nothing else, the only Medium among them |
| Checklist audit skills (FMSM; a vulnerability-scan skill) | [checklist-audit.md](checklist-audit.md) | Their own checklists | Member | Same hunt: 5 findings each, 2 each found by nothing else |
| Siblings of a fixed bug | [siblings.md](siblings.md) | A bug already fixed | Member | One fix led to the same own-key mistake in three more places; a second and third reader of one file format |
| Unwritten rules, whole sweep | [unwritten-rules.md](unwritten-rules.md) | A rule the code relies on and never checks | Member, only on a trigger, or on an area never swept (below) | One sweep of 83 files: 689 rules, 64 reachable breaks, 8 left after checking against current `main`, 5 filed. None had been found by the audit skills |
| Clock-shift | [clock-shift.md](clock-shift.md) | The same tests on a later date | Member (script, weekly) | Two lab tests that fail from 2027-01-01. Built after a dated test turned every open PR red |
| Structure | [structure.md](structure.md) | "Should these pieces change together?" | Member, in finished areas | One audit: 9 bugs along the way, 7 fixed and merged |
| Test strength | [test-strength.md](test-strength.md) | Mutants the tests should kill | Member for test gaps, not bugs | Same hunt: 664 mutation sites in 18 files, 52 real test gaps, no survivor that showed wrong code |
| Line-level review (Open Code Review), tech-debt-audit | [checklist-audit.md](checklist-audit.md) | Their own checklists | Optional | Earlier rounds: 31 and 38 merged PRs. About half of Open Code Review comments were not bugs |
| Spec against code | [spec-against-code.md](spec-against-code.md) | Story acceptance criteria, the algorithm doc | Trial | Not yet run as its own method. Stories are the expectation source for most fixes, which is not the same thing |
| Twin against twin | [twin-against-twin.md](twin-against-twin.md) | The other copy, by feeding both the same generated inputs | Trial | Not yet run. First step: which twins have outputs a script can compare |
| Step-order model | [step-order-model.md](step-order-model.md) | Every order the steps can happen in | Trial | One run on the daily cron lock: no bug, and a map of what each guard protects |

**The unwritten-rules sweep reruns only on a trigger:** a file set is new, has changed a lot since its pin, or
two fixes in one batch name the same broken rule. On a plan area never swept it may run with no trigger. That
part is on trial, and its bar is on [the card](unwritten-rules.md#a-sweep-with-no-trigger-on-an-area-never-swept):
1 proved bug of its own per 2 such sweeps, otherwise back to trigger-only (Austin decided 2026-12-02).

## Which shape each method fits

The map gives every file its shapes ([process.md, section 4.2](../../docs/process.md#42-map)). The plan picks the
method by shape.

| Shape | What it looks like | Methods |
|---|---|---|
| Value | Parses, formats, converts, ranges, rounds | Checklist audit. Unwritten rules, on its trigger. (A property per fix is the Fixer's, not a Hunter's) |
| Step-order | Locks, leases, day stamps, retries, debounced saves, page-leave handlers | Break-it, the chaos and timing lens. Step-order model (trial) |
| Twin | Has a copy that must agree | Siblings. Twin against twin (trial) |
| Dated | Reads the clock or builds dates | Clock-shift |
| Seen | What a person sees or is sent | Break-it. Checklist audit |
| Glue | None of the above | Structure. Checklist audit. Test strength |
| Content | Reads shipped text (articles, guides, stories) | No card of its own. Whatever method runs there checks all the shipped content, not one example |
| Boundary | Sign-in, tokens, keys, one person's data near another's | No card of its own. Whatever method runs there, a candidate that cites a line inside the Boundary range is private from the first line, and so is one whose defect is a security matter. A plain defect or a test gap on other lines of the file is an ordinary candidate ([hunter.md](../hunter.md#private-candidates)) |

Spec against code has no row in the process's shape table. Its card proposes where it fits.

A file can have several shapes, and then several methods fit it. Each method and area is its own Hunter run.

## What each card needs before it can start

The Coordinator fills these in the Hunter's task file
([the slots](../coordinator-hunt.md#the-hunters-task-file)). Each card repeats its own under "What your task names".

| Card | Needs a tool of its own | Needs from the task, beyond the area, leads and budget |
|---|---|---|
| break-it | A browser driver; a local build of the app | The lens or lenses; how the app is built and served here |
| checklist-audit | The audit skill, pinned | Which skill (a line `Skill: <name>`, from the run's list: `HUNT_SKILLS` or the owner's words, [the card](checklist-audit.md#choosing-the-skills-one-line)), its source and pin |
| siblings | No. `git grep` is enough | The fixed item: so it cannot be a first-run method |
| unwritten-rules | The repo's test runner; a property-testing library | The trigger |
| clock-shift | `timeshift.py`, which runs vitest only | The runner; on another runner, the shifter to use, or not started |
| structure | The maintainer's skill and measures, where the repository has them | Whether they exist here. Without them it runs by search and co-change |
| test-strength | A mutation tool for the language | The tool, or hand mutants only; the time cap |
| spec-against-code | The test runner; a property-testing library | The spec to read; the blind roles' outputs |
| twin-against-twin | The test runner for each side | The pairs; each side's runner |
| step-order-model | The model checker | That it installs here; the time cap |

Why: in the 2026-12-01 dry run on a static site four of the eleven methods could not run as their cards were
written, and the Coordinator found that out card by card.

## How a method earns or loses standing

Standing is earned, not assigned.

- **Member:** the method has found, on this repo, at least one proved bug that no other method found in the same
  run.
- **Trial:** everything else that is on. A trial has a bar written before it runs, listed in
  `$STATE_DIR/memory/trials.md`, and the owner approves it. At its end it is kept, changed or cut by its bar
  ([process.md, section 8](../../docs/process.md#8-how-a-rule-changes)). Each trial card states its bar.
- **Optional:** off unless the owner turns it on for a run.
- **Losing standing:** a method that goes two runs and five results without a proved bug of its own drops to
  optional until the owner turns it back on.
- **What counts.** Learn counts proved items by method from the run folders, so a method's standing rests on
  what the Decider proved from its candidates, not on how many candidates it wrote. A run that was not full
  ([partial is never clean](../hunter.md#the-run-status)) counts as a run that did not look.

A Hunter never changes a standing, and neither does the Coordinator. The Coach proposes; the owner decides.

## What every card holds

What the method checks the code against; which shapes it fits; what its task names; the tools it needs and how to pin them; the
procedure, step by step; its cost per file, with where the number came from (where it has been measured); what counts as a candidate and what never does; how to plant a violation that shows the
method can fail; its bounds and what to record as coverage; its evidence so far; and, for a trial, its bar.

A card does not repeat the rules in [hunter.md](../hunter.md): the candidate fields, private candidates, the
known lists, the run status, the instrument rules and the output files are all there.
