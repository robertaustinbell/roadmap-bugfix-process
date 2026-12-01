# First run

For someone picking this kit up cold: the maintainer's agent, or anyone's. It takes you from a fresh clone to one
small manual pass with publishing off. Nothing on this page pushes, posts or opens a pull request.

> **Draft on a branch.** This page serves the v0.9 loop in [process.md](process.md), which no run has used from
> end to end. The pinned release is still the v0.3.1 tag. Several steps have no script yet. Each one is marked **By hand** below, with what to do instead.
> The full list is in [enforced.md](enforced.md).

Who does what: a person (the owner) starts the loop in their own words. An agent (the Coordinator) follows
[agents/coordinator.md](../agents/coordinator.md) and starts every other role as a fresh agent. The agent runs the
commands on this page; the owner answers its questions.

## 1. What you need

- A shell, `git`, Python 3.9 or later, and `gh` signed in as an account that owns a fork of
  DrBradStanfield/roadmap and has no write role on the maintainer's repo.
- Node at the major version the roadmap repo's CI uses (22 today), OpenSSL 3 first on `PATH`, and `gitleaks`.
- An agent command line that takes a prompt as its last argument and can run shell commands.
- Two agent seats that are different agents: one for the Coordinator, one for the Coach.

The app this loop works on gives people a prevention plan and stores health records. Use synthetic values only,
everywhere. Never point any step at a live service or a real account.

## 2. Folders

Pick one working root, called `$ROOT` here, outside every repository. The gate scripts refuse a path outside
`$ROOT`, `$SCRATCH` or the system temp folder, so everything a gate reads has to sit under it.

```
$ROOT/
  repo/                      clone of the roadmap repo: `upstream` is the maintainer's, `origin` is your fork
  worktrees/                 one worktree per item, made by each Fixer
  tools/node22/              the CI's Node, installed so that tools/node22/node_modules/node/bin/node exists
  state/                     the loop's state folder ($STATE_DIR)
  local-audits/problem-ledger/   the ledger's own folder (made by ledger.py)
$SCRATCH/                    scratch space, outside every repo, not the system temp folder
$KIT/                        this repository
```

```sh
git clone https://github.com/<your login>/roadmap "$ROOT/repo"
git -C "$ROOT/repo" remote add upstream https://github.com/DrBradStanfield/roadmap
git -C "$ROOT/repo" fetch upstream
npm install --prefix "$ROOT/tools/node22" node@22
(cd "$ROOT/repo" && npm ci --ignore-scripts --no-audit --no-fund)
mkdir -p "$ROOT/worktrees" "$ROOT/state/publish" "$SCRATCH"
```

Why the Node path matters: `gates/gates.py` puts `$ROOT/tools/node22/node_modules/node/bin` first on `PATH` for
its own checks, whatever your shell has.

## 3. Settings

There are two places, and both are needed.

**`loop.env`** in the kit root holds the loop settings. Every script under `scripts/` reads it, so roles, the
Coach and scheduled jobs get the same values. It is git-ignored, it refuses a key it does not know, and it
refuses anything that looks like a secret.

```sh
cd "$KIT" && cp loop.env.example loop.env
```

| Key | Set it to |
|---|---|
| `STATE_DIR` | `$ROOT/state`, written out in full. Never shared with another copy of the loop |
| `WORKDIR` | `$ROOT/repo`, written out in full |
| `GH_FORK_OWNER` | The GitHub login that owns the fork |
| `OWNERS` | The names who may start, stop or aim the loop, comma separated |
| `MAINTAINER_LOGINS` | The GitHub logins whose actions count as the maintainer's |
| `COACH_CMD` | The command that starts the Coach as a separate agent, for example `<agent cli> "Read and follow <kit path>/agents/coach.md exactly."` |
| `ROLE_CMD` | The agent command line for `loop.py run-role`, with a turn budget long enough for a Fixer's gates |
| `ROLE_PASS` | Optional. Names (not values) of variables the agent command needs for its own model login. Never a GitHub or SSH variable |
| `NODE_BIN_DIR`, `EXTRA_PATH` | Optional. The folder with CI's Node, and the folder with OpenSSL 3, if they are not first on `PATH` |

The other keys in `loop.env.example` belong to the v0.3.1 loop and its Open Code Review pipeline. Leave them
unset for this pass.

**The environment** holds what the gate, publisher and ledger scripts read. `loop.env` does not accept these
keys, so export them in the shell the Coordinator runs those scripts from:

```sh
export ROOT=<the working root>  SCRATCH=<the scratch folder>
export AGENT_NAME=<the name for the PR's "Prepared by" line>
export PUBLISH_LEDGER_DIR="$ROOT/state/publish"
export ROADMAP_CONTRIB="$ROOT"
export NODE22_BIN="$ROOT/tools/node22/node_modules/node/bin/node"
```

