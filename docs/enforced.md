# What is enforced, and what is only asked

A rule in a prompt is a request. A rule in a script is a wall. This page says which is
which for every rule in [the process](process.md), so nobody trusts a wall that is not
there. It is checked against the scripts each release.

Three states:

- **Script**: a named script refuses or fails. The check has a test with an input that
  trips it and one that does not, unless the last column says otherwise.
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
| No work opens without a session an owner started | Script | `scripts/coordinator/session.py` | The owner check is a typed name. It stops accidents and records who asked. It cannot tell who is typing |
| A scheduler continues a session and never starts one | Script | `session.py gate` | |
| Tools, settings and Node version are checked before a run | Script | `scripts/loop.py preflight` | |
| The signed-in GitHub account has no write role on the maintainer's repo | Script | `loop.py preflight` | Skipped with `--offline` |
| A role's environment holds no GitHub token and no SSH agent; `gh` is signed out; `git push` to GitHub fails | Script | `loop.py run-role` | Only for roles started through it. A role running as the same user can still open credential files by path. Only a separate user account or a container stops that |
| The isolation probe runs before the first role | Asked | Coordinator prompt | The probe exists because a runtime can run tool commands outside the scrubbed process |
| Harness self-test in every role's workspace | Asked | Coordinator prompt | |
| Every instrument shows it can fail before its results count | Script for the publish gates (`gates/run_mutants.py` removes each blocking check and a test must fail). Asked for every other tool | | |
| The Coordinator is watched from its first step | Script | `scripts/coach/watch.py` | Starts the Coach command. Cannot make the Coach read |

## Map and Hunt

| Rule | State | By | Limit |
|---|---|---|---|
| The safe list is rebuilt every run from the refactor ledger and open PRs | Not built | | Done by hand from the Mapper prompt |
| Each file has a shape and a harm reach | Asked | Mapper prompt | A judgment, checked by Learn against where bugs were found |
| Coverage has three states and "not looked at" is never clean | Asked | Mapper and Coordinator prompts | |
| A Hunter cannot read another Hunter's output while both run | Script | `loop.py run-role` (private output folder per finder) | |
| A Hunter run that did not finish is never a clean scan | Asked | Hunter and Coordinator prompts | |
| A new method is a trial with a bar set first | Asked | Coach prompt; `memory/trials.md` | |

## Prove, class and route

| Rule | State | By | Limit |
|---|---|---|---|
| The witness fails on fresh `main` and the control passes | Asked | Decider prompt; rerun by the Fixer and by each checker | |
| The sealed proof is rerun by a script in a clean copy | Not built | | The Fixer and three checkers rerun it by hand |
| The expectation source is recorded, and a clinical expectation is never loop-inferred | Asked | Decider prompt; checked by the Reviewer on high-harm fixes | |
| Two raters class every item | Script | `ledger/ledger.py rate-source` | The raters are two models of one family |
| The private check runs before any route | Asked | Decider prompt | The v0.8 design made this a script. It is not built |
| The harm class never appears in public text | Not built | | Asked of every role today |
| A high-harm question goes out only with the owner's word for that item | Asked | Coordinator prompt | |

## Fix and check

| Rule | State | By | Limit |
|---|---|---|---|
| The Fixer and checkers push and post nothing | Script when started through `loop.py run-role`; otherwise Asked | | |
| Every surface is listed | Script lists them: `gates/surfaces.py` | It warns and never blocks. It may not block until it has been attacked on about 200 real commits |
| `claims.md` exists, and universal words in the PR text have a proof row | Script | `gates/prepost_check.py` | It checks the section exists, not that each proof is sound. The Adversary does that |
| A stated count or net line total matches the script's own count | Script | `prepost_check.py` with `netloc.py` | |
| Size: over 250 added lines outside the story fails; 151 to 250 needs a stated reason | Script | `prepost_check.py` | |
| Story ids are free on `main`, in open PRs and in the maintainer's recent branches | Script | `prepost_check.py` | Six label shapes that do not occur in the real story file are not handled ([register](../gates/GATES.md)) |
| House prose rules on the PR text | Script | `prepost_check.py` | |
| Clock-shift over new and changed tests | Script exists: `gates/timeshift/timeshift.py` | The publisher does not require its log. The Reviewer checks the log is newer than the head |
| Each claim is mutated and a test fails | Asked | Fixer prompt; rerun by the Adversary | |
| The high-harm steps | Asked | Fixer, Adversary and Reviewer prompts | On trial |
| Three checks, each fresh, each on the exact head | Script | `publisher/new_pr.py` reads the newest file of each and its `HEAD:` line | It cannot tell that the agent was fresh |
| A checker names its model, and same-model review is disclosed | Asked | Checker prompts | |

