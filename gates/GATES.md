# Gate register: every script that can refuse a publish

Started 2026-12-01 (medical-grade review, change 7). A gate is a script whose FAIL stops `new_pr.py`; `new_pr.py` itself is in the table since v0.9, because its own refusals are walls too.
A helper only prints. Rule: a new FAIL check goes into a gate only together with a seeded failing
input and a clean input in that gate's test file, and this table is updated in the same change.

| Script | Role | What it refuses | Test file | Seeded FAIL inputs | Mutants (check deleted, seeded test must fail) | False refusals on history | Last checked |
|---|---|---|---|---|---|---|---|
| `../publisher/new_pr.py` | the publisher: runs every gate below, and is the only script that pushes | already published; a stop file (`HOLD.md`, `PUSH-REFUSED.md`, `NOT-REPRODUCED.md`, `DECISION-NEEDED.md`, `PREREQ.md`, `SECURITY-ROUTE.md`, `STALLED.md`, `NO-TRIGGER.md`, `DUPLICATE.md`, `ALREADY-RULED.md`); a switch file of the earlier pipeline (`TEXT-DEFERRED.md`, `LEGACY-NO-FIRST-TRY`: v0.9 honours neither); worktree off the checked head or dirty; any of the three checks missing, not clear, or clear on another head; a failing `prepost_check.py` or `presync_check.py`; no attribution line; a read-back that differs | `test_new_pr.py` (22 tests) | 11 refusals seeded, each against a folder that is otherwise clean, plus one clean folder through every gate in dry-run mode. Not seeded: the opt-in local suite, `WAIT-FOR-PUSH`, no commit above main, a merge conflict, the presync exit status, the secret and story checks as called from here, the local gitleaks result, a generated-facts error, a body that mentions the full suite, the branch already on `origin` (eleven) | 11 killed, 0 survived (`run_mutants.py`; the `raise` on the check's line becomes a no-op) | not measured: it reads check files, not history | 2026-12-01 |
| `gates.py` | gate (called by `new_pr.py`) | stale base, unclean merge, secret-shaped text, unsafe paths and refs | `test_gates.py` (62 tests; one needs the roadmap clone through `$ROOT` and today fails with it, see Known defects) | yes | not recorded here | measured before each change; number not recorded here | 2026-12-01 |
| `prepost_check.py` | gate | 33 FAIL checks: hold and pause files, AC ids, "untouched" claims, size, prose rules, generated block, claims file, universal claims, net prod-LOC, (check 13, v0.9) a line starting `VERDICT:` or the private harm class in the title, the body or any commit message of the branch, and seven that keep a run that could not check from looking like a pass: a GitHub read that could not run, four kinds of bad saved read under `--github-dir`, and two for a run that stops early (see "Saved GitHub reads" and "The summary line") | `test_prepost_check.py` (67 tests) and `test_story_labels.py` (25 tests, 6 expected failures) | 32 of 33 (the unset AGENT_NAME refusal has no seeded test here; `test_new_pr.py` seeds the publisher's own refusal of it) | 32 killed, 0 survived (`run_mutants.py`) | check 13 only: 0 refused in 8,883 commit messages (64,020 lines) of the maintainer's `main`, of which the newest 3,000 hold 19,098 lines (`replay_posted_text.py`). The other checks: not measured | 2026-12-01 |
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

## Saved GitHub reads

This is `prepost_check.py --github-dir DIR`.

A role runs signed out of GitHub, so it cannot make the two GitHub reads of check 2 (is the AC id free in the open
PRs and in the maintainer's recent `claude/*` branches). The Coordinator, signed in, saves those reads into a folder
before it starts the role, and the role passes `--github-dir DIR`. With the flag the script starts no `gh` process and
makes no `git` read of GitHub; every other check is unchanged. Without the flag it reads live, as the publisher does.
`DIR` must lie inside an allowed folder (`gates.safe_path`), and every file read must lie inside `DIR`.

Files in `DIR` (UTF-8). `<base>` is the ref the gate is run against (`upstream/main`), `<story>` is
`docs/user-stories.md`.

| File | Shape | How the Coordinator makes it |
|---|---|---|
| `open-prs.json` | A JSON list, one object per open PR (`[]` when there are none). Read here: `number` (integer) and `files` (a list of objects, each with a string `path`). The other keys the Coordinator saves (`title`, `headRefName`, `headRefOid`, `body`, `author`) are not read by this script and may be present | `gh pr list -R <repo> --state open --limit 200 --json number,title,headRefName,headRefOid,body,author,files` |
| `pr-diffs/<number>.diff` | The unified diff of one open PR, as `gh` prints it. Required for every PR in `open-prs.json` whose `files` holds `<story>`, except the PR given with `--pr`; it must have a `diff --git` line for `<story>`. Diffs of other PRs may be there and are not read | `gh pr diff <number> -R <repo>` |
| `branches.json` | A JSON list, one object per `claude/*` branch of the maintainer's repository (`[]` when there are none), each with these four keys (others, such as a readable `date`, may be present and are not read): `name` (string, the branch name, for example `claude/fix-x`), `sha` (string, 7 to 40 lower-case hex digits: the branch tip that was read), `committed` (integer: the tip's commit time in Unix seconds) and `story_diff` (`null` when the branch does not change `<story>`, else a path relative to `DIR`, for example `branches/fix-x.diff`). A branch whose `committed` is more than 7 days old is skipped, as in the live read | `git ls-remote <maintainer repo> 'refs/heads/claude/*'`, fetch them, then `git log -1 --format=%ct <branch>` for `committed` |
| the file each `story_diff` names | The branch's change to `<story>` against `<base>`, with the whole file as context: one `diff --git` line (for `<story>`) and one hunk that starts at line 1. The story an added line belongs to is the heading above it, so a diff with less context is refused, not guessed at | `git diff -U100000 <base>...<branch> -- docs/user-stories.md`; when it prints nothing, write `"story_diff": null` |

What the flag adds to the output:

- FAIL, naming the file: a file that is missing, unreadable, not UTF-8, or (a `story_diff` path) outside `DIR`; an
  `open-prs.json` or `branches.json` that is not JSON of the shape above; a PR or branch diff with no `diff --git`
  line for `<story>`; a branch diff that is not one file and one hunk from line 1. There is no silent skip: an absent
  `branches.json` is a FAIL, an empty list in it is "no branches".
- WARN: the oldest file read was last modified more than `--github-max-age-min` minutes ago (default 240). The line
  gives the age in minutes and the file. Age is the file's modification time, so a copy made with plain `cp` looks
  fresh; the Coordinator writes the files and the role reads them in place.
- The two clash FAILs are the live ones. The branch one names the saved tip: `Brad's branch brad/<name> (saved at
  <sha, 9 digits>) adds US-n ACm`.
- Limit: the script trusts what the files say. An empty list written after a failed `gh` call reads as "no open PRs".
  The publisher, signed in, runs the same gate with live reads before anything is pushed.

Without the flag, a `gh` that is absent, signed out, failing, or printing something other than the JSON asked for is a
FAIL (`GitHub reads could not run (gh pr list: ...)`), for `gh pr list` and for each `gh pr diff`. Before 2026-12-01
the first stopped the script with no summary and the second was skipped without a word.

## The summary line

Every run of `prepost_check.py` ends its standard output with one line, `prepost_check: N FAIL, M WARN; ...`, and
`N` is the number of `FAIL:` lines above it. That holds for a bad argument (exit 2), a path outside the allowed
folders, a failed `git` command and an error the script does not handle (the traceback goes to standard error); each
of these also prints its own FAIL line, so `N` is at least 1 and the exit status is not 0.
**A log without the summary line means the gate could not run. It is never a pass**, whatever else the log holds.
Only `--help` exits without it.

## Known defects

- Fixed 2026-12-01: `gates.parse_ci_jobs` wanted the aggregate job to need every other job. The maintainer's
  `ci.yml` gained a job that runs after `test`, so no aggregate was found and `ci_required_jobs` fell back to a
  fixed job list whose names no longer exist: every green head read as pending. The aggregate is now the job that
  needs every job except those that run after it, and jobs after it are not required (a failed one still turns
  the head red). Replay on the operator's machine: 29 versions of `ci.yml` (26 unchanged, 3 newly read) and 40
  recent pull-request heads that GitHub shows green (old reader: 40 pending; new reader: 40 green).
- None open in the blocking checks.
- Open, live reads only (not changed 2026-12-01): `prepost_check.py` without `--github-dir` reads the maintainer's
  `claude/*` branches with `git ls-remote` and `git fetch`, and a failure of either skips the branch check with no
  line printed. `--github-dir` has no such skip.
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

- The 12 WARN lines of `prepost_check.py` (one, the age of the saved reads, has a test), and in the other scripts the
  refusals that print no FAIL line (a bad path, a failed `git` or `gh` command). `prepost_check.py` has none of
  those left: see "The summary line".
- The tests use a fake `gh` (or, for `--github-dir` and the gh-absent case, a PATH with no `gh`), a local bare
  repository as `upstream` and a fake vitest file. The saved-read fixtures are written by the tests, one of them by
  `git diff -U100000` itself; no file a Coordinator saved from GitHub has been through the gate yet. They show each check fires
  and stays quiet on the seeded inputs. They do not show how often a check refuses a correct fix on real commits.

- `new_pr.py --ci` (the wait for CI and the ready line) and the eleven publisher refusals listed as not seeded above.

Run: `python3 -m unittest test_prepost_check test_presync_check test_new_pr` (about 2 minutes; `test_new_pr` needs
`node`, as `test_presync_check` does) and `python3 run_mutants.py` (53 mutants, about 3 minutes) from this folder.
