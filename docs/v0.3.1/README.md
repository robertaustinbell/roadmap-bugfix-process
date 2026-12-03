# The v0.3.1 pages

These pages describe release v0.3.1 of this kit, which is the git tag `v0.3.1`. That tag is still
the pinned release: the skill in `skills/` starts it.

They are kept here for two reasons:

- **History.** They show how the loop worked before v0.9, and why some rules exist.
- **A few v0.3.1 scripts and tests still read them.** `scripts/check_kit.py` requires rules in
  five of these pages, `tests/test_kit_contracts.py` and `tests/test_driver.py` read four of them,
  and the v0.3.1 scripts under `scripts/` name them.

**Where a page here differs from [docs/process.md](../process.md), v0.9 rules.** The known
differences:

| v0.3.1 says | v0.9 says |
|---|---|
| A start gate waits for the maintainer's action on the last round's PRs | There is no start gate. A PR publishes when its three checks clear and the owner says go |
| A local full suite at the exact head is a gate | CI on the pushed head is the full-suite check |
| Items below the bar go on a human-review list | Each item gets a route: a question, or a park with a reason |
| Four finders run by default | Methods are picked by the shape of the code, and each earns its standing |
| The PR body needs Testing, Risk and How to revert | The body is the section list in the Fixer prompt |
| Work is counted by round and by finder | Work is counted by method and by harm class, in the ledger |

## The pages

| Page | What it was |
|---|---|
| [process.md](process.md) | The v0.3.1 loop on one page |
| [roles.md](roles.md) | Who and what could do which action |
| [evidence-bar.md](evidence-bar.md) | What counted as a confirmed bug |
| [prioritization.md](prioritization.md) | How the Coordinator picked each round's work |
| [independent-review.md](independent-review.md), [repair-rounds.md](repair-rounds.md), [regression-review.md](regression-review.md) | Review and repair |
| [validation-and-sandbox.md](validation-and-sandbox.md) | The offline sandbox, the full suite, live checks |
| [human-review-and-escalation.md](human-review-and-escalation.md) | The human-review list and when to stop |
| [open-code-review-pipeline.md](open-code-review-pipeline.md) | The Open Code Review finder pipeline |
| [publishing.md](publishing.md), [scheduling.md](scheduling.md), [status-reporting.md](status-reporting.md) | Running it |
| [decisions.md](decisions.md), [open-questions.md](open-questions.md) | Changes to the process, and what was unsettled |

The v0.3.1 role prompts that v0.9 replaced are in [agents/v0.3.1/](../../agents/v0.3.1/bug-fixer.md).

The v0.9 pages are one folder up: [process.md](../process.md), [enforced.md](../enforced.md),
[first-run.md](../first-run.md) and [repo-guide.md](../repo-guide.md).
