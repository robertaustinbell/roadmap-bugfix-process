# Gate register: every script that can refuse a publish

Started 2026-12-01 (medical-grade review, change 7). A gate is a script whose FAIL stops `new_pr.py`.
A helper only prints. Rule: a new FAIL check goes into a gate only together with a seeded failing
input and a clean input in that gate's test file, and this table is updated in the same change.

| Script | Role | What it refuses | Test file | Seeded FAIL inputs | Mutants (check deleted, seeded test must fail) | False refusals on history | Last checked |
|---|---|---|---|---|---|---|---|
| `gates.py` | gate (called by `new_pr.py`) | stale base, unclean merge, secret-shaped text, unsafe paths and refs | `test_gates.py` (57 tests) | yes | not recorded here | measured before each change; number not recorded here | 2026-11-28 |
| `prepost_check.py` | gate | 24 FAIL checks: hold and pause files, AC ids, "untouched" claims, size, prose rules, generated block, claims file, universal claims, net prod-LOC | `test_prepost_check.py` (48 tests) and `test_story_labels.py` (25 tests, 6 expected failures) | 23 of 24 (the unset AGENT_NAME refusal has no seeded test) | 23 killed, 0 survived (`run_mutants.py`) | not measured | 2026-12-01 |
| `presync_check.py` | gate | 10 FAIL checks: worktree state, expected head, live PR head, merge with main, import boundary, scanner tests | `test_presync_check.py` (19 tests) | 10 of 10 | 10 killed, 0 survived (`run_mutants.py`) | not measured | 2026-12-01 |
| `netloc.py` | used by prepost check 12 | a stated net prod-LOC that differs from the count | `test_netloc.py` (17 tests) | yes | not recorded | calibrated on four of Brad's own numbers | 2026-11-30 |
| `pr_facts.py` | used by `new_pr.py` | hand-written facts the generated block should state | `test_pr_facts.py` (8 tests) | yes | not recorded | not measured | 2026-11-30 |
| `secret_check.mjs` | gate (through `gates.py`) | secret-shaped text on added lines | covered through `test_gates.py` | yes | not recorded | not measured | 2026-11-28 |
| `surfaces.py` | helper | nothing (WARN only) | `test_surfaces.py` (12 tests) | none | none | needs the 200-commit break-test before it may block | 2026-12-01 |
| `timeshift/timeshift.py` | helper | nothing (the fixer brief requires a clean run) | none | calibrated on 2 known dated failures | none | not measured | 2026-12-01 |

## Known defects

- None open in the blocking checks.
- Fixed 2026-12-01: the "AC already exists on main" FAIL in `prepost_check.py` could not fire for a story that
  exists, and refused any new story. It now reads the story by lines, takes the story from the heading above each
  added line, treats the same (story, id) on a removed line as an edit, and skips annotation lines ("AC39 note",
  "AC5 RETIRED", "AC41 tests:") and indented test lists. Checked before going live: replay over 1,161 story commits
  and 783 merges as the gate sees them (`replay_story_has.py` and a fresh agent's own replay): 0 wrong refusals, 0
  missed clashes; every refusal is a real duplicate id. 0 of 34 open PRs fail it.
- Shapes the check does not handle, none of which occur in the real story file today (`test_story_labels.py`, six
  expected failures): a heading naming two stories, an indented heading, numbered, checkbox or `+` lists, an
  upper-case id suffix, a label in a table, a label inside a code block.

## Not covered

- The 11 WARN lines of `prepost_check.py`, and refusals that print no FAIL line (a bad path, a failed `git` or `gh`
  command).
- The tests use a fake `gh`, a local bare repository as `upstream` and a fake vitest file. They show each check fires
  and stays quiet on the seeded inputs. They do not show how often a check refuses a correct fix on real commits.

Run: `python3 -m unittest test_prepost_check test_presync_check` (about 45 s) and
`python3 run_mutants.py` (about 90 s) from this folder.
