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
- Node at the major version the roadmap repo's CI uses (22 today), OpenSSL 3 first on `PATH`, and the
  `gitleaks` secret scanner in two places: on `PATH` for preflight, and under `$ROOT/tools/gitleaks/` for the
  publisher (section 2 says how).
- An agent command line that takes a prompt as its last argument and can run shell commands.
- Two agent seats that are different agents: one for the Coordinator, one for the Coach.

The app this loop works on gives people a prevention plan and stores health records. Use synthetic values only,
everywhere. Never point any step at a live service or a real account.

### A repo the kit was not written for

The prompts, the gates and [repo-guide.md](repo-guide.md) are written for DrBradStanfield/roadmap. Before the
loop runs on any other repo, write a short repo profile first. For the roadmap repo the profile is
[repo-guide.md](repo-guide.md): use it as the model (the lanes, the bar a change must clear, how to test, how
the maintainer reviews, what he wants to receive). The Coordinator names the profile in every role's prompt
file, and says in the manifest's limits which gates do not fit that repo.
Why: the rule comes from the one run on a repo the kit was not written for
([trial-static-site.md](trial-static-site.md), "Write a repo profile first"), and it is still right: much of
what the prompts take for granted is roadmap-specific.

## 2. Folders

Pick one working root, called `$ROOT` here, outside every repository. The gate scripts refuse a path outside
`$ROOT`, `$SCRATCH` or the system temp folder, so everything a gate reads has to sit under it.