## Publish and follow up

| Rule | State | By | Limit |
|---|---|---|---|
| Publish only on the owner's go | Asked | Coordinator prompt | `new_pr.py` is a dry run without `--go`. Nothing ties `--go` to the owner's words |
| Stop files block publishing: `HOLD.md`, `NOT-REPRODUCED.md`, `DECISION-NEEDED.md`, `PUSH-REFUSED.md` | Script | `new_pr.py`, `prepost_check.py` | |
| Stop files `PREREQ.md`, `SECURITY-ROUTE.md` and `STALLED.md` block publishing | Not built | | A folder holding one of these has no clear checks, so the check gate stops it in practice. That is luck of ordering, not a wall |
| Worktree clean and on the checked head; head merges with fresh `main`; scanner tests pass | Script | `new_pr.py`, `gates/presync_check.py` | |
| Secret-shaped text refused; the scan fails closed when its binary is missing | Script | `gates/gates.py`, `secret_check.mjs`, local gitleaks | |
| No `VERDICT:` line in anything posted | Script in the v0.3.1 publisher only (`scripts/publish/driver.py`). Not built in `new_pr.py` | | Asked of every role today |
| Never push to a pull request the maintainer is reviewing | Not built in this kit | `gates.py` has the guard (`in_review_guard`) and its tests | No script in this kit calls it: `new_pr.py` only opens new branches, and the repair push script is not published here |
| A pause file blocks posting until it is acknowledged | Script | `prepost_check.py` | The pause file is written by hand when his request is seen |
| The PR is read back and must match | Script | `new_pr.py` | |
| The ready line waits for green CI on the exact commit | Script writes the line to an outbox (`new_pr.py --ci`) | Sending it is a separate, asked step |
| Posting never runs chained after an edit | Asked | Coordinator prompt | |
| Never merge, approve, label or close on the maintainer's repo | Script, by access: the fork account has no write role there | `loop.py preflight` checks it | |
| One ledger row per item to closure; outcomes; the 30-day held check | Script | `ledger.py refresh`, `held`, `trend` | Run by a schedule on the owner's machine, which this kit only shows as an example |
| The weekly high-harm list goes to the owner only | Script | `ledger/weekly_report.py` | |

## Learn and the kit itself

| Rule | State | By | Limit |
|---|---|---|---|
| The Coach changes nothing | Asked | Coach prompt | It runs with the same file access as other roles |
| The Coach is not the Coordinator's agent | Asked | Setting | |
| A prompt, model or tool change reruns the standing test set | Asked | `evidence/sendback-set/held_out.py` shows which items a prompt already cites | |
| Required rules stay in their pages, outside comments and code blocks | Script | `scripts/check_kit.py` | |
| No private path, name, phone number, address or house-style breach in the kit | Script | `scripts/check_kit.py` | Pattern checks. A person still reads each public change |
| Removing any publish gate of the v0.3.1 publisher fails a test | Script | `scripts/mutation_check.py` | |
| The running loop uses the release the owner approved | Script | The skill pins `kit_ref` and stops when `HEAD` differs | |

## The not-built list, in the order it should be built

1. Stop files `PREREQ.md`, `SECURITY-ROUTE.md`, `STALLED.md` in the publisher.
2. A publish gate that refuses a harm class or a `VERDICT:` line in the title, body or
   commit messages.
3. The safe-list script for the Map stage.
4. The clock-shift log as a publisher requirement.
5. The sealed-proof rerun script.
6. The private check as a script.
7. Tying `--go` to a recorded owner approval for that run.
8. A repair push script that calls the in-review guard.
