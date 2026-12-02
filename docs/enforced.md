# What is enforced, and what is only asked

A rule in a prompt is a request. A rule in a script is a wall. This page says which is
which for every rule in [the process](process.md), so nobody trusts a wall that is not
there. It is checked against the scripts each release.

Three states:

- **Script**: a named script refuses or fails. The check has a test with an input that
  trips it and one that does not, unless the last column says otherwise. The last column
  also says where the wall ends: a row marked Script is true only inside that limit.
- **Asked**: a role prompt says it. Another role may check it. Nothing stops a role that
  ignores it.
- **Not built**: the process names it and nothing does it yet. A role does the work by
  hand from its prompt until a script exists.

Moving a row from Asked to Script is always a win. It follows the gate rule in
[process.md, section 8](process.md#8-how-a-rule-changes): tested, then attacked on real
history before it may block.

## Start

| Rule | State | By | Limit |
|---|---|---|---|
| No work opens without a session an owner started | Script for `session.py`'s own commands (`may-open-round`, `round-opened`, `gate`). Asked everywhere else | `scripts/coordinator/session.py` | The owner check is a typed name. It stops accidents and records who asked. It cannot tell who is typing. `loop.py run-role` and `publisher/new_pr.py` never ask the session, so a role or a publish can start with none: the Coordinator prompt holds that |
| A scheduler continues a session and never starts one | Script | `session.py gate` | |
| Tools, settings and Node version are checked before a run | Script | `scripts/loop.py preflight` prints each problem as `MISSING:` and each check it did not make as `NOTE:` ([the list](first-run.md#what-preflight-checks)) | It checks the tools of the method cards only when the setting `METHOD_TOOLS` lists them, and nothing checks that list against the cards or the profile. It checks that the first word of `ROLE_CMD` and `COACH_CMD` exists, not that the agent is signed in. OpenSSL is checked only where a setting says the repository needs it, or on the default repository. With `ROOT` unset the publisher's scanner folder is not checked. It reads settings, never the repo profile. Copying the `NOTE:` lines into the manifest is Asked |
| A copy of the loop that must not publish cannot | Script | `PUBLISH=off`: `publisher/new_pr.py` refuses `--go` after every gate has run, and a value that is neither `on` nor `off` refuses too | The setting is read from the environment of whoever runs the publisher. A Coordinator that sets `PUBLISH=on` in its own command gets past it: not doing so is Asked. `--ci` is not refused |
| The signed-in GitHub account has no write role on the maintainer's repo | Script | `loop.py preflight` | Skipped with `--offline`, and under `NO_FETCH=1`, where the publisher cannot push at all |
| A role's environment holds no GitHub token and no SSH agent; `gh` is signed out; `git push` to GitHub fails | Script | `loop.py run-role` | Only for roles started through it. A role running as the same user can still open credential files by path. Only a separate user account or a container stops that |
| A session that starts on an approval given in advance keeps the owner's words apart from any proposal, and its questions go to a file with the path taken | Asked | Coordinator prompt | `session.py` records whatever words it is given under whatever name it is given |
| The repo profile is written before the first role, and every role reads it first | Asked | Coordinator prompt; every role prompt | No script writes it, checks its fields or checks that a prompt file names it. A profile cannot loosen a script's wall, and nothing but the prompts stops one from claiming to loosen an asked rule |
| The kit runs from a git checkout at the approved release | Asked | Coordinator prompt; first-run.md | `check_kit.py` needs git to list files. In a plain copy, or in a folder that is not the top of a checkout, it checks nothing, prints one line that says the kit must be a git checkout at the approved release, and exits 2. It does not compare `HEAD` with the approved release |
| The isolation probe runs before the first role | Asked | Coordinator prompt | The probe exists because a runtime can run tool commands outside the scrubbed process |
| Harness self-test in every role's workspace | Asked | Coordinator prompt | |
| Every instrument shows it can fail before its results count | Script for the publish gates. Asked for every other tool | `gates/run_mutants.py` removes each blocking check and a test must fail (the count of checks is in [the register](../gates/GATES.md); the publisher's own are among them) | Every refusal of the publisher's dry run and `--go` has a seeded test and a mutant. `new_pr.py --ci` has neither ([register](../gates/GATES.md)) |
| The Coordinator is watched from its first step | Script, from `session.py start` on. Ending the watch at close is Asked | `scripts/coordinator/session.py`: `start` begins the marker `coordinator--session`, `round-opened <run>` begins `coordinator--<run>` and ends the session one, and `stop` ends the session one. Each prints whether the watch took it. `scripts/coach/watch.py` counts a `begin` for `ACTIVITY_TTL_MIN` minutes (default 120); `loop.py run-role` renews the Coordinator's when a role starts and when it ends | A Coordinator that resumes in a new context after its marker lapsed begins again by hand, and so does one started by a scheduler tick. While a marker counts, `session.py gate` does not pass. The script starts the Coach command. It cannot make the Coach read. No real run has used it yet: in the first run on the roadmap repository registering was by hand and came 6 minutes 45 seconds late |
| The run manifest is kept current and fits its shape | Script, when the Coordinator uses it. Using it at each step is Asked | `scripts/manifest.py`: `init`, `role-start`, `role-end`, `item`, `held-private`, `leads`, `limit`, `next`, `end`, `check`. Every time is the clock's. An edit that would break the shape of `templates/manifest.json` is not written | The file can still be edited by hand, and `session`, `kit`, `options`, `seats`, `go` and `last_item_settled` are typed. It checks that a status, a route or a state is an allowed word, not that it is true. A value that looks like a harm class is a `WARN:` line of `check`, not a refusal. No real run has used it yet |
| A run-log line carries the time it was written, and the log has one home | Script, when the Coordinator uses it | `scripts/runlog.py add` appends to `$STATE_DIR/runs/<run>/RUN-LOG.md` with the UTC time from the clock, and marks a workaround with `WORKAROUND:` | It does not read the text: keeping a class, a private detail and a credential out of the log is Asked. A line typed into the file by hand is not stopped |
| One role can run on a second model | Script | `scripts/loop.py run-role --model <name>` hands the name to the launcher as its first argument and records it in `dispatch.json` | It checks that the name is a plain name. It does not check that the model exists, or that it differs from another role's. Which roles get it is Asked. The harness self-test and its log (`logs/harness-self-test.log`) are by hand |

## Map and Hunt

| Rule | State | By | Limit |
|---|---|---|---|
| The safe list is rebuilt every run from the refactor ledger and open PRs | Not built | | Done by hand from the Mapper prompt |
| Each file has a shape and a harm reach | Asked | Mapper prompt | A judgment, checked by Learn against where bugs were found |
| Coverage has three states and "not looked at" is never clean | Script marks the rows a finished Hunter run covers, when the Coordinator runs it. The rest is Asked | `scripts/manifest.py coverage`: only a run whose `run_status` is `ok` or `empty_valid` and whose `run.json` names the files it read changes a row, to `looked-at` with the files read N of M, or to `finding` when the decision log builds an item with a folder on its candidate. A `leads-<area>` run never gives `looked-at` | It trusts what the Hunter wrote in `run.json`. The next run's Mapper still builds its table from the run records, by hand. No real run has used it yet |
| A Hunter cannot read another Hunter's output while both run | Script | `loop.py run-role hunter` (a private output folder and its own copy of `known.json` per Hunter, moved to `runs/<run>/hunt/<id>/` when it exits; the same for a v0.3.1 finder) | Only for a Hunter started through it under the role name `hunter`. The folder is hidden by its unguessable name in the temp folder, not by file permissions. `<id>` is whatever `--id` the Coordinator gave: the prompts read `hunt/<method>-<area>/`, and nothing checks the id has that form |
| A Hunter run that did not finish is never a clean scan | Script for the manifest and the coverage rows, when the Coordinator uses it. Asked for every reader | `scripts/manifest.py role-end hunter` copies the status from `run_status` in the Hunter's `run.json` and refuses a different one (the Coordinator's own two, `timeout` and `empty_invalid`, excepted); with no `run.json` that parses the status is `empty_invalid`. `manifest.py end` refuses `done` and `nothing_found` while a role has no end, a status is not `ok` (or `empty_valid` for a Hunter), a lead is open or no Coach report is named | The Decider, the Mapper and the Coach read the status themselves. A manifest edited by hand passes no check until `manifest.py check` is run |
| Every Mapper lead reaches a Hunter and ends with an outcome; a lead with none makes the run partial | Script counts them, when the Coordinator runs it. Giving each lead to a Hunter is Asked | `scripts/manifest.py leads --count`: leads in from the two lead files, leads resolved from each Hunter's `run.json` and the `blocked` lines, the open ones listed, and `end` then refuses a clean end state | A public lead is matched to its outcome by the `file:line` at the start of the lead text, so a lead a Hunter reworded counts as open. Private leads are matched by count only. More outcomes than leads is refused |
| A Hunter's task file names what its card needs (leads, trigger, lenses, tools, budget) | Asked | Coordinator prompt; each method card | A card tells its Hunter to stop when a slot it needs is missing |
| A new method is a trial with a bar set first | Asked | Coach prompt; `memory/trials.md` | |
| Every rule on trial has a row in `memory/trials.md`, with its bar word for word | Script builds the rows. The check warns only and never blocks | `scripts/trials.py build` and `check` | A mark is the word `Trial` followed by `(`, a comma, a full stop or `on the next`, and in a method card the `Standing:` line with the word trial. Another wording is not found. A method card carries no bar, and the row says so. Results are written by hand, on the owner's word |
| A Hunter that drives a browser reaches nothing outside the machine | Asked | The break-it card: a block on the browser context, proved on a plant | No script blocks the network. In the second dry run a block set on one page let a second tab load one live script (a read, nothing posted) |

## Prove, class and route

| Rule | State | By | Limit |
|---|---|---|---|
| The witness fails on fresh `main` and the control passes | Asked | Decider prompt; rerun by the Fixer and by each checker | |
| The sealed proof is rerun by a script in a clean copy | Not built | | The Fixer and three checkers rerun it by hand |
| The expectation source is recorded, and a clinical expectation is never loop-inferred | Asked | Decider prompt; checked by the Reviewer on high-harm fixes | |
| Two raters class an item | Script when someone runs it on that item. That every item was classed is Asked | `ledger/ledger.py rate-source`. A private item is rated from `SECURITY-ROUTE.md`, and its lines go to the top of that file only | Run as a command, `ledger.py` reads `loop.env` itself, so the bare command works (tested with a stand-in rater). Nothing checks that every item was classed. The raters run outside the launcher, as `claude` processes with the Coordinator's whole environment and read and write tools only: nothing scrubs them as `loop.py run-role` scrubs a role. The private path has tests with stand-in raters: no test shows what a real rater writes. Its refusal of a file that already has a `Harm:` line has no test. It starts its raters with one vendor's command line, and the raters are two models of one family. Without that command line the Coordinator starts two raters and writes the line by hand, which is Asked |
| The private check runs before any route | Asked | Decider prompt | The v0.8 design made this a script. It is not built |
| The harm class never appears in public text | Script for a new PR's title, body and commit messages. Asked everywhere else | `gates/prepost_check.py` check 13, which `publisher/new_pr.py` runs on every publish | It refuses `Harm: H0` to `Harm: H3` and the words "harm class". A class written another way is not seen. It does not read the diff (comments, test titles, story lines), and no script here posts issues, questions or comments, so those stay asked. Replayed on 8,883 commit messages of the maintainer's `main`: 0 refused |
| A high-harm question goes out only with the owner's word for that item | Asked | Coordinator prompt | |

## Fix and check

| Rule | State | By | Limit |
|---|---|---|---|
| The Fixer and checkers push and post nothing | Script when started through `loop.py run-role`; otherwise Asked | `run-role` takes the v0.9 role names and `--run` (the start is recorded in `runs/<run>/dispatch.json`) | The same limit as the Start row: files under the user's home stay reachable |
| Every surface is listed | Script lists them | `gates/surfaces.py` (from `STATE.json`, or from `--worktree`, `--base`, `--head`, `--title-file`, `--body-file` before that file exists) | It warns and never blocks. It may not block until it has been attacked on about 200 real commits |
| `claims.md` exists, and universal words in the PR text have a proof row | Script | `gates/prepost_check.py` | It checks the section exists, not that each proof is sound. The Adversary does that |
| A stated count or net line total matches the script's own count | Script | `prepost_check.py` with `netloc.py` | A newest commit message that states no number is a WARN, not a FAIL |
| Size: over 250 added lines outside the story fails; 151 to 250 needs a stated reason | Script | `prepost_check.py` | |
| The GitHub reads for signed-out roles are saved whole, with receipts | Script, when the Coordinator runs it. Running it before each stage is Asked | `scripts/save_reads.py`: file lists past 100 are paged, a failed read gets a receipt that is not `0` and no empty file, and the exit status is 1. Issue searches are saved for every public candidate (`--searches-for hunt`) and item (`--searches-for items`) and for the phrases a role asked for (`--phrases`), open and closed, each with a receipt and a row in `searches/INDEX.json`. Nothing of a candidate marked `security_sensitive`, of a candidate in a file the map shapes `Boundary`, or of an item folder with `SECURITY-ROUTE.md` is sent to a search | Its tests use a stand-in `gh` and a local clone. Nothing checks that the save is newer than the pin, beyond the gate's own 240-minute warning, or that the searches were saved before the Decider or a Question writer started. It asks for 1,000 open pull requests and fails at that number. A derived search uses a candidate's symbols and its title's words: a duplicate raised in other words is not found. One search returns at most 100 hits, and the index marks such a search `may_be_cut`. No real run has used the search options yet |
| Story ids are free on `main`, in open PRs and in the maintainer's recent branches | Script | `prepost_check.py`: live reads for the Coordinator and the publisher, the Coordinator's saved reads for a signed-out role (`--github-dir`) | Six label shapes that do not occur in the real story file are not handled. A read that failed is a FAIL and never "none": a failed `git ls-remote` or `git fetch` of his branches, a list of 200 open pull requests (the number one read asks for, live and saved, so it may be cut short), a saved list whose receipt (`<file>.exit`) says the read failed, and an empty saved list with no receipt. With `--github-dir` the script trusts what the saved files and their receipts say, and the receipts are written by hand ([register](../gates/GATES.md)) |
| A gate run that could not check is never a pass | Script for `prepost_check.py`. Asked for the roles that read its log | Every way out of `prepost_check.py` prints a FAIL line and the summary line `prepost_check: N FAIL, ...` | A log with no summary line means the gate did not run. Reading the log that way is a prompt rule for the Fixer, the Reviewer, the Repair and the Coordinator. `presync_check.py` also ends with its summary line on every way out |
| A check that does not apply on the repository prints an `N/A:` line with its reason and is counted in the summary line | Script | The gate scripts and the publisher, by the settings `BASE_REF`, `NO_FETCH`, `STORY_FILE`, `SCANNER_TESTS` and `UPSTREAM_REPO` ([GATES.md](../gates/GATES.md), section "On another repository") | That every `N/A:` line is one the profile lists is Asked: no script reads the profile. The settings are read from the environment, so whoever runs the script must export them |
| A gate the profile lists as not applying is recorded N/A with its reason and a stand-in check; the complexity gate is counted by hand on a file type its tool cannot read | Asked | Fixer prompt; recounted by the Reviewer | No script reads `gates.md`. The complexity tool exits 0 with "No source files to analyze." on such a file |
| House prose rules on the PR text | Script | `prepost_check.py` | It checks one character, one phrase and the sign-off line, in the title, the body and the added story lines. Plain short sentences are Asked |
| Clock-shift over new and changed tests | Script exists. Running it is Asked | `gates/timeshift/timeshift.py` | `gates/test_timeshift.py` covers its exits, including the could-not-run exit 3. Other runners need `--cmd` and `--probe-cmd` and a runner that honours a clock setting. The publisher does not require its log. The Reviewer checks the log is newer than the head |
| Each claim is mutated and a test fails | Asked | Fixer prompt; rerun by the Adversary | |
| The high-harm steps | Asked | Fixer, Adversary and Reviewer prompts | On trial |
| Three checks, each on the exact head, and none can be waived | Script | `publisher/new_pr.py` (`folder_gates`): the newest `review*.md`, `adversary*.md` and `brad-adversary*.md` must each be clear with a `HEAD:` line naming the worktree's head. The two switch files that let a failing check through (`TEXT-DEFERRED.md`, `LEGACY-NO-FIRST-TRY`) are refused when present | It reads files. It cannot tell that the agent was fresh, or that a checker and not the Fixer wrote the file. The title and body files are not bound to the checked head: an edit after the checks is seen by no script, so the Coordinator compares their hashes by hand. The review line needs only the word APPROVE on line 1 and a `HEAD:` line of 7 or more characters of the sha |
| Each of the three checks is a fresh agent | Asked | Coordinator and checker prompts | |
| A checker names its model, and same-model review is disclosed | Asked | Checker, Fixer and Repair prompts | The Fixer writes the sentence when its task says so, and the Reviewer blocks when a same-model report meets a body without it |

## Publish and follow up

| Rule | State | By | Limit |
|---|---|---|---|
| Publish only on the owner's go | Asked | Coordinator prompt | `new_pr.py` is a dry run without `--go`. Nothing ties `--go` to the owner's words. `PUBLISH=off` refuses `--go` outright (Start table) |
| Stop files block publishing: `HOLD.md`, `NOT-REPRODUCED.md`, `DECISION-NEEDED.md`, `PUSH-REFUSED.md`, `PREREQ.md`, `SECURITY-ROUTE.md`, `STALLED.md`, `NO-TRIGGER.md`, `DUPLICATE.md`, `ALREADY-RULED.md` | Script | `new_pr.py` (all ten); `prepost_check.py` (`HOLD.md` only) | The file's presence in the item folder is the refusal. A stop file under another name, or left outside the folder, is not seen. `new_pr.py --ci` does not look at stop files. `PUSH-REFUSED.md` is written by no v0.9 role |
| Worktree clean and on the checked head; head merges with fresh `main`; scanner tests pass | Script | `new_pr.py`, `gates/presync_check.py` | "Clean" means tracked files: an untracked file is not seen |
| Secret-shaped text refused; the scan fails closed when its binary is missing | Script | `gates/gates.py`: `secret_check.mjs` on added lines, then gitleaks from `$ROOT/tools/gitleaks/` with its recorded hash | The missing-binary case of the first scanner has a test. The gitleaks outcomes (missing folder, missing hash file, changed hash, a hit) are tested with a stand-in binary in `gates/test_other_repo.py`, and "could not run" and "flags this tree" are separate messages. Without the repository's own rules the kit's shape rules and gitleaks' default rules run, each with a WARN. No script installs or checks that folder ([first-run.md](first-run.md#the-publishers-secret-scanner)) |
| Two files of the earlier pipeline are still read | Script | `new_pr.py` (`WAIT-FOR-PUSH` holds a publish until named pull requests were pushed by a driver that is not in this kit); `gates/gates.py` (`LOCAL-SUITE` turns on the old local suite check) | No v0.9 role writes either. If one is found in an item folder, tell the owner. Neither waives a check |
| No `VERDICT:` line in anything posted | Script for a new PR's title, body and commit messages | `gates/prepost_check.py` check 13, run by `new_pr.py` on every publish; `scripts/publish/driver.py` in the v0.3.1 publisher | A line that starts with it, after spaces or `>` marks. No script in this kit posts a comment or an issue, so for those it stays asked |
| Never push to a pull request the maintainer is reviewing | Not built in this kit | `gates.py` has the guard (`in_review_guard`) and its tests | No script in this kit calls it: `new_pr.py` only opens new branches, and the repair push script is not published here |
| A pause file blocks a new publish until it is acknowledged | Script for a `new_pr.py` publish. Asked for every other post | `prepost_check.py`, which `new_pr.py` runs | The pause file is written by hand when his request is seen. `new_pr.py --ci`, a push by hand and a comment posted by hand are not stopped by it |
| The PR is read back and must match | Script | `new_pr.py`: author, base, head, title, body, open and not a draft | The author it expects is the setting `GH_FORK_OWNER`, which must be exported to the publisher; unset, it is the first install's login |
| The ready line waits for green CI on the exact commit | Script writes the line to an outbox, for a first publish only | `new_pr.py --ci` | `--ci` has no test. It refuses a head that is not the one the publisher first pushed, so it writes no line for a repaired head: that line, and the CI watch before it, are by hand. Sending any ready line is a separate, asked step |
| Posting never runs chained after an edit | Asked | Coordinator prompt | |
| Never merge or label on the maintainer's repo | Script, by access: the fork account has no write role there | `loop.py preflight` checks it | Skipped with `--offline` |
| Never approve or close on the maintainer's repo | Asked | Coordinator prompt | The account can still close or reopen its own pull requests and issues, comment, and leave an approving review. No access rule stops those |
| One ledger row per issue or pull request the owner has on the maintainer's repo; outcome events; the 30-day held check | Script, when run | `ledger.py refresh`, `held`, `trend` | Rows exist only for what is posted, and each refresh rebuilds them, so nothing typed into a row survives. An unpublished item's record is its `SOURCE.md` and its entry in `decisions.json`. `held` checks that test files from merged pull requests still exist, not a revert or a fix forward. `trend` reads the fix folders of the earlier pipeline and counts nothing in v0.9 item folders. Run by a schedule on the owner's machine, which this kit only shows as an example |
| The weekly high-harm list goes to the owner only | Script prints the list. Who receives it is Asked | `ledger/weekly_report.py` | The script only prints. Where the printout goes is the schedule's setting and the Coordinator's rule |

## Learn and the kit itself

| Rule | State | By | Limit |
|---|---|---|---|
| The Coach changes nothing | Asked | Coach prompt | It has more reach than any other role. `watch.py` starts it with the whole environment of whoever called the watch, which is usually the signed-in Coordinator, and nothing scrubs that environment as `loop.py run-role` does for other roles. Where `COACH_CMD` is `launchers/claude-code.sh`, that launcher removes the GitHub and SSH variables and signs `gh` out before the Coach starts: by a list of names, which is weaker than the launcher's allow-list, and with no test. Its placeholders are not filled in for it either: it finds the run from the session file |
| The Coach is not the Coordinator's agent | Asked | Setting | |
| The Coach reports before the run closes | Asked | Coordinator and Coach prompts | `watch.py end` only records that the Coordinator stopped. It does not signal the Coach, which sees `cooldown` at its next poll. The Coordinator waits for the report file for `COOLDOWN_MIN` plus 15 minutes |
| Every papercut a role wrote reaches the Coach | Script, when the Coordinator runs it | `gates/papercuts.py` reads every `PAPERCUTS.md` and the `papercuts` list at the top level of every `run.json` under the run folder, and names a line or a file it could not read | It groups by the exact `tried` text. It reads no folder named `private` and not the Coach's own folder. A papercut written anywhere else (a role's notes, a final reply) is not collected |
| A prompt, model or tool change reruns the standing test set | Asked | `evidence/sendback-set/held_out.py --prompts` shows, per item and per v0.9 prompt, which test-set items a prompt already cites | It sees a citation by PR number only. The old briefs folder has left the tree, so without `--prompts` it reads the v0.9 prompts too, unless `BRIEFS` names a folder of older briefs |
| Eleven named phrases stay under their headings, outside comments and code blocks | Script | `scripts/check_kit.py` | It proves only that a phrase sits under a heading: three in README, two in the scorecard page, six in v0.3.1 pages. None of the fourteen rules of process section 3 and no v0.9 prompt is on its list. Those are kept by review |
| No private path, name, phone number, address or house-style breach in the kit | Script | `scripts/check_kit.py` | Pattern checks. A person still reads each public change |
| Removing any publish gate of the v0.3.1 publisher fails a test | Script | `scripts/mutation_check.py` | |
| The running loop uses the release the owner approved | Asked. A script checks only that the skill names a pin | `scripts/check_kit.py` checks that the skill's `kit_ref` is a tag or a full sha | Stopping when `HEAD` differs from the pin is a sentence in the skill and in the Coordinator prompt. The pin is the v0.3.1 tag, so nothing pins v0.9 |

## The not-built list, in the order it should be built

1. The safe-list script for the Map stage.
2. The clock-shift log as a publisher requirement.
3. The sealed-proof rerun script.
4. The private check as a script.
5. Tying `--go` to a recorded owner approval for that run.
6. A repair push script that calls the in-review guard and puts the repaired text through
   `prepost_check.py`.
7. A test for `new_pr.py --ci` (the wait for CI and the ready line)
   ([register](../gates/GATES.md)).
8. The harm-class and `VERDICT:` check over the diff's own text (comments, test titles,
   story lines), after its own replay on history.
9. The gates, the publisher and `ledger/weekly_report.py` reading `loop.env` themselves.
   Today they read the environment only (`ledger/ledger.py` reads the file when run as a
   command). A role gets the values from `loop.py run-role`. A shell that
   runs one of those scripts by hand takes them with one line:

       eval "$(python3 scripts/loopenv.py export)"

10. A publisher refusal that says "scanner missing" when that is the cause. Preflight
    now checks the scanner folder (`$ROOT/tools/gitleaks/`).
11. The publisher binding the checked title and body to the checked head (a hash the
    checkers write and the publisher compares).
12. A session check in `loop.py run-role` and in `publisher/new_pr.py`.
13. `ledger.py rate-source` with a rater command setting, so it runs without one
    vendor's command line.
14. `ledger.py trend` reading v0.9 item folders, and one file for per-item facts before
    publication.
15. Scrubbing the Coach's environment in `watch.py`, as `loop.py` does for roles.
16. `session.py answer` accepting v0.9 item ids. Today the Coordinator writes `HR-`
    before the item id.

17. `check_kit.py` comparing the checkout's `HEAD` with the approved release. Today it
    says in one line when the kit is not a git checkout, and checks no commit.
18. Preflight reading the repo profile. Today it reads settings only (`NO_FETCH`,
    `PUBLISH`, `METHOD_TOOLS`, `NEEDS_OPENSSL`), which the Coordinator sets from the
    profile by hand.
19. `loop.py run-role` starting a role detached, and taking a second attempt for a Hunter
    id. Today the Coordinator starts it detached by hand and moves the first folder to
    `hunt-superseded/`.
20. `ledger.py rate-source` starting its raters through `loop.py run-role`, so both
    rating paths pick models the same way and both are scrubbed (with item 13).
21. `timeshift.py` on a test runner other than vitest, and a plain message when the
    runner is not vitest.
22. The complexity gate on shell and markup. Today the Fixer counts by hand and the
    Reviewer recounts.
23. `surfaces.py` listing commit bodies. Today a checker reads them by hand.
24. `papercuts.py` grouping lines about one tool. Today it groups by the exact `tried`
    text, so a papercut two roles met in other words shows as two.
25. A script that writes or checks the repo profile, and one that checks every `N/A:`
    line of a gate log against it.
26. A script that checks every line of the Mapper's lead files against `areas.json` (the
    area named holds the file). Today the Mapper checks it by hand, and the Coordinator
    goes by the file.
