# Gate register: every script that can refuse a publish

Started 2026-12-01 (medical-grade review, change 7). A gate is a script whose FAIL stops `new_pr.py`.
A helper only prints. Rule: a new FAIL check goes into a gate only together with a seeded failing
input and a clean input in that gate's test file, and this table is updated in the same change.

| Script | Role | What it refuses | Test file | Seeded FAIL inputs | Mutants (check deleted, seeded test must fail) | False refusals on history | Last checked |
|---|---|---|---|---|---|---|---|
| `gates.py` | gate (called by `new_pr.py`) | stale base, unclean merge, secret-shaped text, unsafe paths and refs | `test_gates.py` (57 tests) | yes | not recorded here | measured before each change; number not recorded here | 2026-11-28 |
| `prepost_check.py` | gate | 24 FAIL checks: hold and pause files, AC ids, "untouched" claims, size, prose rules, generated block, claims file, universal claims, net prod-LOC | `test_prepost_check.py` (46 tests) | 23 of 24 (the unset AGENT_NAME refusal has no seeded test) | 23 killed, 0 survived (`run_mutants.py`) | not measured | 2026-12-01 |
| `presync_check.py` | gate | 10 FAIL checks: worktree state, expected head, live PR head, merge with main, import boundary, scanner tests | `test_presync_check.py` (19 tests) | 10 of 10 | 10 killed, 0 survived (`run_mutants.py`) | not measured | 2026-12-01 |
| `netloc.py` | used by prepost check 12 | a stated net prod-LOC that differs from the count | `test_netloc.py` (17 tests) | yes | not recorded | calibrated on four of Brad's own numbers | 2026-11-30 |
| `pr_facts.py` | used by `new_pr.py` | hand-written facts the generated block should state | `test_pr_facts.py` (8 tests) | yes | not recorded | not measured | 2026-11-30 |
| `secret_check.mjs` | gate (through `gates.py`) | secret-shaped text on added lines | covered through `test_gates.py` | yes | not recorded | not measured | 2026-11-28 |
| `surfaces.py` | helper | nothing (WARN only) | `test_surfaces.py` (12 tests) | none | none | needs the 200-commit break-test before it may block | 2026-12-01 |
| `timeshift/timeshift.py` | helper | nothing (the fixer brief requires a clean run) | none | calibrated on 2 known dated failures | none | not measured | 2026-12-01 |

## Known defects

- **`prepost_check.py`, `story_has` (the "AC already exists on main" FAIL) cannot fire for a story that exists.**
  The heading pattern is compiled with `re.S`, so `.*$` runs to the end of the file and the story block it captures
  is always empty. Checked 2026-12-01 on `upstream/main` e82838060: US-02 AC4, US-07 AC1 and US-17 AC15 all come
  back "not on main". For a story that does not exist it searches the whole file, so a brand-new story adding AC1 is
  refused. Pinned by two expected-failure tests (`test_ac_on_main_in_same_story_fails`, `test_new_story_ac1_passes`).
  Not fixed yet: a change to a blocking check needs the break-test on history commits first.

## Not covered

- The 11 WARN lines of `prepost_check.py`, and refusals that print no FAIL line (a bad path, a failed `git` or `gh`
  command).
- The tests use a fake `gh`, a local bare repository as `upstream` and a fake vitest file. They show each check fires
  and stays quiet on the seeded inputs. They do not show how often a check refuses a correct fix on real commits.

Run: `python3 -m unittest test_prepost_check test_presync_check` (about 45 s) and
`python3 run_mutants.py` (about 90 s) from this folder.
