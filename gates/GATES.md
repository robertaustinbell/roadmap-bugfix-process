# Gate register: every script that can refuse a publish

Started 2026-12-01 (medical-grade review, change 7). A gate is a script whose FAIL stops `new_pr.py`; `new_pr.py` itself is in the table since v0.9, because its own refusals are walls too.
A helper only prints. Rule: a new FAIL check goes into a gate only together with a seeded failing
input and a clean input in that gate's test file, and this table is updated in the same change.

| Script | Role | What it refuses | Test file | Seeded FAIL inputs | Mutants (check deleted, seeded test must fail) | False refusals on history | Last checked |
|---|---|---|---|---|---|---|---|
| `../publisher/new_pr.py` | the publisher: runs every gate below, and is the only script that pushes | already published; a stop file (`HOLD.md`, `PUSH-REFUSED.md`, `NOT-REPRODUCED.md`, `DECISION-NEEDED.md`, `PREREQ.md`, `SECURITY-ROUTE.md`, `STALLED.md`, `NO-TRIGGER.md`, `DUPLICATE.md`, `ALREADY-RULED.md`); a switch file of the earlier pipeline (`TEXT-DEFERRED.md`, `LEGACY-NO-FIRST-TRY`: v0.9 honours neither); worktree off the checked head or dirty; any of the three checks missing, not clear, or clear on another head; a failing `prepost_check.py` or `presync_check.py`; no attribution line; a read-back that differs | `test_new_pr.py` (22 tests) | 11 refusals seeded, each against a folder that is otherwise clean, plus one clean folder through every gate in dry-run mode. Not seeded: the opt-in local suite, `WAIT-FOR-PUSH`, no commit above main, a merge conflict, the presync exit status, the secret and story checks as called from here, the local gitleaks result, a generated-facts error, a body that mentions the full suite, the branch already on `origin` (eleven) | 11 killed, 0 survived (`run_mutants.py`; the `raise` on the check's line becomes a no-op) | not measured: it reads check files, not history | 2026-12-01 |
| `gates.py` | gate (called by `new_pr.py`) | stale base, unclean merge, secret-shaped text, unsafe paths and refs | `test_gates.py` (62 tests; one needs the roadmap clone through `$ROOT` and today fails with it, see Known defects) | yes | not recorded here | measured before each change; number not recorded here | 2026-12-01 |
| `prepost_check.py` | gate | 26 FAIL checks: hold and pause files, AC ids, "untouched" claims, size, prose rules, generated block, claims file, universal claims, net prod-LOC, and (check 13, v0.9) a line starting `VERDICT:` or the private harm class in the title, the body or any commit message of the branch | `test_prepost_check.py` (52 tests) and `test_story_labels.py` (25 tests, 6 expected failures) | 25 of 26 (the unset AGENT_NAME refusal has no seeded test here; `test_new_pr.py` seeds the publisher's own refusal of it) | 25 killed, 0 survived (`run_mutants.py`) | check 13 only: 0 refused in 8,883 commit messages (64,020 lines) of the maintainer's `main`, of which the newest 3,000 hold 19,098 lines (`replay_posted_text.py`). The other checks: not measured | 2026-12-01 |
| `presync_check.py` | gate | 10 FAIL checks: worktree state, expected head, live PR head, merge with main, import boundary, scanner tests | `test_presync_check.py` (19 tests) | 10 of 10 | 10 killed, 0 survived (`run_mutants.py`) | not measured | 2026-12-01 |
| `netloc.py` | used by prepost check 12 | a stated net prod-LOC that differs from the count | `test_netloc.py` (17 tests) | yes | not recorded | calibrated on four of Brad's own numbers | 2026-11-30 |
| `pr_facts.py` | used by `new_pr.py` | hand-written facts the generated block should state | `test_pr_facts.py` (8 tests) | yes | not recorded | not measured | 2026-11-30 |
| `secret_check.mjs` | gate (through `gates.py`) | secret-shaped text on added lines | covered through `test_gates.py` | yes | not recorded | not measured | 2026-11-28 |
| `surfaces.py` | helper | nothing (WARN only). Refuses its own arguments when a path is outside the allowed folders or a ref is not a plain name | `test_surfaces.py` (18 tests) | none | none | needs the 200-commit break-test before it may block | 2026-12-01 |
| `timeshift/timeshift.py` | helper | nothing (the fixer brief requires a clean run) | none | calibrated on 2 known dated failures | none | not measured | 2026-12-01 |

## Check 13: what is refused in posted text (v0.9)

It lives in `prepost_check.py`, not in `new_pr.py`, for three reasons. That script already reads all three inputs
(title file, body file, the branch's commits). `new_pr.py` runs it on every publish, on the body file that is posted
(the one with the generated block), and v0.9 removed the switch that skipped it. The script also runs on its own
(`--pr N`), so a repair can put its text through the same check; no script in this kit makes a repair do so.

- A line that starts with `VERDICT:` after optional spaces, tabs or `>` quote markers. Upper case only, line start
  only. The maintainer's auto-ship workflow selects comment lines that contain that text; a wider pattern (the text
  anywhere in a line) also had 0 hits in his newest 3,000 commit messages, and was not chosen because a sentence
  about the reviewer file may name the token in passing.
- `Harm: H0` to `Harm: H3` (any letter case, up to three spaces after the colon) and the words `harm class` (any
  letter case, a line break between them counts). A bare `H2` is not refused: it is ordinary text. His newest 3,000
  commit messages have 3 lines with a bare `H0` to `H3` word and 1 line with the word harm; the check refuses none.
- Limits. It reads the commits between the merge base and `HEAD`, merge commits included. It does not read code
  comments, test titles or story lines in the diff, and it does not see a class written another way ("high harm",
  "H2 item"). A fix whose own subject is that workflow cannot quote such a line at a line start, in a code block
  either: one earlier body of this loop did, and would be refused until reworded.

## Known defects

- None open in the blocking checks.
- Open, outside the blocking checks: `test_gates.Shards.test_required_jobs_from_upstream_main_and_fallback` fails
  with the roadmap clone present. The maintainer's `ci.yml` on `main` has a job that the aggregate `test` job does
  not need, so `parse_ci_jobs` finds no aggregate and `ci_required_jobs` uses the fixed 2026-11-04 list. Seen
  2026-12-01, not changed here.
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

- `new_pr.py --ci` (the wait for CI and the ready line) and the eleven publisher refusals listed as not seeded above.

Run: `python3 -m unittest test_prepost_check test_presync_check test_new_pr` (about 2 minutes; `test_new_pr` needs
`node`, as `test_presync_check` does) and `python3 run_mutants.py` (about 4 minutes) from this folder.