27. `watch.py end` asking the Coach for its report. Today the Coordinator waits for it.
28. `loop.py run-role` passing an agent's own model login when its variable name ends in
    `TOKEN` (for Claude Code, `CLAUDE_CODE_OAUTH_TOKEN`). Today `ROLE_PASS` refuses every
    such name, so a role cannot start on a token login.
29. The scripts refusing to run when `OWNERS`, `GH_FORK_OWNER` or `ROOT` is unset. Today
    `loop.py adopt` and `session.py` fall back to the first owner's name, and the gates, the
    publisher and the ledger to his login and folder.
30. Preflight checking that the agent command behind `ROLE_CMD` and `COACH_CMD` is signed
    in to its model. Today it checks that the first word exists, and for the kit's own
    launcher that `claude` is on `PATH`.
31. `loop.py run-role` writing the manifest's role entry itself (`manifest.py role-start`
    and `role-end`), and refusing a Decider or a Question writer while
    `github/searches/INDEX.json` is missing. Today both are steps the Coordinator runs.
32. `check_kit.py` reading `.sh` files. Today it reports `launchers/claude-code.sh` as an
    unknown file type and does not scrub it.
33. A test for `launchers/claude-code.sh`. (Its first run with a real agent was the
    isolation probe of the first setup on the roadmap repository, 2026-12-02: signed
    out, push refused.)
