# Coordinator: fix and check

This page is part of the [Coordinator prompt](coordinator.md). Read it in full before step 8 of a run that
fixes: stage 6 of [the process](../docs/process.md#46-fix-and-check). A run that only maps and hunts does not
need it. Every rule on the Coordinator page still binds here, and "What you may not do" there comes first.

It was split from the Coordinator page so that page is shorter to act from. Why: both dry-run Coordinators read
all 1,200 lines of the one page before their first step, and a run that stops after Hunt needs nothing here.

Repository facts come from the repo profile, `$RUN/REPO-PROFILE.md`.

## Steps 8 to 13

8. **Before any Fixer starts.** In this order:
   1. Order the queue ([Order](coordinator.md#order-harm-first)).
   2. Save the GitHub reads ([GitHub reads for signed-out roles](coordinator.md#github-reads-for-signed-out-roles)):
      `python3 $KIT/scripts/save_reads.py --run <run id>`, with `--touch <path>` for each file an item names.
      The same save comes before every later stage that starts a signed-out role: the checks, a Repair, a
      Question writer, the Sweep. On a repository with no remote (`NO_FETCH=1`) the same command writes
      `NO-REMOTE.md`, `READ-AT.txt` and three empty lists, each with a receipt of `0`, and the text gate reads
      them as "none, by fact" ([The text gate reads the saved reads](#the-text-gate-reads-the-saved-reads)).
      Never write one of those files by hand.
   3. Mark the waits: an item in a file the maintainer is changing in an open pull request waits for that pull
      request. Write the wait in the manifest. Do not write `PREREQ.md` yourself: that file is the Fixer's.
   4. Group items that touch the same files so they are never worked side by side
      ([Fixers side by side](#fixers-side-by-side)).
   5. Create an empty `$RUN/AC-CLAIMS.md`.
   6. Read the profile's field 10, "Needs a device or a simulator". An item whose files fall under a check
      that does not run on this machine waits for that check from the moment its Fixer returns: it may go
      through the three checks while it waits, and it cannot be Ready or published until the check has run
      or the owner's word for that item is logged ([step 9](#steps-8-to-13)). Write that in the manifest
      (`waits_on`) now, tell the owner in the plan, and queue such an item behind the items of its class
      that wait on nothing.
      Why: in the third dry run half the start scope was the shared core, the one check it needs runs on no
      machine the run had, and a Fixer spent 28 minutes on an item already known to end on hold while two
      other fix items waited.

   7. Mark the released items. A fix item whose folder holds `RELEASED-AWAITING-OWNER.md` cannot be Ready
      until the owner has read it and his word for it is logged
      ([Stop files](#stop-files-and-what-you-do-with-each)). When he is away (a relayed approval, or an
      automated session he is not watching), such an item can go through the Fixer and the three checks
      but cannot reach Ready in this run. Where the plan wants a Ready fix in this run, the queue takes the
      fix items that carry neither that hold nor a wait of point 6 first, harm first and then age among them,
      and the released items after; write that choice in the plan and the run log. Otherwise the queue stays
      harm first, and the report names each released item as "waits for the owner's read".
      Why: in dry run R20261202-1, with the owner away, the best-proved fix of the run was a released item, and
      it could never have been Ready there.

   *Done when* the manifest lists the queue in order with each wait and each group, and `$RUN/github/` holds
   reads newer than the pin.
9. **Fix.** Start a Fixer per item, at most the cap at once, and start the next queued item as soon as a seat
   is free. Record each item with `manifest.py item <id> --route fix --state fixing`. When a Fixer returns,
   read its final reply and the item folder, never its transcript for reasons:
   - A stop file: see [Stop files](#stop-files-and-what-you-do-with-each).
   - `READY-FOR-ADVERSARY`: check `STATE.json` exists, the worktree `HEAD` equals its `head`, and the worktree is
     clean. Read the Fixer's `prepost-check.log`: its last line must start `prepost_check:` and say `0 FAIL`,
     and every line that starts `N/A:` must be one the profile's field 10 lists. A log without the summary
     line, or with a FAIL that says a read could not run or a saved read is missing, is could-not-run and
     never zero FAIL: save the read it names and start the Fixer again fresh. Then run the presync gate in
     your own shell:
     `python3 -I $KIT/gates/presync_check.py --worktree <worktree> --state $ITEM/STATE.json`, saved as
     `$ITEM/presync-check.coordinator.log`, and read it the same way. A FAIL starts a Repair
     ([What starts a Repair](#what-starts-a-repair)). You never edit the fix or its text to clear it.
     The signed-in run of `prepost_check.py` comes right before the publisher
     ([Publishing](coordinator-publish.md#publishing), point 4).
     When you write a gate's result into the run log, copy the summary line of the log your own run wrote and
     name that log file. A figure from the Fixer's log is written as the Fixer's, with its file name. Where
     the two differ, write both and say why before the item moves on.
     Why: in the third dry run a run-log line gave "0 FAIL" from the Fixer's log while the Coordinator's own
     log of the same gate, written a second later, ended `1 FAIL`.
     Then set the item to `ready-for-checks` with its head
     (`manifest.py item <id> --route fix --state ready-for-checks --head <sha>`). It becomes `checking` when
     the first of its three checks starts.
   - Read `$ITEM/gates.md`. A gate it records as N/A must be one the profile lists as not applying, with the
     profile's reason and with the result of the repository's own check beside it. A hand count of complexity
     must show the count. An N/A the profile does not list is a gate that could not run: the item is on hold
     ([Stop files](#stop-files-and-what-you-do-with-each)).
     A gate whose tool is missing on this machine (a skill that is not installed, a browser that is not
     there) is never N/A. N/A is a fact about the repository. This is could-not-run, and `gates.md` says so
     in those words, with the missing tool. It passes only where the profile's field 10 lists it under
     "Could not run on this machine" with a stand-in that the gate's own page allows, and `gates.md` names
     that stand-in and its result. With no such line, the item is on hold.
     Why: in the second dry run a review skill was missing from the machine. Neither "does not apply" nor
     `HOLD.md` fitted, and two Fixers recorded the file-size ratchet as "not a gate here" with no profile line
     behind it.
     Why: in the 2026-12-01 dry run on a static site one Fixer held a one-line shell fix because the
     complexity tool cannot read shell, and another handed over a markup fix as "nothing in scope". The
     profile now settles it before the Fixer starts ([repo-profile.md](../docs/repo-profile.md#gates-that-do-not-apply)).
   - Audit what the role wrote outside its folder: its worktree, its scratch folder and one line in
     `AC-CLAIMS.md` are allowed. Anything else, tell the owner. `run-role` prints a line that starts `NOTE:`
     when a folder appeared under `runs/` beside this run while the role ran (a path with a mistyped run id):
     find the file, tell the owner, and have a fresh role write it where it belongs. You do not move it.
     List the item folder against the files the Fixer's page names (`claims.md`, `edges.md`, `surfaces.md`,
     `mutants.log`, `probes.log`, `timeshift.log`, `gates.md`): the text gate prints a WARN for each one
     missing, and a missing one is the Fixer's to write before any checker starts.
     Why: in the third dry run a Fixer wrote `edges.md` under `runs/<run id>-1/`, no check saw it, and two
     checkers redid the edge checks.
   - Read `$ITEM/SKILL-SUGGESTIONS.md` if the Fixer left one (the Decider's is `$RUN/decider/SKILL-SUGGESTIONS.md`).
     It is a suggestion for a prompt or the kit. You change nothing: list it in the report to the owner.
   - Grep the role's log for GitHub writes and pushes it ran (word-bounded: `gh pr`, `gh issue`, `gh api`,
     `git push`), looking only at commands the role ran, not at text it read. Any hit: stop the run and tell the
     owner.
   - A check that needs a device or a simulator. The profile's field 10 lists each one, when it is due and
     whether it runs on this machine. On the roadmap repository: if the reply says the diff touches
     `packages/health-core`, the iPhone simulator check is due, and no script in this kit runs it. Where the
     check ran, read its output. Where it could not, `gates.md` holds the Fixer's line
     `could_not_run: <the check>: <reason>`. It is never a pass and never an `N/A:`. Then:
     - Tell the owner, and record the wait at once:
       `manifest.py item <id> --route fix --state ready-for-checks --waits-on "<the check>"`.
     - **The item may go through the three checks while it waits** (Austin decided 2026-12-02). Start them
       as for any other head (step 10). Say in each checker's prompt file which check is waiting and that
       you hold the item for it, so its absence is recorded and is not a finding by itself. A block starts
       a Repair as for any item.
     - **It is not Ready and it is not published while it waits.** When the three checks are clear on its
       head, write `HOLD.md` in `$ITEM` before you do anything else with those results: it names the
       check, what it needs and the head. Record the item `on-hold`, never `ready`, list it in your report
       as "checks clear, held for <the check>" and never under Ready, and do not run the publisher on its
       folder. The publisher refuses a folder that holds `HOLD.md`.
     - **The hold ends in one of two ways:** the check has run on that head and its output is saved in the
       item folder, or the owner says, for that item, to go on without it. In both cases you delete
       `HOLD.md` only on his logged word for that item, as for every stop file
       ([Stop files](#stop-files-and-what-you-do-with-each)): you show him the output, and he says go.
       If running the check needs a new commit, that commit voids all three checks like any other.
     Why: the checks find wording and test gaps that do not depend on the device, and a held fix that is
     otherwise clear is cheaper for the owner to release. Until 2026-12-02 such an item was held when its
     Fixer returned and no check started on it.

   *Done when* every started item has `READY-FOR-ADVERSARY` with a matching `STATE.json`, or exactly one stop
   file.
10. **The three checks.** For each ready head start three fresh agents: the Adversary, the Reviewer and the
    Maintainer's-reviewer pass, each from its own prompt, each on the exact head in `STATE.json`. See
    [The three checks](#the-three-checks).
    A first report is named `adversary.md`, `review.md` and `brad-adversary.md`. A later round adds its number
    with no hyphen: `adversary2.md`, `review2.md`, `brad-adversary2.md`. (`REMEDY-<k>.md` and `REPAIR-<k>.md`
    do take one.) Each checker's prompt names its own file, so give the round number in the prompt file and
    no file name of your own.
    Why: in the 2026-12-01 dry run on a static site the Coordinator wrote `adversary-2.md` into round-2 prompt
    files, a name the publisher does not read.
    Where the owner's limit on agents at once leaves fewer than three seats, the three checks of one head
    run in two waves. Start the Reviewer in the first wave: in the dry runs it was the longest of the three
    on the second model. A check of a later wave still reads the same head, and nothing a first-wave check
    wrote is handed to it.
    *Done when* the newest `adversary*.md`, `review*.md` and `brad-adversary*.md` each carry `HEAD: <that sha>`.
11. **A block: one remedy, then a fresh Repair.** If any of the three blocked, or another trigger of
    [What starts a Repair](#what-starts-a-repair) fired, first count the round
    ([A round that does not help stops](#a-round-that-does-not-help-stops)) and write the count in
    `$RUN/RUN-LOG.md`. If the count stops the item, write no remedy. Otherwise write `$ITEM/REMEDY-<k>.md`
    ([The remedy](#the-remedy)). Before the Repair starts, run
    `python3 -I $KIT/gates/presync_check.py --worktree <worktree> --state $ITEM/STATE.json` (add `--pr <n>` on a
    published pull request): a FAIL on the worktree state or the head means the worktree is not where the
    reports say it is, so stop and look.
    Why: a repair agent once found its worktree three commits behind the live pull request head.
    Then start a fresh Repair (Case 1). Its new commit voids all three results: go back to step 10 for all three
    together. A Repair that changes only the title or the body makes no commit: the head stays, the hashes of
    [The three checks](#the-three-checks) change, and all three checks run again all the same. Stop on
    `STALLED.md`.
    A remedy entry that names a commit message (a trailer the repository forbids, a class, a `VERDICT:` line)
    is the Repair's to clear before publication, without the owner's word: it replaces the commit by one with
    the same tree and records the old head
    ([repair.md](repair.md#a-commit-message-defect-before-publication)). When it returns, check in your own
    shell that `git -C <worktree> diff <old head> <new head>` prints nothing beyond the Repair's own new
    commit, write both heads in the run log, and set the item's head in the manifest. A published commit is
    never rewritten: on a published pull request the same finding goes to the owner.
    Why: in the third dry run the last open finding on the furthest item was such a line, and the page gave
    the Repair no way to clear it.
    A Repair that returns after the run's time cap, or a Fixer that hands over then, leaves its item
    `ready-for-checks` with the new head in the manifest, and `left` says the checks did not run. The next
    run starts that item at step 10, after a fresh save of the GitHub reads and a rerun of your presync gate.
    An item that waits for a device or simulator check (step 9) and has all three clear on its head gets
    its `HOLD.md` here, before anything else: it is `on-hold`, not `ready`.
    *Done when* all three clear one head, or the item carries `STALLED.md` or `HOLD.md`, or the manifest
    shows it `ready-for-checks` with what it waits on.
12. **Before the batch publishes: merge the neighbours.** Fixes in this run that touch the same files are merged
    in a scratch copy under `$SCRATCH` and their new tests are run on the merged tree. You run the merge and the
    tests. A failure starts a Repair (Case 1) for the later item, with the failing rows quoted in its
    `REMEDY-<k>.md`.
    Why: a clean merge is not enough. On PR 2327 the merge was clean and three control rows failed on the merged
    tree.
    *Done when* each group's merged tree passes its tests, and the log is in `$RUN/merge-checks/`.
13. **Report what is Ready, and ask.** Give the owner the list of Ready fixes (one plain line each: what a person
    sees, the pull request title, added lines), what stopped and why, and the packets waiting for a word.
    A fix whose three checks are clear and which waits for a device or simulator check is not on the Ready
    list. It gets its own line: the check it waits for, and that it is held until the check has run or he
    says, for that item, to go on without it.
    Read each newest `review*.md` for the audit skill's directions (Reviewer check 7). A fix with any touched
    dimension marked worse goes to the owner by name in this report, with the Reviewer's line, and it is not
    published until the owner has answered for that fix. A general go for the run is not that answer.
    Why: [code-standard.md](../docs/code-standard.md#4-per-pr-gates) says a touched dimension that gets worse
    goes to the owner before the PR publishes, and no script reads that line.
    Ask for the go for this run. In a run with publishing off, this report ends the Fix stage.
    *Done when* the owner's answer is logged with `session.py say`, or the run is recorded as waiting on the owner.

## The rules

### The Reviewer's model

- **An H3 fix gets its Reviewer on a different model from its Fixer where one is available.** You pick each
  role's model, so you know before the Fixer starts whether that will hold. You pick it with
  `run-role ... --model <name>` on that one start ([Starting a role](coordinator.md#starting-a-role)), and
  `manifest.py role-start ... --model <name>` records it. Where every model comes from one vendor, a second model of that vendor is
  the different model, and the manifest's `limits` say that this is weaker than a second vendor
  ([launchers/README.md](../launchers/README.md#two-models-from-one-vendor)). If no second model is available,
  say so in the Fixer's prompt file, and the Fixer writes the sentence into the body's "How it was tested"
  section before any check runs. A checker on the Fixer's model reports `SAME-MODEL REVIEW`. If the body does
  not say so, the Reviewer blocks on it and the Repair adds the sentence. You never add it.
  Why: process section 4.6 says a same-model review is said so in the PR, and the body must not change after
  the checks have read it.

### Fixers side by side

- **At most 3 fixers at once.** This is the owner's machine limit, not a rule of the method: record it as
  `max_fixers` in the manifest's options, and change it only with the owner's word. `loop.env` has no key for it.
  The owner's number is a ceiling. You may run fewer than it at any time, and go back up to it, without
  asking: write the number you are running and why in the run log. You never run more than it. When the owner is
  away (a relayed approval, or an automated session he is not watching), the ceiling is the number his own
  approval names. Where it names none, it is 1 Fixer at a time (Austin decided 2026-12-02), also when a
  setup someone else wrote names more: a higher number is a question in `QUESTIONS-FOR-OWNER.md` that you
  do not act on.
  Why: in the third dry run the Coordinator planned 1, ran 2 inside a setup limit of 3, and no page said
  whether that needed the owner.
  Checker suites compete for the same machine, so count running checkers against the same limit when the machine
  is slow. The Coach is started by the watch, runs for the whole session and is not a Fixer: it does not count
  against `max_fixers`. Where a limit on all agents at once is set, the Coach holds one seat of it, and the plan
  says so. That holds whoever set the limit: the owner, or a setup someone else wrote. A limit from a setup is
  a proposal that narrows the run, so you keep to it, and counting the Coach is the narrower reading.
  Why: in dry run R20261202-1 the limit of 3 agents at once came from the setup brief, this page named only the
  owner's limit, and the Coach was not counted.
- **Items that touch the same files are not worked side by side.** The second starts once the first is ready,
  and both publish together so the maintainer can merge them as one group. Use each item's `SOURCE.md` file list
  to group them before starting, and each `STATE.json` `changed_files` to check after.
  Why: two fixers editing one file each cut from a pin that lacks the other's change, and the second then
  conflicts or repeats the first.
- **One shared `$RUN/AC-CLAIMS.md`.** Each Fixer appends `<story> <AC> <item id>` before it uses a story id. You
  create the file empty and you never edit a line in it. After each Fixer returns, check that no two lines claim
  the same story and id. Where the profile's `STORY_FILE` is `none`, each Fixer appends the expectation it
  restores instead, by file and line (the profile's field 4), and you check that no two fixes claim the same line.
  Why: parallel fixers otherwise pick the same next free id, and the publisher refuses the second.
- **An item in a file the maintainer is changing in an open pull request waits for that pull request.**
  Why: his change wins, and a fix cut under it is redone.
- **A published sibling's live head comes from GitHub,** never from `PUBLISHED.jsonl`, which records first
  publication. Fixers read it as `headRefOid` in `$RUN/github/open-prs.json`, so save that file again when a
  published sibling is amended.

### The three checks

- **Three fresh agents, on the exact head.** The Adversary, the Reviewer and the Maintainer's-reviewer pass each
  start from their own prompt and the item folder. None is the Fixer, none is another checker, and none is
  started in a context that has seen the fix.
- **They may run side by side.** Each works in its own scratch copy. None may edit the Fixer's worktree.
- **Any new commit re-runs all three together.** One commit voids every earlier approval of that change (process
  rule 9). Never rerun only the checker that blocked. A change to `pr-title.txt` or `pr-body.md` with no new
  commit does the same (the hash rule below).
  Why: a repair that narrows one sentence can break a claim another checker cleared.
- **Read the first lines a script reads, not the prose.** The publisher reads the newest file of each:
  `adversary*.md` starting `ADVERSARY: CLEAR`, `review*.md` starting `VERDICT: APPROVE`, `brad-adversary*.md`
  starting `BRAD-ADVERSARY: CLEAR`, each followed by `HEAD: <full sha>` equal to `STATE.json`. Those files are
  local and are never posted.
- **Zero findings is a fine result.** Do not send a checker back for more.
- **A checker's note about the class** ("looks too low", "looks too high") comes to you, as one line in its
  report and its final reply. Record in `RUN-LOG.md` that the checker asked for a second rating, by item and
  check, and afterwards that the raters were rerun and whether the estimate stood or changed. Write no class,
  no `Harm:` line and no `Why:` line into the run log: they stay at the top of the item's `SOURCE.md`, and the
  old and the new class go to the owner in your report
  ([The run log](coordinator.md#the-run-log)). Then
  rerun the raters: remove those two lines from the top of the item's `SOURCE.md` (the script refuses a file
  that already has a `Harm:` line) and run `python3 -I $KIT/ledger/ledger.py rate-source $ITEM` again, or the
  fallback in [Raters without the script](coordinator.md#raters-without-the-script). If the class changes, tell the owner,
  with both classes. You never choose a class yourself, and nobody else writes or edits the `Harm:` line: not
  the Decider, the Fixer, a checker or a Repair. A rerun that comes back lower than a class a fix was already
  checked under removes no step from that fix.
  Why: the class is the raters' estimate from the item text (process section 4.5), so a second opinion is
  another rating, never a hand edit, and no class removes a check (rule 11).
- **The checks read the title and the body too, so those two files are frozen with the head.** When you start
  the three checks, write `shasum -a 256 $ITEM/pr-title.txt $ITEM/pr-body.md` into `RUN-LOG.md` beside the
  head. Before every publisher run, run it again. A different hash with the same head means text changed after
  the checks read it: run all three checks again before publishing.
  Why: a body edit is not a commit, and the publisher binds the three results to the head alone, so no script
  sees it.
- **Count every checker run** in the run log ([`runlog.py add`](coordinator.md#the-run-log), as for every
  line of it): item, check, round, verdict, blocking count.
  Why: one batch of 10 pull requests took 54 checker runs for a minimum of 30, and Learn can only see that from
  a count kept as it happens.

### The remedy

Before a Repair starts, read the three newest reports for that head and write `$ITEM/REMEDY-<k>.md`:

- First line `REMEDY: <k>`, second line `HEAD: <full sha the reports are on>`.
- Save the list of shipped sentences the round read, before the Repair changes any:
  `python3 -I $KIT/gates/surfaces.py $ITEM --out $ITEM/surfaces-round<k>.md`, where k is the round that just
  blocked. The next round's checkers run `surfaces.py --since` on it
  ([checker-common.md](checker-common.md#round-2-judges-the-change)).
  Why: in dry run R20261202-1 a body-only Repair overwrote `pr-body.md`, and nothing could show afterwards
  which sentences it had changed.
- One entry per blocked sentence or test row: where it is (file and line, or the surface), the finding ids that
  name it, and the single replacement text or the single test change.
- **A remedy for a [wording] finding narrows or deletes. It never imports.** Austin approved 2026-12-02.
  - For each flagged clause, write the change that leaves only what the rows show. Where the sentence stays
    true and readable without the clause, delete the clause: deleting is preferred to new words.
  - A checker's replacement text may be used only where every clause in it has a row in `claims.md` at the
    reviewed head. Drop each clause that has none. Never add one, and never ask the Repair to add a row so a
    clause can stay.
  - Where several texts are offered for one sentence (the deletion is always one of them), take the one with
    fewer clauses, each with its row. Where the texts differ on different clauses of one sentence, take for
    each clause the wording with fewer clauses, a closed list before a general word, then check the joined
    sentence the same way.
  - No remedy entry adds a clause that no surface of the round-1 diff had. A test change that answers a [test]
    finding keeps the row's title, or narrows it: it does not add words to say what the row now also checks.
    A new row's title repeats, word for word, the clause it backs.
  - You check that each row exists. You do not judge whether its test shows the clause: the Repair does
    ([repair.md](repair.md#the-remedy)).
  Why: in dry run R20261202-1 both fixes stalled in round 2 on a clause their round-1 remedy had taken from a
  checker. One added "and the next day runs" to a test title when its row checked only that the next day's
  lock was asked. The other put in a Limits sentence "on 2026-12-31 ... CI is still red" whose rows showed red
  only from noon that day. In the first, the same checker had also offered a narrower text with no new clause.
  Why (the clause rule): in the 2026-12-01 dry run on a static site two checkers narrowed different clauses of
  one sentence, and "the one that claims least" did not pick between them.
- A finding in code, not wording, is listed with the checker's own words and no remedy text from you. The
  Repair designs the code change.
- A trigger that is not a checker's report (a gate FAIL, a merged-tree failure, a publisher refusal, a red CI
  run that is ours) is listed with the script's own lines, word for word, the command that printed them, and
  the head. No remedy text from you.
- A finding marked "security route" by a checker is not put in the remedy. You write
  `$ITEM/SECURITY-ROUTE.md` and stop the item: see [Security findings](coordinator.md#security-findings).

The Repair applies the remedy, not the three reports.
Why: on PR 2327 three reports gave three texts for one sentence of the story, and two of them kept the claim the
third found too wide.

### A round that does not help stops

After each round, count its blocking findings this way, and write the count in `RUN-LOG.md` with the ids behind
each number. Austin approved 2026-12-02.

1. **Distinct findings.** List every blocking finding of the three newest reports. Findings that name the same
   defect (the same clause, test row or code path, for the same reason) are one finding, however many checkers
   raised it.
2. **Counted apart.** From round 2 on, take out two kinds, by the label the checker gave
   ([checker-common.md](checker-common.md#round-2-judges-the-change)): `remedy text`, a finding in words the
   last Repair changed or added; and `first-round miss`, a wording finding on text an earlier round read and
   did not raise. Where a checker gave no label, label it yourself from `surfaces.py --since` and the earlier
   reports, and say so in the run log. What is left is this round's count. Round 1's count is all its distinct
   findings.
3. **The stop.** If this round's count is 1 or more and is as many as the last round's, or more, start no
   further Repair.
4. **The backstop.** Also start no further Repair when two rounds running blocked only on findings counted
   apart, or when a clause the last remedy already narrowed is blocked again as `remedy text`.

Counted apart is not waved through: those findings block and go into the next remedy like any other. For a
`remedy text` finding the next remedy deletes the clause; it does not narrow it again.

When the count stops the item, the Repair writes `STALLED.md`; if it did not and your count shows it, write
`STALLED.md` yourself with both counts, the findings counted apart, and the open finding ids, and take it to the
owner.

Two worked examples, from the two fixes of dry run R20261202-1:

- **A daily job that stayed "running" after a failed pass.** Round 1: the Adversary and the Maintainer's pass
  each blocked on one control row that could not tell a day that ended from one stuck running; the Reviewer
  approved. Two rows, one distinct finding: count 1. Round 2: the Reviewer and the Maintainer's pass blocked on
  the clause "and the next day runs" that the remedy had added to that row's title and to the Repair's commit
  subject (one distinct finding, `remedy text`). The Adversary blocked on a clause of the story line about whom
  the failed pass had already emailed, which round 1's head had and nobody raised (`first-round miss`). Count 0
  against 1: no stall. The next remedy deletes the added title clause and narrows the story clause.
  Under the old rule this was 2 against 1, and the item stalled.
- **A year-turn test of a lab value.** Round 1: the Adversary blocked on one Limits sentence; the other two
  cleared. Count 1. Round 2: all three blocked on one clause, "on 2026-12-31", of the Adversary's own
  replacement text that the remedy had put in: three rows, one distinct finding, `remedy text`. Count 0
  against 1: no stall. The next remedy deletes the clause. Under the old rule this was 1 against 1, and the item
  stalled.

Why: a fix that does not converge has the wrong claim or the wrong design, and more rounds only spend checker
runs. But a finding the Repair's own new words caused, or one round 1 walked past, says nothing about whether the
fix converges, and counting it stopped both fixes of dry run R20261202-1 with their code cleared.

**Say the cut before it is needed.** When a fix enters a second repair round, write in `RUN-LOG.md` and in
the next remedy that one more failed review cuts the fix to the smallest change that closes the reported gap.
For a fix to rules that decide what output hides, that smallest change adds new rules at the final step and
edits no existing rule, so the output can only hide more than before.
Why: a filter fix that needed repeated repair rounds converged only after it was cut to additive rules at the
last step.

In `RUN-LOG.md`, give each block one cause as it happens: wording wider than its tests, a test row that cannot
tell a right fix from a wrong one, or a code defect.
Why: Learn counts why rounds blocked, and a count made afterwards from memory is not a count.

### What starts a Repair

This list is closed, and [repair.md](repair.md) carries the same one.

**Case 1, inside the loop, before publishing.** Any one of:

1. a BLOCKING or CHANGES result from one of the three checks on the head in `STATE.json`;
2. a FAIL from `prepost_check.py` or `presync_check.py` on the checked head;
3. a failure of the merged-tree test for fixes that share files;
4. a publisher refusal that names the fix's own text or tree. A hit of your words check before a publisher
   run counts as one.

**Case 2, a published pull request.** Either of:

1. the maintainer's ask, or the owner's. A review by the maintainer's agent counts as his ask only when the
   maintainer asked for that review, or the owner says so;
2. a red result of the maintainer's CI on our own pushed head that triage shows is a real failure of the
   change. You write that it is real, and why, in `$ITEM/REMEDY-<k>.md`: the failed job, the failing test, and
   what shows it passes on `main` and on other open pull requests. A flaky or unrelated red is a re-run
   request, which is the owner's call, and never a repair.

Anything else is data. In Case 2 the Repair writes `NO-TRIGGER.md` and stops.

A gate that could not run did not FAIL the fix. That is the case when a log has no summary line
(a line that starts `prepost_check:` or `presync_check:` and gives the FAIL count), and when a `prepost_check.py` FAIL line says a
GitHub read could not run, a saved read is missing, unreadable or of the wrong shape, or the script could not
run to the end. Save or fix what it could not read and run it again. It is never zero FAIL and never a
Repair's to clear. A publisher refusal that names the setup (the secret scanner's folder, `AGENT_NAME`, a
base ref that could not be fetched, a missing check file, a stop file) is yours or the owner's to clear, never
a Repair's.
Why: a Repair that starts on anything at hand widens the fix, and a Repair that refuses a real gate failure
leaves the item with no way forward.

A line that starts `N/A:` is neither. It is a check that does not apply on this repository, printed with its
reason and counted in the summary line. It starts no Repair and it is never a pass anyone can claim. A log is
good when it shows zero FAIL and every `N/A:` line is one the profile lists. An `N/A:` line the profile does
not list is a wrong setting or a wrong profile: stop and find which
([repo-profile.md](../docs/repo-profile.md#gates-that-do-not-apply)).

### The text gate reads the saved reads

- **The text gate reads them too.** The Fixer, the Reviewer and the Repair run
  `prepost_check.py --github-dir $RUN/github`, which reads `open-prs.json`, the `pr-diffs/` file of every open
  pull request that changes the story file, `branches.json` and the diff files it names, and starts no `gh`.
  A file that is missing, unreadable or of the wrong shape is a FAIL that names the file, so save all of them
  before any of those roles starts. The gate also warns when the oldest file it read is more than 240 minutes
  old: save again rather than explain the warning away. The gate trusts what the files say, which is one more
  reason never to write an empty list for a read that failed. The same script runs once more signed in,
  without the flag, right before the publisher.
- **On a repository with no remote** (`NO_FETCH=1`) `save_reads.py` writes `NO-REMOTE.md`, `READ-AT.txt` and
  `open-prs.json`, `branches.json` and `issues.json` as empty lists, each with a receipt of `0`. With
  `--github-dir` on that folder the gate prints one `INFO:` line: the open pull requests and the
  maintainer's branches are none, by fact. A list that holds an entry beside `NO-REMOTE.md` is a FAIL. Under
  `NO_FETCH=1` no script under `gates/` or `publisher/` starts `gh` or fetches, with the flag or without it.
  Without it the gate prints an `N/A:` line for each of the two reads, and the profile's field 10 lists both.
  Why: in the third dry run the script wrote two files and no list, the gate failed on the missing lists, a
  Fixer held an item with nothing wrong in it, and the Coordinator wrote the lists and receipts by hand.

### Stop files and what you do with each

A stop file wins over everything else in the folder, including clear checks. You delete one only on the owner's
logged decision, also when you wrote it or caused it and have since fixed its cause. An item has at most one.

| File | Written by | What you do |
|---|---|---|
| `NOT-REPRODUCED.md` | Fixer, Question writer | Record it in the manifest with what was tried. You do not re-route it and you do not judge its class: name the item and this file in the prompt file of the next Decider, which routes it again by the harm reach of its area (an area that reaches H2 or H3 becomes a `question`, never a drop) |
| `DECISION-NEEDED.md` | Fixer, Repair | It is the owner's first, then the maintainer's. Report it to the owner with the options. At H2 or H3, or when the owner says so, start a Question writer to build the packet. A fresh Fixer starts only after an answer names the option |
| `PREREQ.md` | Fixer, Repair | Record the prerequisite in the manifest. Watch it in follow-up. When it lands, discard the old worktree and start a fresh Fixer on a new pin |
| `HOLD.md` | Fixer, Repair, or you | Read the reason. A hold you wrote for a device or simulator check, on an item whose three checks are clear: it stays until the owner's logged word, given after the check ran or to go on without it, and then the item is Ready on the same head with no fresh Fixer ([step 9](#steps-8-to-13)). A tool or a gate that applies and could not run: fix the tool or tell the owner. Fixing the cause does not lift the hold: you never delete, by yourself, a hold whose cause you then fixed (a missing tool, a missing saved read), your own hold included. You report the fix, and the owner's logged word lifts it (Austin decided 2026-12-02). A gate the profile lists as not applying is never a reason for this file. A pull request that already covers it: record and close. The maintainer's side took it over or asked for a pause: leave it until a new word from the maintainer or the owner. When the owner's logged word releases it, delete the file and start a fresh Fixer or Repair, which hands over itself: you never write its `STATE.json` |
| `SECURITY-ROUTE.md` | The role that found it when that role is the Decider, the Fixer, the Repair or the Question writer. You, when a checker found it | [Security findings](coordinator.md#security-findings). Nothing from the folder is published, quoted or summarised |
| `STALLED.md` | Repair, or you | Take it to the owner with the findings that recur and the options: narrow the claim, change the design, ask the maintainer. No further round without the owner's word |
| `NO-TRIGGER.md` | Repair (Case 2) | What it was given is not in [What starts a Repair](#what-starts-a-repair). Start no repair. Tell the owner what arrived and from whom |
| `DUPLICATE.md` | Question writer | An open issue already covers the question. Record its number in the manifest's entry for the item and post nothing |
| `ALREADY-RULED.md` | Question writer | The maintainer already approved an option. Tell the owner, and name the item and this file in the prompt file of the next Decider, which routes it as a `fix` that builds his ruling and cites it |
| `PUSH-REFUSED.md` | No v0.9 role. A driver of the earlier pipeline wrote it | If you find one, tell the owner. The publisher refuses the folder while it is there |

All of these live in `$ITEM`.

**`RELEASED-AWAITING-OWNER.md` is a hold on publishing, not a stop on the work.** The Decider writes it in the
folder of an item it released from the private route, and it may sit beside a `STATE.json` and beside one stop
file. Start the Fixer, the three checks, a Repair or a Question writer on such an item as on any other. Do not
run the publisher on its folder, and post nothing about it, until the owner has read the item and his word for
it is logged. Then you delete the file, and nobody else does
([coordinator.md](coordinator.md#security-findings)). If a role on the item finds that a line the fix must
change is inside the map's `Boundary` range, it writes `SECURITY-ROUTE.md`, and the item is private again.
Why: the owner approved the line rule on the condition that he reads the first 10 released items before
anything about them leaves the machine.

**The publisher is the wall. You take a second look before every publisher run.** `publisher/new_pr.py` refuses
a folder that holds any of the ten stop files in the table, the hold file `RELEASED-AWAITING-OWNER.md`, or one
of the two old switch files
([Role separation](coordinator.md#role-separation), [enforced.md](../docs/enforced.md)). The second look costs one command,
so run it, and expect no output:

    ls $ITEM/HOLD.md $ITEM/NOT-REPRODUCED.md $ITEM/DECISION-NEEDED.md $ITEM/PUSH-REFUSED.md $ITEM/PREREQ.md $ITEM/SECURITY-ROUTE.md $ITEM/STALLED.md $ITEM/NO-TRIGGER.md $ITEM/DUPLICATE.md $ITEM/ALREADY-RULED.md $ITEM/RELEASED-AWAITING-OWNER.md $ITEM/TEXT-DEFERRED.md $ITEM/LEGACY-NO-FIRST-TRY 2>/dev/null

Any file listed: do not run the publisher on that folder. Read the folder listing too, for a stop file under
another name.
Why: the script sees a stop file only under its exact name and only inside `$ITEM`. A file named another way, or
left outside the folder, is not seen.

"Held" is also a publish state (merged, and still on `main` 30 days later). It has nothing to do with `HOLD.md`.
Write "on hold" for the stop file and "Held" for the state.

The earlier pipeline had two switch files, `TEXT-DEFERRED.md` and `LEGACY-NO-FIRST-TRY`, that let a folder
publish past a check. `new_pr.py` now refuses a folder that holds either. Never write either.
Why: [process.md](../docs/process.md#47-publish-and-follow-up) says the newest result of each of the three
checks clears the exact head, with no exception.

### Recording a decision on an item

- **Record the owner's decision on an item** with
  `session.py answer HR-<item id> --by <owner> --choice <n> --words "<verbatim>"`. The script accepts only an
  id that starts `HR-` and holds letters, digits and hyphens after it, so put `HR-` before the item id and
  write a `.` or `_` in the run id as `-`. Write the pair (the `HR-` id and the item id) in `RUN-LOG.md`, and
  name it in the prompt file of the next Decider. The maintainer's answer to a question is recorded the same
  way, in his words. A stop file is deleted only on such a logged decision.
  Why: `session.py answers` is how the Decider reads what was decided, and it keys each answer by that id.

### A security finding from a checker

- **Who writes the stop file.** The role that found it reports it. The Decider, the Fixer, the Repair or the
  Question writer writes `$ITEM/SECURITY-ROUTE.md` when it is the finder. A checker writes no stop file: it
  marks the finding "security route" in its report and its final reply and writes nothing else. So when any
  checker's report or reply says "security route", you write `$ITEM/SECURITY-ROUTE.md` at once, whatever the
  three verdicts say: one line naming the report file and the finding id, and no detail. Then set the item to
  `on-hold` in the manifest and route it privately.
  Why: the publisher's wall is that file, and three clear checks beside a flagged finding would otherwise
  publish.

## What you write in this stage

Beside the files the Coordinator page lists under [Outputs](coordinator.md#outputs):

| File | Holds |
|---|---|
| `$RUN/AC-CLAIMS.md` | Created empty. Fixers append |
| `$RUN/merge-checks/` | Logs of the merged-tree test runs |
| `$ITEM/REMEDY-<k>.md` | One remedy per blocked sentence or test row, or the script's lines for a trigger that is not a checker's report |
| `$ITEM/prepost-check.coordinator.log`, `$ITEM/presync-check.coordinator.log` | Your own runs of the two gates: signed in where the repository has a remote |
| `$ITEM/HOLD.md`, `$ITEM/STALLED.md`, `$ITEM/SECURITY-ROUTE.md` | Only in the cases this page names. The last one only when a checker found a security finding |
