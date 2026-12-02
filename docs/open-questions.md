# Open questions

Questions about the v0.9 loop that wait on the owner's word. Nothing here is decided. Each entry says what was
asked, where it came from, and what the kit does until there is an answer. An answered question moves to the
page it changes, through [process.md, section 8](process.md#8-how-a-rule-changes).

The v0.3.1 loop has its own list: [v0.3.1/open-questions.md](v0.3.1/open-questions.md).

## From the 2026-12-02 dry runs

Two sources: the second dry run on a static site (run R20261201-1: its kit feedback, its 17 workarounds, its
questions for the owner and its Coach report with six proposed trials), and the first setup on the roadmap
repository (run R20261202-1, publishing off). What was a plain defect of a page or a script was fixed in the
same change as this page. What follows needs a decision.

### The private route

1. **Should a test gap or a plain defect in a `Boundary` file be public?** Today every candidate in a file
   the map shapes `Boundary` is private. In the second dry run that made 3 of 8 proved items private, two of
   them test gaps, and none could be fixed. The feedback proposes: private only when the finding itself is
   about sign-in, tokens, keys, one person's data reaching another, or a way past a guard.
   Until answered: the default is not narrowed. Such an item is held for the owner with the rule that made it
   private, counted, and listed in the report by id. He may release one item at a time.
2. **Who receives private items where no maintainer's channel exists?** The profile says "held for the
   owner". Three items of run R20261201-1 wait in their folders.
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
    section 8 says a prompt change reruns the set first. No rerun against the v0.9 prompts exists yet.
15. **What makes a file set "new" for the unwritten-rules sweep?** The card's first trigger is "the file set
    is new". In the first setup on the roadmap repository the Coordinator read it as "never swept in this
    state folder". On a first run every area is new by that reading, so the trigger holds nothing back. The
    other reading is the age of the code. Until answered, the task file and the plan name the reading used.
16. **How should a contributor agent's commits be attributed on the roadmap repository?** The maintainer's
    pages say commits carry his identity only. The first setup there left this unconfirmed.

### What this change added and the owner has not yet seen

17. **Three settings:** `PUBLISH` (`on` or `off`, default `on`), `METHOD_TOOLS` and `NEEDS_OPENSSL` (unset:
    checked on the default repository only). Their names and defaults are his to confirm. Preflight still
    reads settings and not the repo profile.
18. **The Coordinator prompt is now five pages.** The automated-session rules moved to
    `agents/coordinator-automated.md`, as asked, together with the rules for a start approved in advance.
    To bring the main page under 900 lines without dropping a rule, stage 6 moved to
    `agents/coordinator-fix.md` and stages 2 and 3 to `agents/coordinator-hunt.md`, the same way the publish
    page was split. Is that the split he wants?
19. **The harm rubric on another repository.** Its classes are health-data classes. On the static site the
    raters and the Mapper used them by analogy, and the profile's field 13 carried the local meaning. Should a
    profile be able to carry its own mapping?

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