34. `surfaces.py` listing test names, comments and docstrings of test files that are not
    JavaScript or TypeScript. Today a Fixer writes those rows by hand.
35. `ledger.py rate-source` tested with real raters on a private item.
36. A network block for a Hunter's browser that a script sets and checks.
37. `loop.py run-role` registering a role with its process id, so a role that runs longer
    than `ACTIVITY_TTL_MIN` still counts as working.
38. A harness self-test script that runs the profile's small test in each workspace and
    writes `logs/harness-self-test.log`. Today the Coordinator runs it and sends the output
    there by hand.
39. `manifest.py` filling `session`, `kit`, `options` and `seats` from the session file and
    git, and setting `go` and `last_item_settled`. Today those keys are typed.
40. `session.py start` writing the start exchange into `owner-talk.jsonl` itself. Today
    `session.py say` is a separate step, and the first run on the roadmap repository had
    no such file.
41. A recall measure: bugs planted in a snapshot, and a script that scores what each
    method found. None exists, on any repository
    ([open questions](open-questions.md#from-the-2026-12-02-dry-runs)).

Built in v0.9 and no longer on this list: the stop files `PREREQ.md`, `SECURITY-ROUTE.md`
and `STALLED.md` in the publisher, the gate that refuses a harm class or a `VERDICT:`
line in the title, body or commit messages, the text gate reading the Coordinator's
saved GitHub reads for a signed-out role (`prepost_check.py --github-dir`), seeded tests
and mutants for the six publisher refusals that had none (local suite, `WAIT-FOR-PUSH`,
story checks as called from the publisher, generated-facts error, full-suite mention,
branch already on `origin`), `check_kit.py` saying in one line that the kit is not
a git checkout, `scripts/save_reads.py` (the saved GitHub reads with their receipts),
preflight sorted into `MISSING:` and `NOTE:` with `NO_FETCH=1` and `PUBLISH=off`, the
scanner folder check in preflight, `loopenv.py export`, the Coordinator registered with
the Coach watch by `session.py`, `scripts/manifest.py` (the manifest in small checked
edits, the lead count, the coverage rows), `scripts/runlog.py` (run-log lines timed by the
clock), `scripts/trials.py` (the trial rows, and a warning for a mark with none), issue
searches in `scripts/save_reads.py`, `papercuts.py` reading each Hunter's `run.json`,
`loop.py run-role --model`, and `ledger.py` reading `loop.env`. None of these eight has
run in a real run yet: each has tests only.
