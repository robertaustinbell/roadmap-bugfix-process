# Changelog

## Unreleased

### Removed: the v0.3.1 code and pages (2026-12-05)

The owner decided on 2026-12-05 to remove all of v0.3.1 from `main`. The tag `v0.3.1` is unchanged and keeps every
removed file: `git checkout v0.3.1 -- <path>` brings one back.

- `scripts/publish/` (the v0.3.1 publish driver, `driver.py`, and its README). `publisher/new_pr.py` with the gates
  in `gates/` is the publisher.
- `scripts/ocr/` (the Open Code Review pipeline: `mech.py`, `monitor.py`, `st.py` and its README).
- `scripts/mutation_check.py` and its CI step. `gates/run_mutants.py` deletes each blocking check of the publish
  gates and checks a test fails.
- `tests/test_driver.py`, `tests/test_mutation_check_copy.py`, and the `mech.py` tests in
  `tests/test_coach_watch.py`.
- `docs/v0.3.1/` (16 pages) and `agents/v0.3.1/` (the Bug fixer, the independent reviewer and the OCR pipeline
  agent).
- `templates/pr-body.md` and `templates/review-verdict.schema.json`, read only by the removed driver and reviewer.
- The OCR jobs in `schedules/`. The gated Coordinator tick and the Coach watch stay.
- The `loop.env` keys only the removed scripts read: `ATTRIBUTION`, `PUSH_REMOTE`, `KNOWN_FLAKY`,
  `DRIVER_MAX_LOAD`, `SUITE_TIMEOUT_MIN`, `SUITE_MAX_WORKERS`, `KEEP_AWAKE`, `ALLOW_FORCE_WITH_LEASE`,
  `OCR_PIPELINE_CONFIG`, `OCR_BASE_DIR`, `OCR_PIPELINE_DIR`, `ROADMAP_WORKTREE`, `UPSTREAM_BRANCH`, `ROUND_DIR`,
  `FIXES_DIR`, `PUBLISH_DRIVER` and `NOTIFY_CMD`. A `loop.env` that still sets one is refused by
  `scripts/loopenv.py check` with `unknown setting <key>`: delete the line.
- The Coach feedback roles `bug-fixer`, `independent-reviewer` and `ocr-pipeline-agent` in
  `scripts/coach/items.py`. Their prompts are gone, so no role answers under those names.
- Six required phrases in `scripts/check_kit.py` that sat in the removed v0.3.1 pages. The five in `README.md` and
  the scorecard page stay.

The contract tests that read the removed pages now read the v0.9 pages: the Decider's status table
(`agents/decider.md`, "Reach and status") against `templates/decision.schema.json`, and the Hunter's example and
run statuses (`agents/hunter.md`) against `templates/candidate.schema.json`.

The v0.9 loop, the publisher and the gates behave as before.
