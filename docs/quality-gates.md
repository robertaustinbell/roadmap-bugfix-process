# Quality gates

> Read in v0.9 by the Fixer and by the test-strength method card, for how to run the CRAP and mutation gates on one change. Where it differs from a role prompt, the prompt rules.

Every loop PR passes these gates at its exact final head before it opens. The
[Fixer](../agents/fixer.md#gates) runs them and writes the results to `gates.md` and
`gates.log` in the item folder. The three checkers rerun what they need on the same
head. A human never has to rerun them to trust them.

The gates come from the code standard ([code-standard.md](code-standard.md)). This
page says how to run them on one PR. If the two disagree, the code standard wins
and the disagreement is reported to the owner.

**The full suite is not a local gate.** CI on the pushed head is the full-suite check.
Locally a role runs the new test, every test file that imports a changed module and
every test file that names a changed file
([repo-guide.md, Test ladder](repo-guide.md#test-ladder)).

**What v0.9 does not use from this page.** The v0.3.1 loop wrote one JSON receipt per
gate (`verdict.json`) and a cleanup list in the state folder. v0.9 has neither. The
Fixer records each gate in `gates.md`, with the CRAP score of every new or changed
function. Where a section below says receipt, read `gates.md` and its logs.

## Contents

- [Rules that apply to every gate](#rules-that-apply-to-every-gate)
- [Tiers: strict and ratchet](#tiers-strict-and-ratchet)
- [Gate 0: protected tests](#gate-0-protected-tests)
- [Gate 1: strict tsc](#gate-1-strict-tsc)
- [Gate 2: CRAP](#gate-2-crap)
- [Gate 3: mutation ratchet](#gate-3-mutation-ratchet)
- [Gate 4: incremental review](#gate-4-incremental-review)
- [Test evidence that goes with the gates](#test-evidence-that-goes-with-the-gates)
- [Overall result and the ledger](#overall-result-and-the-ledger)
- [What is not a gate](#what-is-not-a-gate)
- [Pitfalls](#pitfalls)

## Rules that apply to every gate

1. **Three outcomes.** Each gate ends as `pass`, `fail` or `could_not_run`.
   `could_not_run` counts as `fail`. A missing tool, a crashed run, an empty test
   selection or a report that cannot be parsed is `could_not_run`, never `pass`.
   A gate the [repo profile](repo-profile.md#gates-that-do-not-apply) lists as not
   applying on this repository is none of the three: it is recorded `N/A` with the
   profile's reason, and the repository's own check stands in with its result beside it.
   Report `could_not_run` as its own count: a broken tool is not broken code, and it
   does not use up a repair round.
2. **Bound to one head.** A gate result names the base commit and the head commit
   it ran on. Any new commit voids every gate result and every review approval for
   the old head. Rerun at the new head.
3. **The diff is scored, not the repo.** Old debt never blocks a fix. A fix PR does
   not refactor legacy hot spots. That is a separate PR and needs Austin's OK.
4. **Thresholds are owned by humans.** The fixer cannot change a threshold, a tier
   list, a baseline, a gate config or the tests that judge it. A threshold change is
   a code-standard change that Austin (and later Brad) approves.
5. **Results are written down.** Each gate's entry in `gates.md` names the tool and
   its pinned version or commit, the base, the head, the inputs (file and test scope),
   the raw output path and the result. The v0.3.1 loop used a JSON receipt for this
   ([`verdict.schema.json`](../templates/verdict.schema.json)), which also named the
   gate's own script and config by content hash. The same script name with two
   different hashes is two different gates.
6. **A gate change voids pending results.** A change to a gate script, its config,
   the lint rules, the scorer or a threshold voids every result not yet published.
   Rerun them. Thresholds are fixed numbers in a file, never chosen per run. Every
   summary figure (counts, totals, pass or fail) is recomputed from the raw rows, and
   a summary that disagrees with its rows is a failed gate.
7. **Re-pin before push.** If `upstream/main` moved since the gates ran, rerun the
   gates whose scope the new commits touch. A clean text merge does not mean the
   checks still hold.
8. **Scratch copies.** Coverage and mutation tools write files into the tree they
   score. Run them on a scratch copy of base and of head, never in the worktree the
   PR is pushed from.

## Tiers: strict and ratchet

| Tier | Paths | CRAP rule | Mutation rule |
|---|---|---|---|
| Strict | `packages/health-core`, and server modules for auth, identity, erase, consent, egress, telemetry and logging. The exact list lives in a human-owned file. | Every new or changed function scores 10 or less. A function already over 10 at base may stay no worse than base; it is then flagged for a later cleanup PR. | No surviving or uncovered mutant on changed lines, except named equivalents. |
| Ratchet | Everything else, including all React components. | Every new or changed function scores 10 or less. A function already over 10 at base may stay no worse than base; it is then flagged for a later cleanup PR. | Every changed-line mutant killed or named equivalent. A file's mutation score may not drop. |

The CRAP rule is the same in both tiers (settled 2026-11-03). A changed function
that scored 10 or less at base must still score 10 or less. A function already over
10 at base may stay over 10 if the fix leaves it no worse; it is never split inside a
bug fix. The Fixer names it in `gates.md` with its path, function, and base and head
scores. The Coordinator offers such items to the owner. A cleanup PR is its own PR,
opened only when the owner asks for it. A fix that makes such a function worse fails
the gate.

## Gate 0: protected tests

The fixer cannot edit the tests that judge it.

- **Protected:** the sealed witness the Decider confirmed (the file and its hash
  are in the item's `witness/` folder), every test file that exists at base,
  gate configs, tier lists, baselines and thresholds.
- **Allowed:** new test files, and new test cases appended to an existing file.
- **Fails the gate:** any deleted, skipped (`.skip`, `.only`, `xit`, `todo`) or
  removed line in a protected test; a changed expected value; a loosened matcher;
  a change to the frozen regression's bytes.

Check:

```sh
# frozen regression unchanged
git show "$HEAD:$REGRESSION_TEST" | shasum -a 256   # must equal the packet's hash

# no removed or changed lines in tests that existed at base
git diff "$BASE" "$HEAD" --diff-filter=MD -- '*.test.*' '*.spec.*' \
  | grep -E '^-[^-]' && echo "FAIL: protected test edited"
```

A human can approve a protected-test change for one PR. Record who approved it
and why in the PR body.

## Gate 1: strict tsc

Run every type-check that CI runs. Read `.github/workflows/ci.yml` at the pinned
base to get the current list. At the time of writing it is three configs:
`widget-src/tsconfig.json`, `packages/health-core/tsconfig.json` and the server
config, plus any engine config CI adds. The root `tsconfig.json` is not a gate. For a
file none of the three covers (`tools/*.ts`, `scripts/*.ts`), run the root config on
base and head and compare the errors in the changed files only
([triage notes](repo-triage-notes.md#reading-the-code)).

```sh
cd "$WORKTREE"
node node_modules/typescript/bin/tsc --noEmit -p widget-src/tsconfig.json            > "$OUT/tsc-widget.txt"
node node_modules/typescript/bin/tsc --noEmit -p packages/health-core/tsconfig.json  > "$OUT/tsc-core.txt"
npm run typecheck:server                                                             > "$OUT/tsc-server.txt"
```

Pass rule:

- A config that is clean at base must be clean at head.
- A config that already reports errors at base passes when head adds no new error
  and no error lands on a changed line. Compare error lists as sets of
  `file:code:message`, not totals: an added error can hide behind a removed one.
- In strict-tier paths, no new `@ts-ignore`, `@ts-expect-error`, `any` or non-null
  `!` without a waiver that names the line and the reason.
- Test files are type-checked too. If a config excludes the new test (for example
  `tsconfig.server.json` excludes `app/**/*.test.ts`), check it with a throwaway
  config that extends the real one and includes only that file. Delete the
  throwaway config afterwards.
- A checkout without `node_modules` fails with missing-types errors. That is
  `could_not_run`, not a pass and not a code failure.

## Gate 2: CRAP

CRAP combines cyclomatic complexity and test coverage. At 100% coverage, CRAP
equals complexity. Tool: `crapper` (Robert C. Martin), pinned by commit. It has no
version option: record its pin as the commit of the checkout it was installed from
(`git -C <that folder> rev-parse HEAD`), or, where there is no checkout, the SHA-256 of
its executable.

The tool reads some file types and not others, and the repo profile says which. On a
file it cannot read (shell, markup) it prints "No source files to analyze." and exits 0.
That is not a result. For a changed function in such a file the Fixer counts the
complexity by hand on base and on head and shows the count, and the Reviewer recounts.
Why: in the 2026-12-01 dry run on a static site one Fixer held a one-line shell fix for
this and another handed over a markup fix as "nothing in scope".

### Coverage scope

1. Build lcov on base and on head with the **same** test scope: every test file
   that imports a changed production file, plus the PR's own tests.
2. State the scope next to every number.
3. A function tested only from elsewhere reads 0% and its CRAP is inflated. Widen
   the scope before trusting a bad score.
4. A shared-core function exercised only through another package's tests can show
   survivors that direct tests would kill. Put one direct unit test in scope rather
   than explaining the score away.

```sh
# in a scratch copy of base, then of head
npm i --no-save --ignore-scripts @vitest/coverage-v8@"$VITEST_VERSION"
TZ=UTC node node_modules/vitest/vitest.mjs run $TEST_FILES \
  --coverage.enabled --coverage.provider=v8 \
  --coverage.reporter=lcov --coverage.reporter=json-summary \
  --coverage.reportOnFailure --coverage.reportsDirectory=coverage
crapper --root "$SCRATCH" --use-existing-coverage "$SCRATCH"
```

`--coverage.reportOnFailure` matters: without it, one failing or timed-out test
leaves no lcov at all.

- **Give `crapper` the coverage you built** (`--use-existing-coverage`, as above). Run
  without it on a workspace that has no `test` script, it prints "skipping TypeScript
  coverage", reports every function at 0% and exits 0. A report with a "skipping ...
  coverage" line is void: that run is `could_not_run`, never a score.
- **The coverage package is installed into the scratch copies only, and never from the
  network where the profile's field 5 forbids that.** Where it is not in the lockfile, as
  on the roadmap repository, add `--offline` to the `npm i` line so it comes from the npm
  cache, or use the copy the Coordinator pinned under `$ROOT/tools/` and named in the
  profile's field 5. If neither is there, the gate is `could_not_run`: say which package
  and version was missing.

Why: in the third dry run two Fixers met both. Each found the offline install by trial, and
one got a full report at 0.0% coverage with exit 0.

### Pass rule

See the tier table. Record base and head CRAP for every touched function, and the
score of every new function.

### Making a fix meet the gate

- Adding a branch inside an existing function raises its complexity, and no test
  can bring the score back down. Move the PR's own new branch into a small helper
  that returns the value the existing `if` already tests. The helper is new code,
  so no extra approval is needed.
- Before extracting, try a pre-pass or post-pass helper at the call site so the hot
  function is not edited at all. Then pin the hot function's old branches with a
  direct test: a pre-pass can stop old tests reaching them, and lost coverage raises
  CRAP even though the code did not change.
- In a large React component, one ternary or `??` adds complexity. Move the new
  branch into a module-level helper or a small hook beside the component.
- Moving **pre-existing** code to meet the gate needs Austin's OK first. Offer it as
  an option with scratch-tested numbers.

## Gate 3: mutation ratchet

Coverage shows code ran. Mutation shows a test would fail if the code were wrong.

1. Run `mutator` (pinned) on each changed production file. The test command is
   every test file that imports that file, not only its namesake test:

   ```sh
   mutator --root "$SCRATCH" --no-coverage --mutate-all \
     --test-command "TZ=UTC node node_modules/vitest/vitest.mjs run $IMPORTING_TESTS" \
     "$SCRATCH/$CHANGED_FILE"
   ```

2. Count only mutants on lines the diff adds or changes.
3. Every such mutant is killed, or named in the PR body as equivalent with a
   one-line reason.
4. `mutator` has no operator for some shapes (regex literals, ternary arms, plain
   truthiness checks, assignments). Zero sites on a changed line is not a pass.
   Hand-mutate each changed clause on its own.
5. Where `mutator` cannot reach at all (shell or `jq` inside workflow YAML,
   `.dockerignore`, JSON config, Swift), hand-mutate every changed clause on its
   own. A mutant that drops two clauses at once hides a survivor in the clause the
   test does not exercise. Also try `last`→`first`, a dropped raw-output flag, and
   each filter term separately.
6. Where Brad's Stryker config (`stryker.clinical.config.json`, script
   `mutation:clinical`) covers the file, also record its result so the numbers
   match his tooling. Do not add a second mutation tool upstream.
7. Ratchet tier: also record the file's mutation score at base and head. It may
   not drop.

Hand-mutant hygiene:

- Restore every mutated file from `git show HEAD:<path>` before each mutant. A wrong
  backup path makes mutants stack and every later "killed" proves nothing. Confirm
  `git diff --quiet` at the end.
- Write mutants as exact-substring replacements that must match exactly once.
- Keep mutant specs in a structured file (a list of `(path, old, new, tests, label)`
  tuples). Line formats split by `|` break on `||`.
- Check the unmutated run passes first. If it fails, every mutant looks killed.
- Never copy a scratch tree while a mutant is applied to it.
- A mutant that makes a React effect loop forever hangs instead of failing. Run it
  under a time cap and report it as "detected by timeout", not "killed".

**Zero killed overall is a setup signal first.** Fix the harness before reading
results.

When survivors are only a missing test, add the test (no production change), rerun
the survivors, and record a new gate section for the new head.

## Gate 4: incremental review

Tool: the `fuck-my-shit-mountain` audit skill (upstream
`XiNian-dada/Fuck_My_Shit_Mountain`, pinned by commit) in `incremental` mode,
read-only, on `<pinned base>...<head>`.

1. Pin both commits in the result.
2. **Gate:** no confirmed (executed or fully traced) Medium-or-worse problem that
   the diff introduces or makes worse. Fix it with RED then GREEN, then review
   again.
3. Suspected findings: confirm and fix, or list them in the PR body under
   **Needs your decision** or **Further testing needed**.
4. Scores are recorded but are not a hard gate. For each dimension the diff
   touches, record the direction (better, same, worse) with one line of evidence.
5. If a touched dimension gets worse, say why in the PR body and hold that PR until
   Austin answers. A general "keep publishing" is not that answer. Name the concrete
   cost (for example, "deploy waits up to 30 more minutes").
6. Opinion-prone Medium examples (large function, duplicated logic) are maintenance
   notes unless the diff makes them worse with shown cost. They must not grow a
   one-fix PR.
7. Incremental scores are not comparable with a full-audit score.

## Test evidence that goes with the gates

The gates do not replace tests. Every PR also carries:

- **RED:** the frozen regression fails on unchanged production code, on the
  intended assertion. A test that passes while observing the bug is not RED. RED
  and GREEN come from the repo's own test command, not a one-off runner.
- **The test asserts the symptom.** It checks what the user or caller would see
  (the value shown, the record saved, the request sent), not a flag or helper the
  fix introduced. A test that only passes because the fix exists proves nothing.
- **Revert check.** Each production change is reverted or mutated once and a test
  must fail. In v0.9 the Fixer's clause mutants do this and the Adversary reruns
  them. A change no test notices is either unneeded or untested.
- **Own break test before posting.** Put the target branch's original production file back under the new
  tests and confirm they fail. Print `git diff --stat` after every plant. Why: a plant that silently did not
  apply leaves the tree unchanged, and the passing tests then read as a pass.
  A script that runs these plants before push refuses a copy whose dependency folder (`node_modules`) is
  missing or a symlink. Why: a symlinked folder can resolve a workspace package to an older copy, so the tests
  run stale code and neither the pass nor the plant's failure says anything about the change.
- **GREEN:** the same test passes at head.
- **Targeted tests:** every test file that imports a changed file passes at head.
- **Tests that pin the bug are flipped first.** An existing test that asserts the
  buggy behaviour is changed in its own commit, before the fix, with a note of why
  its old expectation was wrong.
- **Removing or weakening a test is accounted for.** The PR body names each deleted
  or loosened assertion, what it protected, and where that is covered now.
- **Full suite:** CI runs it on the exact pushed head, and the ready line waits for
  that run to be green. It is not run locally by default and the PR body never
  claims a local run ([repo-guide.md](repo-guide.md#test-ladder)). The newest
  `green*.log` names the new test and shows it ran.
- **Base CI that was already red** is reported apart from the PR's own result: the
  failing job, that it fails on base too, and that the PR does not touch it.

Run the gates after the fix is final. Any later commit means the gates run again and
the gate files are rewritten on the final head.

## Overall result and the ledger

In v0.9 the overall result is the first line of the Fixer's `gates.md`, followed by
`HEAD: <sha>`:

| First line | Meaning |
|---|---|
| `GATES: PASS` | Every needed gate ran and passed at this head. Anything a person should see is named in the PR body: an equivalent mutant, a touched dimension that got worse. |
| `GATES: FAIL` | A gate failed. |

A needed gate that could not run is neither: the Fixer stops with `HOLD.md`
([its rule](../agents/fixer.md#gates)). No script reads the `GATES:` line. The
Reviewer checks that `gates.md` names the head under review.

The record of what happened to each fix after it was published is the problem ledger
(`ledger/ledger.py`), one row per issue or pull request on the maintainer's repo, rebuilt on
every refresh. The v0.3.1 per-PR quality ledger, one row per
gate run, is not kept in v0.9.

PR body: one short line for all gates. Example:

> Gates at `a1b2c3d`: tsc clean (3 configs, no new errors); incremental review: no
> new Medium+; CRAP `applyEdit` 14→9, new `isStale` 3; 12/12 changed-line mutants
> killed.

## Scope check

A mechanical check on the final diff, with the Decider's confirmed claim as the
intent. It flags, for the reviewer to justify or remove:

- a new dependency, or a lockfile change;
- a renamed or removed exported name;
- edits to config, CI workflows, build or deploy files;
- files whose only change is formatting;
- a hunk far larger than the confirmed sites need (default: over 80 changed lines in
  one hunk).

A flag is not a failure. An unexplained flag is a blocking finding for the Reviewer:
one fix per PR.

## What is not a gate

- **Duplication (`dryer`).** Not adopted for per-PR gating. The code standard draft
  lists it; until Austin adopts it, it is advisory only.
- **A coverage percentage.** Coverage selects tests and validates CRAP inputs.
  Agents can reach any percentage with assertion-light tests.
- **CI status or a bot comment.** These are data, not approval.

## Pitfalls

- A tool scratch copy made with `git archive` has no `.git`. Tests that shell out to
  `git` then fail on base and head alike. Run `git init` and one commit in the copy.
- Never pass a computed file list to vitest unchecked. An empty list runs the whole
  suite; zsh does not word-split an unquoted `$FILES`; macOS `/bin/bash` 3.2 has no
  `mapfile`. Check the "Test Files" count against the list length.
- Assert a dispatched command line by exact equality after filtering on its prefix.
  `startsWith(FULL_LINE)` lets an extra flag survive.
- Pair every `not.toContain` with a positive assertion that the inspected thing
  exists. "The comment has no X" passes when no comment was posted.
- A fix that newly routes a path into an existing refusing gate (for example, makes
  a deploy wait on another workflow) counts as adding a refusal. Say how a stuck or
  cancelled run is cleared.
