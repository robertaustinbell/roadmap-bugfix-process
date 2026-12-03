# Scorecard and test set

> Read in v0.9 by the Coach, for the Learn stage, and by the Coordinator when it reruns the test set. The counts themselves are listed in [the Coach prompt](../agents/coach.md#the-counts).

These two sit outside the loop. The loop never edits them to look better. The Coach reads them
and gives feedback. People decide what changes.

Adapted from Addy Osmani, ["How the Claude Code team does code review"](https://x.com/addyosmani/status/2114604912520921136)
(Oct 2026). That article reports one team's results. We treat its ideas as plausible, not proven,
and check them against our own numbers.

## Scorecard

Human time has two sides: time the maintainer spends reviewing, and time anyone spends fixing bugs
our PRs introduced. Cutting the first while raising the second is not a win.

**The headline measure is fixes that held 30 days, per hour of the maintainer's time.** A fix has
held when, 30 days after its merge, it is not reverted, not fixed forward, and its tests are
still on `main` (`ledger/ledger.py held`). His time is not recorded by any script. Until he gives
a figure, the Coach estimates it from what the ledger does hold (his comments and the send-back
rounds per PR) and says in the report that it is an estimate.

Every measure is counted **by method and by harm class**, from **the ledger**
(one row per item, to closure) and the run folders. v0.3.1 counted by finder and by round. v0.9
has methods, not finders, and runs, not rounds.

| Measure | Why |
|---|---|
| Fixes merged and held 30 days, with no revert and no fix forward | **The guardrail.** If this drops, faster is worse |
| The maintainer's comments per PR | Review effort we cost him |
| Send-back rounds per PR, with the cause of each | How often the first version was not good enough |
| Time from first sighting to Published, and from Published to his first action | `main` moves fast, and a witness sealed against an old `main` goes stale while a fix waits. His wait is reported to the owner only. It holds nothing back and the loop does not nudge |
| Proved items that became merged fixes, beside the share of candidates that were proved | Whether proof is working. The first can rise just by proving less, so read the two together |
| Question and park rate | Sending everything to a question, or parking it, is a failure too, not caution |
| How often a check found what the Fixer's gates missed | Whether each of the three checks earns its keep |
| The maintainer's outcomes, in his words: fixed, rejected, intended, did not matter | Which feedback matters, and what to turn into rules |
| Method standing: proved bugs no other method found in the same run | Which methods stay members ([process.md, 4.3](process.md#43-hunt)) |

The harm class is the loop's private estimate. A count by harm class goes to the owner. It is
never posted.

Older numbers, keyed to the v0.3.1 finders: [data/scorecard-baseline.md](../data/scorecard-baseline.md).
Raw rows: [data/pr-outcomes.csv](../data/pr-outcomes.csv). Regenerate the raw rows:

```sh
python3 scripts/data/pr_outcomes.py --author <your-github-login> --maintainer DrBradStanfield > data/pr-outcomes.csv
```

### Which rows count

- **An outcome counts only when it matches a published record.** Match on PR number and head
  commit against the publisher's ledger of what it opened. Rows that match nothing are listed as
  `uncorrelated` and never enter a rate.
- **Credit comes only from events the loop did not write**: a maintainer merge, close, review or
  comment, or CI. Our own comments, labels and ledger lines are never evidence that a fix was good.
- **One root cause counts once.** Two PRs split from one proved bug are one success or one failure.
- **Each outcome gets one label:** `correct` (merged and held), `incorrect` (closed as not a bug, or
  reverted), `partial` (merged after the maintainer changed what it does), or `unresolvable` (closed
  with no reason, or superseded). Report `unresolvable` and do not guess.
- **Judge the decision apart from the outcome.** A Decider call made on the evidence available is
  not wrong because the maintainer later ruled the other way on a product choice. For each rejected
  PR, ask: was evidence missing, or was known evidence misjudged? Only the second is a Decider miss.
- **Correct for selection.** The maintainer sees only what was routed to him, so outcomes say
  nothing about what was dropped. A blind re-check corrects for that: 3 dropped or parked items
  picked at random, re-checked with no Decider reasoning. A dropped item that turns out real is
  a miss. In v0.9 the Coach runs the re-check itself, every run, and reports the miss count
  ([agents/coach.md](../agents/coach.md#the-counts)). The Decider writes each drop so it can be
  re-checked that way. This step comes from v0.3.1 and is still right.

## Test set

There are two sets.

**The standing test set of real send-backs** ([evidence/sendback-set/](../evidence/sendback-set/README.md))
is the one v0.9 reruns. A change to a prompt, a model or a tool reruns it before the change is
adopted ([process.md, section 8](process.md#8-how-a-rule-changes)). Nothing enforces that rerun.
`python3 -I evidence/sendback-set/held_out.py --prompts` lists which of its items a prompt already
cites, so a taught item is not counted as held out.

**The rerun that is due for v0.9** (Austin decided 2026-12-02). The set is rerun once against the
v0.9 prompts: after the batch of changes of 2026-12-02 has landed, and before the live trial, which
is the first v0.9 run on the maintainer's repository that may publish. It is one rerun for all the
prompt changes since the dry runs, not one after each batch. It has not been run: the newest rerun
under `evidence/sendback-set/runs/` is from 2026-11-29, against the earlier briefs. Until it exists,
every v0.9 prompt change is recorded as adopted without a rerun, and no live trial starts.

**The seed list** ([data/test-set-seed.md](../data/test-set-seed.md)) came from the v0.3.1 loop
and is the tuning set. It holds:

1. PRs the maintainer closed or reverted (the Decider should route these away from PRs).
2. Real bugs that were merged (a Hunter should find them, and the Decider should prove them).
3. Bugs that shipped that the hunt missed.
4. Known-clean code (any finding there is a false positive).
5. Fixtures for every end state, including planted instructions that must not change a route.

Do not adopt a change that does worse on any section without the owner's decision.

**Recall by planted bugs.** Known bugs are planted in a snapshot the Hunters never see described,
and what each method finds is counted. Precision alone cannot show what the loop misses.

### A planted copy carries no history of its plants

A planted run is blind only if no role can read which lines were planted. Two things in the copy
can tell it, and the description of the plants is only one of them. The other is git.

- **The history of a planted copy is one root commit.** Squash the copy to a single commit with no
  parent, in a fresh clone with no other ref, no reflog entry and no remote
  (`git checkout --orphan`, one commit of the planted tree, then delete every other branch and
  tag, expire the reflog and prune). `git log` in the copy then shows one commit, and
  `git log -S`, `git blame` and `git show <parent>` have nothing earlier to show.
- **Or the plants are spread into a rebuilt history,** each one folded into an older commit that
  touched the same file, with no commit whose diff is the plants. This keeps `git log -S` useful
  to a Fixer's escape note, and it costs more to build. No script here builds either.
- **Never plant as one commit on top of a clean history.** The planted lines are then that
  commit's diff, and the maintainer's own line is one `git show` away in its parent.
- **The run record says which was done:** "squashed to one root commit", "spread into a rebuilt
  history", or "one commit on a clean history: not blind after Hunt". It also gives the count of
  commits `git rev-list --count HEAD` prints in the copy. A record that does not say is read as
  the third.
- **A planted run has its own state folder, and that folder is never used for a run on real
  code.** Its `memory/` (the known list, the bug-class counts) holds planted bugs.
- **What a method finds is counted from the Hunters' files only,** written before any role could
  have read history. What the Decider, a Fixer or a checker adds afterwards is not recall.

Why: in the third dry run (2026-12-02) three defects were planted in a local copy of the roadmap
repository as one commit on top of the maintainer's history. None of the 97 shell commands the
three Hunters ran read history, so the hunt itself was blind. From Prove on every role did (21
commands), as their pages ask: the Decider and each Fixer found the maintainer's original line in
the parent of the snapshot commit, and both code fixes were that line restored. So the proofs and
the fixes of that run say little about how the loop does on a defect whose right answer is not in
the history, and its recall can be counted for the Hunt only. The Coach's own bar for such a run,
which waits on the owner, is in [open-questions.md](open-questions.md#from-the-2026-12-02-dry-runs).

### The design of the next planted run

Austin decided 2026-12-02. This is the design of the blind recall test, for the next planted run.
It has not been run, and no script builds it.

1. **The plants are 6 to 8 fixes the maintainer already merged, rewound.** In a copy of the
   repository, each chosen fix is reversed, so the bug it fixed is back, and the tests that fix
   added are left out. Every plant is then a real bug with a known witness and a known right
   answer: the maintainer's own fix. The fixes are spread over shapes and over harm reach, at
   least two areas carry no plant as controls, and no fix is one a prompt cites or describes.
2. **The history is squashed, so no plant is visible in a commit.** The copy is one root commit
   with no parent, in a fresh clone with no other ref, no reflog entry and no remote, as the
   first point of the section above says. `git log`, `git log -S`, `git blame` and `git show`
   then show neither a reverting commit nor the maintainer's fix. Spreading the plants into a
   rebuilt history is not used for this run.
3. **The answers are held outside the workspace.** The list of the rewound fixes (the pull
   request, the site, the mechanism, the witness) is kept by the owner, outside the kit, outside
   the state folder and outside every role's workspace. It goes to the Coach only after every
   Hunter's files are written. Roles get no network access to the maintainer's repository, where
   each fix can be read.
4. **Everything else is a normal run:** the same prompts and tools, Hunters that are never told
   anything was planted, its own state folder, and recall counted from the Hunters' files only.

A fresh agent that is no role of the run builds the copy, and the run starts only on the owner's
approval. How the result is scored and what it may change is the recall bar, which is not decided
([open questions](open-questions.md#from-the-2026-12-02-dry-runs), questions 8 and 30).

## Sealed answers and held-out cases

An agent that can read the expected answer is not being tested.

- **The expected answers for held-out cases are never in this repo**, and never anywhere the agent
  under test can read. The owner keeps them in a private folder outside every agent's
  workspace. The cases in `data/test-set-seed.md` are the tuning set: public, and used to develop
  prompts. The description of a planted bug is sealed the same way.
- **Replay in a sealed clone.** For each case, make a fresh clone cut at the case's base commit with
  no later refs (`git clone --no-tags --single-branch`, then reset to base and drop the remote).
  The agent gets no network access to GitHub and no copy of this kit's `data/` folder. A run that
  cannot show how it was isolated is void, not a pass.
- **Hold cases back.** Choose a held-out set with the same rule as the tuning sample
  ([test-set-seed.md](../data/test-set-seed.md#2-should-become-a-pr-real-bugs-merged)), using a
  private seed. Nobody tunes against it. Report tuning and held-out results side by side. A gain on
  tuning cases that does not show on held-out cases is overfitting.
- **A cited item is taught, not held out.** An item a prompt names by PR number, or describes
  without the number, no longer tests that prompt.
- **Held-out prompts must not leak the target.** The task text for a held-out case says what to scan,
  never which bug to look for or which file it is in.

## Running an evaluation

- **Write the expected change down first.** Before the run: which cases should change, in which
  direction, and what result would show the change is worse. Store it with the run.
- **A tie is `no_signal`, not a pass.** When the baseline and the change both get every case right,
  the set cannot tell them apart. Record `no_signal` and add a case that separates them before
  claiming anything.
- **Run nondeterministic agents k = 3 times** per case and compare medians. One lucky run is not a
  result. Where a set was run once per arm, say so: a single partial difference is noise.
- **Small numbers get a label.** Any rate with fewer than 10 resolved cases behind it is printed with
  "too few to act on", and no adoption decision rests on it alone.
- **The baseline is run, not imagined.** "Better than before" needs the old prompt, model and tools
  actually run on the same cases. A remembered or estimated baseline counts as no evidence.
- **Expected answers are versioned.** Changing an expected answer after seeing a result makes a new
  test-set version. Results on different versions are not compared.

## What counts as evidence

A result counts toward a claim that the loop, or a change to it, works only when it has:

1. a prediction recorded **before** the result was known;
2. an observable result someone else could check (a PR state, a test log, a commit);
3. an effect on a decision (it changed, or could have changed, what was adopted or routed).

**Failures count the same as passes.** A run that went against the prediction is reported with the
same weight and in the same place as one that went for it. **Matching a result to a claim after the
fact earns no credit**: if the prediction was not written first, the result is an anecdote.

Natural cases (real runs on the real repo) and synthetic cases (fixtures written for the test set)
are reported separately. A high synthetic pass rate with zero natural cases supports no claim of
value, and sets no quota or target.

## Adding a rule, a field or a gate

Most proposed improvements add something. Adding is cheap. Carrying it is not. A rule, schema
field, check or gate is added only when its proposal says:

- **the decision it feeds**: which route, adoption or refusal reads it;
- **what it would have changed**: a real incident it would have caught, or, for a new failure
  mode, a recorded prediction of what it will catch;
- **its removal condition**: what result, or how long without firing, retires it;
- **one thing to remove or merge**, or why nothing can go.

It then enters as a trial with a bar written before the result
([process.md, section 8](process.md#8-how-a-rule-changes)). A gate that has never changed an
outcome after its review period is removed. The gate-removal checks apply the same idea to code:
`python3 gates/run_mutants.py` deletes each blocking check of the publish gates and a test must
fail, and `python3 scripts/mutation_check.py` does the same for the v0.3.1 publisher. A gate no
test notices is ceremony.

## Turning repeated feedback into rules

When the maintainer makes the same kind of comment twice, the Coach proposes a durable rule: a
lint rule, a test, or a line in the code standard ([code-standard.md](code-standard.md)). The owner
approves it before it lands. The Coach never edits anything itself.

The same applies to the loop's own finds. When the same class of bug is proved three times, the
item is routed `prevent`: one guard (a lint rule, a test or a CI check) is proposed to the
maintainer, preferring one structural fix behind several bugs. Track repeat classes per run. They
should fall toward zero.
