# Method: spec against code

Read with [hunter.md](../hunter.md). Standing: **trial. Never yet run as its own method.**

## What it checks the code against

What the maintainer wrote the code should do: the acceptance criteria of the stories, and the algorithm doc for
the clinical engine. Stories are already the expectation source for most fixes, which is not the same thing.
There, a bug is found some other way and the story is its proof. Here the written spec is read first, turned
into rules without sight of the code, and the code is then run against those rules.

It looks for code that was wrong from the start. It also finds spec lines that are stale, silent or unclear.
Those are questions, not bugs.

## Shapes it fits

The process's shape table has no row for this method. Proposal: Value and Seen files whose behaviour a story or
the algorithm doc states in checkable terms (cut-offs, tiers, ages, what is shown or withheld). Many old areas
have no written criteria, so expect gaps.

## Who does what

The method needs readers who have not seen the code. One agent cannot be blind to code it has read, so the
Coordinator starts the blind roles and you, the Hunter, run the rest.

| Role | Sees | Writes |
|---|---|---|
| Two extractors, on two different model families | Only the spec excerpt | A rule list each: id, the spec lines, the rule, its kind, whether it is testable, whether it is ambiguous |
| Reconciler | The excerpt and both rule lists | Every disagreement that would change an output, and every rule either reader flagged ambiguous, each with a deciding input and a one-line question |
| Oracle writer | The excerpt, both rule lists, and a shared input and output contract | A small program that computes the expected output from the rules. It never sees the code |
| Hunter (you) | Everything, the code included | The excerpt, the contract, the adapter, the generator, the canaries, the triage, the candidates |

**Two model families means two vendors.** Where the run has one vendor's models only, the Coordinator does not
start this method and records it as not run, with that reason. Two models of one family are not a stand-in.
Why: the two extractors are there to disagree, and two models of one family share what they misread.

**Blindness is checked, not assumed.** After each blind role exits, search its log for paths outside its folder
and for names of code files. A read of code voids that role's output. This check is a search of a log, not a
wall: say so in `run.json`.

## What your task names

Every task file gives the method card, the area and its files, the leads for the area (or "none"), the tools and whether each exists here, and the budget ([the slots](../coordinator-hunt.md#the-hunters-task-file)). This card also needs **the spec to read**: the story file or, where the
profile's field 3 says there is none, the spec pages it names in their order. And it needs the blind roles the
Coordinator started, with where each one's output is. Without a written spec for the area, stop and say so.

## Tools and pins

The repo's test runner in a scratch copy. A property-testing library pinned outside the roadmap repo, as on the
[unwritten-rules card](unwritten-rules.md#tools-and-pins). The two model families of the extractors, named in
`run.json`.

## Procedure

1. **Cut the excerpt.** Copy the spec lines for your area into `$OUT/spec/excerpt.md` and keep the original line
   numbers on every line, so every rule and candidate cites the real line.
2. **Write the contract:** the input fields and the output fields the oracle and the code will both be compared
   on. Compare only outputs a surface really shows a person. A value that exists in the results and is withheld
   from the screen is not an output.
3. **Hand the excerpt and contract to the Coordinator** for the blind roles, and wait for the rule lists, the
   reconciliation and the oracle.
4. **Write the adapter along the real caller path,** not along the function's signature. Use the same steps the
   app uses to get from a person's input to the result, with the time passed in explicitly. Read every
   production caller for each optional argument before you choose a default.
   Why: a default no caller passes can hide a whole branch of the engine, or make a finding out of a state no
   person can be in.
5. **Write the generator:** every cut-off the spec prints, at the exact value, one step either side and a hair
   either side; each crossed with the variants the spec names (sex, age band, a missing value); the
   combinations where one rule overrides another; the instants either side of an age gate; and seeded random
   profiles. Record the seed and the case count.
6. **Prove the harness** (Planting, below) before you read any difference.
7. **Run the code against the oracle** and collect the differences by rule, not by case.
8. **Run properties that need no oracle** (a worse value never gives a milder tier within one family; a person
   below an age gate is shown only what the spec allows them) under several time zones, and compare outputs
   across zones to separate fields that are local dates by design from a fault at a gate. A property the spec
   does not state is loop-inferred: its failure is a question, not a code bug.
9. **Triage each differing rule** into one of: code bug; spec stale; spec silent; spec unclear; product call;
   harness artifact. Before you call anything a code bug, search the code for a comment that explains the
   behaviour and run `git log -S` on both the spec line and the code line. Search the whole spec before you
   call it silent.
   Why: a comment saying the behaviour is intended turns a "bug" into a question about the spec's wording.
10. Keep the triage table as `$OUT/triage.md`.

## What counts as a candidate, and what never does

Counts: a rule triaged as a code bug. The source tag is the spec line (`[source: algorithm doc, line n]` or
`[source: story US-nn ACn]`), which the maintainer wrote. Give one synthetic input, what the spec line gives,
and what the code gives.

Never counts as a bug candidate:

- Spec stale, silent or unclear, and product calls. Each becomes one row in `run.json` `surprises` with the
  deciding input and the one-line question, for the question route. A test that pins what the code does today
  beside the spec line passes by design: it is material for a question, not a witness.
- A harness artifact. Fix the harness and note the miss (hunter.md, Instruments).
- A rule only one extractor found and the reconciler marked unclear.
- Any expectation of your own about a clinical value (process rule 10). If the spec does not say it, it is a
  question.

## Planting a violation

Three checks, all required before a difference counts:

1. **The code against itself gives no difference.** Otherwise the harness is wrong.
2. **Planted bugs are caught.** In a scratch copy of the code, plant four to six single-line bugs, one at a time:
   a shifted cut-off, `<` for `<=`, round for floor, a dropped priority branch, an age off by one. Each must be
   caught against the clean code and against the oracle.
3. **Compare per case, not by totals.** Against the oracle, compare the set of (case, field) differences with a
   clean run of the same size and seed.
   Why: existing differences between spec and code swamp the totals, so a plant can leave the count looking the
   same.

## Bounds and coverage

Record in `run.json`: the spec lines in the excerpt (the range, N of M lines of the section); rules extracted by
each reader, rules agreed, rules ambiguous; rules with a generated case and rules without; the seed and case
count; the time zones run; the plants and which were caught; the blindness check per role. A rule marked not
testable is `not_assessed`. A pass covers the rules extracted, on the inputs generated.

## Evidence so far

None as its own method. Source: [process.md, section 4.3](../../docs/process.md#43-hunt). The v0.8 design
listed it as the first method to add, in one area with strong criteria
([Appendix A1](../../docs/design/v0.8/PROCESS-v0.8.md#a1-more-oracles)).

## The bar (a proposal for the owner)

Not yet approved and not yet in `memory/trials.md`. A trial runs only after the owner approves its bar
([process.md, section 8](../../docs/process.md#8-how-a-rule-changes)).

- **Run:** one area with strong acceptance criteria.
- **Keep if:** it yields one proved bug that no other method found in that area.
- **Otherwise:** it stays off. What it cost (agent runs, by role) is reported with the result either way.
