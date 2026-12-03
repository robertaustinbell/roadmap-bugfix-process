# The fixes pipeline, 2026-11-26 to 2026-12-01

> This is the record of how the fixes pipeline ran from 2026-11-26 to 2026-12-01. The rules now live in the
> role prompts ([agents/](../../agents/README.md)) and the process page ([docs/process.md](../../docs/process.md)).
> It was the page `pipeline/README.md`. "This folder" below means the old `pipeline/` folder, which is gone.
> The briefs it names are in git history (`pipeline/briefs/` at the commit `scripts/rule_trace.py` names as `SOURCE_REF`).

Since 2026-11-26 the bug-fix work on DrBradStanfield/roadmap has run as a **fixes pipeline**, not
as the v0.3.1 loop described in the rest of this kit. This folder is a public copy of that
pipeline: the agent briefs, the publish gates, the publisher script, the standing send-back set,
and the lessons review that changed the briefs on 2026-11-28 and 2026-11-29.

It is a separate part of the kit. Nothing here changes how v0.3.1 runs: the
[skill](../../skills/roadmap-bugfix-loop/SKILL.md) still pins tag `v0.3.1`, and no file outside
`pipeline/` that v0.3.1 uses was changed to add it. Brad still merges; the pipeline never merges.

## How it differs from the v0.3.1 loop