```
$ROOT/
  repo/                      clone of the roadmap repo: `upstream` is the maintainer's, `origin` is your fork
  worktrees/                 one worktree per item, made by each Fixer
  tools/node22/              the CI's Node, installed so that tools/node22/node_modules/node/bin/node exists
  tools/gitleaks/            the publisher's secret scanner: the binary `gitleaks` and `gitleaks.sha256`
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

### The publisher's secret scanner

The publisher runs its own copy of gitleaks, and it looks in one place only. `gates/gates.py`
(`gitleaks_if_present`) needs all three of these, and refuses when any is missing:

1. the folder `$ROOT/tools/gitleaks/`;
2. the binary at `$ROOT/tools/gitleaks/gitleaks`;
3. the file `$ROOT/tools/gitleaks/gitleaks.sha256`, whose first word is the SHA-256 of that binary, as lower-case
   hex. The gate hashes the binary on every run and compares.

```sh
mkdir -p "$ROOT/tools/gitleaks"
cp "$(command -v gitleaks)" "$ROOT/tools/gitleaks/gitleaks"      # or unpack a release you checked into this folder
(cd "$ROOT/tools/gitleaks" && shasum -a 256 gitleaks > gitleaks.sha256)
"$ROOT/tools/gitleaks/gitleaks" version
```

The gate then runs that binary in the fix's worktree with the roadmap repo's own `.gitleaks.toml`.

What a missing install looks like. The dry run in section 6 ends with

```
gitleaks: binary or gitleaks.sha256 missing in <root>/tools/gitleaks; reinstall it (see SOURCE.txt) before pushing
REFUSED: local gitleaks flags this tree
```

or, when the binary changed after the hash was written, `gitleaks: binary hash does not match gitleaks.sha256;
refusing to trust it` above the same `REFUSED:` line. Neither is a secret in the fix. The `REFUSED:` line is the
same one a real hit prints, so read the line above it. A real hit has no `gitleaks:` line above it. The
`SOURCE.txt` it names is a note of the first install and is not in this kit: this section replaces it.

`loop.py preflight` does not check this folder. It runs the `gitleaks` on `PATH` (or `GITLEAKS_BIN`), which the
publisher never uses. So check the folder by hand before the first dry run.
Why: without it the publisher refuses every folder, and the refusal reads like a secret was found.

## 3. Settings

There are two places, and both are needed.

**`loop.env`** in the kit root holds the loop settings. Every script under `scripts/` reads it, so roles, the
Coach and scheduled jobs get the same values. It is git-ignored, it refuses a key it does not know, and it
refuses anything that looks like a secret. A variable already set in the environment wins over the file.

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
| `ROOT`, `SCRATCH` | The working root and the scratch folder, written out in full |
| `AGENT_NAME` | The name for the PR's "Prepared by" line |
| `PUBLISH_LEDGER_DIR` | `$ROOT/state/publish`, written out in full |
| `LEDGER_STATE` | Optional. Where the problem ledger lives. Unset, it is `$ROOT/local-audits/problem-ledger` |

The other keys in `loop.env.example` belong to the v0.3.1 loop and its Open Code Review pipeline. Leave them
unset for this pass.

**The environment.** `loop.env` accepts `ROOT`, `SCRATCH`, `AGENT_NAME`, `PUBLISH_LEDGER_DIR` and `LEDGER_STATE`,
and `loop.py run-role` hands them to every role. But the scripts under `gates/`, `publisher/` and `ledger/` do
not load `loop.env` themselves: they read the environment only. So in the shell the Coordinator runs those
scripts from, export the same values by hand:

```sh
export GH_FORK_OWNER=<the GitHub login that owns the fork>
export ROOT=<the working root>  SCRATCH=<the scratch folder>
export AGENT_NAME=<the name for the PR's "Prepared by" line>
export PUBLISH_LEDGER_DIR="$ROOT/state/publish"
export NODE22_BIN="$ROOT/tools/node22/node_modules/node/bin/node"
```

What each does when it is missing from that shell:

- `GH_FORK_OWNER`: the gates, the publisher and the ledger fall back to the first install's login. With
  publishing on, the publisher would push the branch to your fork and then open and read back the pull request
  under the wrong head owner. This pass never publishes, but export it now so the habit is there.
- `ROOT`: the scripts fall back to the first install's folder under the home folder, and refuse your paths.
- `SCRATCH`: a path in your scratch folder is refused.
- `AGENT_NAME`: the text gate fails closed.
- `PUBLISH_LEDGER_DIR`: the publisher writes its ledger and `outbox.txt` beside its own script, inside the kit.
- `NODE22_BIN` is read by `gates/timeshift/timeshift.py` only. It is not a `loop.env` key. Unset, the script
  uses the `node` on `PATH`.

`loop.env` still refuses two older names, `ROADMAP_CONTRIB` and `NODE22_BIN`. `ledger.py` reads
`ROADMAP_CONTRIB` from the environment when it is set and uses `ROOT` when it is not, so you do not need it.

Whose pull requests the ledger follows is `LEDGER_AUTHOR` when set, else `GH_FORK_OWNER`. Both are read from
the environment.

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
- Preflight's gitleaks check is the one on `PATH`. The publisher's copy under `$ROOT/tools/gitleaks/` is
  checked by hand: `shasum -a 256 "$ROOT/tools/gitleaks/gitleaks"` must print the hash that is in
  `gitleaks.sha256` beside it (section 2).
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
   python3 scripts/loop.py run-role mapper --run <run id> --id isolation-probe --prompt-file <file>
   cat "$ROOT/state/runs/<run id>/logs/mapper-isolation-probe.log"
   ```

   It passes when `gh` is not signed in, `GH_CONFIG_DIR` is set, and the push is refused. If the role is signed
   in, start no role. The usual cause is an agent runtime that runs its tool commands through another process,
   one that still holds your sign-in. Use a runtime whose shell is a child of the role process, change
   `ROLE_CMD`, and probe again.
   **By hand:** the probe is asked of the Coordinator. No script runs it or checks that it ran. The probe is
   started under the role name `mapper` only because the launcher needs a role name it accepts: every role gets
   the same environment.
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

Keep it to one area and, if you can, one item. Every role below is its own fresh agent, started through the
launcher with a prompt file that names the role's prompt and fills in the placeholders:

```sh
python3 scripts/loop.py run-role <role> --run <run id> --prompt-file <file> [--id ID] [--cwd DIR]
```

