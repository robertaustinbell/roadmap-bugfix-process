# First run

For someone picking this kit up cold: the maintainer's agent, or anyone's. It takes you from a fresh clone to one
small manual pass with publishing off. Nothing on this page pushes, posts or opens a pull request.

> **Draft on a branch.** This page serves the v0.9 loop in [process.md](process.md). It has been followed once,
> in the 2026-12-01 dry run on a static site, with publishing off. No run has used it on the roadmap repository.
> The pinned release is still the v0.3.1 tag. Several steps have no script yet. Each one is marked **By hand** below, with what to do instead.
> The full list is in [enforced.md](enforced.md).

Who does what: a person (the owner) starts the loop in their own words. An agent (the Coordinator) follows
[agents/coordinator.md](../agents/coordinator.md) and starts every other role as a fresh agent. The agent runs the
commands on this page; the owner answers its questions.

The owner is whoever starts and stops the loop on this machine. To make an agent the Coordinator, open it with
a shell on the machine that holds the kit and say, in your own words, what to work on and that it is to read and
follow `agents/coordinator.md`. With Claude Code that is one session started in the kit's folder. The Claude
desktop app can hold the seat too, with limits ([launchers/README.md](../launchers/README.md#with-the-claude-desktop-app)).
Nothing on this page needs a scheduler, a message channel, a second vendor's model, or any skill, wrapper or
state from the machine the kit was written on. Where a later page names one of those, it says what to do
without it, and [Running it as the maintainer](#running-it-as-the-maintainer) lists them.

## Which pages a first run needs

Read these, in this order. Nothing else is needed for a first pass with publishing off.

1. This page.
2. [process.md](process.md), in full.
3. [repo-profile.md](repo-profile.md): the file the Coordinator writes before any role starts.
4. [enforced.md](enforced.md): which rules a script holds and which are only asked.
5. [agents/coordinator.md](../agents/coordinator.md), then the prompt of each role as it is started:
   the Mapper, the Hunter with one method card, the Decider, the Fixer, the three checkers with
   [checker-common.md](../agents/checker-common.md), and the Repair.
6. [ledger/HARM-RUBRIC.md](../ledger/HARM-RUBRIC.md) and the first rule of
   [security-findings.md](security-findings.md).

Reference for later stages. A first pass does not need these, and none of them is to be deleted:

| Page or folder | Needed when |
|---|---|
| [agents/coordinator-publish.md](../agents/coordinator-publish.md), past its points 2 to 4 | Publishing is on, or a pull request is already open |
| [coordination-with-brads-agent.md](coordination-with-brads-agent.md), the rest of [security-findings.md](security-findings.md) | Anything reaches the maintainer's side |
| [agents/question.md](../agents/question.md), [agents/sweep.md](../agents/sweep.md) | An item is routed `question`; a run has published something |
| [agents/rater.md](../agents/rater.md) | `ledger.py rate-source` cannot run on this machine |
| The ledger's `refresh`, `held`, `trend` and the weekly report | Something is published |
| [repo-guide.md](repo-guide.md), [code-standard.md](code-standard.md), [repo-triage-notes.md](repo-triage-notes.md) | The run is on the roadmap repository. Elsewhere the repo profile stands in |
| [scorecard-and-test-set.md](scorecard-and-test-set.md), `evidence/`, `data/` | Learn, and before a prompt or model change is adopted |
| `docs/v0.3.1/`, `agents/v0.3.1/`, `agents/finders/`, `schedules/`, `skills/`, `diagrams/` | The v0.3.1 loop, and history. `agents/finders/` only through the checklist-audit card |
| About 30 of the 40 keys in `loop.env.example` | The v0.3.1 loop. Section 3 lists the ones v0.9 reads |

Why: in the 2026-12-01 dry run on a static site the Coordinator never opened any page in the second list, and
could not tell that from the kit beforehand.

## Running it as the maintainer

For the maintainer of the repository, or his agent, running the loop on his own repository. He is then both
the owner and the maintainer of these pages. No rule is removed, and no check is merged into another. No run
has been done this way yet.

**Before anything else: the loop's GitHub account is not your own.** Preflight refuses an account that can
write to the repository (`MISSING: the account can write to ...`), and the publisher reads each pull request
back and expects the fork account as its author. Your own account can merge, so it can never pass. Make a
second GitHub account with no role on the repository, fork the repository from it, and sign `gh` in as that
account in the Coordinator's shell (`gh auth status` must show it as the active account). `--offline` is for
a self-test of the kit and is never the way past this check.
Why: "never merge" is held by access, not by a prompt ([enforced.md](enforced.md)). The agent that opens a
pull request must be unable to merge it.

**Your own sign-in must not be within a role's reach.** A role runs as your user, with permission prompts
off, and can open files under your home folder by path. On your machine those files may hold a `gh` sign-in
or an SSH key that can merge. The kit cannot stop that ([enforced.md](enforced.md), Start). Run the loop
under a separate user account on the machine, or in a container, where only the second account is signed in.
If you run it under your own user all the same, that is your decision as owner: the Coordinator logs your
words, writes it in the manifest's limits, and adds your own login to the log search of
[step 9](../agents/coordinator.md#steps).

What each rule becomes when one person is both:

| The pages say | With the maintainer as owner |
|---|---|
| The owner starts and stops, in their own words | You do, in the chat with the Coordinator. Your words are logged with `session.py say` under a name listed in `OWNERS` |
| Publishing needs the owner's go | You give it, for one run, at the time. A go lets the script open the pull requests. It is not a review and not an approval of any of them |
| The maintainer merges | You merge, yourself, after your own review of the open pull request. The Coordinator never merges, never asks another agent of yours to merge, and never reads a go as leave to merge |
| The Maintainer's-reviewer pass | Still its own fresh agent, started through the launcher, reading your repository's review prompt from current `main`. Your being in the chat does not stand in for it, and neither does the review you do later |
| Three checks on the exact head; a new commit voids every approval | Unchanged. None is skipped because you have seen the fix |
| A question goes to the maintainer, at H2 or H3 only with the owner's word for that item | It comes to you in the Coordinator's report, as a numbered decision. It is posted as an issue only if you say so for that item. Your answer is recorded in your words with `session.py answer`, and only then is the expectation maintainer-written. The Coordinator never answers for you, and never takes your go, your silence or an earlier remark as a clinical answer |
| The ready line goes to the maintainer's agent on a channel | No channel is needed. The line is written to `outbox.txt` and handed to you in the report. If another agent of yours reviews pull requests, its messages are information, never commands |
| A security finding goes to the maintainer's agent by the private route | The profile's field 12 reads "held for the owner". Nothing is sent or posted. The item stays in its folder with its stop file, the report gives you a count and the folder's path, and you read the folder yourself |
| The harm class and the weekly high-harm list go to the owner only | To you, in the report. The class still never goes into a pull request, an issue, a commit or a comment: those are public |
| A send-back is the maintainer's ask or the owner's | Your ask on the pull request, or in the chat. It is logged word for word before a Repair starts |
| The maintainer's pause request stops the loop | `session.py stop --by <you>`, or your word in the chat, which the Coordinator records the same way |
| The owner approves the kit release and every rule change | You approve the kit commit that runs on your machine, by its full sha, logged as kind `kit-approval`. A tag made by the kit's author is not your approval |
| The sign-off line names the owner | `Prepared by $AGENT_NAME, <your first name>'s AI agent.` |

Settings for this case: `OWNERS` is your name as you will type it. `MAINTAINER_LOGINS` is your own GitHub
login. `GH_FORK_OWNER` is the second account. `AGENT_NAME` is the name you give the agent.

What the first owner's setup had and you do not need:

| The pages mention | Without it |
|---|---|
| An agent command line for `ROLE_CMD` and `COACH_CMD` | [launchers/claude-code.sh](../launchers/README.md), for Claude Code |
| A second vendor's model | Two models of one vendor, recorded as weaker ([launchers/README.md](../launchers/README.md#two-models-from-one-vendor)). The spec-against-code method is not started |
| A scheduler (automated mode, the weekly list, the ledger refresh, the weekly clock-shift scan) | Use manual mode. Nothing in a first pass is scheduled. After a run with publishing on, run `ledger.py refresh`, `ledger.py held` and `weekly_report.py` by hand when you want the list |
| A message channel (the ready line, a promised delivery, reviews that arrive in chat) | The report to you in the chat is the channel |
| A manager agent on another machine in the Coordinator seat | Not needed. The agent you started is the Coordinator |
| The audit skills, the four finder tools, a shared `fast-check` install, an iPhone simulator | None is needed for a first pass. `--finders ""` at preflight. A role that meets a missing tool says so and never works from memory of it. An item that needs the simulator is put on hold |

*Done when* preflight prints `ready` with `gh` signed in as the second account, the manifest's `limits` say
which user account the roles run under and that one vendor's models are used, and the first plan the
Coordinator shows you says both.

## 1. What you need

| What | With publishing off | On a repository other than the roadmap |
|---|---|---|
| A shell, `git`, Python 3.9 or later | Needed | Needed |
| The kit as a git checkout at the release the owner approved | Needed. `scripts/check_kit.py` lists the kit's files with git. In a plain copy it prints one plain line saying the kit must be a git checkout and exits 2. A plain copy is not a supported way to run: clone the kit | Needed |
| An agent command line that takes a prompt as its last argument and can run shell commands. For Claude Code the kit has one: [launchers/claude-code.sh](../launchers/README.md). It needs the `claude` command installed and signed in (`claude --version`, `claude auth status`) | Needed | Needed |
| Two agent seats that are different agents: one for the Coordinator, one for the Coach. With one vendor: two separate processes with separate contexts, on two models where the sign-in offers two. The Coordinator is the session you talk to, and the Coach is started by the watch from `COACH_CMD` | Needed | Needed |
| `gh` signed in as an account that owns a fork of the maintainer's repo and has no write role on it. The maintainer's own account cannot be that account ([Running it as the maintainer](#running-it-as-the-maintainer)) | Needed for the saved GitHub reads and for preflight to print `ready` | Only where the repository has a remote on GitHub. With none, nothing is read and nobody signs in |
| Node at the major version the roadmap repo's CI uses (22 today), OpenSSL 3 first on `PATH`. Check with `openssl version`: it must start `OpenSSL 3`. macOS ships another library under that name, so install OpenSSL 3 with your package manager and put the folder that holds its `openssl` in `EXTRA_PATH` | Needed on the roadmap repository | No. The repo profile names the runtime this repository's tests need |
| The `gitleaks` secret scanner on `PATH` (for preflight) and under `$ROOT/tools/gitleaks/` (for the publisher; section 2 says how). Install it with your package manager, or unpack a release from the gitleaks project's own releases page after checking its published checksum. `gitleaks version` must answer | Needed for the publisher's dry run | Needed for the publisher's dry run |
| `shasum`, for the hash checks on these pages. Where a Linux machine has no `shasum`, `sha256sum <file>` prints the same line as `shasum -a 256 <file>` and `sha256sum -c` checks the same list | Needed | Needed |

The app this loop works on gives people a prevention plan and stores health records. Use synthetic values only,
everywhere. Never point any step at a live service or a real account.

### Write the repo profile

The prompts and the gates were written on DrBradStanfield/roadmap. Every repository fact a role needs is read
from one file, `runs/<run id>/REPO-PROFILE.md`. The Coordinator writes it at Start, right after the pin and
before the first role, for every repository, the roadmap included (section 5, step 4). It names the profile in
every role's prompt file. The full template, the rules and a filled profile for the roadmap repository are in
[repo-profile.md](repo-profile.md). The fields, one line each:

```
 1 Clone and worktrees        the clone's path; the command that cuts a worktree
 2 Base and remote            BASE_REF; a remote or NO_FETCH=1; UPSTREAM_REPO; whether GitHub reads exist
 3 Expected behaviour         STORY_FILE or none; then spec pages, design pages, tests' intent, owner's answers
 4 A new requirement          how it is recorded; with no story file, the spec line or test intent, no invented id
 5 Tests                      one small test; the full local check; type checks; environment; what never to run
 6 Harness self-test          the recipe
 7 Review contract            the maintainer's review prompt and format, or the owner's rule pages
 8 Safe list                  the refactor ledger, or every tracked production file minus files in flight
 9 Bug-class families         the kit's defaults, a mapping, or a replacement
10 Gates                      which apply; each that does not, with its reason and what stands in
11 Hunting methods            which cards have their tools here
12 Security route             who receives a private finding, or "held for the owner"
13 People and harm            what a person sees; what counts as high harm here
14 Never do                   the repository's own list
```

A profile never loosens [process.md, section 3](process.md#3-rules-that-never-change).
Why: in the 2026-12-01 dry run on a static site the kit said to write a profile "on the model of" a 752-line
page and did not say which facts later roles depend on. Most of that run's 16 workarounds were one of the
fields above.

## 2. Folders

Pick one working root, called `$ROOT` here, outside every repository. The gate scripts refuse a path outside
`$ROOT`, `$SCRATCH` or the system temp folder, so everything a gate reads has to sit under it.

On the roadmap repository the clone is `$ROOT/repo`, and that is what the prompts write. On another
repository the clone may sit elsewhere under `$ROOT`: `WORKDIR` in `loop.env` and field 1 of the repo profile
both name it, and wherever a page writes `$ROOT/repo`, that path is meant.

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

The fork must exist first. Signed in as the fork account: `gh repo fork DrBradStanfield/roadmap --clone=false`.
`<your login>` below is that account, the one `GH_FORK_OWNER` names.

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
| `WORKDIR` | The clone: `$ROOT/repo` on the roadmap repository, written out in full |
| `GH_FORK_OWNER` | The GitHub login that owns the fork |
| `OWNERS` | The names who may start, stop or aim the loop, comma separated. A name here is what you type after `--by` and `--name`. Always set it: unset, two scripts fall back to the first owner's name |
| `MAINTAINER_LOGINS` | The GitHub logins whose actions count as the maintainer's |
| `COACH_CMD` | The command that starts the Coach as a separate agent, for example `<agent cli> "Read and follow <kit path>/agents/coach.md exactly."` With Claude Code: `<kit path>/launchers/claude-code.sh <model> "Read and follow <kit path>/agents/coach.md exactly."`, every path written out in full |
| `ROLE_CMD` | The agent command line for `loop.py run-role`, with a turn budget long enough for a Fixer's gates. With Claude Code: `<kit path>/launchers/claude-code.sh <model>`, written out in full ([launchers/README.md](../launchers/README.md)). That launcher sets no turn limit, so the Coordinator's wall-time cap is the budget. Give the command as a full path: a role started with `--cwd` does not find a relative one |
| `ROLE_PASS` | Optional. Names (not values) of variables the agent command needs for its own model login. Never a GitHub or SSH variable. With Claude Code signed in through `claude auth login`, leave it unset. With an API key: `ANTHROPIC_API_KEY`. A name that ends in `TOKEN` is refused, a model login included ([enforced.md](enforced.md), not built) |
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

**The repository settings.** Five more settings tell the gate scripts and the publisher which repository they
are on. They are read from the environment. The repo profile states each value. Export them in the same shell
before a gate or publisher run, and leave one unset only where the profile's value is the default:

| Setting | Default | Meaning |
|---|---|---|
| `BASE_REF` | `upstream/main` | The ref a fix is cut from and compared with |
| `NO_FETCH` | unset | `NO_FETCH=1`: the repository has no remote. Nothing is fetched, and the publisher's dry run runs every gate and says the push step is not available |
| `STORY_FILE` | `docs/user-stories.md` | The story file. The word `none` means there is none, and each story-id check prints an `N/A:` line |
| `SCANNER_TESTS` | the scripts' own default | The repo-wide scanner tests. `none` means there are none |
| `UPSTREAM_REPO` | `DrBradStanfield/roadmap` | The maintainer's repository on GitHub |

A check that does not apply prints a line that starts `N/A:` with its reason, and the summary line counts it.
An N/A is never silent and never a pass anyone can claim: a log is good when it shows zero FAIL and every
`N/A:` line is one the profile lists. The rest is in [gates/GATES.md](../gates/GATES.md), section "On another
repository".

What each of the first group does when it is missing from that shell:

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
| `python3 scripts/check_kit.py` | `0 problem(s)` | The kit's pages, links and required rules are intact. It needs a git checkout: in a plain copy it prints one plain line saying the kit must be a git checkout and exits 2 |
| `python3 -m unittest discover -s tests` | `OK` | The kit's own scripts behave as their tests say. Several of these tests need the git checkout too |
| `python3 scripts/loopenv.py check` | `ok` | `loop.env` is valid and every required key is set |
| `python3 scripts/loop.py preflight --finders ""` | `ready` | Settings, remotes, Node, dependencies, OpenSSL, gitleaks, the agent commands, and that the signed-in account is the fork owner with no write role on the maintainer's repo. `--offline` skips the GitHub sign-in, role and open-PR checks |
| `python3 scripts/loop.py reconcile` | `every open PR is known to this state folder` | No open pull request from the fork account is unknown to this state folder |
| `python3 -I gates/test_prepost_check.py` and `python3 -I gates/test_presync_check.py` | `OK` | The publish gates fire on their seeded inputs |
| `python3 gates/run_mutants.py` | Every row killed | Each blocking gate check, once deleted, makes its test fail. This is the "can it fail" proof for the gates |

Notes:

- **Run the kit's own tests in a shell without the run's exports.** Open a fresh shell for the three test
  rows above (`unittest discover`, the two `gates/test_*.py` files and `run_mutants.py`), with none of the
  exports of section 3 in it, `AGENT_NAME` above all. The tests expect their own defaults.
  Why: in the 2026-12-01 dry run on a static site, with `AGENT_NAME` exported as section 3 says,
  `gates/test_prepost_check.py` showed 88 failures and `run_mutants.py` 60. Without it: 67 tests OK, and 53
  mutants killed with none surviving. The failures said nothing about the gates.
- **A repository with no remote.** Preflight checks the clone's remotes, the GitHub account and the tools of
  the roadmap repository's CI, so there it cannot print `ready`, with `--offline` or without. `reconcile` has
  no pull requests to list. That is expected. The Coordinator goes on only when publishing is off for the run,
  every problem left is one the repo profile explains, and the owner has seen the whole list (or, on an
  approval given in advance, the list is in `QUESTIONS-FOR-OWNER.md`). Each problem goes into the manifest's
  limits. A preflight that knows the profile is on the not-built list in [enforced.md](enforced.md).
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

Stop on any other failure and give the owner the whole list at once. Nothing on this page lets a
Coordinator go past a failure of the kit check, the settings check, the gate tests or the mutants.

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

   **A start approved in advance.** Where the owner approved the run beforehand and is not present, the
   Coordinator logs the approving words exactly as given, and who relayed them, and uses those words alone as
   `--request`. A plan someone else wrote is logged as a proposal, never as the owner's words. The manifest
   says the session started on a relayed approval. Each question the Coordinator would have asked goes into
   `$STATE_DIR/QUESTIONS-FOR-OWNER.md` with the path it took. Publishing still needs the owner's own go at the
   time ([the rule](../agents/coordinator.md#steps)).
3. **Pin.** With a remote: `git -C "$ROOT/repo" fetch upstream`, and record
   `git -C "$ROOT/repo" rev-parse upstream/main` as the run's pin. With no remote: fetch nothing, and record
   the commit the base ref names in the clone. Make `$STATE_DIR/runs/<run id>/` and write the first
   `MANIFEST.json` there.
   **By hand:** no script writes the manifest. Its fields are in the
   [Coordinator prompt](../agents/coordinator.md#manifestjson).
4. **Write the repo profile.** `runs/<run id>/REPO-PROFILE.md`, from the template in
   [repo-profile.md](repo-profile.md), every field filled from the repository at the pin or from the owner's
   answers ([section 1](#write-the-repo-profile)). No role starts before it exists. **By hand:** no script
   writes or checks it.
5. **The isolation probe.** Before the first role of the run, prove that a role cannot reach GitHub signed in.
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

   Where the clone has no `origin` remote, line 3 fails for want of a remote and proves nothing. Push to a
   GitHub URL instead: `git -C <clone> push --dry-run https://github.com/example/isolation-probe-never-pushed
   HEAD:refs/heads/isolation-probe-never-pushed`. The launcher rewrites a push to GitHub, so the refusal names
   `push-disabled-by-loop.invalid`.

   It passes when `gh` is not signed in, `GH_CONFIG_DIR` is set, and the push is refused. If the role is signed
   in, start no role. The usual cause is an agent runtime that runs its tool commands through another process,
   one that still holds your sign-in. Use a runtime whose shell is a child of the role process, change
   `ROLE_CMD`, and probe again. With [launchers/claude-code.sh](../launchers/README.md) also read the `tools`
   line of the log: it must name only shell and file tools.
   **By hand:** the probe is asked of the Coordinator. No script runs it or checks that it ran. The probe is
   started under the role name `mapper` only because the launcher needs a role name it accepts: every role gets
   the same environment.
6. **Harness self-test.** In a throwaway worktree cut from the pin, run the recipe in the profile's field 6.
   On the roadmap repository: `npm ci --ignore-scripts --no-audit --no-fund` and one small existing test,
   `node node_modules/vitest/vitest.mjs run <one test file> --maxWorkers=2`, with `TZ=UTC` and `NODE_ENV`
   unset. It passes with dependencies resolving from inside that copy. **By hand:** no script does this.
7. **Every other instrument shows it can fail.** For each tool this pass will use beyond the publish gates, run
   it once on a planted violation and once on a clean input, and write both results down. A tool that cannot
   fail is dropped from the pass and named in the manifest's limits. **By hand.**

*Done when* preflight printed `ready` (or the no-remote case of section 4 is recorded), the profile is written,
the probe is signed out, and the plan names the area, the method, the budget and what is left out.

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
| 2 Map | The stage is described in [process.md](process.md#42-map) | The safe-list script. Build the safe list by the rule in the profile's field 8 (on the roadmap repository: the maintainer's refactor ledger and the open pull requests), and write the shapes, harm reach, coverage table and lead file into `runs/<run id>/map/` |
| 3 Hunt | `loop.py run-role hunter --id <method>-<area>`: a private output folder per Hunter, moved to `runs/<run id>/hunt/<method>-<area>/` when it exits | The Hunter's task file: the Coordinator names the leads, the trigger, the lens or lenses, the tools and the budget ([the slots](../agents/coordinator.md#the-hunters-task-file)). Counting the Mapper's leads in and resolved. And a Hunter run that did not finish is never a clean scan: only the Coordinator's record says so |
| 4 Prove | The Decider prompt; the witness and control files | The sealed-proof rerun script. The Fixer and each checker rerun the witness, and the Coordinator checks their logs show it. The Decider writes each proved item's folder itself (`runs/<run id>/items/<id>/` with `SOURCE.md` and `witness/`): nobody copies it |
| 5 Class and route | `python3 ledger/ledger.py rate-source <item folder>`: two fresh raters, the higher class on a split. It needs one vendor's command line | Without that command line, the two raters and the `Harm:` lines ([the Coordinator's fallback](../agents/coordinator.md#raters-without-the-script)). The private check. Read each item against the private test in [process.md](process.md#45-class-and-route) before any route. When unsure, it is private |
| 6 Fix and check | The Fixer, the three checkers and Repair prompts; `gates/prepost_check.py`, `presync_check.py`, `surfaces.py`, `netloc.py`, `timeshift/timeshift.py` | The GitHub reads a signed-out role needs, which the text gate also reads (`prepost_check.py --github-dir`). The remedy that merges three reports into one. Checking that every `N/A:` line and every gate marked N/A is one the profile lists. All three are the Coordinator's |
| 7 Publish | `python3 -I publisher/new_pr.py <item folder> --gates-20261104` as a dry run | In this pass, everything after the dry run is off. See below |
| 8 Learn | The Coach, started by the watch | Counting why rounds blocked. The Coordinator keeps the counts as they happen |

The steps, in order:

1. **Map and Hunt.** Save the Mapper's reads first: the open pull requests, and one read for each pull request
   the maintainer's refactor ledger cites ([the commands](../agents/coordinator.md#github-reads-for-signed-out-roles)).
   With no remote there is nothing to read: write `READ-AT.txt` and `NO-REMOTE.md` in `runs/<run id>/github/`.
   Create the four loop-memory files if they are missing
   ([step 2 of the Coordinator prompt](../agents/coordinator.md#steps)). Start a Mapper
   ([agents/mapper.md](../agents/mapper.md)). Give every line of its lead file to a Hunter
   ([Leads](../agents/coordinator.md#leads)). Then start one Hunter ([agents/hunter.md](../agents/hunter.md)) with
   one method card on the area: `run-role hunter --run <run id> --id <method>-<area> --prompt-file <file>`.
   Its prompt file holds every slot the card needs. For a first run pick a card that needs no fixed item and
   whose tools the profile says exist here
   ([the table](../agents/methods/README.md#what-each-card-needs-before-it-can-start)).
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
   a line that starts `prepost_check:` and says `0 FAIL`, and every line that starts `N/A:` must be one the
   profile lists. A log without the summary line is a run that could not run. It is never zero FAIL.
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
   name and a class only in its plain forms ([the exact commands](../agents/coordinator-publish.md#publishing)). Then,
   from a shell with the five exports of section 3 and the profile's repository settings, the text gate once
   more signed in (no `--github-dir`),
   and the dry run:

   ```sh
   python3 -I gates/prepost_check.py --worktree <worktree> --title-file <item>/pr-title.txt --body-file <item>/pr-body.md
   python3 -I publisher/new_pr.py "$ROOT/state/runs/<run id>/items/<id>" --gates-20261104
   ```

   Without `--go` the publisher runs every gate, prints the plan and pushes nothing. `REFUSED: <reason>` that
   names the fix's own text or tree is a finding for a Repair, not something to edit around. A refusal that
   names the setup is yours to fix: a refusal that names a failed `git fetch` means the profile's `BASE_REF`,
   or `NO_FETCH=1` where there is no remote, is not exported in your shell;
   `REFUSED: local gitleaks flags this tree` under a `gitleaks: ... missing`
   line is the scanner install of section 2, and `REFUSED: called without --gates-20261104` means the flag is
   missing from the command (its text about a driver is from the earlier pipeline). The fix is now in the
   state called Ready: a local branch with all three checks clear on its head.

   **Off in this pass:** `--go` (push and open the pull request), `--ci` (wait for the maintainer's CI and write
   the ready line to `outbox.txt`), and sending the ready line. They need the owner's go for the run, which
   nothing in the scripts ties to `--go`. The Coordinator holds that rule.
10. **Close.** Collect the papercuts (`python3 -I gates/papercuts.py "$ROOT/state/runs/<run id>"`), count the
    Mapper's leads in and resolved, write `MANIFEST.json` in full except its end state, reply to the Coach's
    open items (`python3 scripts/coach/items.py open coordinator`), then:

    ```sh
    python3 scripts/coordinator/session.py pass-done <run id>
    python3 scripts/coach/watch.py end coordinator --id <run id>
    python3 scripts/coach/watch.py status        # must print: cooldown
    ```

    Then wait for the Coach's report, `runs/<run id>/coach/REPORT-<k>.md`, for at most `COOLDOWN_MIN` minutes
    (default 30) plus 15. Read it, and only then write the manifest's end state. If no report arrives in that
    time, the run closes as `partial` and says the Coach did not report.
    Why: the Coach writes its report in the cooldown after the last agent ends its watch. In the 2026-12-01
    dry run on a static site the Coordinator ended its watch as its last action, and the run closed as partial
    for timing alone.

    A run in which any role did not finish, or a Mapper lead has no outcome, closes as `partial`. Partial is
    never clean.

## 7. What a good first pass looks like

- The owner's words are in `state/owner-talk.jsonl`, and `session.py status` shows the mode and the scope.
- The probe's log shows a signed-out role, and no role log shows a `gh` write or a `git push`.
- One item folder holds a sealed witness, a class in `SOURCE.md`, and either a stop file or a head that the
  three checks cleared and the publisher's dry run accepted.
- Nothing was pushed or posted: no new branch on the fork, no new pull request, no comment.
- `MANIFEST.json` says what ran, what stopped and what is left, and the report to the owner gives usage as turns
  and wall time per role and model.
- `REPO-PROFILE.md` has every field filled, every Mapper lead has an outcome, every `N/A:` line in a gate log
  is one the profile lists, and the Coach's report was read before the end state was written.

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

The list at the top of this page says which pages a first run needs and which are reference.

1. [process.md](process.md): the whole loop on one page.
2. [enforced.md](enforced.md): which rules a script holds, which are only asked, and what is not built.
3. [agents/coordinator.md](../agents/coordinator.md), then [agents/README.md](../agents/README.md) and the
   prompt of each role you will start. Before the first run with publishing on:
   [agents/coordinator-publish.md](../agents/coordinator-publish.md).
4. [ledger/HARM-RUBRIC.md](../ledger/HARM-RUBRIC.md): how the class is set, and why it stays private.
5. [gates/GATES.md](../gates/GATES.md): every script that can refuse a publish, with its test.
6. [security-findings.md](security-findings.md): the private route.
7. [evidence/lessons/](../evidence/lessons/REPORT.md): why the rules are what they are.
