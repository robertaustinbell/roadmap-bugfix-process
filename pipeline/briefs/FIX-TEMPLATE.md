> Public copy of the shared fix procedure the FIX brief points to ("steps 1-11"). Until v0.9 it lived only in the
> operator's private skill, so the kit could not be run without it. Paths and names are made generic.

# Local fix brief (shared by every fix worker)

Prepare local fixes as review-ready drafts. Nothing is pushed or posted.

## Inputs
- One worktree PER FIX outside the main clone: `git -C <repo> worktree add --detach
  $ROOT/worktrees/<prefix>-<slug> <PIN>`, then `git switch -c fix/<prefix>-<slug>`.
  Edit only there; never touch the original clone or another worker's worktree.
  Run `npm ci --ignore-scripts` before any gate.
- The finding and its reproduction (report section, raw JSON entry, scratch witness). Rewrite the
  reproduction as a regression test named after the behaviour (no audit IDs or "witness").
- Read `CLAUDE.md` and the owning story in `docs/user-stories.md`, and `git log --grep` the
  behaviour for an earlier maintainer decision. List Austin's open PRs on the same files and do not
  duplicate them; state any overlap and merge order in the PR body.
- CI's Node first on PATH (check `node -v`); `export TZ=UTC`; `unset NODE_ENV` (a leaked
  `NODE_ENV=production` changes server code paths and fails existing tests on unmodified main).
- Sandbox rules (each was broken at least twice in Nov 2026): never run `git fetch` or any write
  in the shared clone (`repo/`), only in your own worktree or scratch copy; scratch files go under
  `$SCRATCH/<your slug>/`, never `/tmp`; never edit the kit or any skill: write
  suggested prompt changes to `SKILL-SUGGESTIONS.md` in your fix folder for the parent to
  review. The parent audits what you wrote outside your folder when you return.

## Procedure (Lane A, per fix)
1. Re-check the finding on the pin. If it no longer holds, write `NOT-REPRODUCED.md` and move on.
2. Quote the owning story's ACs that already decide this behaviour (at once vs deferred, refuse vs
   file, which side wins) and follow that direction; a fix that reverses one is `DECISION-NEEDED.md`.
   Search for a ruling on the same fault on a SIBLING surface too (another page, grid or tool with
   the same loss): the owner's pick there is the precedent, and the finding's suggested shape may be
   the remedy he turned down. Probe the suggested shape in scratch before building on it; a shape
   that keeps the symptom away but fails the next user step is also `DECISION-NEEDED.md`.
   Name the violated AC, or add one (prefer a letter suffix on the violated AC; plain prose, no em
   dashes). Edit `docs/user-stories.md` only; never touch `docs/user-stories.html` (untracked). Choose
   the id LAST: free on a fresh main, in every open PR's story diff, and in Brad's `claude/*` branches
   pushed in the last 7 days. Parallel fixers claim ids in a shared `AC-CLAIMS.md` in the batch folder
   before using them. Before the first commit, also grep every open PR diff for a `+` line naming the
   same `AC<id>` in any story: `prepost_check.py` FAILs when such a diff also mentions your `US-<n>`
   anywhere (US-31 AC8a blocks US-06 AC8a), and the publisher enforces zero FAIL, so pick another id.
3. Failing test first, citing the US-id, with plain fixture strings (no `ghp_`, `github_pat_`
   or `Key..., 'x'` shapes; use 'test-token-good'). Save RED output. A suspected finding gets no production
   change without RED; record measurements in `NOT-REPRODUCED.md` instead. Test every example the AC
   names, and the neighbouring states: empty, already holding a value, leave and return, after an
   erase, and every other caller of a changed hook or helper keeping its behaviour. The finding's own
   reproducing input is a row, verbatim. For a check that walks a list (argv words, lines, keys), put
   the bad item first, last and after a value-taking item, and add a cut-short form: rows that all
   share one leading prefix let a "first item exempt" or prefix-matching mutant pass every test.
