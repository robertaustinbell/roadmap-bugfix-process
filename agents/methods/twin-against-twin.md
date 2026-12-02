# Method: twin against twin

Read with [hunter.md](../hunter.md). Standing: **trial. Never yet run.**

## What it checks the code against

The other copy. A twin is a file with a copy that must agree: the web engine and the iPhone engine, two storage
backends, an `.mjs` file and its TypeScript copy. Where both twins can be run by a script on the same input, you
feed both the same generated inputs and compare what comes out. A disagreement is a candidate that arrives with
its witness: the input.

The [siblings](siblings.md) method reads twins after a fix. This one runs them, with no fix needed.

## Shapes it fits

Twin.

## What your task names

Every task file gives the method card, the area and its files, the leads for the area (or "none"), the tools and whether each exists here, and the budget ([the slots](../coordinator-hunt.md#the-hunters-task-file)). This card also needs the pairs of the map's twin map that touch your area,
and for each side the runner that can call it here (the profile's fields 5 and 11).

## Tools and pins

The repo's test runner, in a scratch copy. A property-testing library pinned outside the roadmap repo, as on the
[unwritten-rules card](unwritten-rules.md#tools-and-pins), or a seeded generator of your own. For a Swift twin,
the installed Xcode and one simulator, never a device. Record every pin and the seed.

## Procedure

1. **First, find which twins have outputs a script can compare.** This is the method's first open question and
   its first result. For each pair in the map's twin map that touches `$AREA`, fill one row of
   `$OUT/comparable.md`:

   | Question | Why it matters |
   |---|---|
   | Do both sides take the same input, or can one adapter build both inputs from one generated case? | Without it there is no "same input" |
   | Is each side's output a value a script can read (a returned value, a stored record), not a screen? | A screen cannot be compared by a script |
   | Is each side deterministic once the clock and any random source are fixed? | Otherwise every run disagrees |
   | Can both sides run here with no live service? | A storage backend needs a local fake. A real account is never used |
   | What differences are by design? | Each needs the comment, story line or note that says so |

   A pair that fails any of the first four is **not comparable**: record why, and go no further with it.
   If no pair in the area is comparable, that is the run's result. The status can still be `empty_valid`.
2. **Report twin-map errors.** A pair the map lists that is not a twin, or a twin the map misses, is a map error
   (hunter.md, step 2).
3. **Write the adapter along each side's real caller path** (the steps the app really takes to reach the twin),
   not along its signature.
4. **Write the generator:** boundary values of every input field, the values the stories name, and seeded random
   cases. Synthetic values only.
5. **Prove the harness** (Planting, below).
6. **Run both sides and compare.** Normalise only the by-design differences you listed in step 1, each by its
   own named rule. Never add a normalising rule to make a difference go away: an unexplained difference is the
   thing you are looking for.
7. **Shrink each disagreement** to the smallest input that still shows it, and group disagreements by the line
   that causes them.
8. **Find which side is right.** Look for a story line, the algorithm doc, a maintainer test or comment that
   decides it.

## What counts as a candidate, and what never does

Counts: a disagreement between comparable twins on an input a real person or caller can supply. One candidate
per causing line, with both sites in `locations` and the smallest input in `trigger`.

- If a maintainer-written source says which side is right, tag that source, and name the other twin in `trace`.
- If nothing says which is right, the tag is `[source: twin <file>:<line>]`, and you say plainly in `unchecked`
  that either side may be the wrong one. The Decider will send it as a question.
- A disagreement about a clinical value is never settled by you (process rule 10).

Never counts:

- A by-design difference with its citation. It goes in `fine.md`.
- A disagreement on an input no caller can supply. It goes in `run.json` `not_reachable_today`.
- A difference between pairs that are not twins. Extending the method beyond twins (the same value worked out by
  the page and by the server) waits until it works on twins.
- A pair you could not run on both sides. It is `not_assessed`, never "agrees".

## Planting a violation

1. **Each twin against itself gives no difference.** Otherwise the harness or the determinism is wrong.
2. **A planted bug is caught.** In the scratch copy, change one line in one twin (a shifted boundary, a dropped
   branch), run, and see a disagreement at that line. Then restore it. Do this once on each side.
3. **The comparison can see every field.** Change one output field in the adapter's result for one side and see
   it reported, so a field dropped by normalising is not silently ignored.

## Bounds and coverage

Record in `run.json`: the pairs in the area, and for each whether it was comparable and why not; per pair, the
seed, the case count and the input domain; the by-design differences normalised, each with its citation; the
plants and which were caught; which side could not run. A pass is "no disagreement on these inputs", with the
seed and count. It is never "the twins agree".

## Evidence so far

None. Not yet run. Source: [process.md, section 4.3](../../docs/process.md#43-hunt). The idea is in the v0.8
design, [section 4](../../docs/design/v0.8/PROCESS-v0.8.md#4-the-oracles-in-the-core) (differential testing of
twins, "new and untested") and
[Appendix A3](../../docs/design/v0.8/PROCESS-v0.8.md#a3-new-testing-methods-from-the-outside-review).

## The bar (a proposal for the owner)

Not yet approved and not yet in `memory/trials.md`. A trial runs only after the owner approves its bar
([process.md, section 8](../../docs/process.md#8-how-a-rule-changes)).

- **Run:** one area whose twins have outputs a script can compare. Finding that area is step 1, and its
  comparability table is reported whether or not the trial goes on.
- **Keep if:** it yields one proved bug that no other method found in that area.
- **Otherwise:** it stays off. What it cost is reported with the result either way.
