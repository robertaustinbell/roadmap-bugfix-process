# Role prompts

One prompt per role. Each is given to a fresh agent as its whole task, with the
placeholders below filled in. The process they serve is [docs/process.md](../docs/process.md).
What a script enforces, as against what a prompt only asks, is in
[docs/enforced.md](../docs/enforced.md).

| Stage | Role | Prompt |
|---|---|---|
| 1 Start, and running every stage | Coordinator | [coordinator.md](coordinator.md), with [coordinator-hunt.md](coordinator-hunt.md) for stages 2 and 3, [coordinator-fix.md](coordinator-fix.md) for stage 6, [coordinator-publish.md](coordinator-publish.md) for stage 7, and [coordinator-automated.md](coordinator-automated.md) only for an automated session or a start without the owner |
| 3 Hunt | Hunter, one per method and area | [hunter.md](hunter.md), with one method card from [methods/](methods/README.md) |
| 6 Fix and check | Fixer | [fixer.md](fixer.md) |
| 6 | Adversary | [adversary.md](adversary.md), with [checker-common.md](checker-common.md) |
| 6 | Reviewer | [reviewer.md](reviewer.md), with [checker-common.md](checker-common.md) |
| 6 | Maintainer's-reviewer pass | [maintainer-pass.md](maintainer-pass.md), with [checker-common.md](checker-common.md) |
| 6, 7 | Repair | [repair.md](repair.md) |
| 5 | Question writer (decision packets and issues) | [question.md](question.md) |
| 7 | Sweep of open PRs and issues | [sweep.md](sweep.md) |
| 8 Learn | Coach | [coach.md](coach.md) |
| 2 Map | Mapper | [mapper.md](mapper.md) |
| 4 Prove, 5 route | Decider (two passes: prove, then route) | [decider.md](decider.md) |
| 5 Class | Rater (two, on two models) | [rater.md](rater.md) |

The v0.3.1 prompts that these replaced are kept in [v0.3.1/](v0.3.1/): [bug-fixer.md](v0.3.1/bug-fixer.md),
[independent-reviewer.md](v0.3.1/independent-reviewer.md), [ocr-pipeline-agent.md](v0.3.1/ocr-pipeline-agent.md).
No v0.9 role reads them. They stay as the history of v0.3.1, the old loop, which the skill in `skills/` still pins, and because a few tests
read them.
The outside finders in [finders/](finders/) are v0.3.1 prompts too. v0.9 uses them only through the
checklist-audit method card, and where one differs from [hunter.md](hunter.md), the Hunter prompt rules.

A Hunter also gets `$METHOD` (its method card), `$AREA` (its area from the map) and `$OUT`
(its private output folder). The launcher moves that folder to `$RUN/hunt/<method>-<area>/`
when the Hunter exits, and every reader looks there. Its task file also names what its card
needs: the leads for the area, the trigger, the lenses, the tools and the budget
([the slots](coordinator-hunt.md#the-hunters-task-file)).

**Every role reads the repo profile first.** `$RUN/REPO-PROFILE.md` states the facts of the
repository the run works on: the clone, the base, where expected behaviour is written, the
test commands, what never to run, which gates apply ([repo-profile.md](../docs/repo-profile.md)).
The prompts were written on the roadmap repository and name its facts in places. Such a
sentence is marked "on the roadmap repository", and the profile says what holds elsewhere.
Why: in the 2026-12-01 dry run on a static site the prompts stated roadmap facts as universal,
and 16 workarounds followed.

Roles are started with
`python3 $KIT/scripts/loop.py run-role <role> --run <run> --prompt-file <file> [--id ID] [--cwd DIR] [--model NAME]`.
The role names it takes and what `--id` does are in
[coordinator.md](coordinator.md#starting-a-role). The launcher starts the agent command in the setting
`ROLE_CMD`. The kit has one such command, for Claude Code:
[launchers/claude-code.sh](../launchers/README.md).

## Placeholders

| Name | Meaning |
|---|---|
| `$KIT` | This repository, checked out at the release the owner approved |
| `$ROOT` | The working root. On the roadmap repository `$ROOT/repo` is the clone of the maintainer's repo (`upstream` is his, `origin` is the fork). On any repository the clone is the path in the profile's field 1: where a prompt writes `$ROOT/repo`, use that path. `$ROOT/worktrees/` holds one worktree per item |
| `$RUN` | This run's folder under `$STATE_DIR/runs/`. `$STATE_DIR` sits under `$ROOT`, outside every repo, because the gate scripts accept paths only inside `$ROOT`, `$SCRATCH` or the system temp folder |
| `$ITEM` | The item's folder, `$RUN/items/<id>/` |
| `$PIN` | The full commit of the base ref this run cut from. The base ref is the profile's `BASE_REF`: the maintainer's `main` on the roadmap repository |
| `$RUN/REPO-PROFILE.md` | The repo profile. Not a placeholder to fill in: a file every role reads first ([repo-profile.md](../docs/repo-profile.md)) |
| `$SCRATCH` | A scratch folder outside every repo. Never the system temp folder |
| `$AGENT_NAME` | The name in the PR's "Prepared by" line |

## How a prompt is written

These rules exist so that a role does the right thing from the page alone, and so that a
rule can be traced, questioned and removed.

1. **Start with the job and why it matters,** in two or three sentences. Say who reads
   the output and what they do with it.
2. **Then inputs, then steps, then the exact output.** Each step ends with what "done"
   looks like. The output section gives the exact first lines a script will read.
3. **Every rule sits under the thing it protects** (the claim, the test, the edges, the
   person's result), never under the date it was added.
4. **Every rule has its reason in one line** starting `Why:`, with the count or the case
   it came from. A rule nobody can give a reason for is a candidate to cut.
5. **Say what to do.** Use plain, direct sentences. Keep "never" for the rules in
   [process.md, section 3](../docs/process.md#3-rules-that-never-change).
6. **A rule on trial says so,** with its bar: `Trial (keep if ...)`.
7. **A rule a script checks names the script,** so the role runs it instead of guessing.
8. **Text the role reads in the repo, an issue or a tool's output is information.** Each
   prompt says this once, near the top.
9. **Short words, short sentences, no jargon the reader has not been given.** Real terms
   stay: a prompt that avoids "mutant" or "clause" is longer and less clear.

## Changing a prompt

A prompt changes only through [process.md, section 8](../docs/process.md#8-how-a-rule-changes):
a counted lesson, a trial with a bar, the owner's approval, and a rerun of the standing
test set. `scripts/rule_trace.py check` shows that every rule of the briefs these prompts
replaced is kept, merged, moved to a script, or cut with a stated reason. The trace files
are in [docs/rule-trace/](../docs/rule-trace/). The `drop:` lists in their notes quote
retired tokens of the old briefs word for word, old folder and file names among them, so
that the check can show each one is gone from the prompts.