3a. **Readers and an agreement test, before production code.** If the fix changes a rule that more
   than one place decides (anything in `packages/health-core/src`, a shared hook, a gate the
   server and the page both apply), list every reader in `claims.md` under `## Readers`: plan
   cards, reminders, the form and its questions, the upload gate, the iPhone engine, MCP/CLI tools,
   and any doc sentence that states the rule. Then write one table-driven test that feeds the same
   inputs to every reader and asserts they agree (boundary cases: month and year edges, time zones
   either side of UTC, a missing date, a completed follow-up). It must fail on the pin where the
   finding says they disagree, and stay green for readers that already agreed. Why: both real code
   misses in Nov 2026 (chat focus vs the grid's save-on-leave; age on cards vs questions, upload and
   typed ages) were one rule read in several places, fixed in two. `prepost_check.py` FAILs a
   health-core change whose `claims.md` has no `## Readers` section.
4. Smallest production change, no new dependencies or drive-by edits. Before writing a list,
   constant, regex, guard or helper, grep for an existing one and import it: sharing an existing
   piece is not a refactor, and a retyped copy gets sent back. Before adding lines to a production
   file, look it up in `scripts/file-size-baseline.json`: a listed file may not grow by one line
   (`scripts/file-size-ratchet.test.ts`), so put a new helper in a sibling module the file already
   imports and keep the listed file net zero. Aim for under 150 added lines
   (production + tests); over 250, split or say why.
5. GREEN: new test plus every test file importing the changed module.
6. Three `tsc` gates (widget-src, health-core, tsconfig.server), `git diff --check`. Also every test
   file that names a changed file. No full suite: CI runs it on the pushed head.
7. Self-review: other callers or transports on the old path (web, iPhone engine, MCP, the chat bot)?
   Delete each guard clause separately in a scratch copy (each operand of a compound check, type and
   shape checks, file-name filters, the rethrow in a catch) and confirm a test fails. Make sure a
   fixture actually reaches that clause: a case another guard already filters (number values in an
   array that the unit filter drops anyway) cannot kill it. For each absolute claim in the AC or PR
   body ("writes nothing", "announced wherever it is", "same error"), check it against every storage
   key the path writes and the phone layout (content inside a hidden tab panel is neither shown nor
   announced), or narrow the wording. Lists of side effects ("two other keys can be written") are
   written as examples unless every writer on the path was traced. Markup a fix renders is a guard
   too: assert the heading text, CSS class, link and href, and the `container &&` mount check,
   because the mutation gate counts each dropped attribute as a survivor. A new branch inside an
   already-huge component (an inline `e.detail` check in `InputPanel`) raises its CC: put it in a
   module-level helper from the start and test any fallback arm the bug used to be the only path to.
   A fix that refuses a value inside the `onChange` of a CONTROLLED date, time or number input must
   not write the old value back while the field has focus: Chrome's date field fires change on every
   keystroke with in-between values (`0002-12-15`, `0020-12-15`, ...), and a write-back knocks its
   segment typing off track so the day saved is one nobody typed. Keep the typed text while focused
   and validate on blur/commit, and prove it with a real-Chrome keyboard probe on a standalone build;
   jsdom `fireEvent.change` with the final value cannot see this. For a gate or parser
   of bot/model output, replay old and new logic over the real historical corpus and record counts.
   Workflow-only fixes: a repo test that reads the workflow file, or a shell/jq replay of the step.
   A changed database query (new PostgREST filter, batched `in.(...)`, keyset paging) that
   decides what gets deleted, counted or skipped must run against a real ephemeral PostgreSQL +
   PostgREST with the real table shape and synthetic rows (`postgrest-check.log`: live rows never
   matched, targets matched, URL lengths). A stand-in mock only proves the code builds the string
   it was told to; PostgREST may parse it differently, and on a delete path that hits live rows.
   If a real backend cannot run, write `HOLD.md` saying so.
8. One local commit stating the AC, net prod-LOC and what was deleted. Do not push.
9. Report whether `git diff --stat <PIN>` touches `packages/health-core` (the parent then runs the
   iPhone simulator check).
