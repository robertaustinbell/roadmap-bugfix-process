# Gate register: every script that can refuse a publish

Started 2026-12-01 (medical-grade review, change 7). Running the gates on a repository other than the first: see "On another repository". A gate is a script whose FAIL stops `new_pr.py`; `new_pr.py` itself is in the table since v0.9, because its own refusals are walls too.
A helper only prints. Rule: a new FAIL check goes into a gate only together with a seeded failing
input and a clean input in that gate's test file, and this table is updated in the same change.

| Script | Role | What it refuses | Test file | Seeded FAIL inputs | Mutants (check deleted, seeded test must fail) | False refusals on history | Last checked |
|---|---|---|---|---|---|---|---|
| `../publisher/new_pr.py` | the publisher: runs every gate below, and is the only script that pushes. Since 2026-12-01 a refusal does not end the run: every gate that can still run does, each refusal is printed, and the last line is `new_pr: N REFUSED, M WARN, K N/A; <mode>` | already published; a stop file (`HOLD.md`, `PUSH-REFUSED.md`, `NOT-REPRODUCED.md`, `DECISION-NEEDED.md`, `PREREQ.md`, `SECURITY-ROUTE.md`, `STALLED.md`, `NO-TRIGGER.md`, `DUPLICATE.md`, `ALREADY-RULED.md`, and since 2026-12-02 `RELEASED-AWAITING-OWNER.md`, the hold on an item released from the private route until the owner has read it); a switch file of the earlier pipeline (`TEXT-DEFERRED.md`, `LEGACY-NO-FIRST-TRY`: v0.9 honours neither); worktree off the checked head or dirty; any of the three checks missing, not clear, or clear on another head (since 2026-12-04 a review is clear only when its line 1 is exactly `VERDICT: APPROVE`); a maintainer-pass report named outside the series `brad-adversary.md`, `brad-adversary2.md`, `brad-adversary3.md`, ... (2026-12-04: a dated, suffixed or copied name could be read as the newest), and since 2026-12-04 (self-run R20261204-2 D-2) a gap in that series or a digits-only date, and the same for `review*.md` and `adversary*.md` (`gates.report_series` reads all three): when two reports could each be the newest, the check refuses and names them; no attribution line; a title holding a line break or control character (2026-12-04: it is posted and read back as one line); its own words check (a `VERDICT:` line or the harm class in the title, the body or a commit message) and the secret scan, both before any fetch; a base that was not fetched or does not resolve; no commit above the base; a merge conflict; the story checks of `gates.py`; a failing `prepost_check.py` or `presync_check.py`; generated facts that cannot be built; a body that mentions the full suite; the opt-in local suite stale or failing, or (2026-12-04) its report holding no test result or no test that passed, which is `could_not_run`; a `WAIT-FOR-PUSH` file naming a pull request that was not pushed; the branch already on `origin` at another commit; `--go` or `--ci` under `NO_FETCH=1`; `--go` under `PUBLISH=off`, or under a `PUBLISH` value that is neither `on` nor `off` (2026-12-02); `--github-dir` with a remote, with no folder after it, or naming a folder that is not there (2026-12-02); a read-back that differs (since 2026-12-04 a read-back that fails, too, leaves the pull request's ledger line, with `verified: false`). Since 2026-12-05 (self-run R20261204-3 D-32) the CI detail `--ci` prints is masked value by value before its 400-character cut (class `CiStepOutput`). Since 2026-12-06 (self-run R20261205-4) it prints the tree scan's `INFO: gitleaks tree scan:` line, which counts the ignored files the scan left out (see "The secret scan without the repository's own rules") | `test_new_pr.py` (76 tests) and `test_other_repo.py` (class `Publisher`, 19 tests, on a repository with no remote and no story file; class `NoGhUnderNoFetch`, on one with a story file and no remote) | 30 refusal lines seeded, each against a folder that is otherwise clean, plus one clean folder through every gate in dry-run mode on each of the two fixtures. Seven were added 2026-12-01 for six refusals that had no test (class `SixMore`: the opt-in local suite, two lines; `WAIT-FOR-PUSH`; the story checks as called from here; a generated-facts error; a body that mentions the full suite; the branch already on `origin`), each with a quiet control on the same folder. One more was added 2026-12-02 for `--go` under `PUBLISH=off`, with the same folder publishing under `PUBLISH=on` as its control, and three for `--github-dir`, with a dry run that passes under `NO_FETCH=1` as their control. One test was added 2026-12-02 for the hold file `RELEASED-AWAITING-OWNER.md`: a clean folder with the file is refused in a dry run and with `--go`, and passes once the file is deleted. Three were added 2026-12-04 (class `MaintainerSeries`) for a maintainer-pass report named outside the series, by name (dated, suffixed, copied, `1`, a leading zero), with the series ending CLEAR as the control. Two were added 2026-12-04 (self-run R20261204-2 D-2): a gap in the maintainer-pass series (`MaintainerSeries`), and a dated review or zero-padded adversary report beside a numbered one that blocks (`ThreeChecks`), with the same folder holding the series only as the control. One was added 2026-12-04 (self-run R20261204-2 D-38, `ThreeChecks`) for a review whose line 1 holds APPROVE but is not `VERDICT: APPROVE` (`VERDICT: NOT APPROVED`, `VERDICT: DISAPPROVE`, a bare `APPROVE`), with `VERDICT: APPROVE` on the same folder as the control. Three were added 2026-12-04 for an opt-in suite report with no test result (`SixMore` and class `LocalSuiteReport`: an empty list, no list, numTotalTests 0, a result that is not an object, and no test that passed: numPassedTests 0, or every test skipped as when a name filter matches none), with one passed file, and one passed test beside a skipped one, as the control. Three were added 2026-12-04 for a title holding a line break or control character (`PostedText` and class `TitleOneLine`), with one-line titles as the control. One was added 2026-12-04 for a read-back that fails after `gh pr create` (`Go`): one ledger line with the URL and `verified: false`, no `PUSHED`, a rerun refused. Three were added 2026-12-04 (`Publisher`) for the tree scan's rules, which are read at the base: a `.gitleaks.toml` the branch adds, edits, removes or leaves untracked is not handed to gitleaks, a `.gitleaksignore` at the top of the worktree that is not the base's is refused, and rules at the base that are not a plain file are refused; they surface through the existing gitleaks refusal line, with the base's own rules and ignore list as the control. Three more were added 2026-12-04 (`Publisher`) for the second gitleaks run, over the branch's own commits (a finding there, and a run that ends with another status; two of them through a scanning form of the stand-in), and for a `.gitleaks.toml` at the base whose `[extend]` names another rules file, with the base's own commits and `[extend] useDefault` as the controls. Two were added 2026-12-04 (`Publisher`, review repair of self-run R20261204-2 D-41) for a line that only a merge commit of the branch adds and a later commit removes: refused through the scanning stand-in, and through the real gitleaks binary when one is named by `REAL_GITLEAKS` or on `PATH` (skipped otherwise), each with the same merge without the line as the control. Since 2026-12-05 (self-run R20261204-3 D-23) the two refusals of `--ci` are seeded too (class `CiStep`, 8 tests, which also hold its not-green, pending and recorded-result exits), and the title rule, the opt-in local suite's rerun rule and the maintainer pass's first two lines are held clause by clause (classes `TitleOneLine`, `SuiteRerun`, `MaintainerPassFirstLine`). One was added 2026-12-05 (self-run R20261204-3 D-36, `Go`) for a read-back that differs in a field other than the author: one subtest per field, with the unchanged read-back publishing as the control; the `READBACK MISMATCH` mutant is seeded by it too. Four were added 2026-12-05 (self-run R20261204-3 D-37, class `BaseMovedByFetch`): when the fetch moves the base, the words check and both secret scans run again against the fetched base, and a refusal made against the base as it stood before the fetch is not kept. Four were added 2026-12-06 (self-run R20261205-4 D-42, `CiStep`, now 12 tests): the value after `--wait` is the wait for CI, and a head still pending `CI_TIMEOUT_S` after its `PUSHED` time writes `CI-INCOMPLETE.md` and exits 1, with no `--wait` value and a head pushed just now as the controls. Three were added 2026-12-06 (`Publisher`, self-run R20261205-4) for the tree scan's scope: a token-shaped line only in ignored files passes with the one INFO line, and the same line tracked at the base, untracked and not ignored, staged, staged and then changed in the worktree, tracked although ignored, or tracked at `HEAD` and removed from the index is refused; a staged `.gitleaksignore` that is not the base's is refused; and the real gitleaks binary passes the line in an ignored `__pycache__` file and refuses it in a tracked one (run only where that binary is present). Two were added 2026-12-06 (self-run R20261205-4 D-46, review repair, class `Worktree`): whether the worktree is dirty is read by the user's own `git status`, so a clean checkout written under a user attributes file that sets `*.ts text eol=crlf`, with a file touched, publishes, and a changed file under the same attributes file is refused | 43 killed, 0 survived (`run_mutants.py`; the `raise` on the check's line becomes a no-op, and for the two refusals raised inside `gates.py` the `R.attempt(...)` call that surfaces them does). 34 are refusal lines. Two are `NO_FETCH=1` guards made false: the one that hands the text gate the saved reads, and the one that keeps the publisher from reading `origin`. One takes the name `RELEASED-AWAITING-OWNER.md` off the stop-file list. One (2026-12-04) makes the check for a maintainer-pass report named outside the series false. Six since 2026-12-05 (self-run R20261204-3 D-23): the two refusals of `--ci` (among the refusal lines above), and four conditions made loose: a 200-character title, a head that is not green, a pending head (exit 75), a recorded result. One since 2026-12-05 (D-37) makes the re-check after a fetch that moves the base false | not measured: it reads check files, not history | 2026-12-02 |
| `gates.py` | gate (called by `new_pr.py`) | stale base, unclean merge, secret-shaped text, unsafe paths and refs, a setting that is not a plain name; an adversary report that says CLEAR and lists an open blocking finding, in any list or Markdown form (since 2026-12-04 a numbered, `+`, quoted, table, heading, task-box, bold or bare line too). Since 2026-12-04 (self-run R20261204-2 D-2) a review or adversary report named outside its series `review.md`, `review2.md`, ... with no gap (`report_series`; the publisher's review and adversary checks refuse with its line, and their two `raise` lines are the mutants that cover it). The secret scan is never skipped: without the repository's own rules it runs the kit's seven shape rules and gitleaks' default rules, each with a WARN (see "On another repository"). Since 2026-12-05 (self-run R20261204-3 D-8) no CI file it writes names a script the kit lacks: an untriaged `CI-RED.md` says to triage by hand and read the log of each failed job (class `CiFilesNameOnlyKitScripts`). An adversary report clears only when its line 1 is exactly `ADVERSARY: CLEAR` (class `AdversaryFirstLine`, 2026-12-05, D-23). Since 2026-12-05 (self-run R20261204-3 D-31) CI text it copies out of a log (the step and test-report excerpts, a check's output in `CI-RED.md`, a test name in the flaky outbox line) is masked before it is cut (class `LogParse`), and every file a red CI writes (`CI-RED.md`, `ci-red-detail.json`, `CI-FLAKY.md`) holds its CI text masked; a file `CI-FLAKY.md` called flaky at this head that fails CI again is flaky-suspect, its name compared masked on both sides (D-32, class `TriageRed`). Since 2026-12-06 (self-run R20261205-4 D-3) no CI file it writes names an agent or a person to ask for a re-run: `CI-INCOMPLETE.md` and `CI-FLAKY.md` say that how a re-run is asked for is the owner's call each time (`agents/coordinator-publish.md`, step 7), the full-suite refusal names `publisher/new_pr.py --ci` as the step that records CI and quotes the first 120 characters of the line (class `Files`), and its module docstring names only scripts the kit holds (class `CiFilesNameOnlyKitScripts`). Since 2026-12-06 (D-25) rows hold clauses its docstrings state: a report's line 2 `HEAD: <sha>` is 7 to 40 hex digits (class `HeadLine`); `classify_ci` is pending with no CI run, no check run, or a required job or workflow run still running, red on a commit status in state `error` or a workflow run that finished badly, matches a `*` job name to one matrix value, and takes the newest CI run as the attempt (class `ClassifyCiClauses`); an untriaged `CI-RED.md` is written again from newer detail (class `UntriagedRedIsRewritten`); `parse_ci_jobs` reads no job named with an expression, no matrix with an `include` line, and no top-level key after the jobs block into the last job (class `CiJobsShape`); a co-author trailer naming a model by a word holding `gpt` is a hit (class `GptTrailer`); and `triage_red` does not read a sidecar file of another head (class `TriageRed`). Since 2026-12-06 (D-34) each shape `mask_secrets` masks is masked with no key word before it (class `LogParse`, 17 tests). Since 2026-12-06 (self-run R20261205-4, approved by the owner) the gitleaks tree run reads what could be pushed, and a staged `.gitleaksignore` that is not the base's is refused (see "The secret scan without the repository's own rules") | `test_gates.py` (131 tests, of which 4 are skipped on the operator's machine; one needs the roadmap clone through `$ROOT` and today fails with it, see Known defects); the settings, the fetch plan, the shape rules (class `Shared`, 6 tests: since 2026-12-06, self-run R20261205-4 D-34 and D-40, each kit shape rule trips on its own shape alone, the `sk-` key rule needs a digit and an upper-case letter in the match, and no tracked file of the kit trips a kit shape rule) and the gitleaks outcomes through `test_other_repo.py` | yes | 4 killed, 0 survived (`run_mutants.py`, since 2026-12-04, on a copy of `gates.py` that the publisher loads): rules at the base whose `[extend]` names another rules file, a finding in the branch's own commits, that run ending with a status but 0 or 1, and (2026-12-06, self-run R20261205-4) a staged `.gitleaksignore` that is not the base's. The rest: not recorded here | measured before each change; number not recorded here | 2026-12-01 |
| `prepost_check.py` | gate | 43 FAIL checks: hold and pause files (since 2026-12-04 an ack releases only the pause whose SHA-256 it names, and only when it is not older than that pause), AC ids (since 2026-12-04 the open-PR and branch clash checks read the story id from the heading above each added AC line as well as from the title, and an added AC line whose story neither tells is a WARN: replayed as if no title named a story on the maintainer's 400 newest commits that touch `docs/user-stories.md` (396 add AC lines), it would have refused 0; per commit, not per PR, and his `main` as fetched on 2026-11-14. It stays a WARN until the owner says otherwise), "untouched" claims, size, prose rules, generated block, claims file, universal claims, net prod-LOC, (check 13, v0.9) a line starting `VERDICT:` or the private harm class in the title, the body or any commit message of the branch, (check 14, 2026-12-02) an AI tool's trailer in a commit message of the branch, which is a FAIL only under `AI_TRAILER_CHECK=block` and a WARN otherwise (see "Check 14"), a saved list that holds an entry beside `NO-REMOTE.md` (2026-12-02), and fourteen that keep a run that could not check from looking like a pass: a `gh` read that could not run, a `git ls-remote` or `git fetch` of the maintainer's branches that fails, a `git log`, `git diff` or `git show` that fails on a branch that was fetched, a list of exactly 200 open PRs (live or saved: it may be cut short), six kinds of bad saved read under `--github-dir` (two of them about the receipt files), two for a run that stops early, a base that does not resolve and a story file that should be on the base and is not (see "Saved GitHub reads", "The summary line" and "On another repository"). Since 2026-12-05 (self-run R20261204-3 D-9) every `-U0` diff it reads is run with `--no-color --no-ext-diff --no-textconv --text --inter-hunk-context=0`, and the retyped-list `git grep` ignores the user's `core.attributesFile`, so the user's git config does not change what it reads. Since 2026-12-06 (self-run R20261205-4 D-1, D-2, D-45) every git read whose output it parses starts from `netloc.GIT_READ`, so the user's `core.quotePath` and `core.attributesFile` change no name or count it reads, its `--numstat` reads included (class `UserAttributesFileNumstat`); changed files and numstat rows are read with `-z`, each file under its own name, and each file's diff is asked for by a literal pathspec (class `ChangedFileNames`); the story diff is read through `netloc.hunk_body`, which takes each hunk's lines by the counts of its `@@` header, and story lines are numbered at `\n` only, as git numbers them (class `StoryHunkCounts`); a file name it prints (checks 1, 11, 12 and 15) is one line, in git's quoted form when the name holds a control character or a line or paragraph separator or starts with a quote mark (`netloc.quoted`, class `OneLinePerName`) | `test_prepost_check.py` (132 tests), `test_story_labels.py` (41 tests, 6 expected failures; since 2026-12-04 class `ReplayReads`, 5 tests: `replay_story_has.py` stops when a git read fails, so an unread `upstream/main` is not counted as 0 refusals, and since 2026-12-05 reads the story diff as the gate does, whatever the user's diff settings; since 2026-12-06, self-run R20261205-4 D-45, class `HunkCounts`, 11 tests, for the story-label readers through `hunk_body`) and `test_other_repo.py` (class `Prepost`, 8 tests, on a repository with no remote and no story file; class `NoGhUnderNoFetch`, 6 tests, on one with a story file and no remote) | 43 of 43 | 45 killed, 0 survived (`run_mutants.py`): the 43 FAIL checks, and the two guards that keep it from starting `gh` or a fetch under `NO_FETCH=1`, each made false | check 13: 0 refused in 8,883 commit messages (64,020 lines) of the maintainer's `main`, of which the newest 3,000 hold 19,098 lines (`replay_posted_text.py`). Check 2's story id read from the heading above each added AC line (2026-12-04, self-run R20261204-2 D-21): replayed as if no title named a story on the 400 newest commits of his `main` that touch `docs/user-stories.md` (396 add AC lines), 0 refused (per commit, not per PR; his `main` as fetched on 2026-11-14). Check 14: not replayed on his history yet, so it warns and does not block, see "Check 14". The other checks: not measured. Since 2026-12-06 (self-run R20261205-4 D-30) both replays are held by `test_replay_counts.py` (14 tests): a row fails when a counter or an output clause of either replay is removed | 2026-12-02 |
| `presync_check.py` | gate | 17 FAIL checks: worktree state, expected head, a base that was not fetched (two ways) or does not resolve, merge with the base, live PR head (three), import boundary, scanner tests (four: did not run (since 2026-12-04 also a report holding no test that ran: an empty or missing result list, a file whose tests were all skipped, a file status other than passed or failed, or a named file the report does not list), a new failure, a failure at HEAD whose base run could not run (said so, never "passes on" the base; 2026-12-04), a scanner list naming no file in the worktree, whether `SCANNER_TESTS` is set or left at the default list (the default since 2026-12-04)), and two for a run that stops early. Since 2026-12-06 (self-run R20261205-4 D-17) the import boundary keys each import as the pair of its file and its whole line, read field by field from `git grep -z` (a name holding a newline is read whole), and a `git grep` that fails, or a hit it does not write in that form, stops the run with a FAIL, since it is not "no import" (class `ImportBoundaryKeys`); the FAIL line writes each file and line as one line, in git's quoted form when needed (`netloc.quoted`, class `OneLinePerName`); whether the worktree is clean is read by the user's own `git status`, since the user's attributes file wrote the checkout (D-46, review repair, class `UserAttributesFile`); rows hold the boundary's import forms, the base run and the scanner tests' environment clause by clause (D-32, classes `ImportForms`, `BaseRun`, `ScannerEnvironment`). Since 2026-12-06 (D-7) the scanner tests run with `EXTRA_PATH` right after CI's Node on `PATH` (`gates.suite_path`) | `test_presync_check.py` (67 tests) and `test_other_repo.py` (class `Presync`, 7 tests, and one of class `NoGhUnderNoFetch`) | 17 of 17 | 18 killed, 0 survived (`run_mutants.py`): the 17 FAIL checks, and the guard that keeps `--pr` from starting `gh` under `NO_FETCH=1` | not measured | 2026-12-02 |
| `netloc.py` | used by prepost check 12 | a stated net prod-LOC that differs from the count. Since 2026-12-04 a `/* ... */` block opened after code on a line is a block: the lines inside it and the line closing it are not counted. Since 2026-12-04 (Coach trial R20261204-1, 3) a Python `test_*.py` file in any folder is a test, as under `tests/`: its lines are not counted. Since 2026-12-04 (self-run R20261204-2 D-5) a file whose name git quotes (a quote mark, a backslash, a control character) is counted under its own name, a diff header it cannot read is a ValueError, and lines are split at `\n` only, so a form feed or U+2028 inside a line no longer drops the rest of the hunk from the count. Since 2026-12-05 (self-run R20261204-3 D-9) the diff is read with `--no-textconv --text --inter-hunk-context=0`, so the user's git config does not change the count. Since 2026-12-06 (self-run R20261205-4 D-21) these lines of block comments are not counted: `/* a */ /* b */`, `/* a */ /* b */ /* c */`, `{/* a */} {/* b */}`, `*/ /* y */` closing a block, and `/* a */ /* b` with the second comment left open to the next line; `{/* a */ /* b */}` (two comments in one brace) still is (class `TwoBlockCommentsOnALine`). Since 2026-12-06 (self-run R20261205-4 D-1, D-2, D-45, D-46) it holds the readers the gates share: `GIT_READ`, the one start of every git read in `gates/` and `publisher/` whose output a gate parses (`core.quotePath=false`, and `core.attributesFile` set to the null device); `numstat_rows`, which reads `git diff --numstat -z` with each name as written and a rename as one row with both names, and refuses output git does not write (class `NumstatRows`); `hunk_body`, which takes a `-U0` diff's removed and added lines by the counts of each `@@` header; and `quoted`, which writes a name as one printed line, in git's quoted form when it holds a control character or a line or paragraph separator or starts with a quote mark, and is used for the names its own command prints (class `QuotedNames`). The guard class `OneGitReadPrefix` fails on a git read in those folders that does not start from `GIT_READ`: a list starting with a plain `git` that names `diff`, `diff-tree`, `grep`, `merge-tree`, `ls-files`, `ls-tree` or `show`, or that passes on arguments it does not show. `git status` is not one of them, and `gates._git_paths` is left out by name with its reason (see "The secret scan without the repository's own rules") | `test_netloc.py` (83 tests) | yes | not recorded | calibrated on four of Brad's own numbers | 2026-11-30 |
| `pr_facts.py` | used by `new_pr.py` | hand-written facts the generated block should state. Since 2026-12-01 it does not build the block from a list of exactly 200 open PRs (the number its one read asks for, so the list may be cut short); the publisher then refuses with `generated facts: ...`. Since 2026-12-02, under `NO_FETCH=1`, it starts no `gh` process and fetches nothing: `open_prs()` refuses, and the block says the open PRs were not checked (since 2026-12-04 also when the caller passes a list, and in the preview's `--no-network`, which reads no open PR either). Since 2026-12-05 (self-run R20261204-3 D-22) a newest green log holding two or more test-run summaries gives no counts line (the reason goes to stderr); it is not a refusal, the publisher goes on, and no mutant row covers it (class `OneRunPerGreenLog`). Since 2026-12-06 (self-run R20261205-4 D-1, D-2) its git reads start from `netloc.GIT_READ`, and changed files are read with `--numstat -z`, each under its own name; a renamed file is listed `old => new` (class `NumstatUnderUserSettings`); each file name it prints is one line, in git's quoted form when needed (`netloc.quoted`), and the open-PR overlap is matched on the real names (class `OneLinePerName`) | `test_pr_facts.py` (34 tests) and one of class `NoGhUnderNoFetch` in `test_other_repo.py` | yes | 2 killed, 0 survived (`run_mutants.py`: the full-list refusal, and the `NO_FETCH=1` refusal of `open_prs()`). The rest: not recorded | not measured | 2026-12-02 |
| `secret_check.mjs` | gate (through `gates.py`) | secret-shaped text on added lines; since 2026-12-05 (self-run R20261204-3 D-30) every added line is read as text whatever the file's content, attributes or diff settings say, with no external diff program the repository names (the kit scan's diff flags). Since 2026-12-06 (self-run R20261205-4 D-33) rows hold that its canaries stop the scan with exit 3 when the rules at the base flag a plain string, miss a token shape or have no shapes block, and that a range, an option or a name holding `=` given as base or head exits 2 with the usage line | covered through `test_gates.py` (class `SecretHelper`; and class `SecretHelperStandIn`, 5 tests, with stand-in rules at the base, so no roadmap clone is needed; skipped without `node`) | yes | 6 hand mutants killed 2026-12-06 (the two canaries, the shapes block, the range, the option, a name holding `=`); none in `run_mutants.py`. The rest: not recorded | not measured | 2026-12-05 |
| `surfaces.py` | helper | nothing (WARN only). Refuses its own arguments when a path is outside the allowed folders or a ref is not a plain name. Since 2026-12-02, `--since <saved list>` prints only the lines new or changed since a list it saved, for round 2's scope; it refuses a file that lists no surface line. Since 2026-12-04 a PR body line names the section only when GitHub shows it as a heading, and the lines inside a fenced code block, a line starting `#2262` and the text beside an HTML comment are listed. Since 2026-12-04 (Coach trial R20261204-1, 1) the PR title and each commit subject are marked `[U]` whatever their words, and the last line counts the lines marked `[U]` and, in brackets, those with a universal word. Since 2026-12-04 (self-run R20261204-2 D-4, D-5) it lists each `#` comment and docstring line added to a Python file that is not a `test_*.py` file, a comment after code in every code file, and every added line of a file whose name has a space or a letter git quotes or that follows a line starting `++ `; a diff git does not write stops it with a message. A docstring on the line of its `def`, `async def` or `class` header (`def f(): "Never empty."`) is listed too (review repair of D-4); a string after other code on its line, or on a line joined to code by a backslash, is not a docstring. Since 2026-12-05 (self-run R20261204-3 D-9) its diff is read with `--inter-hunk-context=0` too, so the user's git config does not change the list. Since 2026-12-06 (self-run R20261205-4 D-22) the story file is the `STORY_FILE` setting: its added lines are listed as story lines, and a file named `user-stories.md` still is (class `StoryFileSetting`) | `test_surfaces.py` (73 tests) | none | none | needs the 200-commit break-test before it may block | 2026-12-01 |
| `timeshift/timeshift.py` | helper | nothing (the fixer brief requires a clean run). Exit 0 no dated failure, 1 a dated failure, 3 could not run | `test_timeshift.py` (34 tests: a caller's command through `--cmd`, the tests that fail with no shift listed by name; of the vitest path only the could-not-run exit and the clock shim `shift.mjs` under Node (since 2026-12-04: `Date()` without `new` returns a string under a shift). Since 2026-12-02: `--days` with a file list, known artifacts skipped with a file list and never bisected (`--known` names another list), and the report written after every pass, so a run killed mid-way leaves one. Since 2026-12-04: `--edges` with `--cmd` refused unless the probe reaches a part-day offset given in `SHIFT_MS`. Since 2026-12-04 (self-run R20261204-2 D-11, D-12): under `--cmd` a failure is its file's whatever exit status, at shift 0, in the bisect and at the edge moments; `--edges` tries every month-start moment in its 366-day window, also on 30 and 31 December; a vitest report in which no test of a named file ran is could-not-run, as in `presync_check.py`); `test_timeshift_clauses.py` (29 tests, since self-run R20261205-4 D-27: a shift of 0 or -1, `--days 0`, `--workers` 0 or -1, `--suite` with `--cmd` and a file, the file names `-x`, `-` and `--days`, an empty `--cmd` or `--probe-cmd` element and a known list whose `files` is text, a list or a number are could-not-run; the bisect dates a failure from day 1 as day 1; `--clock-env` `iso` and `ms` reach the command; the edge moments leave out a file failing at shift 0 and a known artifact; a vitest report with a failed file is measured when it counts no test that passed or no test, and a file that did not load is listed); `test_timeshift_edge_clock.py` (4 tests, since self-run R20261205-4 D-23: every `--edges` process, each file under `--cmd` and the vitest run, starts at the moment the report names, with its offset taken as that process starts) | a planted dated test and a frozen control through `--cmd`; the vitest path: calibrated on 2 known dated failures | none | not measured | 2026-12-01 |

## Check 13: what is refused in posted text (v0.9)

It lives in `prepost_check.py`, not in `new_pr.py`, for three reasons. That script already reads all three inputs
(title file, body file, the branch's commits). `new_pr.py` runs it on every publish, on the body file that is posted
(the one with the generated block), and v0.9 removed the switch that skipped it. The script also runs on its own
(`--pr N`), so a repair can put its text through the same check; no script in this kit makes a repair do so.

- A line that starts with `VERDICT:` after optional spaces, tabs or `>` quote markers. Upper case only, line start
  only. The maintainer's auto-ship workflow selects comment lines that contain that text; a wider pattern (the text
  anywhere in a line) also had 0 hits in his newest 3,000 commit messages, and was not chosen because a sentence
  about the reviewer file may name the token in passing.
- `Harm: H0` to `Harm: H3` (any letter case, up to three spaces after the colon) and the words `harm class` (any
  letter case, a line break between them counts). A bare `H2` is not refused: it is ordinary text. His newest 3,000
  commit messages have 3 lines with a bare `H0` to `H3` word and 1 line with the word harm; the check refuses none.
- Limits. It reads the commits between the merge base and `HEAD`, merge commits included. It does not read code
  comments, test titles or story lines in the diff, and it does not see a class written another way ("high harm",
  "H2 item"). A fix whose own subject is that workflow cannot quote such a line at a line start, in a code block
  either: one earlier body of this loop did, and would be refused until reworded.

## Check 14: an AI tool's trailer in a commit message (2026-12-02)

It lives in `prepost_check.py` beside check 13, because that script already reads every commit message between
the merge base and `HEAD`, and every role and the publisher run it. It is general: it reads no repository's rule
file.

- **It warns by default and blocks only on a setting** (Austin decided 2026-12-02). `AI_TRAILER_CHECK` is
  `warn` unless it says `block`. Under `warn` each line below is a `WARN:` line, the gate's FAIL count does not
  move and the exit status is not changed by it. Under `block` each is a `FAIL:` line. Any other value is
  refused by every gate script and the publisher (`setting AI_TRAILER_CHECK is neither warn nor block`).
  Both modes have tests (`test_prepost_check.py`, class `AiTrailer`), and the mutant that deletes the FAIL
  line is run in block mode.
- **What flips it to `block`:** a replay of this script's check over the maintainer's history (as
  `replay_posted_text.py` does for check 13) with 0 false refusals, written into this register, and then
  the owner's word. Until both, nobody sets `block` for a run. The replay script is not built
  ([enforced.md](../docs/enforced.md), the not-built list).
- What is named, in any letter case, after optional `>` quote marks or list marks:
  a line that starts `Co-Authored-By:` and names an AI tool; a line that starts `Claude-Session:`; a line that
  starts `Generated with` or `Generated by`, after any symbols, and names an AI tool. The tool names are a list in
  `gates.py` (`AI_TOOL_WORDS`), plus any word that holds `gpt`.
- What is not: a co-author who is a person. A name of two or more words whose first word is also a first name
  (`claude`, `devin`, `gemini`), with no other tool word and no word such as `opus`, `code`, `bot` or `agent` on
  the line, passes. A sentence that says something was generated with a script passes, since it names no tool.
- `ALLOW_AI_TRAILER=1` (a setting, stated in the repo profile's field 14) turns each such line into an `INFO:`
  line, in both modes. Only the value `1` does.
- Why it exists: in the third dry run (2026-12-02) the role's agent runtime added a co-author line to a Fixer's
  commit. The repository's own rules forbid it, no gate named it, and it blocked the fix in round 1 and then
  held it, because removing it meant rewriting a commit three checkers had read. The launcher now starts the
  agent with attribution off (`launchers/claude-code.sh`), and this check is the wall behind that.
- **Not replayed on the maintainer's history yet.** By the gate rule
  ([process.md, section 8](../docs/process.md#8-how-a-rule-changes)) a new check is attacked on real history
  before it may block. This one went in blocking, with its seeded test and its mutant only, and was set to warn
  on the owner's decision of 2026-12-02.
  The Coach of that run ran a sketch of such a check over 261 commits of the repository copy with 0 refusals,
  but that was another script, on a copy with planted commits. Until this script has been run over the
  maintainer's history (as `replay_posted_text.py` does for check 13), its false-refusal rate is not known.
  The rule it nets is not loosened by this: a commit of a fix carries no AI tool's trailer, the Fixer reads
  its own messages back, and each checker reads them against the repository's commit rules and blocks on one
  ([fixer.md](../agents/fixer.md#commit-messages)). The replay is on the not-built list of
  [enforced.md](../docs/enforced.md).
- Limits. A line written another way is not seen (a tool not on the list, a trailer under another key). It
  does not read the pull request body, where the publisher's own sign-off line names the agent on purpose.
  A person whose whole name is one word that is also a tool's name is refused.

## Check 15: lines removed from a test file that exists at base (2026-12-04, a WARN only)

Coach trial R20261204-1, proposal 2. It lives in `prepost_check.py` beside the other checks that read the diff.

- One `WARN:` line per file that matches `*.test.*`, `*.spec.*` or a Python `test_*.py` (in any folder), exists at
  the merge base and loses lines on the branch (`git diff --numstat --no-renames --diff-filter=MD`): the path and
  the number of removed lines. A deleted test file counts with all its lines; a rename is read as a delete. Since
  2026-12-06 (self-run R20261205-4 D-2) the rows are read with `-z`, each file under its own name.
- **It never fails the gate.** The FAIL count does not move and the exit status is not changed by it; a `git diff`
  that fails here is a WARN too, and since 2026-12-06 so is a row it cannot read (class `ChangedFileNames`). By the gate rule ([process.md, section 8](../docs/process.md#8-how-a-rule-changes))
  it may not block until a fresh agent has attacked it on about 200 commits and counted false warnings; the owner
  names who runs that. The Coach's sketch would have warned on 29 of 148 commits of that run's history, not
  triaged. A warning does not supply the approval Gate 0 of [quality-gates.md](../docs/quality-gates.md#gate-0-protected-tests)
  asks for.
- Why: in run R20261204-1 a fix removed a line from `gates/test_surfaces.py`; the hand-run Gate 0 grep reads
  `*.test.*` and `*.spec.*` only and matched nothing, and the maintainer pass blocked on it.
- Tests: `test_prepost_check.py`, class `BaseTestLinesRemoved` (a seeded branch with a removed line in a `.test.ts`,
  a changed line in a `test_*.py` outside `tests/` and a deleted `.spec.ts`; a control with appended lines, a new
  test file and a production edit). No mutant: `run_mutants.py` deletes FAIL checks, and this is not one.
- Not changed: the hand-run grep of Gate 0 still reads what it read. Pointing it at this check removes a step,
  so it is the owner's call.

## Under `NO_FETCH=1`: no `gh` process and no fetch (2026-12-02)

A repository with no remote has nothing for `gh` to read. Under `NO_FETCH=1` no script in this folder or in
`../publisher/` starts a `gh` process or fetches:

| Script | What it does in place of the read |
|---|---|
| `prepost_check.py`, without `--github-dir` | `N/A: open PRs not read (NO_FETCH=1): ...` and `N/A: fetch not run (NO_FETCH=1): the maintainer's recent claude/* branches were not read, ...`. Both are counted in the summary line. Check 2 then covers the base only |
| `prepost_check.py --github-dir DIR` | Reads the saved lists, as with a remote. On the folder `scripts/save_reads.py` writes for a repository with no remote it prints `INFO: the saved reads say this repository has no remote (NO-REMOTE.md): ... none, by fact` and no N/A line for the two reads |
| `presync_check.py --pr N` | `N/A: live head of PR #N not read (NO_FETCH=1): ...` |
| `pr_facts.py` | The block says `Open PRs on the same code files: not checked (NO_FETCH=1: no remote was read).` `open_prs()` and `merge_with()` refuse when called |
| `new_pr.py` | The dry run runs every gate. It hands the text gate `--github-dir` when the caller names a folder, or when `$RUN/github` (two levels above the fix folder) holds `open-prs.json`. It does not read `origin`. `--go` and `--ci` are refused |
| `gates.py` | `gh_json()` refuses and `job_log()` returns nothing, before any process is started |

Seeded tests: class `NoGhUnderNoFetch` in `test_other_repo.py` and class `NoFetch` in `test_pr_facts.py`. A
stand-in `gh` that records every call is first on `PATH`, every GitHub URL leads to a folder that does not
exist, and each test asserts that the record is empty. The control is the same fix with `NO_FETCH` unset: the
stand-in is started and the gate FAILs. The mutants make each guard false.

Why: in the third dry run (2026-12-02), on a local copy of a repository with a story file and no remote,
`prepost_check.py` started `gh pr list` twice, once from the Coordinator's shell and once inside the publisher.
`gh` was signed out and exited 4, the gate FAILed, and no fix could have passed the publisher's dry run there.
The fix has tests. It has not been through a run yet.

## Saved GitHub reads

This is `prepost_check.py --github-dir DIR`.

A role runs signed out of GitHub, so it cannot make the two GitHub reads of check 2 (is the AC id free in the open
PRs and in the maintainer's recent `claude/*` branches). The Coordinator, signed in, saves those reads into a folder
before it starts the role, and the role passes `--github-dir DIR`. With the flag the script starts no `gh` process and
makes no `git` read of GitHub; every other check is unchanged. Without the flag it reads live, as the publisher does.
`DIR` must lie inside an allowed folder (`gates.safe_path`), and every file read must lie inside `DIR`.

Files in `DIR` (UTF-8). `<base>` is the ref the gate is run against (`upstream/main`), `<story>` is
`docs/user-stories.md`.

| File | Shape | How the Coordinator makes it |
|---|---|---|
| `open-prs.json` | A JSON list, one object per open PR (`[]` when there are none). Read here: `number` (integer) and `files` (a list of objects, each with a string `path`). The other keys the Coordinator saves (`title`, `headRefName`, `headRefOid`, `body`, `author`) are not read by this script and may be present | `gh pr list -R <repo> --state open --limit 200 --json number,title,headRefName,headRefOid,body,author,files` |
| `open-prs.json.exit` | The receipt of that read: the exit status of the command that wrote `open-prs.json`, as text (`0` when it worked). Required when the list is empty; when it is there it must hold `0` | `; echo $? > open-prs.json.exit` right after the command above |
| `pr-diffs/<number>.diff` | The unified diff of one open PR, as `gh` prints it. Required for every PR in `open-prs.json` whose `files` holds `<story>`, except the PR given with `--pr`; it must have a `diff --git` line for `<story>`. Diffs of other PRs may be there and are not read | `gh pr diff <number> -R <repo>` |
| `branches.json` | A JSON list, one object per `claude/*` branch of the maintainer's repository (`[]` when there are none), each with these four keys (others, such as a readable `date`, may be present and are not read): `name` (string, the branch name, for example `claude/fix-x`), `sha` (string, 7 to 40 lower-case hex digits: the branch tip that was read), `committed` (integer: the tip's commit time in Unix seconds) and `story_diff` (`null` when the branch does not change `<story>`, else a path relative to `DIR`, for example `branches/fix-x.diff`). A branch whose `committed` is more than 7 days old is skipped, as in the live read | `git ls-remote <maintainer repo> 'refs/heads/claude/*'`, fetch them, then `git log -1 --format=%ct <branch>` for `committed` |
| `branches.json.exit` | The receipt of that read: `0` when the `git ls-remote` and the fetch both worked, else their exit status. Required when the list is empty; when it is there it must hold `0` | written by the Coordinator after the fetch |
| the file each `story_diff` names | One branch's diff, never another's (since 2026-12-06, self-run R20261205-4 D-18: `scripts/save_reads.py` gives each branch a file of its own, and when it cannot, that read fails with a receipt of `1`). The branch's change to `<story>` against `<base>`, with the whole file as context: one `diff --git` line (for `<story>`) and one hunk that starts at line 1. The story an added line belongs to is the heading above it, so a diff with less context is refused, not guessed at | `git diff -U100000 --no-color --no-ext-diff --no-textconv --text <base>...<branch> -- docs/user-stories.md` (the flags since 2026-12-05, self-run R20261204-3 D-9: the user's git config does not change the saved diff); when it prints nothing, write `"story_diff": null` |

What the flag adds to the output:

- FAIL, naming the file: a file that is missing, unreadable, not UTF-8, or (a `story_diff` path) outside `DIR`; an
  `open-prs.json` or `branches.json` that is not JSON of the shape above; a PR or branch diff with no `diff --git`
  line for `<story>`; a branch diff that is not one file and one hunk from line 1. There is no silent skip: an absent
  `branches.json` is a FAIL.
- FAIL, the receipts (2026-12-01). A list (`open-prs.json` or `branches.json`) whose receipt `<file>.exit` exists and
  holds anything but `0` is not used, whatever it holds. An empty list with no receipt is a FAIL too, because an empty
  file written after a failed command reads the same as "none"; an empty list whose receipt holds `0` is "none". A
  list that is not empty and has no receipt is read as before.
- FAIL: `open-prs.json` holds exactly 200 pull requests, the number one read asks for, so it may be cut short. A
  longer list is taken as read page by page (`gh api --paginate`).
- WARN: the oldest file read was last modified more than `--github-max-age-min` minutes ago (default 240). The line
  gives the age in minutes and the file. Age is the file's modification time, so a copy made with plain `cp` looks
  fresh; the Coordinator writes the files and the role reads them in place.
- The two clash FAILs are the live ones. The branch one names the saved tip: `Brad's branch brad/<name> (saved at
  <sha, 9 digits>) adds US-n ACm`.
- Limit: the script trusts what the files and their receipts say. Since 2026-12-02 `scripts/save_reads.py`
  writes the files and both receipts, pages a file list past 100, and writes a receipt that is not `0` and no
  new list when a read failed. Since 2026-12-05 (self-run R20261204-3 D-3) a `gh` read that exits 0 and prints
  nothing (or only white space), and a paged file list shorter than the part the first read showed, count as
  failed reads too. A Coordinator can still write them by hand. A list that is not empty needs no
  receipt, so a hand-made partial list from a command that failed late is read as whole unless its receipt
  says so. The publisher, signed in, runs the same gate with live reads before anything is pushed.

**A repository with no remote** (2026-12-02). Under `NO_FETCH=1` `scripts/save_reads.py` writes `NO-REMOTE.md`,
`READ-AT.txt`, and `open-prs.json`, `branches.json` and `issues.json` as empty lists, each with its receipt holding
`0`. That is the one shape the gate reads as "none, by fact": with `NO-REMOTE.md` in `DIR` and both lists empty with
a receipt of `0`, it prints an `INFO:` line saying so. `NO-REMOTE.md` beside a list that holds an entry is a FAIL,
since one of the two is wrong. A folder with `NO-REMOTE.md` and no lists (what the script wrote before this date)
is still a FAIL for each missing list, and the line says to run the script again. An empty list written by hand
with no receipt is still a FAIL.

Without the flag, a `gh` that is absent, signed out, failing, or printing something other than the JSON asked for is a
FAIL (`GitHub reads could not run (gh pr list: ...)`), for `gh pr list` and for each `gh pr diff`. Before 2026-12-01
the first stopped the script with no summary and the second was skipped without a word. The live list asks for 200
open PRs (`--limit 200`), and a list of exactly 200 is a FAIL as possibly cut short. The maintainer's `claude/*`
branches are read with `git`: a `git ls-remote` or `git fetch` that fails is a FAIL (`the maintainer's claude/*
branches could not be read (git fetch: ...)`), and so is a `git log`, `git diff` or `git show` that fails on a branch
after the fetch worked (`the maintainer's branch brad/<name> was fetched and then could not be read (...)`). A branch
that adds no line to the story file, or deletes the file, is not a failed read.

## The summary line

Every run of `prepost_check.py` ends its standard output with one line,
`prepost_check: N FAIL, M WARN, K N/A; files=... added=... AC(story)=[...] title AC=[...]`. `N` is the number of
`FAIL:` lines above it, `M` of `WARN:` lines and `K` of `N/A:` lines (checks that do not apply on this repository;
see "On another repository"). That holds for a bad argument (exit 2), a path outside the allowed
folders, a failed `git` command and an error the script does not handle (the traceback goes to standard error); each
of these also prints its own FAIL line, so `N` is at least 1 and the exit status is not 0.
**A log without the summary line means the gate could not run. It is never a pass**, whatever else the log holds.
Only `--help` exits without it.

Since 2026-12-01 the same holds for `presync_check.py`: its last line is
`presync_check: N FAIL, M WARN, K N/A; HEAD <sha, 12 digits>; <base ref> <sha, 12 digits, or the word unresolved>`,
also after a bad argument, a failed `git` or `gh` command or an error it does not handle. `new_pr.py` ends with
`new_pr: N REFUSED, M WARN, K N/A; <mode>`, where the mode is `dry run (nothing pushed)`, `--go` or `--ci`, and it
prints the summary line of each of the two gates above with the path of its full log. The lines of a failing gate
are shown indented under the publisher's `REFUSED:` line, so only the publisher's own lines start in column one.

## On another repository

Until 2026-12-01 each of these scripts stopped on a fact about the repository it was written for (a remote named
`upstream`, the ref `upstream/main`, a story file at `docs/user-stories.md`) before it ran any check that is general.
On a repository without those, no wall stood. Now the general checks run first and all of them run; what is written
for one repository is driven by six settings.

### The settings

Read from the environment. The gates do not read `loop.env`; the names are the ones `scripts/loopenv.py` accepts, so
one export line serves both, and `loop.py run-role` hands each one that is set to a role. Unset or empty keeps the
first repository's value. A value that is not a plain name (an option, a path with `..`, an absolute path) is
refused by every script with a FAIL.

| Setting | Default | What it is |
|---|---|---|
| `BASE_REF` | `upstream/main` | The ref a fix is cut from and compared with. On a repository with no remote: a local ref or a sha. It is the default of `--base` in `prepost_check.py` and `netloc.py` |
| `NO_FETCH` | unset | `1`: no script fetches or starts `gh`, and the base is used as it stands locally (see "Under `NO_FETCH=1`"). The publisher's dry run still runs every gate; `--go` and `--ci` are refused |
| `STORY_FILE` | `docs/user-stories.md` | Path of the story file. The word `none`: the repository has no story file |
| `SCANNER_TESTS` | `tests/*.test.ts` and three ratchet tests under `scripts/` | Comma-separated repo-wide scanner tests that `presync_check.py` runs, `*` allowed, paths relative to the worktree. The word `none`: there are none |
| `UPSTREAM_REPO` | `DrBradStanfield/roadmap` | The GitHub repository. Read by `gates.py`, `pr_facts.py`, `prepost_check.py` (also for the URL of the maintainer's branches), `presync_check.py` and `new_pr.py` |
| `ALLOW_AI_TRAILER` | unset | `1`: a commit message may carry an AI tool's trailer, and check 14 of `prepost_check.py` prints an `INFO:` line in place of its WARN or FAIL. Any other value: not allowed |
| `AI_TRAILER_CHECK` | `warn` | What check 14 does with such a trailer: `warn` prints a `WARN:` line, `block` a `FAIL:` line. It is the owner's setting, not a fact of the repository: it stays `warn` until the replay and his word ("Check 14"). A value that is neither is refused with a FAIL |
| `NODE_BIN_DIR` | `$ROOT/tools/node22/node_modules/node/bin` | The folder of CI's Node, the one preflight checked: `gates.py` runs `secret_check.mjs` and the suite with it. `scripts/loopenv.py export` prints it (since 2026-12-05, self-run R20261204-3 D-16), so gates run by hand in a shell set up from that export use the same Node |
| `EXTRA_PATH` | unset | Extra `PATH` entries for the suite (where preflight checks OpenSSL). Since 2026-12-06 (self-run R20261205-4 D-7) the gates put it on the suite's `PATH` right after `NODE_BIN_DIR` (`gates.suite_path`, used by `rerun_file` and by `presync_check.py`'s scanner tests), preflight checks `node` and `openssl` in the same order (`scripts/loop.py`, `tool_path`), and `scripts/loopenv.py export` prints it |

A run on a repository with no remote, no story file and no scanner tests:

    export ROOT=<working root> SCRATCH=<scratch folder> AGENT_NAME=<name>
    export BASE_REF=<sha or local ref> NO_FETCH=1 STORY_FILE=none SCANNER_TESTS=none

### What N/A means

A line that starts `N/A: ` says that one check written for a particular repository does not apply here, and why.
It is not a FAIL and not a pass of that check: the check did not run. Three rules hold in every script.

- N/A is never silent. Each check that does not apply prints its own line, and the summary line counts them
  (`K N/A`), so a reader sees how much did not apply.
- N/A comes only from a setting or from the tree itself (`STORY_FILE=none`, `SCANNER_TESTS=none`, `NO_FETCH=1`,
  `--no-tests`, a folder the check is about that this repository does not have). A check that should apply and
  cannot run is a FAIL: with the settings unset, a missing `upstream` remote, a missing story file or a base that
  does not resolve each print a FAIL, and the checks that do not need them still run.
- Every story-id line starts with the same words, then names the check:
  `N/A: no story file on this repository (STORY_FILE=none): <which check>`.

The N/A lines, all of them:

| Script | Line | When |
|---|---|---|
| `prepost_check.py` | `N/A: no story file on this repository (STORY_FILE=none): check 1, ...`, `: check 2, ...`, `: check 4, ...` (three lines) | `STORY_FILE=none` |
| `prepost_check.py` | `N/A: fetch not run (NO_FETCH=1): the maintainer's recent claude/* branches were not read, ...` | `NO_FETCH=1` with a story file and no `--github-dir` |
| `prepost_check.py` | `N/A: open PRs not read (NO_FETCH=1): gh is never called on a repository with no remote, ...` | `NO_FETCH=1` with a story file and no `--github-dir` (2026-12-02; before, the script started `gh` here) |
| `prepost_check.py` | `N/A: this repository has no packages/health-core/src on the base, ...` | the base has no such folder |
| `presync_check.py` | `N/A: fetch not run (NO_FETCH=1): the base <ref> is used as it stands locally` | `NO_FETCH=1` |
| `presync_check.py` | `N/A: live head of PR #<n> not read (NO_FETCH=1): ...` | `NO_FETCH=1` with `--pr` (2026-12-02) |
| `presync_check.py` | `N/A: this repository has no widget-src/src at HEAD, ...` | the head has no such folder |
| `presync_check.py` | `N/A: no repo-wide scanner tests on this repository (SCANNER_TESTS=none)` or `N/A: scanner tests not run (--no-tests)` | the setting or the flag |
| `new_pr.py` | `N/A: fetch not run (NO_FETCH=1): the base <ref> is used as it stands locally` | `NO_FETCH=1` |
| `new_pr.py` | `N/A: no story file on this repository (STORY_FILE=none): the story checks (...)` | `STORY_FILE=none` |
| `new_pr.py` | `N/A: the push and the pull request are not available on this repository (NO_FETCH=1: ...)` | `NO_FETCH=1` |

### Which checks are general and which are specific

General checks run first, in this order, on any repository. Specific ones run after them.

| Script | General (run anywhere) | Specific (N/A or FAIL when they cannot apply) |
|---|---|---|
| `prepost_check.py` | From the folder and the text, before any `git` read: hold and pause files, house prose in the title and body, the sign-off line, the generated-facts marker and hand-written facts, `claims.md`, the "Not tested" section, a `VERDICT:` line or the harm class in the title or body. Then from the diff against the base: universal claims, "untouched" claims, size, retyped lists (WARN), the self-mock WARN, lines removed from a base test file (WARN, check 15), stated net prod-LOC, and in every commit message the same two refusals and no AI tool's trailer (check 14). One WARN names the Fixer's files the fix folder lacks | The story ids (check 1, 2 and 4, with the GitHub reads of check 2), house prose in the added story lines, the "## Readers" rule for `packages/health-core/src` |
| `presync_check.py` | Worktree clean; `--head` or the `STATE.json` head equals `HEAD`; the base resolves; `HEAD` merges with the base | The fetch (N/A under `NO_FETCH=1`), the live PR head (`--pr` only), the import boundary of `widget-src/src`, the scanner tests |
| `new_pr.py` | Before any fetch: not already published, stop files, refused switch files, worktree on the head and clean, the three checks on the exact head, the sign-off line and title length, no full-suite claim, the words check, the secret scan (both scanners). After the fetch: the base resolves, a commit above the base, a clean merge, `presync_check.py`, the generated facts, `prepost_check.py` | The fetch, the story checks of `gates.py`, the open PRs in the generated block (under `NO_FETCH=1` the block says they were not checked), whether `origin` already has the branch, the push, the pull request and the read-back |

In `new_pr.py` a failed fetch is its own refusal, printed after the folder gates, and the gates after it still run
on the base as it stands locally. One dry run therefore lists everything that is wrong.

### The secret scan without the repository's own rules

Two scanners run on every publish and neither is ever skipped.

- Added lines. With `tools/secret-rules.mjs` on the base: the repository's own rules through `secret_check.mjs`,
  failing closed on any error, as before. Without that file: the kit's seven shape rules (`gates.KIT_SHAPES`: GitHub
  token, GitHub fine-grained token, `sk-` key, AWS key id, Slack token, JWT, private key header) on the same lines,
  and `WARN: the repository's own secret rules were not found (...)`. A hit prints the file, the line number and
  the rule, never the value. The `sk-` key rule needs a digit and an upper-case letter in the match (self-run
  R20261205-4 D-34, D-40; `test_other_repo.py`, class `Shared`), and the copy of these rules that
  `scripts/coach/export.py` holds for a run without `gates.py` is held to `gates.KIT_SHAPES` by
  `tests/test_coach_export_local_shapes.py`. Since 2026-12-04 the kit's scan reads `git diff --text --no-textconv
  --inter-hunk-context=0` and takes every line inside a hunk as content, by that hunk's `@@` line counts
  (`test_other_repo.py`, class `KitShapeAddedLines`). `secret_check.mjs` reads the same diff since 2026-12-05,
  with no external diff program (self-run R20261204-3 D-30; `test_gates.py`, class `SecretHelper`). Since
  2026-12-05 (D-9) `netloc.py`, `surfaces.py` and `prepost_check.py` read their `-U0` diffs with these flags too.
  Since 2026-12-06 (self-run R20261205-4 D-46) every git read in `gates/` and `publisher/` whose output a gate
  parses starts from `netloc.GIT_READ`, so the user's `core.quotePath` and `core.attributesFile` change none of
  them (`test_netloc.py`, class `OneGitReadPrefix`). Two reads keep the user's own git, since the user's attributes
  file wrote the checkout: whether the worktree is clean (`git status` in `presync_check.py` and `new_pr.py`, review
  repair of D-46), and the lists `gates._git_paths` gives the tree run below. There the `git diff --name-only` of the
  index against the worktree names other files when the user's attributes file (a filter or an eol rule) is left
  out, so the guard leaves that function out by name, with that reason (`OneGitReadPrefix.LEFT_OUT_FUNCTIONS`); its
  `ls-tree` and `ls-files` lists are the same from either start.
- What could be pushed from the worktree, by gitleaks from `$ROOT/tools/gitleaks/` with its recorded hash. Since
  2026-12-06 (self-run R20261205-4, approved by the owner) the tree run reads a copy, at the same relative paths, of
  every file tracked at `HEAD`, every file in the index and every untracked file git does not ignore; each staged
  copy that differs from the worktree (changed or removed there) is read by a run of its own; ignored files are left
  out (git pushes an ignored file only after `git add -f`, which puts it in the index, where this scan reads it),
  and how many were left out is printed on one line starting `INFO: gitleaks tree scan:`. A staged
  `.gitleaksignore` that is not byte for byte the base's is refused (`gitleaks could not run: ...`), as is one at
  the top of the worktree. Missing binary, missing or
  changed hash, or any exit status but 0: refused (`gitleaks could not run: ...` or `gitleaks flags this tree`; the
  two no longer share one message). Rules (since 2026-12-04): read at the base, never from the branch under check,
  as `secret_check.mjs` reads its own. The base's `.gitleaks.toml` and `.gitleaksignore` are copied to a temp folder
  and named on the command line, so the worktree's copies are not read, and `GITLEAKS_CONFIG` and
  `GITLEAKS_CONFIG_TOML` are not passed on. gitleaks always reads a `.gitleaksignore` at the top of the folder it
  scans, so one there that is not byte for byte the base's is refused. A base that does not resolve, or rules there
  that are not a plain file: refused (`gitleaks could not run: ...`). Without `.gitleaks.toml` at the base:
  gitleaks' default rules, and `WARN: the repository's own gitleaks rules were not found (...)`. A `.gitleaks.toml`
  at the base whose `[extend]` names another rules file (any `[extend]` key but `useDefault` and `disabledRules`):
  refused (`gitleaks could not run: ...`), since the scans take every rule from the base's own file (2026-12-04).
- The branch's own commits, by a second gitleaks run (2026-12-04): `gitleaks git --log-opts='--diff-merges=remerge
  <base>..HEAD' --ignore-gitleaks-allow`, with the same rules and ignore list from the base. Every line a commit of
  the branch adds is read, whatever comment it carries, and so is a line a later commit removes. Merge commits are
  read too: `git log -p` shows no diff for a merge, so `--diff-merges=remerge` is passed and a line that only a
  merge commit adds is read (a plain range, or `--cc`, misses it). The base's own commits are
  outside the range. A finding: refused (`gitleaks flags the branch's commits ...`); any other status but 0:
  refused (`gitleaks could not run on the branch's commits ...`).

### The clock shift with another test runner

`timeshift/timeshift.py --cmd '<JSON list with one "{files}" element>' --probe-cmd '<JSON list>' FILE...` runs a
caller's test command once per file and per shift, with the offset in `SHIFT_DAYS` and `SHIFT_MS` and in each
`--clock-env NAME=FORMAT` (formats `days`, `ms`, `seconds`, `faketime`, `epoch`, `iso`). Exit 0: no dated failure.
Exit 1: a dated failure. Exit 3 and a line starting `COULD-NOT-RUN: `: nothing was measured. An `--edges` moment is
given in `SHIFT_MS` (to the millisecond) with `SHIFT_DAYS` 0, so with `--edges` the probe is also run that way and
the run is refused (exit 3) unless the runner's clock reaches that offset within 10 minutes.

### Limits

- Tried once on real fixes: two fix branches of a static website with no remote and no story file (2026-12-01,
  copies in a scratch folder, real gitleaks 8.30.1). Both gates and the publisher's dry run ran to their summary
  lines with 0 FAIL and 0 REFUSED, and a seeded copy (a stop file, a dirty tree, a `VERDICT:` line) was refused
  for each. No false-refusal rate has been measured on any repository but the first.
- The wording of several checks is still the first repository's: "outside the story" in the size check, the
  CLAUDE.md reference in the net prod-LOC WARN, `Brad's branch`. The net prod-LOC WARN appears on every fix of a
  repository that has no such rule, until its commit message states the number.
- `prepost_check.py` knows test files by the name `*.test.ts` (and `.js`, `.tsx`, `.jsx`). On a repository with
  another naming, the self-mock WARN and, with a story file, the "a changed test names the AC" check see no tests.
- `SCANNER_TESTS` files are run with vitest (`node_modules/vitest/vitest.mjs` in the worktree). A repository with
  another runner sets `none` and runs its own suite by its own command; no script here does that. A list, set or
  the default, that names no file in the worktree is a FAIL: vitest is never started with no file (2026-12-04).
- The generated block's test counts are read from a vitest summary in `green*.log`. With another runner the line
  is left out of the body, and a note goes to standard error.
- `STORY_FILE` set to a path assumes the first repository's story shapes (`### US-n` headings, `ACn` labels) and
  a generated page beside it with the same name and `.html`.
- The kit's shape rules are seven token shapes with no high-entropy rule; gitleaks' default rules carry that. The
  rules of a repository that keeps them elsewhere than `tools/secret-rules.mjs` or `.gitleaks.toml` are not found.
- Under `NO_FETCH=1` nothing tells a stale base from a fresh one: the base is whatever the local ref or sha is.
  Nothing can be published in that mode.
- `BASE_REF` is read as `<remote>/<branch>` when fetching: a local branch whose name holds a slash needs
  `NO_FETCH=1`, or the fetch fails with a FAIL that says so.
- The pull request is opened against the branch part of `BASE_REF` (`main` for `upstream/main`) and pushed to the
  remote named `origin`. `UPSTREAM_REMOTE` (read by `scripts/save_reads.py`) is not read here.
- `ledger/ledger.py` reads its repository from `LEDGER_REPO`, not `UPSTREAM_REPO`.
- The clock shift with `--cmd`: a failure is a file's exit status, not a named test; there is no suite mode; one
  process per file and shift is slow. The probe shows that the probe process's clock moved under the shift. It does
  not show that every code path of the tests reads that clock: a date from a database, the network or a file time
  is not shifted. A runner that honours no clock variable needs a shim, and until it has one the script exits 3.

## Known defects

- Fixed 2026-12-01: `gates.parse_ci_jobs` wanted the aggregate job to need every other job. The maintainer's
  `ci.yml` gained a job that runs after `test`, so no aggregate was found and `ci_required_jobs` fell back to a
  fixed job list whose names no longer exist: every green head read as pending. The aggregate is now the job that
  needs every job except those that run after it, and jobs after it are not required (a failed one still turns
  the head red). Replay on the operator's machine: 29 versions of `ci.yml` (26 unchanged, 3 newly read) and 40
  recent pull-request heads that GitHub shows green (old reader: 40 pending; new reader: 40 green).
- Fixed 2026-12-01: `prepost_check.py` without `--github-dir` skipped the branch check with no line printed when
  `git ls-remote` or `git fetch` of the maintainer's `claude/*` branches failed, and skipped one branch the same
  way when `git log` or `git diff` failed on it after the fetch. Each is now a FAIL. Its live list of open PRs asked
  for 100; it asks for 200, and a list of exactly 200, live or saved, is a FAIL.
- Fixed 2026-12-01: `--github-dir` read an empty list written after a failed command as "none". See the receipt
  files in "Saved GitHub reads".
- Fixed 2026-12-01: `pr_facts.py` listed open PRs with `--limit 200` and said nothing when the list was full. It now
  refuses to build the block from exactly 200.
- Fixed 2026-12-02: under `NO_FETCH=1`, `prepost_check.py` without `--github-dir` started `gh pr list` and FAILed
  when it could not read, and `new_pr.py` ran it that way, so the publisher's dry run could not pass on a
  repository with a story file and no remote. `presync_check.py --pr` and the `pr_facts.py` command line started
  `gh` there too. None does now: see "Under `NO_FETCH=1`".
- Fixed 2026-12-02: `scripts/save_reads.py` under `NO_FETCH=1` wrote no lists, so `--github-dir` FAILed on two
  missing files and a Fixer held an item for it. It now writes the empty lists with their receipts.
- Fixed 2026-12-01: 89 tests of `test_prepost_check.py` failed when `AGENT_NAME` was exported in the shell with
  another name. `test_prepost_check.py` and `test_pr_facts.py` now give each run its own name, as the other test
  files did.
- Open: `new_pr.py --ci` (the wait for CI and the ready line, and its two refusals) is tested only with GitHub and CI
  replaced by stand-ins (`test_new_pr.py`, class `CiStep`, 12 tests since self-run R20261205-4 D-42); no test reads a
  real pull request's CI.
- Open: no script pages through the open PRs. On a repository with 200 or more open PRs the live reads of
  `prepost_check.py` and `pr_facts.py` get exactly 200 (`gh` returns at most the number asked for) and refuse, so
  the publisher cannot publish there until paging is built. The saved read can be paged by hand.
- Open: `prepost_check.py` passes the branch names `git ls-remote` prints to `git fetch` without `gates.checked`.
  Each is used inside a refspec that starts with `+refs/heads/`, so none can be read as an option.
- Open, outside the blocking checks: `test_gates.Shards.test_required_jobs_from_upstream_main_and_fallback` fails
  with the roadmap clone present. The maintainer's `ci.yml` on `main` has a job that the aggregate `test` job does
  not need, so `parse_ci_jobs` finds no aggregate and `ci_required_jobs` uses the fixed 2026-11-04 list. Seen
  2026-12-01, not changed here.
- Fixed 2026-12-01: the "AC already exists on main" FAIL in `prepost_check.py` could not fire for a story that
  exists, and refused any new story. It now reads the story by lines, takes the story from the heading above each
  added line, treats the same (story, id) on a removed line as an edit, and skips annotation lines ("AC39 note",
  "AC5 RETIRED", "AC41 tests:") and indented test lists. Checked before going live: replay over 1,161 story commits
  and 783 merges as the gate sees them (`replay_story_has.py` and a fresh agent's own replay): 0 wrong refusals, 0
  missed clashes; every refusal is a real duplicate id. 0 of 34 open PRs fail it.
- Shapes the check does not handle, none of which occur in the real story file today (`test_story_labels.py`, six
  expected failures): a heading naming two stories, an indented heading, numbered, checkbox or `+` lists, an
  upper-case id suffix, a label in a table, a label inside a code block.

## Not covered

- The 16 WARN lines of `prepost_check.py` (five have a test: the age of the saved reads, the Fixer's files a
  fix folder lacks, added 2026-12-02 as a WARN until it has been replayed on the item folders of two past runs,
  check 14 in its default mode, check 15's line per base test file that loses lines, and since 2026-12-06 check
  15's line for a failed read, class `ChangedFileNames`). A bad path or a failed
  `git` or `gh` command prints a FAIL line and the summary line in both gates: see "The summary line".
- The tests use a fake `gh` (or, for `--github-dir` and the gh-absent case, a PATH with no `gh`), a local bare
  repository as `upstream` and a fake vitest file. The saved-read fixtures are written by the tests, one of them by
  `git diff -U100000` itself; no file a Coordinator saved from GitHub has been through the gate yet. They show each check fires
  and stays quiet on the seeded inputs. They do not show how often a check refuses a correct fix on real commits.

- `new_pr.py --ci` (the wait for CI and the ready line) against a real pull request's CI: its tests replace GitHub and
  CI with stand-ins (class `CiStep`).
- Check 14 on real history: see "Check 14".
- The `gh` guard in `gates.py` (`gh_json`, `job_log`) has a test and no mutant: `run_mutants.py` copies that
  file unmutated beside each mutant of another script. Only the four gitleaks rows mutate `gates.py` itself.
- On another repository: gitleaks' own outcomes are tested with a stand-in binary (exit 0, 1, 2, missing, changed
  hash, and since 2026-12-04 the config and ignore list it is handed, read at the base, and the run over the branch's
  commits, also through a scanning form of the stand-in with one token rule). The real binary is used by two tests
  only (a line that only a merge commit adds, and since 2026-12-06 an ignored bytecode file the tree scan leaves
  out, both in `test_other_repo.py`), and only when `REAL_GITLEAKS` names it or it
  is on `PATH`; it is skipped otherwise. Besides those, the real binary ran in the
  one trial named in "On another repository".

Run: `python3 -m unittest test_gates test_prepost_check test_presync_check test_story_labels test_netloc test_pr_facts
test_surfaces test_new_pr test_other_repo test_timeshift test_timeshift_clauses test_timeshift_edge_clock
test_replay_counts test_run_mutants` (802 tests since self-run R20261205-4, counted 2026-12-06 module by module;
measured 2026-12-02 on the machine the kit is written on: 311 tests in just under 4 minutes; 324 since the changes of dry run R20261202-1, which took 9
minutes in one run that day on a busier machine; plan on 4 to 10 minutes, longer beside running roles (the
gate tests took 9.5 minutes beside roles in cold-start run R20261203-1); `test_new_pr` needs `node`, as `test_presync_check` and one
test of `test_other_repo` do) and `python3 run_mutants.py` (112 mutants, about 15 minutes measured 2026-12-04; its
last line reads `112 killed, 0 survived (rows per script: prepost_check.py 45, presync_check.py 18, new_pr.py 43,
pr_facts.py 2, gates.py 4; GATES.md gives the same counts)`) from this folder.
Run them with `BASE_REF`, `NO_FETCH`, `STORY_FILE`, `SCANNER_TESTS`, `ALLOW_AI_TRAILER` and `AI_TRAILER_CHECK` unset: the first three
test files show the first repository's behaviour. `AGENT_NAME` may be exported or not: every test gives its runs their own name (checked 2026-12-01 with the
whole gate suite run once each way).

`run_mutants.py` never edits a real script. Each mutant is a copy in its own temp folder (`mutant-*`, and
`control-*` for the unmutated copies), removed when its run ends, also after Ctrl-C, SIGTERM or an error
(`test_run_mutants.py`, 29 tests, which also checks that every listed text still sits on exactly one refusal line;
since 2026-12-06 (self-run R20261205-4 D-29, class `ControlFirstAndSigterm`), that `main()` stops at a failing
control run before any mutant runs, that the control runs the first and the second seeded test of a row, the test
of a second row of one script and the test of a row of `gates.py`, the last script, and that a SIGTERM during the
control run or a mutant run ends the run with exit status 143 and that copy's temp folder removed;
and, since 2026-12-05 (self-run R20261204-3 D-10, class `GatesMdCounts`), that the last line says "GATES.md gives
the same counts" only after reading this file and finding them the same: the Run: paragraph's mutant count and
quoted last line, and the `N killed, M survived` of each script's table row; any difference is a `GATES.md
differs:` line and exit status 1).
A failing control run, and a listed text on no refusal line or on two, stop the run also under `python -O`
(since 2026-12-04, self-run R20261204-2 D-10: they were `assert` statements, which -O removes). A listed text on no
refusal line or on two ends the run with that one line on stderr and exit status 1, not a traceback.
A run that is interrupted therefore leaves no mutated file in the kit; only a kill that cannot be caught leaves one
temp folder behind, and nothing reads it again.