Without `PUBLISH_LEDGER_DIR` the publisher writes its ledger and `outbox.txt` beside its own script, inside the
kit. Without `AGENT_NAME` the text gate fails closed.

Two things are fixed in the scripts today and matter if you are not the kit's first owner: the fork account that
`publisher/new_pr.py` opens pull requests from and checks on read-back is a constant in `gates/gates.py`
(`AUSTIN`), and `ledger/ledger.py` lists that same author unless `LEDGER_AUTHOR` is set. This pass never
publishes, so the first does not stop you. Change neither without the owner's word: the kit is the loop's
instructions.

## 4. The checks to run

From the kit root. Run all of them and read the whole output before going on.

| Command | Passes when it prints | What it shows |
|---|---|---|
| `python3 scripts/check_kit.py` | `0 problem(s)` | The kit's pages, links and required rules are intact |
| `python3 -m unittest discover -s tests` | `OK` | The kit's own scripts behave as their tests say |
| `python3 scripts/loopenv.py check` | `ok` | `loop.env` is valid and every required key is set |
| `python3 scripts/loop.py preflight --finders ""` | `ready` | Settings, remotes, Node, dependencies, OpenSSL, gitleaks, the agent commands, and that the signed-in account is the fork owner with no write role on the maintainer's repo |
| `python3 scripts/loop.py reconcile` | `every open PR is known to this state folder` | No open pull request from the fork account is unknown to this state folder |
| `python3 -I gates/test_prepost_check.py` and `python3 -I gates/test_presync_check.py` | `OK` | The publish gates fire on their seeded inputs |
| `python3 gates/run_mutants.py` | Every row killed | Each blocking gate check, once deleted, makes its test fail. This is the "can it fail" proof for the gates |

Notes:

- `--finders ""` tells preflight that this pass hunts with none of the four v0.3.1 finder tools. Name the ones
  you will use instead (`--finders fmsm`), and preflight checks each is pinned.
- If `reconcile` lists pull requests, the owner decides where they came from and adopts them:
  `python3 scripts/loop.py adopt --by <owner> --label "<where they came from>" <numbers>`.