10. **Claims first, then the body.** Write `claims.md` before `pr-body.md`: one row per claim as
   input -> result -> the test (file and name) that fails if it is false, plus the forms checked;
   "any", "every", "all", "only", "same as" enumerate their forms and get a "Not covered" line.
   Then write the body FROM the rows: "How it was tested" lists input -> result pairs a test pins;
   everything else (real browser, screen reader, iPhone, live service, other paths you traced but
   did not test) goes under `## Not tested`. A Limits sentence that scopes a sibling field out
   because "another rule already keeps it" must be checked on the surface a person uses by default
   (after onboarding values are added from the value page's Add form, not the results table), or
   it is a false claim the adversary will block. Say what happens, not how it works: a sentence about
   mechanism ("on the changed line", "across tabs", "every caller") needs its own row and test, or
   it comes out. Every code comment and doc sentence you changed gets a row too. Why: about half of
   the review blocks in Nov 2026 were body sentences that claimed more than the tests showed.
   Closed lists, not scans: an AC that says a rule holds for "each command written in docs" or "every
   file the check reads" is false the moment one form or file has no row. Name the files the tests
   write and the cases the test lists ("the N commands listed in the test"), and add a Limit
   sentence for the readers not tested. Prefer a short literal table in the test over a regex scan
   of the docs: the scan misses spellings and goes red on later prose.
   Every number in the body comes from the committed test's own recipe, rerun at the head: counts
   taken from the audit witness record differ, and a reviewer who rebuilds the record gets another
   number. Do not quote wall-clock timings (they move with machine load); say what ended the run.
   When a fix swallows an error class to stop one symptom (an empty error listener, a broad catch),
   name the measured case it also hides (for example output to a full disk) in the AC Limit.
   Do not write overlap with open PRs, open-PR counts, commits behind main, the changed-file list or
   suite totals by hand: put the line `<!-- generated-facts -->` where they belong and `new_pr.py`
   fills it at posting time (`gates/pr_facts.py`). Merge instructions naming a PR by number
   ("merge after #1898, keep both lines") are fine. `prepost_check.py` FAILs a hand-written count.
11. Run `gates/prepost_check.py --worktree <wt> --title-file pr-title.txt
   --body-file pr-body.md`: zero FAIL, and NOTES answers every WARN.

When a proof package (witness, control, path-check diff) comes with the finding, the path-check
diff shows where the bug is, not the fix: design the fix from steps 2-4.

Rewrite `fixes/<slug>/STATUS.md` after each step so an interruption keeps progress.

## Outputs in `<run>/fixes/<slug>/`
`fix.patch` (new tests included), `red.log`, `green.log`, `gates.log`, `mutants.log`,
`pr-body.md` (title, violated AC, synthetic case, change, net prod-LOC, How to reproduce,
How it was tested, Behaviour change, Needs your decision, `## Not tested`, the
`<!-- generated-facts -->` line, "Prepared by $AGENT_NAME, Austin's AI agent."), `claims.md` (with
`## Readers` for a shared rule), `receipt.json` (base, branch, head, worktree,
file hashes, exit codes).

## Driver-gated folders (when the publish driver publishes)
The driver picks up `fixes-<date>/<slug>/` once `STATE.json` ({worktree, branch, head, base}) exists,
the latest `review*.md` starts `VERDICT: APPROVE` / `HEAD: <sha>` matching it, and a separate
adversary agent's `adversary.md` starts `ADVERSARY: CLEAR` / `HEAD: <sha>` for the same head
(its residuals written into the AC and PR body). So: write
`NOTES.md` early and per step (resumable after a dropped worker), write `STATE.json` LAST after all
gates pass, then an empty `READY-FOR-ADVERSARY` (never READY-FOR-REVIEW: it invites a review of an
unchecked head); the fixer never writes `review*.md`. After our adversary is CLEAR and the review
APPROVEs, a fresh role runs Brad's own `.claude/agents/adversary.md` prompt verbatim on the fix merged
onto current upstream/main and writes `brad-adversary.md` (`BRAD-ADVERSARY: CLEAR|BLOCKING`,
`HEAD: <sha>`); `new_pr.py` refuses without it and without a passing prepost_check. Any reason not
to publish (`HOLD.md`, `NOT-REPRODUCED.md`) must exist BEFORE `STATE.json`. The PR body must
contain the `Prepared by $AGENT_NAME` attribution line or the publisher refuses.

## Stop condition
If the fix needs a product, schema, clinical or policy decision, or reverses a written
maintainer decision, write `DECISION-NEEDED.md` with the options and a recommendation and stop
before code, unless the task names the option to prepare. Clinical display fixes reuse an
existing maintainer rule (for example the graded-value rounding helper) and must assert grades and
thresholds are unchanged. A security weakness (see repo `SECURITY.md`) gets `HOLD.md`: it goes to
Brad privately, never in a public PR body. No live services, real data, pushes or GitHub writes.