`<role>` is one of `mapper`, `hunter`, `decider`, `rater`, `fixer`, `adversary`, `reviewer`, `maintainer-pass`,
`repair`, `question`, `sweep`. `--run` records the start in `runs/<run id>/dispatch.json` and the role's output
in `runs/<run id>/logs/<role>-<id>.log`. `--id` names the start, and is the role name when left out. For a
Hunter the id is `<method>-<area>`, lower case with hyphens, and it decides where the output lands:
`runs/<run id>/hunt/<method>-<area>/`
([the full table](../agents/coordinator.md#starting-a-role)). Roles run signed out of GitHub.

| Stage | What exists today | By hand, because its script is not built |
|---|---|---|
| 2 Map | The stage is described in [process.md](process.md#42-map) | The safe-list script. Build the safe list from the maintainer's refactor ledger and the open pull requests, and write the shapes, harm reach and coverage table into `runs/<run id>/map/` |
| 3 Hunt | `loop.py run-role hunter --id <method>-<area>`: a private output folder per Hunter, moved to `runs/<run id>/hunt/<method>-<area>/` when it exits | Nothing, but a Hunter run that did not finish is never a clean scan, and only the Coordinator's record says so |
| 4 Prove | The Decider prompt; the witness and control files | The sealed-proof rerun script. The Fixer and each checker rerun the witness, and the Coordinator checks their logs show it. The Decider writes each proved item's folder itself (`runs/<run id>/items/<id>/` with `SOURCE.md` and `witness/`): nobody copies it |
| 5 Class and route | `python3 ledger/ledger.py rate-source <item folder>`: two fresh raters, the higher class on a split. It needs one vendor's command line | Without that command line, the two raters and the `Harm:` lines ([the Coordinator's fallback](../agents/coordinator.md#raters-without-the-script)). The private check. Read each item against the private test in [process.md](process.md#45-class-and-route) before any route. When unsure, it is private |
| 6 Fix and check | The Fixer, the three checkers and Repair prompts; `gates/prepost_check.py`, `presync_check.py`, `surfaces.py`, `netloc.py`, `timeshift/timeshift.py` | The GitHub reads a signed-out role needs, which the text gate also reads (`prepost_check.py --github-dir`). The remedy that merges three reports into one. Both are the Coordinator's |
| 7 Publish | `python3 -I publisher/new_pr.py <item folder> --gates-20261104` as a dry run | In this pass, everything after the dry run is off. See below |
| 8 Learn | The Coach, started by the watch | Counting why rounds blocked. The Coordinator keeps the counts as they happen |

The steps, in order:

1. **Map and Hunt.** Save the Mapper's reads first: the open pull requests, and one read for each pull request
   the maintainer's refactor ledger cites ([the commands](../agents/coordinator.md#github-reads-for-signed-out-roles)).
   Create the four loop-memory files if they are missing
   ([step 2 of the Coordinator prompt](../agents/coordinator.md#steps)). Start a Mapper
   ([agents/mapper.md](../agents/mapper.md)), then one Hunter ([agents/hunter.md](../agents/hunter.md)) with
   one method card on the area: `run-role hunter --run <run id> --id <method>-<area> --prompt-file <file>`.
   Its output is in `runs/<run id>/hunt/<method>-<area>/`. Record each run's status. If it errored, timed out
   or was cut off, the area has not been looked at.
2. **Prove.** Start the Decider on the candidates. It keeps only what has a witness that fails on the pin for
   the claimed reason and a control that passes, and it records who wrote the expectation the witness checks.
   A finding in sign-in, tokens, keys or one person's data reaching another leaves the public path here and
   goes by the private route ([security-findings.md](security-findings.md)).
3. **Class.** `python3 ledger/ledger.py rate-source "$ROOT/state/runs/<run id>/items/<id>"`. It writes `Harm:` and
   `Why:` at the top of `SOURCE.md`. It starts its raters with one vendor's command line (`claude`). Without
   that tool the Coordinator starts two Rater roles through the launcher, on two different models, and writes
   the two lines itself: the steps are in
   [the Coordinator prompt, "Raters without the script"](../agents/coordinator.md#raters-without-the-script).
   The Coordinator is the only writer of the `Harm:` line. The class is private. It never goes into a pull
   request, an issue or a message.
4. **Save the GitHub reads.** Before the Fixer starts, the Coordinator saves the open pull requests, the diff
   of each that touches the story file, and the maintainer's `claude/*` branches with their story diffs into
   `runs/<run id>/github/`, and names that folder in the Fixer's prompt file
   ([the commands](../agents/coordinator.md#github-reads-for-signed-out-roles)). The Fixer, the Reviewer and
   the Repair run the text gate against that folder. Create an empty `runs/<run id>/AC-CLAIMS.md`.
   **By hand,** and new in v0.9.
5. **Fix.** Start one Fixer on the item ([agents/fixer.md](../agents/fixer.md)):
   `python3 scripts/loop.py run-role fixer --run <run id> --id fix-<item id> --prompt-file <file>`.
   It ends with `READY-FOR-ADVERSARY` and a `STATE.json`, or with exactly one stop file. A stop file is a
   good result for a first pass: read it and report it. The Fixer ran the text gate signed out, against the
   saved reads: `prepost_check.py ... --github-dir <run folder>/github`. Its `prepost-check.log` must end with
   a line that starts `prepost_check:` and says `0 FAIL`. A log without that line is a run that could not
   run. It is never zero FAIL.
6. **Run the presync gate signed in.** The Coordinator, in its own shell:

   ```sh
   python3 -I gates/presync_check.py --worktree <worktree> --state <item>/STATE.json
   ```

   The text gate gets its signed-in run in step 9, right before the publisher.

7. **The three checks.** Start three fresh agents on the exact head in `STATE.json`:
   [the Adversary](../agents/adversary.md), [the Reviewer](../agents/reviewer.md) and
   [the Maintainer's-reviewer pass](../agents/maintainer-pass.md). They are started as `run-role adversary`,
   `run-role reviewer` and `run-role maintainer-pass`, each with `--run <run id>` and its own `--id`. Each
   writes a report whose first two lines a script reads.
8. **A block.** The Coordinator merges the three reports into one `REMEDY-<k>.md`, one remedy per blocked
   sentence or test row, and starts a fresh [Repair](../agents/repair.md). Any new commit re-runs all three
   checks together. A round that blocks on as many findings as the last one stops with `STALLED.md` for the
   owner. What may start a Repair is a closed list
   ([the Coordinator prompt](../agents/coordinator.md#what-starts-a-repair)).
9. **The publisher's dry run, and stop.** The publisher refuses a folder that holds a stop file, and it refuses
   a line starting `VERDICT:` or the harm-class patterns in the title, the body or the commit messages. The
   Coordinator still takes a second look at both first, because the script sees a stop file only under its exact
   name and a class only in its plain forms ([the exact commands](../agents/coordinator.md#publishing)). Then,
   from a shell with the five exports of section 3, the text gate once more signed in (no `--github-dir`),
   and the dry run:

   ```sh
   python3 -I gates/prepost_check.py --worktree <worktree> --title-file <item>/pr-title.txt --body-file <item>/pr-body.md
   python3 -I publisher/new_pr.py "$ROOT/state/runs/<run id>/items/<id>" --gates-20261104
   ```

   Without `--go` the publisher runs every gate, prints the plan and pushes nothing. `REFUSED: <reason>` that
   names the fix's own text or tree is a finding for a Repair, not something to edit around. A refusal that
   names the setup is yours to fix: `REFUSED: local gitleaks flags this tree` under a `gitleaks: ... missing`
   line is the scanner install of section 2, and `REFUSED: called without --gates-20261104` means the flag is
   missing from the command (its text about a driver is from the earlier pipeline). The fix is now in the
   state called Ready: a local branch with all three checks clear on its head.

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
kit pushes a repair to an open pull request or watches its CI, nothing ties `--go` to the owner's recorded
word, and the check for a `VERDICT:` line or a harm class does not read the diff's own text. The ledger holds
one row per issue or pull request on the maintainer's repo, so it stays empty of this pass's item until
something is published. Read [enforced.md](enforced.md) before the first run with publishing on.

## 9. What to read next

1. [process.md](process.md): the whole loop on one page.
2. [enforced.md](enforced.md): which rules a script holds, which are only asked, and what is not built.
3. [agents/coordinator.md](../agents/coordinator.md), then [agents/README.md](../agents/README.md) and the
   prompt of each role you will start.
4. [ledger/HARM-RUBRIC.md](../ledger/HARM-RUBRIC.md): how the class is set, and why it stays private.
5. [gates/GATES.md](../gates/GATES.md): every script that can refuse a publish, with its test.
6. [security-findings.md](security-findings.md): the private route.
7. [evidence/lessons/](../evidence/lessons/REPORT.md): why the rules are what they are.
