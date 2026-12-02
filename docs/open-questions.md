# Open questions

Questions about the v0.9 loop that wait on the owner's word. Nothing here is decided. Each entry says what was
asked, where it came from, and what the kit does until there is an answer. An answered question moves to the
page it changes, through [process.md, section 8](process.md#8-how-a-rule-changes).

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

1. **Should a test gap or a plain defect in a `Boundary` file be public?** Today every candidate in a file
   the map shapes `Boundary` is private. In the second dry run that made 3 of 8 proved items private, two of
   them test gaps, and none could be fixed. The feedback proposes: private only when the finding itself is
   about sign-in, tokens, keys, one person's data reaching another, or a way past a guard.
   Until answered: the default is not narrowed. Such an item is held for the owner with the rule that made it
   private, counted, and listed in the report by id. He may release one item at a time.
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

20. **Coach proposal 5: should the private check read the item's cited lines, and not the shape of its whole
    file?** Count: 3 of 5 proved records went to the private route, 2 of them only because another part of
    their file is shaped `Boundary`. The Hunter had marked 1 of the 3 and the Decider ruled 3, so the two
    pages are already read differently. Proposed bar: of the next 10 records the file rule alone would make
    private, the owner reads each one the narrower rule would release, and 0 of those is later called
    security-relevant by the owner or the maintainer. One that is: back to the file rule at once. "When
    unsure, private" stays. It needs a rerun of the standing test set. This is question 1 again, with a
    count from the roadmap repository.
    Three of the Decider's suggestions hang on it and are not decided here: whether the rule means the file
    or the cited lines (its suggestions 1 and 12: the same question for the known-fine list, where by its
    own two counts five or six proposals were declined for a `Boundary` file), and which status a private
    item takes when it can only happen in a very narrow window of time (suggestion 3: the status table sends
    `latent` to `park`, and a private item is never parked on the Decider's reading alone).
    Until answered: nothing is narrowed. The file rule stands in the Decider, Hunter and Mapper pages, and
    `save_reads.py` follows it too: it sends nothing of a candidate in a `Boundary` file to a search.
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

### Reported and not changed

- `pr_facts.py` leaves the targeted test counts out of a PR body when `green.log` has no vitest summary. On
  another test runner the counts are always left out, with one line on standard error. It changes what a
  published body states, so it was not changed without the owner.
- The Decider's own suggestions from the second dry run: a shared row-writer for witnesses on a `unittest`
  repository, and a warning that a harness which raises `AssertionError` on a crash can make a broken witness
  look like a failing row.
- The complexity and mutation tools were reported to read only named top-level functions. This was not
  checked against the tools' source. The profile template now asks what each tool reaches.
- The helper outside this kit that lists finished refactor areas has the same 100-file limit that
  `scripts/save_reads.py` now pages past. It is not part of the kit.
