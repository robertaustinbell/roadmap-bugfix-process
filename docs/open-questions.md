# Open questions

Questions about the v0.9 loop that wait on the owner's word. Nothing here is decided, except an entry that
starts "Decided" and gives the owner's approval with its date. Each entry says what was asked, where it came
from, and what the kit does until there is an answer. An answered question moves to the page it changes,
through [process.md, section 8](process.md#8-how-a-rule-changes).

The v0.3.1 loop has its own list: [v0.3.1/open-questions.md](v0.3.1/open-questions.md).

## From the 2026-12-02 dry runs

Two sources: the second dry run on a static site (run R20261201-1: its kit feedback, its 17 workarounds, its
questions for the owner and its Coach report with six proposed trials), and the first run on the roadmap
repository (run R20261202-1, publishing off: its 12 workarounds, its Coach report with nine feedback items
and eight proposals, and its Decider's 13 suggestions). That run went through Map, Hunt, Prove, Class and
route and the Question writer. No item was routed `fix`, so the Fixer, the three checks, Repair and the
publisher did not run there. What was a plain defect of a page or a script was fixed in the same change as
this page. What follows needs a decision.

### The private route

1. **Decided. Should a test gap or a plain defect in a `Boundary` file be public?** Until 2026-12-02 every
   candidate in a file the map shaped `Boundary` was private. In the second dry run that made 3 of 8 proved
   items private, two of them test gaps, and none could be fixed.
   Austin approved 2026-12-02: an item is private because of what the defect is and where its cited lines
   are, not because of which file it touches. It is private when the defect itself meets the security test,
   or when a line it cites is inside the line range the map gives the `Boundary` shape in that file. A plain
   defect or a test gap whose cited lines are all outside that range goes by the ordinary routes. When
   unsure, private. The rule is in [process.md, section 4.5](process.md#45-class-and-route).
   The guard, part of the approval: for the first 10 items the narrower rule releases, the owner reads each
   one before anything about it leaves the machine, and his word is logged per item. The bar is 0 of those 10
   called security-relevant by the owner or the maintainer. One miss and the file rule returns for every role
   until he decides again. The Coach counts them, and the publisher refuses a released item's folder until
   the Coordinator deletes `RELEASED-AWAITING-OWNER.md` on his word.
   Still open under this decision: the standing test set has not been rerun for it (question 14), and no run
   has used the rule yet.
2. **Who receives private items where no maintainer's channel exists?** The profile says "held for the
   owner". Three items of run R20261201-1 wait in their folders, and three items and one `prevent` record of
   run R20261202-1.
3. **Is the top of `SECURITY-ROUTE.md` the right home for a private item's class?** `ledger.py rate-source`
   now rates a private item from that file, writes the `Harm:` and `Why:` lines there only, and prints
   neither. The Coach proposed this as a trial (keep if no private item stays at `U` for want of text and no
   rater output leaves the item folder). The trial row for `memory/trials.md`, and whether the standing test
   set is rerun for it, are the owner's.

### Trials the Coach proposed

Its file is `coach/TRIALS-PROPOSED.md` in that run's folder. None is adopted. Every count behind them has
fewer than 10 cases.

4. **A warn-only text check:** a "How to reproduce" step that says "at the base" must name tests the base
   holds. Count: 2 of 4 blocking findings, one sentence. It is a new gate script, so it needs the owner's
   approval and the attack on about 200 real commits before it may block.
5. **`surfaces.py` listing test names, comments and docstrings of Python tests.** Both Fixers wrote those
   rows by hand. A tool change, so the standing test set is rerun first. Until then the Fixer prompt says to
   write the rows by hand, and [enforced.md](enforced.md) lists it as not built.
6. **Method standing: count a confirmed Mapper lead apart from a method's own find.** 4 of 6 proved records
   came from a lead the Hunter was handed, and two methods had no proved find of their own. The proposal: state
   standing both ways for two runs, then adopt the stricter one if they differ.
7. **A parked `not-reproduced` record needs one run attempt on file.** The Coach proved the one parked record
   real in under a minute. The Decider prompt now says an item nobody tried is parked as `could-not-run`, not
   as not reproduced. The trial bar (none proved by the blind re-check in under 10 minutes, over 5 parked
   records) and the test-set rerun are the owner's.
8. **The bar for scoring recall by planted bugs,** written by the Coach before the answers were opened. The
   run has since been scored by the kit's author's agent (4 of 5 planted defects proved, not blind). Is the
   Coach's bar the one to use next time?
9. **Do Ready fixes count toward a trial's bar on a run that publishes nothing?** Every row in
   `memory/trials.md` is stated over "the next 5 PRs", so a dry run can never move one.

### Running a run

10. **Is a Hunter that reports `truncated` restarted?** The pages now say: once, where the plan's budget can
    hold a second run, on what the first did not reach; otherwise not, and the report says so. The second dry
    run did not restart two such Hunters, for the time budget.
11. **Does the Coach's seat count against a limit on all agents at once?** The page says it holds one seat
    where the owner limits all agents. In the second dry run that left two seats, and the three checks ran one
    after another.
12. **Does any request to an outside service stop the run?** One Hunter's second browser tab loaded one live
    script before its block covered every tab. Nothing was posted. The page now says: a read that the role
    reported and blocked itself stops only that method until its block is proved again, and anything that sent
    data stops the run.
13. **Which kit commit is approved for a dry run?** Both runs used a commit of the `v0.9-one-loop` branch with
    no tag. The pages ask for an approval by tag or full sha, logged as `kit-approval`.
14. **Is the standing test set rerun before these changes are adopted?** This change edits the Coordinator
    pages, the Decider, Hunter, Mapper, Fixer, Repair and Rater prompts and five method cards. Process
    section 8 says a prompt change reruns the set first. No rerun against the v0.9 prompts exists yet. The
    change after the first run on the roadmap repository edits the Coordinator pages and the Decider, Hunter,
    Mapper, Question writer, Coach and Rater prompts again, and one method card.
15. **What makes a file set "new" for the unwritten-rules sweep?** The card's first trigger is "the file set
    is new". In the first setup on the roadmap repository the Coordinator read it as "never swept in this
    state folder". On a first run every area is new by that reading, so the trigger holds nothing back. The
    other reading is the age of the code.
    A test is proposed here and not decided. A file set is new when both hold: no `run.json` of this method
    with a full status, in this state folder, covers its files; and the files' first commit on the base ref
    is within N days of the pin. Or when the owner names the area. N is his to set: the card states none.
    Until answered: on a state folder with no sweep on record the Coordinator starts the card on at most the
    plan's areas and records the trigger as `first sweep`, apart from "the file set is new"
    ([the card](../agents/methods/unwritten-rules.md#a-first-sweep)).
16. **How should a contributor agent's commits be attributed on the roadmap repository?** The maintainer's
    pages say commits carry his identity only. The first setup there left this unconfirmed.

### What this change added and the owner has not yet seen

17. **Three settings:** `PUBLISH` (`on` or `off`, default `on`), `METHOD_TOOLS` and `NEEDS_OPENSSL` (unset:
    checked on the default repository only). Their names and defaults are his to confirm. Preflight still
    reads settings and not the repo profile.
18. **The Coordinator prompt is now five pages, and its main page is over 900 lines again.** After the
    change that followed the first run on the roadmap repository it has 923: the manifest commands, the run
    log, the saved searches and the watch each added lines, and no rule was dropped to make room. The automated-session rules moved to
    `agents/coordinator-automated.md`, as asked, together with the rules for a start approved in advance.
    To bring the main page under 900 lines without dropping a rule, stage 6 moved to
    `agents/coordinator-fix.md` and stages 2 and 3 to `agents/coordinator-hunt.md`, the same way the publish
    page was split. Is that the split he wants?
19. **The harm rubric on another repository.** Its classes are health-data classes. On the static site the
    raters and the Mapper used them by analogy, and the profile's field 13 carried the local meaning. Should a
    profile be able to carry its own mapping?

### From the first run on the roadmap repository (R20261202-1)

The Coach's file is `coach/TRIALS-PROPOSED.md` in that run's folder. Every count has fewer than 10 cases.
Three items of that run are on the private route. Nothing of them is on this page but counts.

20. **Decided. Coach proposal 5: should the private check read the item's cited lines, and not the shape of
    its whole file?** Count: 3 of 5 proved records went to the private route, 2 of them only because another part of
    their file is shaped `Boundary`. The Hunter had marked 1 of the 3 and the Decider ruled 3, so the two
    pages are already read differently. Proposed bar: of the next 10 records the file rule alone would make
    private, the owner reads each one the narrower rule would release, and 0 of those is later called
    security-relevant by the owner or the maintainer. One that is: back to the file rule at once. "When
    unsure, private" stays. It needs a rerun of the standing test set. This is question 1 again, with a
    count from the roadmap repository.
    Austin approved 2026-12-02: yes, the cited lines, with the guard this proposal named as its bar. The
    decision and the guard are written out under question 1. The Hunter, Decider, Mapper and Coordinator
    pages state the line rule, and `save_reads.py` follows it: it sends nothing of a candidate that cites a
    line inside a `Boundary` range to a search, and it searches a candidate whose cited lines are all outside
    it. The Decider's suggestion 1 (the file or the cited lines) is answered by this.
    Two of the Decider's suggestions hang on it and are still open:
    - The known-fine list (its suggestion 12): the Decider still accepts no "looked wrong and is fine"
      proposal about a file with the shape `Boundary`, whatever lines the proposal names. By its own two
      counts five or six proposals were declined for that. Should that rule read the lines too?
      Until answered: the file rule stands for the known-fine list.
    - Which status a private item takes when it can only happen in a very narrow window of time (suggestion
      3: the status table sends `latent` to `park`, and a private item is never parked on the Decider's
      reading alone). Until answered: as the Decider's page says.
21. **Coach proposal 6: may the unwritten-rules sweep run on a plan area never swept, on a bar, without a
    trigger?** Count: 2 runs, both started on "the file set is new". They wrote 72 rules in 23 minutes of
    Hunter time and gave 4 candidates: 3 proved, each found by no other method, and 1 already raised by the
    owner. Proposed bar: at least 1 proved bug of its own per 2 area sweeps, at no more than 30 minutes of
    Hunter time per area, over the next 6 area sweeps. Below that, back to trigger-only. Removal: 6 area
    sweeps with fewer than 3 proved bugs of its own. Until answered: the standing is unchanged (member, only
    on a trigger), and question 15 says what a first run does.
22. **Coach proposal 8: the first recall run by planted bugs.** Count: none can exist. Every count so far is
    about what the loop found, and nothing says what it missed. The plan: a fresh agent cuts a snapshot of
    the repository before 6 to 8 fixes the maintainer merged, spread over harm reach, with each fix's tests
    left out, in a clone with no later refs and no remote. Two areas carry no plant. The answers go to the
    owner, outside the kit and every workspace, and to the Coach only after every Hunter's files are
    written. Hunters run as in any run and are never told. Proposed bar, written before any result: with
    fewer than 10 plants every rate is too few to act on and changes no standing; a method that finds 0 of 3
    or more plants of its own shape, in areas it fully ran on, gets a second recall run before any change;
    if every method finds every plant, or none finds any, the planting is flawed and the run counts for
    nothing. Cost: at most 3 Hunter runs of 90 minutes. It follows question 8. Nothing starts without the
    owner's approval.
23. **Do the five tooling proposals become trial rows?** Coach proposals 1, 2, 3, 4 and 7 were plain tooling
    gaps and are built as scripts with tests ([enforced.md](enforced.md)). None blocks a run. The bars the
    Coach proposed are his to approve as rows of `memory/trials.md`: the collected papercuts equal the
    Coach's count over the next 2 runs; the Coordinator's watch marker is within 5 seconds of
    `round-opened` in each of the next 3 runs; 0 trial marks lack a row on the next 2 fresh state folders;
    every question item's issue draft is built over the next 2 runs that route a question; 0 run-log lines
    are more than 2 minutes from the launcher's time over the next 2 runs.
24. **Does the Decider run on a second model?** In that run the Coordinator gave the Decider another model
    than the Hunters', by overriding `ROLE_CMD`. No page asks for it. `loop.py run-role --model` now exists,
    and the pages name the Reviewer, a rater and a recomputing checker as the roles that get the second
    model. Should the Decider be one?

Added by the same change, for the owner to see:

- `session.py gate` no longer passes while the Coordinator that started the session or opened a run is
  still registered with the watch (until it ends its watch, or 120 minutes after its last renewal). A
  scheduler's tick therefore waits for a Coordinator that died without ending its watch.
- The Decider keeps the counts in `bug-classes.md` and leaves private items out of them, with one line
  that says how many. A private record's `witness.test_file` and `witness.control` say `see the item
  folder`, and a `prevent` record over a private item is private too.
- A `question` item with a loop-inferred expectation still gets a witness, which tests the loop's reading
  and says so in `SOURCE.md`, never in the test file. The Decider asked whether such an item should carry
  a failing test at all (its suggestion 7). If the answer is no, that rule goes.
- A new kind of entry in `known.json`, `raised-elsewhere`, for a candidate dropped because an issue, a pull
  request or a ledger row outside the loop already covers it.

### From the third dry run: fixes on a local copy of the roadmap repository (R20261202-1, kit b9dc5c2)

The source is that run's record: its kit feedback, its 13 workaround lines, its 12 questions for the owner,
its 20 papercuts, and its Coach report with nine feedback items and five proposed changes. It ran every
stage with publishing off, on a copy with no remote and three planted defects. What was a plain defect of a
page or a script was fixed in the same change as this section ([enforced.md](enforced.md) lists what was
built). Of that run's 12 questions for the owner, the ones about that run's own items are not carried here.
What follows needs a decision, and nothing below is decided.

25. **May an item that is held for a device or simulator check still go through the three checks while it
    waits?** On the roadmap repository a diff that touches `packages/health-core` needs the iPhone simulator
    check, and no script in this kit runs it. The pages now say how it is recorded: a profile line, the
    Fixer's `could_not_run` line, and a hold by the Coordinator for that one check. For: the checks find
    wording and test gaps that do not depend on the simulator, and a held fix that is otherwise clear is
    cheaper for the owner to release. Against: a new commit after the simulator run voids all three, and
    checker time goes to a fix that may change.
    Until answered: the item is held when its Fixer returns, and no check starts on it.
26. **May the Coordinator lift a `HOLD.md` whose only reason was a tool or a read it has since fixed?** Today
    a stop file is deleted only on the owner's logged word. In that run a Fixer held an item because two
    saved lists were missing. The Coordinator saved them, and the hold still needed the owner, who was
    absent. That cause is fixed in the scripts; the question stands for the next one.
    Until answered: only the owner's logged word, as before.
27. **A commit message defect before publication is now cleared without the owner's word.** The Fixer or the
    Repair replaces the commit by one with the same tree and the corrected message, the old head is
    recorded, each checker compares the two heads, and all three checks run on the new head
    ([repair.md](../agents/repair.md#a-commit-message-defect-before-publication)). A published commit is still
    never rewritten. This loosens "never rewrite a commit a checker has read" for a message only, so it is
    his to confirm or take back. In that run the old rule held the furthest item for the owner over one
    trailer line.
28. **Check 14 of the text gate blocks before its replay.** It refuses an AI tool's trailer in a commit
    message, with a seeded test and a mutant. The gate rule
    ([process.md, section 8](process.md#8-how-a-rule-changes)) asks for an attack on real history before a
    new check may block, and that replay is not done ([GATES.md](../gates/GATES.md)). Should it warn until
    then? Its setting, `ALLOW_AI_TRAILER`, and its default (unset: refuse) are his to confirm too. This is
    question 16 again, from the other side: how a contributor agent's commits are attributed is the
    maintainer's rule, and the gate only knows "no AI tool's trailer" or "allowed".
29. **The bars of the Coach's five proposals.** Its file is `coach/TRIALS-PROPOSED.md` in that run's folder.
    Proposals 1 to 4 are built as scripts or warnings: the trailer check, the no-remote path, the WARN for a
    missing Fixer file, and the WARN for a role that stops early on most of its budget. The rows for
    `memory/trials.md`, with the bars as the Coach wrote them, are his to approve: over the next 10 fixes, 0
    blocks and 0 holds for a forbidden identity line; on the next no-remote dry run, 0 holds or FAILs from a
    missing saved read, 0 `gh` calls and 1 item through the publisher's dry run; over the next 10 fixes, 0
    checker notes on a missing Fixer file; over the next 2 runs, every early stop under 80% of budget
    flagged and restarted once where the plan allows. Every count behind them has fewer than 10 cases.
30. **The Coach's recall bar for a planted snapshot** (its proposal 5, written before any answer was released
    to it). Recall is counted per method only over plants in areas that method fully ran on. Under 10 plants
    a rate is "too few to act on" and changes no standing. A method that finds 0 of at least 3 plants of its
    own shape, in areas it fully ran on, in two planted runs in a row is proposed for optional. The planting
    is flawed, and the result void, if every method finds every plant or if any Hunter command reads the
    snapshot's parent or its diff. A candidate that matches no plant goes to Prove as real. It follows
    questions 8 and 22. The kit now says how a planted copy is built so that its history does not give the
    plants away ([scorecard-and-test-set.md](scorecard-and-test-set.md#a-planted-copy-carries-no-history-of-its-plants)).
    The bar is his to set.
31. **How many Fixers at once on a relayed approval, and what a cap on Hunters counts.** The pages now say the
    owner's number of Fixers is a ceiling: the Coordinator may run fewer and never more. Where a relayed
    approval and its setup name no number, the page says 1. Is that the default he wants? And where a plan
    caps the Hunters ("at most three"), the page says the plan must state whether that counts starts or
    areas, and counts starts when it does not. In that run it was read as starts, so two Hunters that
    stopped early were not restarted.
32. **A start scope someone else wrote, on a relayed approval.** `session.py start --scope` asks for the scope
    in the owner's words. The page now says to pass such a scope with its label in front ("proposal by
    <who>: ..."), logged as a proposal, and only where it narrows his words. Would he rather have a separate
    `--proposed-scope`, or no start at all on a scope he has not seen?
33. **Does a surviving wrong-fix mutant with no killing row block for every checker?** In that run the
    Adversary blocked on one and the Maintainer's-reviewer pass rated the same fact optional, each by its own
    page. One round on one item, so nothing is proposed. The owner may want one rule.
34. **The raters' models.** `ledger.py rate-source` keeps its own pair (`opus` and `sonnet` today), whatever
    the run's second model is. Should the pair follow the run's models A and B, through a setting?
35. **Is the standing test set rerun before this change is adopted?** Question 14 again. This change edits
    the Coordinator pages, the Fixer, Repair, Hunter, Mapper, Coach, Question writer and Sweep prompts, the
    checkers' shared page, and two method cards (test-strength and unwritten-rules). The newest rerun under
    `evidence/sendback-set/runs/` is from 2026-11-29.

Counts from that run that bear on earlier questions, with no new decision asked:

- Question 11 (the Coach's seat): with three agents allowed at once and the Coach holding one seat, the
  three checks of one head ran in two waves, 27 minutes of wall time for one round.
- Question 13 (which kit commit is approved for a dry run): the run again used a commit of the
  `v0.9-one-loop` branch with no tag and no logged approval, named by the person who set it up. The
  Coordinator page now says a dry run goes on at such a commit and logs the question, until he rules.
- Question 10 (a Hunter that reports `truncated`): two of three Hunters stopped early with most of their
  budget left, one naming the budget as its reason after 256 seconds. Neither was restarted.

### Reported and not changed

- `pr_facts.py` leaves the targeted test counts out of a PR body when `green.log` has no vitest summary. On
  another test runner the counts are always left out, with one line on standard error. It changes what a
  published body states, so it was not changed without the owner.
- The Decider's own suggestions from the second dry run: a shared row-writer for witnesses on a `unittest`
  repository, and a warning that a harness which raises `AssertionError` on a crash can make a broken witness
  look like a failing row.
- The complexity and mutation tools were reported to read only named top-level functions. This was not
  checked against the tools' source. The profile template now asks what each tool reaches.
- From the third dry run: the Decider parked one proved item by moving its site from a file on the safe
  list to one off it. The Coach's blind re-check agreed with the park and flagged the move for the owner.
  No page was changed for it.
- From the third dry run: `memory/bug-classes.md` and `memory/known.json` of that run's state folder hold
  planted bugs. The scorecard page now says a planted run keeps its own state folder.
- The helper outside this kit that lists finished refactor areas has the same 100-file limit that
  `scripts/save_reads.py` now pages past. It is not part of the kit.