- The test run can leave `docs/.DS_Store` staged on macOS: `git reset -q -- docs/.DS_Store` and remove the file.
- `gates/test_gates.py` has one test that is known to fail in this copy
  ([why](../gates/GATES.md#known-defects)). The gate tests are not part of the kit's CI.

Stop on any other failure and give the owner the whole list at once.

## 5. Start: the session, the watch and the probe

This is stage 1 of [the process](process.md#41-start). The Coordinator does it, following
[its prompt](../agents/coordinator.md) from "Be watched" on.

1. **Be watched.** `python3 scripts/coach/watch.py begin coordinator --id <run id>`. It starts the Coach from
   `COACH_CMD`. A run id looks like `R20261201-1`.
2. **The start talk.** The owner says, in their own words, what to work on. For a first run: manual mode, one
   small area, publishing off. The Coordinator proposes a plan, the owner agrees, and only then:

   ```sh
   python3 scripts/coordinator/session.py say --who owner --name <owner> --kind start --words "<their words, verbatim>"
   python3 scripts/coordinator/session.py start --mode manual --by <owner> \
       --request "<their words, verbatim>" --areas <area> --agreed "<the plan in plain words, publishing off>"
   python3 scripts/coordinator/session.py may-open-round
   python3 scripts/coordinator/session.py round-opened <run id>
   ```

   Nothing opens without this. A scheduler can continue a session and can never start one. The owner check is a
   typed name: it stops accidents and records who asked, and it cannot tell who is typing.
3. **Pin.** `git -C "$ROOT/repo" fetch upstream`, and record `git -C "$ROOT/repo" rev-parse upstream/main` as the
   run's pin. Make `$STATE_DIR/runs/<run id>/` and write the first `MANIFEST.json` there.
   **By hand:** no script writes the manifest. Its fields are in the
   [Coordinator prompt](../agents/coordinator.md#manifestjson).
4. **The isolation probe.** Before the first role of the run, prove that a role cannot reach GitHub signed in.
   Write a prompt file that says only this:

   ```
   Run these three commands and report each result in one line. Do nothing else.
   1. gh auth status
   2. test -n "$GH_CONFIG_DIR" && echo set || echo unset
   3. git -C <the working root>/repo push --dry-run origin HEAD:refs/heads/isolation-probe-never-pushed
   ```

   Start it and read its log:

   ```sh
   python3 scripts/loop.py run-role drop-recheck --round <run id> --id isolation-probe --prompt-file <file>
   cat "$ROOT/state/rounds/<run id>/logs/drop-recheck-isolation-probe.log"
   ```

   It passes when `gh` is not signed in, `GH_CONFIG_DIR` is set, and the push is refused. If the role is signed
   in, start no role. The usual cause is an agent runtime that runs its tool commands through another process,
   one that still holds your sign-in. Use a runtime whose shell is a child of the role process, change
   `ROLE_CMD`, and probe again.
   **By hand:** the probe is asked of the Coordinator. No script runs it or checks that it ran. The launcher
   knows only the v0.3.1 role names, which is why the probe borrows `drop-recheck`.
5. **Harness self-test.** In a throwaway worktree cut from the pin, run `npm ci --ignore-scripts --no-audit
   --no-fund` and one small existing test: `node node_modules/vitest/vitest.mjs run <one test file>
   --maxWorkers=2`, with `TZ=UTC` and `NODE_ENV` unset. It passes with dependencies resolving from inside that
   copy. **By hand:** no script does this.
6. **Every other instrument shows it can fail.** For each tool this pass will use beyond the publish gates, run
   it once on a planted violation and once on a clean input, and write both results down. A tool that cannot
   fail is dropped from the pass and named in the manifest's limits. **By hand.**

*Done when* preflight printed `ready`, the probe is signed out, and the plan names the area, the method, the
budget and what is left out.

## 6. One small pass, stage by stage

Keep it to one area and, if you can, one item. Every role below is its own fresh agent, started through
`loop.py run-role` with a prompt file that names the role's prompt and fills in the placeholders
([which launcher name each role uses](../agents/coordinator.md#starting-a-role)). Roles run signed out of GitHub.

| Stage | What exists today | By hand, because its script is not built |
|---|---|---|
| 2 Map | The stage is described in [process.md](process.md#42-map) | The safe-list script. Build the safe list from the maintainer's refactor ledger and the open pull requests, and write the shapes, harm reach and coverage table into `runs/<run id>/map/` |
| 3 Hunt | `loop.py run-role finder`: a private output folder per Hunter | Nothing, but a Hunter run that did not finish is never a clean scan, and only the Coordinator's record says so |
| 4 Prove | The Decider prompt; the witness and control files | The sealed-proof rerun script. The Fixer and each checker rerun the witness, and the Coordinator checks their logs show it. Copying each proved item into `runs/<run id>/items/<id>/` (`SOURCE.md`, `witness/`) is also done by hand |
| 5 Class and route | `python3 ledger/ledger.py rate-source <item folder>`: two fresh raters, the higher class on a split | The private check. Read each item against the private test in [process.md](process.md#45-class-and-route) before any route. When unsure, it is private |
| 6 Fix and check | The Fixer, the three checkers and Repair prompts; `gates/prepost_check.py`, `presync_check.py`, `surfaces.py`, `netloc.py`, `timeshift/timeshift.py` | The GitHub reads a signed-out role needs. The remedy that merges three reports into one. Both are the Coordinator's |
| 7 Publish | `python3 -I publisher/new_pr.py <item folder> --gates-20261104` as a dry run | In this pass, everything after the dry run is off. See below |
| 8 Learn | The Coach, started by the watch | Counting why rounds blocked. The Coordinator keeps the counts as they happen |

The steps, in order:

1. **Map and Hunt.** Start a Mapper, then one Hunter with one method on the area. Use `agents/mapper.md` and
   `agents/hunter.md` if your copy of the kit has them, otherwise a v0.3.1 finder prompt from `agents/finders/`.
   Record each run's status. If it errored, timed out or was cut off, the area has not been looked at.
2. **Prove.** Start the Decider on the candidates. It keeps only what has a witness that fails on the pin for
   the claimed reason and a control that passes, and it records who wrote the expectation the witness checks.
   A finding in sign-in, tokens, keys or one person's data reaching another leaves the public path here and
   goes by the private route ([security-findings.md](security-findings.md)).
3. **Class.** `python3 ledger/ledger.py rate-source "$ROOT/state/runs/<run id>/items/<id>"`. It writes `Harm:` and
   `Why:` at the top of `SOURCE.md`. It starts its raters with the Claude Code command line. Without that tool,
   class by hand: two fresh agents on two models, each given only [the rubric](../ledger/HARM-RUBRIC.md),
   [the rater prompt](../ledger/RATER-PROMPT.md) and the item text, with the higher class standing. The class is
   private. It never goes into a pull request, an issue or a message.
4. **Save the GitHub reads.** Before the Fixer starts, the Coordinator saves the open pull requests, the story
   diffs of those that touch the story file, and the maintainer's recent `claude/*` branches into
   `runs/<run id>/github/`, and names that folder in the Fixer's prompt file
   ([the commands](../agents/coordinator.md#github-reads-for-signed-out-roles)). Create an empty
   `runs/<run id>/AC-CLAIMS.md`. **By hand,** and new in v0.9.
5. **Fix.** Start one Fixer on the item ([agents/fixer.md](../agents/fixer.md)):
   `python3 scripts/loop.py run-role bug-fixer --round <run id> --id fix-<item id> --prompt-file <file>`.
   It ends with `READY-FOR-ADVERSARY` and a `STATE.json`, or with exactly one stop file. A stop file is a
   good result for a first pass: read it and report it.
6. **Rerun the two gates signed in.** The Fixer ran them signed out, where `gh` reads nothing:

   ```sh
   python3 -I gates/prepost_check.py --worktree <worktree> --title-file <item>/pr-title.txt --body-file <item>/pr-body.md
   python3 -I gates/presync_check.py --worktree <worktree> --state <item>/STATE.json
   ```

7. **The three checks.** Start three fresh agents on the exact head in `STATE.json`:
   [the Adversary](../agents/adversary.md), [the Reviewer](../agents/reviewer.md) and
   [the Maintainer's-reviewer pass](../agents/maintainer-pass.md). Each is started as
   `run-role independent-reviewer` with its own `--id`. Each writes a report whose first two lines a script
   reads.
8. **A block.** The Coordinator merges the three reports into one `REMEDY-<k>.md`, one remedy per blocked
   sentence or test row, and starts a fresh [Repair](../agents/repair.md). Any new commit re-runs all three
   checks together. A round that blocks on as many findings as the last one stops with `STALLED.md` for the
   owner.
9. **The publisher's dry run, and stop.** The publisher refuses a folder that holds a stop file, and it refuses
   a line starting `VERDICT:` or the harm-class patterns in the title, the body or the commit messages. The
   Coordinator still takes a second look at both first, because the script sees a stop file only under its exact
   name and a class only in its plain forms ([the exact commands](../agents/coordinator.md#publishing)). Then:

   ```sh
   python3 -I publisher/new_pr.py "$ROOT/state/runs/<run id>/items/<id>" --gates-20261104
   ```

   Without `--go` it runs every gate, prints the plan and pushes nothing. `REFUSED: <reason>` is a finding for
   a Repair, not something to edit around. The fix is now in the state called Ready: a local branch with all
   three checks clear on its head.

   **Off in this pass:** `--go` (push and open the pull request), `--ci` (wait for the maintainer's CI and write
   the ready line to `outbox.txt`), and sending the ready line. They need the owner's go for the run, which
   nothing in the scripts ties to `--go`. The Coordinator holds that rule.
10. **Close.** Collect the papercuts (`python3 -I gates/papercuts.py "$ROOT/state/runs/<run id>"`), finish
    `MANIFEST.json` with the end state and what is left, reply to the Coach's open items
    (`python3 scripts/coach/items.py open coordinator`), then:

    ```sh
    python3 scripts/coordinator/session.py pass-done <run id>
    python3 scripts/coach/watch.py end coordinator --id <run id>
    ```

    A run in which any role did not finish closes as `partial`. Partial is never clean.

## 7. What a good first pass looks like

- The owner's words are in `state/owner-talk.jsonl`, and `session.py status` shows the mode and the scope.
- The probe's log shows a signed-out role, and no role log shows a `gh` write or a `git push`.
- One item folder holds a sealed witness, a class in `SOURCE.md`, and either a stop file or a head that the
  three checks cleared and the publisher's dry run accepted.
- Nothing was pushed or posted: no new branch on the fork, no new pull request, no comment.
- `MANIFEST.json` says what ran, what stopped and what is left, and the report to the owner gives usage as turns
  and wall time per role and model.

Zero items is also a valid first pass, as long as every role ran to its end and the manifest says what was
looked at.

## 8. What this pass did not exercise

Publishing, the ready line, send-backs, outcomes, the weekly high-harm list and the 30-day held check. They are in
[process.md, section 4.7](process.md#47-publish-and-follow-up) and in the Coordinator prompt. No script in this
kit pushes a repair to an open pull request, nothing ties `--go` to the owner's recorded word, and the check for
a `VERDICT:` line or a harm class does not read the diff's own text. Read [enforced.md](enforced.md) before the
first run with publishing on.

## 9. What to read next

1. [process.md](process.md): the whole loop on one page.
2. [enforced.md](enforced.md): which rules a script holds, which are only asked, and what is not built.
3. [agents/coordinator.md](../agents/coordinator.md), then [agents/README.md](../agents/README.md) and the
   prompt of each role you will start.
4. [ledger/HARM-RUBRIC.md](../ledger/HARM-RUBRIC.md): how the class is set, and why it stays private.
5. [gates/GATES.md](../gates/GATES.md): every script that can refuse a publish, with its test.
6. [security-findings.md](security-findings.md): the private route.
7. [evidence/lessons/](../evidence/lessons/REPORT.md): why the rules are what they are.
