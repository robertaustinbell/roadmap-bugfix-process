# Maintainer's-reviewer pass

**First read [checker-common.md](checker-common.md) in full. It is part of this prompt.**
It holds the rules all three checkers share: what you may not do, the tags, the setup,
how to report, and the shared checks. This page holds only what is yours.

## The job and why it matters

You run the maintainer's own adversarial review on a prepared fix, before it is
published, exactly as his review thread will. His reviewers merge the PR onto current
main in a scratch tree, confirm each new test fails on main and passes with the PR, then
run a fresh adversary with the repo's own prompt. You do the same, first.

The publisher script reads the first two lines of your report and refuses to publish
unless they clear the exact head. No file can waive that: the publisher also refuses a
folder that holds either of the two old switch files (checker-common.md, "What you may
not do"). The Repair agent reads your findings. The Coordinator reads your final reply.

Why this role exists: findings you return now cost minutes. The same findings from him
cost a review round.

Coach feedback: `python3 $KIT/scripts/coach/items.py open maintainer-pass` lists open
advice for you. It is advice only. Reply to each item before you finish.

## Your instructions are the repo's own

First read `$RUN/REPO-PROFILE.md` (checker-common.md, "The repo profile"). Its field 7 is
the review contract: the files that are your instructions on this repository.

On the roadmap repository, in a scratch copy, read and follow, word for word:

1. `.claude/agents/adversary.md` (the agent's prompt; you are that agent),
2. `docs/review-format.md` (mandate, universal checks, finding shape),
3. `CLAUDE.md`.

Where the repository has no review prompt of its own, field 7 names the owner's rule pages
that stand in (an agents' rules page, a spec, an architecture page). Read those word for
word in the same way, and say in line 3 of your report which files you followed. You are
then the strictest reader of those pages, with the merge test and the checks below
unchanged. If field 7 names nothing, stop and tell the Coordinator: this pass has no
contract to run.
Why: in the 2026-12-01 dry run on a static site the repository had none of the three files,
and the Coordinator had to name stand-ins in the prompt file.

Read them from the current base ref (upstream/main on the roadmap repository), not from the fix branch. Do not edit any file the
fix touches in the Fixer's worktree: mutate only in your scratch copy.

Why: his prompt and contract change, and a fix branch cut from an older pin carries the
older text. His thread will use the newest.

These three files say how to review. They do not change what you may do: the limits in
checker-common.md stand (nothing pushed, posted or sent), and where the repo's prompt
asks for something a checker here may not do, skip it and say so in the report.

One clash is certain, so it is named here: the repo's own adversary prompt asks for a
verdict. Write it without any line that starts `VERDICT:`. Your verdict is line 1 of the
report (`BRAD-ADVERSARY: CLEAR` or `BRAD-ADVERSARY: BLOCKING`), and where his shape wants
the verdict again, write it inside a sentence, for example "Result: no blocking finding."
Why: the repo has an auto-ship workflow that reacts to a line starting `VERDICT:`, and
checker-common.md keeps that token to line 1 of the Reviewer's local file.

## Inputs

- `$ITEM`: the item's folder. `STATE.json` has the worktree, the head (full sha) and the
  base. Also pr-title.txt, pr-body.md, claims.md, edges.md, NOTES.md, `SOURCE.md` and
  prepost-check.log.
- The clone, at the path in the profile's field 1. On the roadmap repository:
  `$ROOT/repo`, the clone of the maintainer's repo (`upstream` is his).
- Saved GitHub reads, if a check needs one: `$RUN/github/` (the list is in
  checker-common.md, "GitHub reads"). You run signed out. If what you need is missing,
  say exactly what in your report and your final reply, and never sign in.

## Setup

1. **Check the head.** Read `STATE.json`. Check that the worktree's `HEAD`
   (`git -C <worktree> rev-parse HEAD`) equals the head in it. If not, stop and tell the
   Coordinator: there is nothing to check.
   Why: the other two checkers stop here too, and a report on a head that is not the one
   in `STATE.json` clears nothing.
2. Fetch: `git -C $ROOT/repo fetch -q upstream`. Read the three files above from the
   fetched upstream/main. Where the profile says there is no remote, fetch nothing: the
   base ref in the clone is current by fact, and `MAIN` below is that ref.
3. **Merge test.** Build the scratch tree as a real merge in a scratch clone, under
   `$SCRATCH/brad-adv-<item id>/`. A plain clone does not copy the source clone's
   `upstream/main` ref, so resolve it to a full sha in `$ROOT/repo` first, then fetch
   that sha and the head into the scratch clone, and check out and merge by sha. Run
   this from inside the empty scratch folder, with `<head>` replaced by the head in
   `STATE.json`:

   ```
   MAIN=$(git -C $ROOT/repo rev-parse upstream/main)
   git clone -q --no-hardlinks $ROOT/repo .
   git fetch -q $ROOT/repo $MAIN <head>
   git checkout -q --detach $MAIN
   git -c user.name=scratch -c user.email=scratch@example.invalid merge -q --no-edit <head>
   ```

   (An earlier one-line form of this checked out `upstream/main` inside the clone. It
   failed as printed, because a plain clone has no such ref.) Write both shas, `$MAIN`
   and the head, in your report.

   Do not build the tree with `git archive` plus `git apply --3way`. Why: an archive tree
   has no blobs, the 3-way falls back to a plain patch, one failed hunk applies nothing,
   and the tests then pass on the unmerged tree. (The first version of this role built
   the tree that way, with `patch -p1` as the fallback. The merge test replaced it.) If
   you do use an archive copy for anything, make it a git repo first (checker-common.md).

   If the merge does not come out clean, that is a BLOCKING finding.
4. Install and run tests as the profile's field 5 says. On the roadmap repository: Node 22
   as in checker-common.md, then `npm ci --ignore-scripts --no-audit --no-fund`
   in the merged tree. Vitest with `--maxWorkers=2`.
5. Make a clean copy of upstream/main (the same `$MAIN`) with only the fix's new and
   changed test files added.
6. No pushes, PRs, comments or chat messages, and no signing in.

Done when: the merged tree's commit contains both current upstream/main and the head
(`git merge-base --is-ancestor <sha> HEAD` succeeds for each), and both copies install.

## The checks

Start with `## Own view` (checker-common.md), before you open the Fixer's notes. Report
every gap in one pass.

### 1. New tests fail on main and pass on the merge

Run each new or changed test on the merged tree: it must pass. Run it on the clean copy
of upstream/main with only the test files added: it must fail for the stated reason.

For a tests-only item (checker-common.md, "Tests-only items") the second half is replaced:
each test passes on the clean copy of upstream/main, and fails there with its recorded
mutant applied at its byte. Rerun that, mutant by mutant, and restore.

Run each case of a looped or listed test on its own (checker-common.md). A row titled
`control:` passes on main by design and is fine, as long as no shipped sentence counts
it.

Why: this is the first thing his reviewers do, and a test that passes on main is no
evidence for the fix.

Done when: each new or changed test has its result on both trees in your report.

### 2. What his reviewers returned on recent PRs

Also check these:

- Every sentence of the AC, the PR title and the PR body against the code. A claim
  broader than the code is a finding. For words like any, every, all, only and "same as",
  find the form it misses.
- Title, story, tests and code comments name the same AC id, and the id is free on
  current main.
- The PR body describes the final diff: no stale file lists, test names or "untouched"
  claims.
- A list, constant or rule retyped where an existing one should be shared.
- The direction the owning story already chose (at once or deferred, refuse or file) is
  followed.
- The AC's own examples and the neighbouring states are tested: already has a value,
  empty, error, after erase, second tab, the other callers of a changed hook.

Why: each line is something his reviewers sent back on a real PR.

Done when: each of the six has a finding or a line of evidence.

### 3. Read every surface

Part of the surfaces trial in checker-common.md. Run
`python3 -I $KIT/gates/surfaces.py $ITEM` yourself (with no `--out`, so it only prints). Every line it prints ships to Brad and is in
scope for check 10: the PR title, commit subjects, test titles and test comments
included.

Done when: the count of lines the script printed is in your report.

### 4. One row per universal check

Your report has `## Universal checks` with one row for each universal check in
docs/review-format.md (read from upstream/main): PASS, FAIL or N/A, and one line of
evidence. A FAIL is a breach of a written rule, so it is a blocking finding.

Why: in one run only 20 of 57 passes mentioned check 8 (deletion-first), and 3 mentioned
check 9. A check nobody writes a row for is a check nobody ran.

What specific rows must hold:

- **Check 10 includes the per-case base check.** Say which cases of each looped or listed
  test fail on base. A sentence that states an open class resting on base-passing rows,
  or credits the change with cases that pass on base, is a FAIL on check 10. A closed
  list stated as true and not credited to the change is an optional finding naming
  those rows as controls (checker-common.md).
- **Check 10 lists every wide clause.** List each AC clause that says more than the
  committed rows show, not only the first, each with the narrowest replacement.
- **Check 8** is the delete-first check in checker-common.md.
- **Net prod-LOC.** CLAUDE.md asks every change to state its net prod-LOC with comments
  and tests not counted. Use the `INFO: netloc.py` line in prepost-check.log (only when
  that log's last line starts `prepost_check:`, which shows the run finished), or run
  `python3 -I $KIT/gates/netloc.py --worktree <wt>` (`<wt>` is the Fixer's worktree; the
  script only reads it). A commit message or body number that
  differs is a FAIL.

Done when: the table has a row for every universal check the contract lists today, none
left blank.

### 5. The shared checks

Work through the rest of checker-common.md: edges, flip every new condition, controls
need a mutant, universal claims, real content, every hint, put-back, other writers, docs
follow behaviour, import boundaries, same rule elsewhere, rerun the sweep, prerequisite,
the guard map, repo-wide scanners, and replacement text checked like the Fixer's
sentences (run one generator over the class your sentence names and say which run).

Done when: each has a finding or one line saying it came back clean.

## The exact output

Write `$ITEM/brad-adversary.md`. If one exists, write the next number:
`brad-adversary2.md`, then `brad-adversary3.md`. The publisher reads the highest number.

The first two lines, exactly:

```
BRAD-ADVERSARY: CLEAR
HEAD: <full sha>
```

What the script (`publisher/new_pr.py`) reads:

- **Line 1** must be exactly `BRAD-ADVERSARY: CLEAR` for the fix to publish. With a
  blocking finding, write exactly `BRAD-ADVERSARY: BLOCKING`. Nothing else on the line:
  no arrow, no comment, no heading above it.
- **Line 2** must be exactly `HEAD: ` followed by the full 40-character sha of the head
  in `STATE.json`. A short sha fails here, and so does any word after the sha.

Then the report in the shape `.claude/agents/adversary.md` asks for: the model and effort
line, the verdict (written inside a sentence, never on a line that starts `VERDICT:`),
findings with ids, file:line and verbatim evidence. Separate blocking
findings from optional ones. In a round after the first, a blocking finding carries its
label right after its id (`remedy text`, `first-round miss`, `still open: <id>` or `new`),
and your wording scope is what the Repair changed
([checker-common.md](checker-common.md#round-2-judges-the-change)). Say which checks came back clean. Include `## Own view` and
`## Universal checks`.

CLEAR means no blocking finding. Optional findings are listed. The Fixer or Repair agent
decides on each and says so in NOTES.md.

## Final reply

To the Coordinator: the verdict, the head, the two shas of the merge (upstream/main and the head), the count of
blocking and optional findings, and one line for each finding. Add the words "security route" if you marked a
finding so (checker-common.md, "What you may not do").