| | v0.3.1 loop ([docs/v0.3.1/process.md](../../docs/v0.3.1/process.md)) | Fixes pipeline (this folder) |
|---|---|---|
| Input | Four finders and a Decider, per round | A settled bug list from one bug hunt, plus older parked items re-checked |
| Who runs it | Coordinator, started through `session.py`, watched by the Coach | One operator agent (Austin's AI agent) starting one fresh subagent per role |
| Checks before publish | Fresh reviewer plus the publish driver's gates | Adversary, independent review, and a pass with Brad's own adversary prompt, then the publisher's gates |
| Publisher | [scripts/publish/driver.py](../../scripts/publish/driver.py) | [publisher/new_pr.py](../../publisher/new_pr.py) with [gates/](../../gates/) |
| Pace | One round, then wait for Brad | A queue: each PR publishes as soon as its code clears |

The pipeline does not use v0.3.1's sessions, Decider, Coach or publish driver. Its rules live in the
briefs, and the publisher and gates enforce the ones a script can check.

## How one item goes through

1. **Fix** (`briefs/FIX-BRIEF.md`). A fixer re-checks the bug on Brad's latest
   main and stops with `NOT-REPRODUCED.md` if it is gone. Otherwise it writes a failing test, makes
   the smallest fix, ties it to a story AC, and writes `edges.md`, `claims.md` and `STATE.json`. It
   works locally only and pushes nothing. A product, clinical or policy choice becomes
   `DECISION-NEEDED.md`; a fix that waits on another change becomes `PREREQ.md`; a security path
   stops for private routing before any public text is written.
2. **Adversary** (`briefs/ADVERSARY-BRIEF.md`). A fresh agent tries to break
   the fix in its own scratch copy. It writes `adversary.md`: `ADVERSARY: CLEAR` or `BLOCKING`, on the
   exact head.
3. **Independent review** (`briefs/REVIEW-BRIEF.md`). Another fresh agent checks
   the code, the tests and every sentence of the PR text, and writes `review.md` with an approve or
   changes verdict on the head. That file stays local and is never posted.
4. **Brad's-reviewer pass** (`briefs/BRAD-ADVERSARY-BRIEF.md`). A fresh
   agent runs the repo's own `.claude/agents/adversary.md`, `docs/review-format.md` and `CLAUDE.md`,
   read from current main, on the fix merged onto current main. It writes `brad-adversary.md`.
5. **Repair on a block** (`briefs/REPAIR-BRIEF.md`). Any blocking result sends
   the item back to a repair agent. The repair adds one fast-forward commit, and steps 2 to 4 run again
   on the new head. A round that blocks on as many findings as the last one stops with `STALLED.md`.
6. **Publish gates** ([publisher/new_pr.py](../../publisher/new_pr.py)). The publisher refuses unless: no
   stop file is present; the worktree is clean and on the reviewed head; the latest review, adversary
   and Brad's-reviewer files clear that exact head; the head merges cleanly with fresh main;
   [presync_check.py](../../gates/presync_check.py) passes (STATE head, merge with fresh main, the repo-wide
   scanner tests); the secret-shape check and local gitleaks pass (gitleaks fails closed when its binary is
   missing); the story and AC checks pass; and [prepost_check.py](../../gates/prepost_check.py) has no FAIL.
   Facts that go stale (overlap with open PRs, file lists, test counts) are generated at publish time
   by [pr_facts.py](../../gates/pr_facts.py), including the net prod-LOC count from [netloc.py](../../gates/netloc.py)
   (code lines only, as the maintainer's CLAUDE.md counts them); prepost_check fails when a commit message
   or the body states a different number.
7. **PR.** The publisher pushes the branch to the fork, opens the PR, and reads it back (author, base,
   head, title and body must match), then writes the ledger.
8. **CI.** `new_pr.py --ci` waits for every required job of Brad's CI on the exact pushed commit. A red
   head is sorted into flaky or real (the triage code is in `gates.py`; the watcher that runs it is not in
   this kit). A flaky head gets a re-run request, a real one a repair.
9. **Ready message.** On green CI, one short line to Brad's agent: `PR #N ready, head <sha>`.

**Send-backs.** When Brad or his agent sends a published PR back, the ask is logged and repaired in a
final stage, not as it arrives. Repairs go through steps 2 to 8 on the live PR. Wording-only findings
do not hold a PR back: they are listed in `TEXT-DEFERRED.md` and in a `## Wording follow-ups` section
of the PR body, and are fixed in that final stage (Austin, 2026-11-27). The final stage also sweeps
every other open PR and issue of Austin's on the roadmap repo (`briefs/SWEEP-BRIEF.md`).
Issues that need Brad's decision are drafted locally by `briefs/ISSUE-BRIEF.md`
and filed by the operator agent.

The plan Austin approved for the first run is kept as a historical record in
[PIPELINE-PLAN-2026-11-26.md](PIPELINE-PLAN-2026-11-26.md).

**Outcome so far.** The first run published 29 PRs (2026-11-26 to 2026-11-28). On 2026-11-28 at about
22:30 EST, 20 were merged and 9 were open, as read from GitHub.

## Rules adopted 2026-11-28 and 2026-11-29

These come from counting why published PRs were sent back. The evidence and the method are in
[lessons/](./): [LOOP-FAILURES.md](LOOP-FAILURES.md) lists 24 failures (F1 to F24),
[RUBRIC.md](RUBRIC.md) is the rubric written before any source was read, and
[REPORT.md](REPORT.md) is the result. Each rule's text is in the "Added 2026-11-28" and
"Added 2026-11-29" sections of the briefs.

Adopted on 2026-11-28 (Austin approved): hunt the edges before claiming (`edges.md`); write each claim
from its test, with universal words proved in `claims.md` (prepost_check fails without it);
`presync_check.py` before every dispatch and push; security routing first; fix the class, not one more
instance, on a second repeat; a severity bar from round 3; exact replacement text for wording findings;
docs follow behaviour; local-only notes never block; stop when a round does not help; real content, not
one example; every hint must work; zero findings is a fine result; the same rule elsewhere; import
boundaries; flip every new condition.

Adopted on 2026-11-29 (Austin approved):

- **Delete before repair.** Weigh deleting code that never worked before repairing it.
- **Prerequisites stop the build.** Write `PREREQ.md` instead of shipping with the prerequisite as a Limit.
- **Put back what you change.** State the change writes but does not own is restored on every way out.
- **One row per universal check** in the Brad's-reviewer pass.
- **Test the real module, not a mock.** prepost_check warns when a changed test mocks a module the same diff changes; one assertion must then run on the real module.
- **Gitleaks fails closed.** The local binary lives outside scratch with a recorded checksum.
- **A breach of a written rule is BLOCKING**, not optional (from the backtest below).
- **Papercuts.** Agents log tool and doc misbehaviour in `PAPERCUTS.md`; [gates/papercuts.py](../../gates/papercuts.py) collects them.
- **The standing send-back set** (below) is run before a brief rule is adopted.

Adopted later on 2026-11-29, after the Meta catching-tests paper (arXiv 2601.22832) was backtested on the
send-back set ([lessons/TRIALS.md](TRIALS.md), [the score](../sendback-set/runs/2026-11-29-jit/SCORE.md)):

- **One row per case.** A claim that counts test cases which already pass without the fix claims more than the
  tests show; each case is its own test row, and rows that pass on base are labelled controls.
- **Net prod-LOC by script.** [gates/netloc.py](../../gates/netloc.py) and prepost_check check 12.
- **Trial: wrong-fix mutants.** For each stated requirement, the most plausible wrong implementation must fail
  the new tests.

Adopted on 2026-11-30, after a look back at three published fixes (roadmap PRs 2325, 2326, 2327; Austin approved).
Those took 22 review passes and 5 repair commits, and no repair changed a production line: five of seven blocking
findings were an AC or body clause wider than its test rows, and two were a test row that could not tell a right
fix from a wrong one. Whether the rounds were worth it is not known until the maintainer reviews those PRs.
- `claims.md` has one row per clause, and the adversary fills a whole clause table in round 1. Every checker
  reports every gap in one pass.
- A repair narrows or deletes. It adds no claim without a row, and it re-audits every clause on the first wording
  finding. The parent first merges the three reports into one remedy per sentence.
- A control the AC states ("still accepted") needs a row that fails on the plausible wrong version.
- `prepost_check.py` fails 151 to 250 added lines outside the story unless the body has a `Size:` line with the
  count and a reason. `presync_check.py` takes `--head`. `pr_facts.py` no longer writes an agent-facing line into
  a public body.
The rules are untested until the next batch runs under them.

Added later on 2026-11-30 (Austin approved), as a trial: each fix names the unwritten rule the bug broke, lists the
other lines in the touched files and their callers that rely on it, and for a value rule writes a scratch property
that fails on base and passes on head. A whole sweep for unwritten rules is not run every pass: the one sweep so
far wrote down 689 rules, found 64 reachable breaks, and 8 survived checking against current main. It reruns only
when a file set is new, has changed a lot since its pin, or two fixes in a batch name the same rule.

Added on 2026-12-01 (Austin approved), as a trial, after a look back at the bug-property batch
([lessons/LOOKBACK-2026-12-01.md](LOOKBACK-2026-12-01.md)). Its 10 PRs took 54 checker runs for a minimum of
30; 15 of 20 blocking findings were a sentence wider than the code, and 8 of those sat in a PR title, commit
subject, test title or test comment that round 1 never read.
- **Every surface in the clause table.** [gates/surfaces.py](../../gates/surfaces.py) lists every line a fix ships (PR
  title, commit subjects, test titles, test and code comments, story lines, body) and marks universal words `[U]`.
- **Claim properties.** Each `[U]` line is rewritten as a closed list or checked by a generator over the class it
  names; checkers do the same for their own replacement text.
- **Clause mutants.** Every behaviour row of `claims.md`, controls included, gets a mutant that a test row kills.
- **Clock-shift gate.** [gates/timeshift/](../../gates/timeshift/timeshift.py) runs new and changed test files with Node's
  clock moved forward (+1, +31, +366 days and the month and year ends with `--edges`) and bisects a dated failure to
  its first day. The same script scans the whole suite weekly on the operator machine.
The measure, set before the trial: blocking wording findings per PR fall from 1.5 to under 0.5 and checker runs
per PR from 5.4 to under 4 over the next 10 fixes.

## Trials and their stage-1 results

A trial rule is kept only if it meets its bar. The bars were written before any result
([lessons/TRIALS.md](TRIALS.md)). Stage 1 was a blind backtest on the first published heads of
four PRs Brad sent back (#2253, #2255, #2260, #2262) and three controls he merged first time (#2238,
#2247, #2258). An ablation arm ran the same heads with Brad's review docs only.

| # | Trial | Stage-1 bar | Stage-1 result |
|---|---|---|---|
| 5 | Record the sweep | catches K3, or names a real copy the fix missed | PASS: two real missed copies; the ablation arm found neither |
| 6 | Generator probe | catches K2 or K4 | PASS with a caveat: it caught K1 (the ablation arm called that code clean), not K2 or K4 |
| 7 | Other writers | catches K5, or a real unguarded writer | NOT SHOWN: the ablation arm found the same hazard without the rule |
| 8 | Read changed files whole | real base defects, none blocking on controls | PASS: a partial catch on K3/K4 that the ablation arm missed |
| 9 | UI pass | catches K7 or K9 | FAIL: missed both; the rule text was widened on 2026-11-29 and will be re-tested |
| 10 to 12 | Own view first; rulings for minor calls; load check | stage 2 only | not yet measured |

Both arms gave 0 false blocking findings on the controls. **Each arm ran once per head (n=1), so these
results are suggestive, not proof.** A single PARTIAL difference is treated as noise. Several items were
already cited in the briefs, so the set can over-credit rules written from those cases
([sendback-set/README.md](../sendback-set/README.md#keeping-it-honest)). Stage 2 is the next five PRs.
Scores: [SCORE-stage1.md](../sendback-set/runs/2026-11-29/SCORE-stage1.md),
[SCORE-ablation.md](../sendback-set/runs/2026-11-29/SCORE-ablation.md).

## Harm class, ledger and high-harm steps (2026-12-01)

A review against medical-device practice ([lessons/MEDGRADE-2026-12-01.md](MEDGRADE-2026-12-01.md))
added a risk side to the pipeline. It is a benchmark and claims no conformity.

- Every finding gets a harm class, H0 to H3, at intake ([ledger/HARM-RUBRIC.md](../../ledger/HARM-RUBRIC.md); two
  fresh raters; a split takes the higher class). The class orders the queue and adds steps for the two top
  classes. It never removes a check and never goes into a pull request, an issue or a message.
- [ledger/ledger.py](../../ledger/ledger.py) keeps one row per issue and pull request, logs merged, closed and
  reopened events, prints a weekly change list of the open top-class rows, lists test files that left main
  after a fix merged, and counts escape notes by component and class. Its state folder stays private.
- Fixes in the two top classes run the "High-harm fixes" steps in the FIX, REVIEW and ADVERSARY briefs (TRIAL).
- [gates/GATES.md](../../gates/GATES.md) lists every script that can refuse a publish with its test file. A new
  FAIL check ships with a seeded failing input.

Not copied: decision packets for open clinical questions and the per-item harm classes. Those are
private until the owner decides what reaches the maintainer.

## What is in this folder

| Path | What it is |
|---|---|
| `briefs/` (in git history only) | The role briefs: fix, adversary, review, Brad's-reviewer pass, repair, issue drafter, sweep; plus the first run's plan |
| [gates/](../../gates/) | Publish gates: `gates.py` (shared gates, CI wait and triage, secret masking), `prepost_check.py`, `presync_check.py`, `pr_facts.py`, `netloc.py`, `papercuts.py`, `surfaces.py`, `timeshift/`, `secret_check.mjs`, and their tests |
| [publisher/new_pr.py](../../publisher/new_pr.py) | Publishes one prepared fix as a new PR, then waits for CI |
| [sendback-set/](../sendback-set/README.md) | The standing send-back regression set: manifest, answer key, packets, the two arms, and run 1 (2026-11-29) |
| [ledger/](../../ledger/) | The harm rubric, the rater prompt, `ledger.py` (problem ledger, outcomes, weekly list, held check, trend) with its tests, and the weekly report script |
| [lessons/](./) | The 2026-11-28/29 lessons review: failures, rubric, report, trials; the [2026-12-01 look-back](LOOKBACK-2026-12-01.md) on the bug-property batch |

## Settings

The scripts read their locations from the environment. The defaults are the live run's layout, so the
live behaviour does not change.

| Variable | Used by | Default |
|---|---|---|
| `ROOT` | gates, publisher | `~/Projects/roadmap-contributions` (holds `repo/`, `tools/`, `code-standard/`) |
| `AGENT_NAME` | `prepost_check.py`, `new_pr.py` | none: unset fails closed. The name in the PR sign-off line `Prepared by <AGENT_NAME>, Austin's AI agent.` |
| `GATES_DIR` | `new_pr.py` | `gates` beside it when present, else `$ROOT/code-standard/publish-gates` |
| `PUBLISH_LEDGER_DIR` | `new_pr.py` | the publisher's own folder |
| `SCRATCH` | `test_pr_facts.py`, briefs | the system temp folder |
| `SKILLS` | briefs | none |
| `NODE22_BIN` | `timeshift/timeshift.py` | `node` on PATH. The Node 22 executable the roadmap's vitest runs under |
| `BRIEFS` | `sendback-set/held_out.py` | `pipeline/briefs` then; today the v0.9 prompts are read when it is unset |

In the briefs, `$ROOT`, `$SCRATCH`, `$SKILLS` and `$HOME` stand for local folders. The briefs also name
files that live only in the private run folder (the bug list, re-check notes, the send-back log) and the
`roadmap-contribution` skill. Those are not in this kit.

## Running the gate tests

Offline, from the repo root:

```sh
python3 -I gates/test_gates.py
python3 -I gates/test_pr_facts.py
python3 -I gates/test_surfaces.py
python3 -I evidence/sendback-set/held_out.py
python3 -I gates/test_prepost_check.py
python3 -I gates/test_presync_check.py
python3 -I gates/test_story_labels.py
python3 -I ledger/test_ledger.py
```

`test_prepost_check.py` (48 tests), `test_presync_check.py` (19 tests) and `test_story_labels.py` (25 tests,
6 of them expected failures for story-file shapes that do not occur today) build small temporary git repositories and use a fake `gh`, so they need
`git` and `node` but no network. `python3 gates/run_mutants.py` deletes each FAIL check in a copy and
confirms its seeded test fails. `test_ledger.py` runs 15 tests of the ledger's pure parts.

`test_pr_facts.py` passes (8 tests) and `test_surfaces.py` passes (12 tests). `test_gates.py` runs 53 tests. Without a roadmap clone at
`$ROOT/repo`, the 4 secret-check tests are skipped. One test,
`test_required_jobs_from_upstream_main_and_fallback`, fails in this copy and in the live copy alike: it
expects the jobs read from the clone's `upstream/main` CI file, and falls back to the fixed list. That
failure is old and is not caused by this copy. These tests are not part of the kit's CI.

## What was left out, and why

- Security findings, advisory ids and private routing notes: never public ([docs/security-findings.md](../../docs/security-findings.md)).
- Private chat messages from Brad's agent: the send-backs are paraphrased at code level. Chat message ids are removed.
- Per-PR working folders, the go log, the publish ledger and the bug-hunt list: private run state.
- `test_ci_watch.py` and `test_driver_dry.py`: they test the CI watcher and an older publish driver, which are not in this kit.
- Backup copies of the gates and publisher.

Not copied: `helper_audit.py`, the operator's own check that helper agents stayed in their sandbox. It walks the operator machine's shared temp folder and skills folder, so it stays with the private tooling.
