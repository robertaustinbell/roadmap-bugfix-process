# First run

## Quick start

A dry run with publishing off, on a local copy of the repository with no remote. The same steps, one line each
with no reasons, are in [checklist.md](checklist.md). **What never happens:** nothing is
pushed, no pull request or issue is opened, nothing is posted and no message is sent. `PUBLISH=off` makes the
publisher refuse `--go`, and under `NO_FETCH=1` no script of a v0.9 run fetches or starts `gh`.

1. **What you need** ([section 1](#1-what-you-need)): a shell, `git` and `shasum`, Python 3.9 or later, an agent
   command line such as Claude Code, signed in, `gitleaks`, Node at the major version of the repository's CI,
   OpenSSL 3 or later where the repository's tests need it (the roadmap repository's do), and the local copy.
2. **The kit:** `git clone https://github.com/robertaustinbell/roadmap-bugfix-process.git kit && cd kit`, then
   `python3 scripts/check_kit.py` prints `0 problem(s)`.
3. **Name the folders in this shell,** before any command below uses them. Every path is written out in full,
   and [the folder rule](#2-folders) says where each may sit:

   ```sh
   KIT="$PWD"                                      # the kit, where step 2 left you
   ROOT="<full path of a new folder outside every repository>"      # state, worktrees, tools/gitleaks
   SCRATCH="<full path of another new folder outside every repository>"
   WORKDIR="<full path of the local copy>"         # the copy stays where it is
   mkdir -p "$ROOT" "$SCRATCH"
   ```

   `loop.env` (step 5) holds the same values for the kit's scripts. It does not set them in your own shell:
   these lines do. Later, `eval "$(python3 scripts/loopenv.py export)"` takes `ROOT` and `SCRATCH` from
   `loop.env` into a shell that runs a gate, but not `WORKDIR` or `KIT`.
4. **The folders, the copy's install and the scanner,** with no network: [A local copy with no
   remote](#a-local-copy-with-no-remote), then [the publisher's secret scanner](#the-publishers-secret-scanner).
5. **Settings** ([section 3](#3-settings)): `cp loop.env.example loop.env`, then set `NO_FETCH=1`, `PUBLISH=off`,
   `WORKDIR`, `ROOT` and `SCRATCH` to the paths of step 3, `STATE_DIR` to `$ROOT/state` written out in full,
   `TOOL_UPDATE=off` where the machine has no network, and the other keys of the table.
   `python3 scripts/loopenv.py check` prints `ok`.
6. **Checks** ([section 4](#4-the-checks-to-run)): `python3 scripts/tools.py start`, the unit tests, then
   `python3 scripts/loop.py preflight` prints `ready` with no `MISSING:` line.
7. **Start:** open one agent session in the kit's folder. Say, in your own words, what to work on, that publishing
   is off, and to read and follow `agents/coordinator.md`. It does [section 5](#5-start-the-session-the-watch-and-the-probe)
   and [section 6](#6-one-small-pass-stage-by-stage).
8. **After the pass:** [section 7](#7-what-a-good-first-pass-looks-like) says what a good first pass looks like,
   [section 8](#8-what-this-pass-did-not-exercise) what it did not exercise, and [section 9](#9-what-to-read-next)
   what to read next.

## About this page

For someone picking this kit up cold: the maintainer's agent, or anyone's. It takes you from a fresh clone to one
small manual pass with publishing off. Nothing on this page pushes, posts or opens a pull request.

> **v0.9, on main since 2026-12-03; this copy is v0.9.4** (the v0.9.3 tag plus page fixes). v0.9 is the
> current loop, and the owner's own loop has run v0.9.2 since 2026-12-03. This page serves the v0.9 loop in
> [process.md](process.md). The status is the one in [README.md](../README.md#status).
> It has had six dry runs, all with publishing off and nothing pushed: two on a static site, and four on local
> copies of the roadmap repository (the kit's home repository) with no remote. In the last, run E, a blind run,
> one fix cleared all three checks, reached Ready and passed the publisher's dry run. That run found 0 of the 6
> planted defects: the Hunt's recall is unmeasured.
> [What a first run costs](#what-a-first-run-costs) gives each run a letter, A to E, and README uses the same
> letters. These pages call run A the second dry run, run C the third dry run and run D the fourth dry run.
> A cold start from a fresh clone of the kit, by an agent given only these pages, reached the end of Hunt in
> 55 minutes with 0 blockers (R20261203-1, 2026-12-03).
> The v0.3.1 tag is the old loop, kept as history. A cold start has not yet gone past Hunt. Several steps have no script yet. Each one is marked **By hand** below, with what to do instead.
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

This is the one reading list for a first run; README and the other pages point here. Read these, in this
order. Nothing else is needed for a first pass with publishing off.

1. This page.
2. [process.md](process.md), in full.
3. [repo-profile.md](repo-profile.md): the file the Coordinator writes before any role starts.
4. [enforced.md](enforced.md): which rules a script holds and which are only asked.
5. [agents/coordinator.md](../agents/coordinator.md), then
   [coordinator-hunt.md](../agents/coordinator-hunt.md) before the Mapper starts and
   [coordinator-fix.md](../agents/coordinator-fix.md) before the first Fixer starts, and the prompt of each
   role as it is started: the Mapper, the Hunter with one method card, the Decider, the Fixer, the three
   checkers with [checker-common.md](../agents/checker-common.md), and the Repair. Of
   [coordinator-publish.md](../agents/coordinator-publish.md), only these parts, as
   [coordinator.md](../agents/coordinator.md) says: [Steps 15 and 16](../agents/coordinator-publish.md#steps-15-and-16),
   points 2 to 4 of [Publishing](../agents/coordinator-publish.md#publishing) for the publisher's dry run, and
   [Questions to the maintainer](../agents/coordinator-publish.md#questions-to-the-maintainer) when an item is
   routed `question`.
6. [ledger/HARM-RUBRIC.md](../ledger/HARM-RUBRIC.md) and the first rule of
   [security-findings.md](security-findings.md).
7. On a repository other than the roadmap: [gates/GATES.md](../gates/GATES.md), section "On another
   repository" (the profile's field 10 copies its `N/A:` lines word for word), and
   [code-standard.md](code-standard.md), sections 3 and 4 (the bug-class families of field 9 and the per-PR
   gates of field 10).

Reference for later stages. A first pass does not need these, and none of them is to be deleted:

| Page or folder | Needed when |
|---|---|
| The rest of [agents/coordinator-publish.md](../agents/coordinator-publish.md): all but the parts in item 5 above | Publishing is on, or a pull request is already open |
| [agents/coordinator-automated.md](../agents/coordinator-automated.md) | The session is automated, a scheduler or a manager agent starts the Coordinator, or the owner approved the run in advance and is not there |
| [coordination-with-brads-agent.md](coordination-with-brads-agent.md), the rest of [security-findings.md](security-findings.md) | Anything reaches the maintainer's side |
| [agents/question.md](../agents/question.md), [agents/sweep.md](../agents/sweep.md) | An item is routed `question`; a run has published something |
| [agents/rater.md](../agents/rater.md) | `ledger.py rate-source` cannot run on this machine |
| The ledger's `refresh`, `held`, `trend` and the weekly report | Something is published |
| [repo-guide.md](repo-guide.md), the rest of [code-standard.md](code-standard.md), [repo-triage-notes.md](repo-triage-notes.md) | The run is on the roadmap repository. Elsewhere the repo profile stands in |
| [scorecard-and-test-set.md](scorecard-and-test-set.md), `evidence/`, `data/` | Learn, and before a prompt or model change is adopted |
| `agents/finders/`, `schedules/`, `skills/`, `diagrams/` | `agents/finders/` only through the checklist-audit card; `schedules/` for an automated session; `skills/` (it still pins the v0.3.1 tag) and `diagrams/` are history |
| The keys in `loop.env.example` that section 3 does not list | Later stages: the Coach watch's timing, an automated session's limits. Section 3 lists the ones a first pass sets |

Why: in the 2026-12-01 dry run on a static site the Coordinator never opened any page in the second list, and
could not tell that from the kit beforehand. The second dry run confirmed the list, and added item 7 above.

## Running it as the maintainer

For the maintainer of the repository, or his agent, running the loop on his own repository. He is then both
the owner and the maintainer of these pages. No rule is removed, and no check is merged into another. No run
has been done this way yet.

**A dry run on a local copy needs no second account.** With `NO_FETCH=1` and `PUBLISH=off` in `loop.env`, a
dry run on a local copy of the repository needs no second GitHub account, no fork and no `gh` sign-in. No script
of a v0.9 run fetches or starts `gh` then, and the publisher refuses `--go`. Start from the
[quick start](#quick-start). Under those two settings `python3 scripts/loop.py preflight` asks for this, and
for nothing on GitHub:

- The settings `STATE_DIR`, `WORKDIR`, `OWNERS`, `MAINTAINER_LOGINS`, `COACH_CMD` and `ROLE_CMD`.
  `GH_FORK_OWNER` may be unset: preflight prints a `NOTE:` line. `MAINTAINER_LOGINS` is your public login, and
  nothing reads GitHub with it.
- The agent commands in `ROLE_CMD` and `COACH_CMD` exist, and each kit launcher's `--check` passes: its command
  line is installed and signed in to its model's vendor, not to GitHub. The same for each launcher `ROLE_MODELS`
  names.
- Where the copy has a `package.json`: Node at the major version CI names, and `node_modules` not older than
  `package-lock.json`.
- OpenSSL 3 or later, only where `NEEDS_OPENSSL=1`. Set it on a copy of the roadmap repository.
- `gitleaks` runs. Where `ROOT` is set, `$ROOT/tools/gitleaks/` holds the binary and a hash that matches it.
- Each skill in `HUNT_SKILLS` and each tool in `METHOD_TOOLS`, where they are set.

It checks no remote, no `gh` sign-in, no account role and no open pull requests: it prints a `NOTE:` line for
each. The table below still says what each rule becomes. `scripts/tools.py start` uses the network unless
`TOOL_UPDATE=off`, but it never starts `gh`.

**Only when the loop will reach GitHub (fetching or publishing): the loop's GitHub account is not your own.**
Preflight refuses an account that can
write to the repository (`MISSING: the account can write to ...`), and the publisher reads each pull request
back and expects the fork account as its author. Your own account can merge, so it can never pass. Make a
second GitHub account with no role on the repository, fork the repository from it, and sign `gh` in as that
account in the Coordinator's shell (`gh auth status` must show it as the active account). `--offline` is for
a self-test of the kit and is never the way past this check.
Why: "never merge" is held by access, not by a prompt ([enforced.md](enforced.md)). The agent that opens a
pull request must be unable to merge it.

**Only when the loop will reach GitHub (fetching or publishing): open pull requests, yours and other
people's.** `loop.py reconcile`, and the same check inside preflight,
lists only open pull requests whose author is `GH_FORK_OWNER`, the second account. It never lists a pull
request you opened under your own login, or one from any other contributor, and none of those needs adopting.
They reach the run another way: the Coordinator saves the whole open list (`open-prs.json`), and the Mapper
and the Fixers treat every file in it as in flight.
A new second account has no open pull requests, so the check prints
`every open PR is known to this state folder`. If it lists some, the second account opened them outside this
state folder: an earlier state folder, another machine, or by hand. Then you choose, as owner:

- `python3 scripts/loop.py adopt --by <you> --label "<where they came from>" <numbers>`. To adopt is to say
  "these are this loop's pull requests": the loop follows them up and counts them at its start gate, like the
  ones it opens itself. It records that in this state folder and changes nothing on GitHub.
- Or, for a run that will not publish, set `PUBLISH=off` in `loop.env`. They are then printed as `NOTE:` lines,
  the run goes on, the publisher refuses `--go`, and none of them is followed up from this state folder.

Why: in the first setup on the roadmap repository a fresh state folder listed 14 open pull requests of the
fork owner as unknown, and no page said what a second operator does about them, or about anyone else's.

**Your own sign-in must not be within a role's reach, in a local dry run too.** A role runs as your user, with
permission prompts off, and can open files under your home folder by path. On your machine those files may hold
a `gh` sign-in or an SSH key that can merge. The kit cannot stop that ([enforced.md](enforced.md), Start). Run
the loop under a separate user account on the machine, or in a container, where only the second account is
signed in, or, for a local dry run, no GitHub account at all.
If you run it under your own user all the same, that is your decision as owner: the Coordinator logs your
words, writes it in the manifest's limits, and adds your own login to the log search of
[step 9](../agents/coordinator-fix.md#steps-8-to-13).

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
| An item released from the private route waits for the owner's word before anything about it leaves the machine (a trial: the first 10) | You are that owner. The Coordinator's report lists each released item by id with its folder and the reason. Read the folder and say, per item, whether it is security-relevant. Until you do, the publisher refuses the folder. So in a run you are not there for, a released item cannot reach Ready: where you want a Ready fix from such a run, say so, and the Coordinator puts fix items that are not released first in the queue ([coordinator-fix.md, step 8](../agents/coordinator-fix.md#steps-8-to-13)) |
| A security finding goes to the maintainer's agent by the private route | The profile's field 12 reads "held for the owner". Nothing is sent or posted. The item stays in its folder with its stop file, the report gives you a count and the folder's path, and you read the folder yourself |
| The harm class and the weekly high-harm list go to the owner only | To you, in the report. The class still never goes into a pull request, an issue, a commit or a comment: those are public |
| A send-back is the maintainer's ask or the owner's | Your ask on the pull request, or in the chat. It is logged word for word before a Repair starts |
| The maintainer's pause request stops the loop | `session.py stop --by <you>`, or your word in the chat, which the Coordinator records the same way |
| The owner approves the kit release and every rule change | You approve the kit commit that runs on your machine, by its full sha, logged as kind `kit-approval`. A tag made by the kit's author is not your approval. Until v0.9 had a tagged release, a dry run with publishing off used the head of the kit's branch, and the Coordinator logged the branch and the sha. v0.9 has had tagged releases since v0.9.1 (2026-12-03), so every run now needs your approval of the commit ([coordinator.md, step 1](../agents/coordinator.md)) |
| The sign-off line names the owner | `Prepared by $AGENT_NAME, <your first name>'s AI agent.` |

Settings for this case: `OWNERS` is your name as you will type it. `MAINTAINER_LOGINS` is your own GitHub
login. `GH_FORK_OWNER` is the second account; leave it unset for a local dry run under `NO_FETCH=1` and
`PUBLISH=off`. `AGENT_NAME` is the name you give the agent.

What the first owner's setup had and you do not need:

| The pages mention | Without it |
|---|---|
| An agent command line for `ROLE_CMD` and `COACH_CMD` | [launchers/claude-code.sh](../launchers/claude-code.sh), for Claude Code, or [launchers/codex.sh](../launchers/codex.sh), for Codex ([launchers/README.md](../launchers/README.md)). With `ROLE_MODELS`, each role may have its own |
| A second vendor's model | Two models of one vendor, recorded as weaker ([launchers/README.md](../launchers/README.md#two-models-from-one-vendor)). The spec-against-code method is not started |
| A scheduler (automated mode, the weekly list, the ledger refresh, the weekly clock-shift scan) | Use manual mode. Nothing in a first pass is scheduled. After a run with publishing on, run `ledger.py refresh`, `ledger.py held` and `weekly_report.py` by hand when you want the list |
| A message channel (the ready line, a promised delivery, reviews that arrive in chat) | The report to you in the chat is the channel |
| A manager agent on another machine in the Coordinator seat | Not needed. The agent you started is the Coordinator |
| The audit skills, the four finder tools, a shared `fast-check` install, an iPhone simulator | None is needed for a first pass. Preflight asks for a finder tool only when `--finders` names it. A role that meets a missing tool says so and never works from memory of it. An item that needs the simulator is put on hold |

*Done when* preflight prints `ready`, with `gh` signed in as the second account where the loop reaches GitHub
(under `NO_FETCH=1` and `PUBLISH=off`, with its `NOTE:` lines and no `gh` call), the manifest's `limits` say
which user account the roles run under and that one vendor's models are used, and the first plan the
Coordinator shows you says both.

## 1. What you need

| What | With publishing off | On a repository other than the roadmap |
|---|---|---|
| A shell, `git`, Python 3.9 or later | Needed | Needed |
| The kit as a git checkout at the release the owner approved | Needed. `scripts/check_kit.py` lists the kit's files with git. In a plain copy it prints one plain line saying the kit must be a git checkout and exits 2. A plain copy is not a supported way to run: clone the kit | Needed |
| An agent command line that takes a prompt as its last argument and can run shell commands. For Claude Code the kit has one: [launchers/claude-code.sh](../launchers/claude-code.sh) ([launchers/README.md](../launchers/README.md)). It needs the `claude` command installed and signed in (`claude --version`, `claude auth status`) | Needed | Needed |
| Two agent seats that are different agents: one for the Coordinator, one for the Coach. With one vendor: two separate processes with separate contexts, on two models where the sign-in offers two. The Coordinator is the session you talk to, and the Coach is started by the watch from `COACH_CMD` | Needed | Needed |
| `gh` signed in as an account that owns a fork of the maintainer's repo and has no write role on it. The maintainer's own account cannot be that account ([Running it as the maintainer](#running-it-as-the-maintainer)) | Needed where the clone has a remote, for the saved GitHub reads and for preflight to print `ready`. Not on a local copy under `NO_FETCH=1` and `PUBLISH=off`: no fork, no second account, nobody signs in | Only where the repository has a remote on GitHub. With none, nothing is read and nobody signs in |
| Node at the major version the roadmap repo's CI uses (22 today), and OpenSSL 3 or later first on `PATH`. Check with `openssl version`: it must print `OpenSSL` and a version of 3 or more. macOS ships another library under that name, so install OpenSSL with your package manager and put the folder that holds its `openssl` in `EXTRA_PATH` | Needed on the roadmap repository | No. The repo profile names the runtime this repository's tests need. Preflight checks Node only where the clone has a `package.json`, and OpenSSL only where `NEEDS_OPENSSL=1`. For a local copy of the roadmap repository run under `NO_FETCH=1`, set `NEEDS_OPENSSL=1` in `loop.env` yourself: with no remote, preflight cannot tell which repository the copy is, and it only notes that OpenSSL was not checked |
| The `gitleaks` secret scanner on `PATH` and under `$ROOT/tools/gitleaks/` (for the publisher; section 2 says how). Preflight checks both. Install it with your package manager, or unpack a release from the gitleaks project's own releases page after checking its published checksum. `gitleaks version` must answer | Needed for the publisher's dry run | Needed for the publisher's dry run |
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
 5 Tests                      one small test; the full local check; type checks; environment; known failures; what never to run
 6 Harness self-test          the recipe
 7 Review contract            the maintainer's review prompt and format, or the owner's rule pages
 8 Safe list                  the refactor ledger, or every tracked production file minus files in flight
 9 Bug-class families         the kit's defaults, a mapping, or a replacement
10 Gates                      which apply; each that does not, with its reason and what stands in; what could not run on this machine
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

Pick one working root, called `$ROOT` here, and one scratch folder, `$SCRATCH`, both outside every repository.

**The folder rule.** Every path given to a gate script or to the publisher must lie, once links are resolved,
inside `$ROOT`, `$SCRATCH` or the system temp folder (`gates/gates.py`, `safe_path`). `loop.py run-role` takes a
prompt file only from inside the state folder, `$ROOT` or `$SCRATCH`. The paths a gate is given are the
worktrees, the item folders in the state folder with their `STATE.json`, title and body files, and the saved
GitHub reads. So the state folder and the worktrees go under `$ROOT`. The system temp folder is there for the
kit's own tests: put nothing of a run in it. The clone itself is not given to a gate, so it may stay where it
is, inside those folders or not: `WORKDIR` names it. One exception, with publishing on: the CI wait reads the CI
file from `$ROOT/repo` (and uses a fixed list of jobs without it), so a clone that will publish goes there. The
settings `ROOT` and `SCRATCH` in `loop.env` name the two folders; a gate reads them from its shell
([section 3](#3-settings), "The environment").

On the roadmap repository with a remote the clone is `$ROOT/repo`, and that is what the prompts write. On a
local copy, or on another repository, the clone may sit elsewhere: `WORKDIR` in `loop.env` and field 1 of the
repo profile both name it, and wherever a page writes `$ROOT/repo`, that path is meant.

```
$ROOT/
  repo/                      clone of the roadmap repo: `upstream` is the maintainer's, `origin` is your fork
  worktrees/                 one worktree per item, made by each Fixer
  tools/node22/              the CI's Node, installed so that tools/node22/node_modules/node/bin/node exists
                             (or set NODE_BIN_DIR to the folder of a Node of CI's major version)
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

### A local copy with no remote

Use this block in place of the one above when you were given a local copy of the repository and no GitHub:
`NO_FETCH=1` and `PUBLISH=off` in `loop.env`.

- No fork step. Skip `gh repo fork`, the clone from GitHub and `remote add upstream`, and no `gh` sign-in is
  needed. Leave the copy where it is, as [the folder rule](#2-folders) allows, and name it in `WORKDIR` and
  field 1 of the repo profile. The state folder and the worktrees still go under `$ROOT`.
- Node: set `NODE_BIN_DIR` to the folder of a Node of CI's major version that is already on the machine.
  `npm install --prefix "$ROOT/tools/node22" node@22` needs the network.
- Install the dependencies from npm's cache, with no network:

  ```sh
  (cd "$WORKDIR" && npm ci --ignore-scripts --no-audit --no-fund --offline)
  ```

- When that fails with `ENOTCACHED`, the cache is cold: it lacks a package the lock file names. Run the same
  command once without `--offline` on a machine with the network. That fills the cache. Every later install
  works with `--offline`. Where the machine can never reach the network, stop and tell the owner: preflight's
  `MISSING:` line for `node_modules` stops a run.
- The scanner of the next section and the folders are made as on any other machine:
  `mkdir -p "$ROOT/worktrees" "$ROOT/state/publish" "$SCRATCH"`.

Why: in cold-start run R20261203-1 (a local copy, no remote) preflight said `node_modules` was missing, and no
page had an install without the network. `--offline` worked only because the machine's npm cache already held
every package.

Why the Node path matters: `gates/gates.py` and `gates/presync_check.py` put CI's Node first on `PATH` for their
own checks, whatever your shell has. They take `NODE_BIN_DIR` from `loop.env` when it is set, and
`$ROOT/tools/node22/node_modules/node/bin` when it is not, then `EXTRA_PATH` when it is set. Preflight checks
`node` and `openssl` on the same `PATH`, in the same order: that Node folder, then `EXTRA_PATH`, then your `PATH`
(where that folder holds no `node`, both find the one on your `PATH`).
Why the same order: in self-run R20261205-4 (D-7) preflight checked the Node first on `PATH` while the gates ran the
one under `$ROOT/tools/node22`, and the suite the gates ran never got `EXTRA_PATH`, where preflight had checked OpenSSL.
Why `NODE_BIN_DIR`: in dry run R20261202-1 the machine had no `$ROOT/tools/node22`, `loop.env` named a Node in
`NODE_BIN_DIR`, the gates did not read it, and they ran only because a Node 22 happened to be first on `PATH`.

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

The gate then runs that binary on the fix's worktree with the roadmap repo's own `.gitleaks.toml` and
`.gitleaksignore` as they are at the base, never the fix branch's copies, and a second time over the fix branch's
own commits, where a `gitleaks:allow` comment on a line the branch adds is not honoured.
The worktree run reads what could be pushed: every file tracked at `HEAD`, every file in the index (a staged copy
that differs from the worktree is read as well) and every untracked file git does not ignore. Files git ignores,
such as the bytecode a repository's own tests leave in `__pycache__/`, are left out; one line
`INFO: gitleaks tree scan: ... left out N ignored file(s)` says how many. The owner approved this in self-run
R20261205-4, where every fix whose worktree had run the tests was refused for such a file.

What a missing install looks like. The dry run in section 6 ends with

```
gitleaks: binary or gitleaks.sha256 missing in <root>/tools/gitleaks; reinstall it (see SOURCE.txt) before pushing
REFUSED: local gitleaks flags this tree
```

or, when the binary changed after the hash was written, `gitleaks: binary hash does not match gitleaks.sha256;
refusing to trust it` above the same `REFUSED:` line. Neither is a secret in the fix. The `REFUSED:` line is the
same one a real hit prints, so read the line above it. A real hit has no `gitleaks:` line above it. The
`SOURCE.txt` it names is a note of the first install and is not in this kit: this section replaces it.

`loop.py preflight` checks this folder: the binary, the hash file, and that the hash matches. It prints
`MISSING: the publisher's secret scanner ...` when one of the three is wrong. It also runs the `gitleaks` on
`PATH` (or `GITLEAKS_BIN`), which the publisher never uses.
Why: without the folder the publisher refuses every item, and the refusal reads like a secret was found.

### What a role can read

A role reads only its working folders: the kit, `STATE_DIR` (its run folder among them), `ROOT`, `SCRATCH`,
`WORKDIR`, the other folders `loop.env` names, and its worktree when `run-role --cwd` names it. It also reads
the system's tools and libraries (everything outside `/Users` and `/Volumes`, the folders on `PATH`) and what
its agent command needs to sign in (Claude Code: `~/Library/Keychains` only; Codex: `~/.codex`). Every other
folder under `/Users` and `/Volumes` is refused: your other projects and repositories, `~/.ssh`,
`~/.config/gh`, other tools' folders, and all of `~/.claude` and `~/.claude.json`.

Of Claude Code's own files, only `~/Library/Keychains` stays readable: its sign-in is in the login keychain,
and without that folder `claude -p` reports "Not logged in". Nothing in `~/.claude` stays readable: not
`projects` (the transcripts of your other sessions), `history.jsonl`, `shell-snapshots`, `session-env`,
`todos`, `settings.json`, nor `~/.claude.json`. This was found by experiment with `claude -p` 2.1.331 on macOS
27.2 (self-run R20261205-4, review repair of kit fix 2): with all of them refused it started, signed in and ran
its Bash, Read and Write tools. The role's own transcript is still written to `~/.claude/projects`, which it
cannot read back. A role started through `claude` never writes `~/.claude.json`, or a file beside it whose name
starts with it: the command line, unable to read it, must not write its defaults over yours.

The folders on `PATH`, the agent command's folder and Python's folder are read whole, so a `PATH` folder under
your home folder (such as `~/.local/bin`) is open to a role. The role's log names each one, on the line
`loop.py: tool folders under the home folder read whole (PATH, the agent command, Python):`.

A file under `/Users` and `/Volumes` is moved (renamed), removed, hard-linked or cloned only inside the role's
working folders (the kit, the state folder, `ROOT`, `SCRATCH`, `WORKDIR`, the ledger folders, `ROLE_READ_ALLOW`,
its `--cwd` and their git folder), never in a tool folder or in `~/Library/Keychains`. So no file of a refused
folder can be brought into a folder a role reads, by `mv`, a program's rename, a hard link (`ln`), a clone
(`cp -c`) or a copy (`ditto`); `tests/test_read_confine.py` holds a row for each.

How it is held: on macOS `loop.py run-role` starts each role inside `sandbox-exec` with a profile that refuses
every read under `/Users` and `/Volumes` and allows those folders again (`scripts/read_confine.py`). The agent
and every command it runs are inside it, so a shell command is refused as the agent's own Read tool is. This
was checked by experiment with Claude Code 2.1.331 on macOS 27.2: the Bash tool, the Read and Grep tools and a
Python child each got `Operation not permitted` outside the allowed folders. Before each start `run-role`
checks the sandbox: a listing of `/Users` and of `/Volumes` must be refused inside it, and a listing of the kit
must succeed. The role's log then starts with `loop.py: reads confined (sandbox-exec)`, and `dispatch.json`
records it under `reads`.

`run-role` starts no role, and says `reads not confined` with the reason, when:

- the machine has no `sandbox-exec` (Linux, Windows);
- a folder a role would read is too wide: `/`, `/Users`, `/Volumes`, your home folder or a folder above it
  (as `ROOT`, `SCRATCH`, `ROLE_READ_ALLOW` or any other folder setting);
- the folder `run-role` was started in is not one a role may read and `--cwd` names none (the agent command
  will not start in a folder it cannot read): start `run-role` from the kit, `ROOT` or the state folder;
- the check of the sandbox above fails.

`ROLE_READS_UNCONFINED=1` in `loop.env` starts roles all the same, with every file you can read open to
them, and the log line and `dispatch.json` say `reads not confined`. Set it only on the owner's word. A folder
a role needs beyond its working folders, such as a package cache that the profile's field 5 names, goes in
`ROLE_READ_ALLOW`, written out in full.

Not held by it: files outside `/Users` and `/Volumes` (the system temp folder among them), the login keychain,
which Claude Code signs in from (a role could still ask it for a stored password), and every other write: a
role can still write or overwrite a file anywhere you can, outside its working folders too. Keep `ROOT`,
`SCRATCH` and `STATE_DIR` to the loop's own files: a role can read all of each. The Coach, started by `scripts/coach/watch.py`, is not started inside the sandbox yet. Not tested yet: whether a process a role starts through launchd, `open` or a tmux server that was already running stays inside the sandbox; until that is checked, treat it as not held.
Why: in self-run R20261205-4 a checker read 1,200 files of a roadmap working copy elsewhere on the machine.

## 3. Settings

Every setting goes in one file.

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
| `GH_FORK_OWNER` | The GitHub login that owns the fork. Under `NO_FETCH=1` with `PUBLISH=off` there is no fork: leave it unset. `loopenv.py check` and preflight do not ask for it then, and preflight prints a `NOTE:` (no script pushes, opens a pull request or calls `gh`). Under `NO_FETCH=1` alone it is still required |
| `OWNERS` | The names who may start, stop or aim the loop, comma separated. A name here is what you type after `--by` and `--name`. Always set it: unset, two scripts fall back to the first owner's name |
| `MAINTAINER_LOGINS` | The GitHub logins whose actions count as the maintainer's. Under `NO_FETCH=1` it is still required: set it to the maintainer's public login (`DrBradStanfield` on a copy of the roadmap repository). No script of a v0.9 run reads GitHub with it then |
| `COACH_CMD` | The command that starts the Coach as a separate agent, for example `<agent cli> "Read and follow <kit path>/agents/coach.md exactly."` With Claude Code: `<kit path>/launchers/claude-code.sh <model> "Read and follow <kit path>/agents/coach.md exactly."`, every path written out in full |
| `ROLE_CMD` | The agent command line for `loop.py run-role`, with a turn budget long enough for a Fixer's gates. With Claude Code: `<kit path>/launchers/claude-code.sh <model>`, written out in full ([launchers/README.md](../launchers/README.md)). That launcher sets no turn limit, so the Coordinator's wall-time cap is the budget. Give the command as a full path: a role started with `--cwd` does not find a relative one |
| `ROLE_MODELS` | Optional. A launcher and a model per role: comma-separated `role=launcher:model` pairs, for example `hunter=codex:gpt-5.6-terra,fixer=claude-code:opus,coach=claude-code:fable`. `role` is a name `run-role` takes, or `coach`; `launcher` is a file `launchers/<launcher>.sh` (`claude-code`, `codex`); `model` is what that launcher takes. A role not named keeps `ROLE_CMD` (the Coach: `COACH_CMD`), and `run-role --model` still wins for one start. Each launcher named needs its own isolation probe in each run ([section 5](#5-start-the-session-the-watch-and-the-probe)). `loopenv.py check` and preflight check every pair and run each launcher's `--check` ([launchers/README.md](../launchers/README.md#a-model-per-role)). Why: the owner asked on 2026-12-03 for a different model in each role |
| `CODEX_BIN` | Optional. The Codex command line for `launchers/codex.sh`, written out in full, where `codex` is not on `PATH` (a Codex inside a desktop app's bundle). Unset: `codex` on `PATH` |
| `HUNT_SKILLS` | Optional. The checklist-audit skills the Hunters may use, comma-separated, in the order you prefer them: `fmsm`, `trail-of-bits`, `tech-debt-audit`, `open-code-review`. **Swapping a skill is this one line:** `HUNT_SKILLS=fmsm` makes FMSM the checklist skill and drops Trail of Bits. Each skill named needs its own setting (`FMSM_SKILL_DIR`, `TOB_SKILLS_DIR`, `TECH_DEBT_SKILL`, `OCR_BIN`), and preflight prints `MISSING:` for one that is not set up. Your words at the start of a run ("use FMSM instead of Trail of Bits") win over it for that run, and the run records which skills ran ([checklist-audit.md](../agents/methods/checklist-audit.md#choosing-the-skills-one-line)). Unset: any of the four, as before. Why: the owner asked on 2026-12-03 to swap the Hunters' skills |
| `TOOL_UPDATE` | Optional. `auto`, `ask` or `off`: what `scripts/tools.py start` does with the outside tools at the start of each run, before preflight. `ask` (the default): it checks each tool against upstream and the Coordinator asks you before updating. `auto`: it brings each to its newest version with no question (an owner who wants every run on the newest tools sets this). `off`: no network, and the installed versions are recorded. The run's manifest records each tool's old and new version, and the report at the end names every tool that changed. `NO_FETCH=1` does not stop tool updates; `off` does. Why: the owner asked on 2026-12-03 that runs use the up-to-date version of each tool |
| `ROLE_READS_UNCONFINED` | Optional. `1` starts roles even where their reads cannot be confined to their working folders (no `sandbox-exec`, as on Linux), so a role can read every file you can. Unset, no role starts there ([What a role can read](#what-a-role-can-read)). Set it only on the owner's word |
| `ROLE_READ_ALLOW` | Optional. Comma-separated full paths a role may read beside its working folders, for example a package cache the profile's field 5 names. Never your home folder or a folder above it ([What a role can read](#what-a-role-can-read)) |
| `ROLE_PASS` | Optional. Names (not values) of variables the agent command needs for its own model login. Never a GitHub or SSH variable. With Claude Code signed in through `claude auth login`, leave it unset. With an API key: `ANTHROPIC_API_KEY`. A name that ends in `TOKEN` is refused, a model login included ([enforced.md](enforced.md), not built) |
| `NODE_BIN_DIR`, `EXTRA_PATH` | Optional. The folder with CI's Node, and the folder with OpenSSL 3 or later, if they are not first on `PATH`. The gates read `NODE_BIN_DIR` too, in place of `$ROOT/tools/node22`, and put `EXTRA_PATH` after it on the `PATH` of the suite they run |
| `ROOT`, `SCRATCH` | The working root and the scratch folder, written out in full |
| `AGENT_NAME` | The name for the PR's "Prepared by" line |
| `PUBLISH_LEDGER_DIR` | `$ROOT/state/publish`, written out in full. Unset, the publisher writes inside the kit, and preflight prints a `NOTE:` that says so |
| `LEDGER_STATE` | Optional. Where the problem ledger lives. Unset, it is `$ROOT/local-audits/problem-ledger` |
| `UPSTREAM_REPO` | The maintainer's repository on GitHub, as `owner/name`. Default `DrBradStanfield/roadmap`. Never the word `none`: with no remote, leave it unset and set `NO_FETCH=1` |
| `BASE_REF` | The ref a fix is cut from and compared with. Default `upstream/main`. A local ref or a sha where there is no remote |
| `NO_FETCH` | `1`: the repository has no remote. Nothing is fetched, and no script of the kit that a v0.9 run uses starts `gh`: preflight and `reconcile` expect no remote, `save_reads.py` writes the GitHub lists as empty with a receipt each, the gates print an `N/A:` line for each GitHub read or read "none, by fact" from those lists, and the publisher's dry run runs every gate and says the push step is not available |
| `STORY_FILE` | The story file. Default `docs/user-stories.md`. The word `none` means there is none, and each story-id check prints an `N/A:` line |
| `SCANNER_TESTS` | The repo-wide scanner tests. Default: the scripts' own list. `none` means there are none |
| `PUBLISH` | `on` or `off`. Default `on`. `off`: this copy never publishes. The publisher refuses `--go`, and preflight and `reconcile` print a missing `origin` remote and open pull requests this state folder does not know as `NOTE:` lines. Set it for a dry run on a clone that must not be able to push |
| `METHOD_TOOLS` | Optional. The commands or paths the method cards of this run need, comma separated, from the profile's field 11. Preflight checks each exists. Unset, it checks none and says so |
| `NEEDS_OPENSSL` | Optional. `1`: preflight checks OpenSSL 3 or later. `0`: it does not. Unset: checked on the default `UPSTREAM_REPO` with a remote only. Under `NO_FETCH=1` an unset value is not checked, and a `NOTE:` says so: on a local copy of the roadmap repository, set it to `1` in `loop.env` (nothing sets it for you) |
| `ALLOW_AI_TRAILER` | Optional. Unset: the text gate names a commit message that carries an AI tool's trailer (a `Co-Authored-By:` line naming one, a "Generated with" line). `1`: this repository allows one. From the profile's field 14 |
| `AI_TRAILER_CHECK` | Optional. `warn` (the default): that check prints a WARN line and fails nothing. `block`: it prints a FAIL. Leave it at `warn` until the check has been replayed on real history with 0 false refusals and you have said so ([GATES.md](../gates/GATES.md), "Check 14") |
| `RATER_MODELS` | Optional. The harm raters' two models for `ledger.py`, two names with one comma, rater A's first. Unset: `opus,sonnet`. Keep one pair from run to run, because ratings are comparable only within a pair. Change it when you want a newer model: the script then prints a `NOTE:` line, and the change is logged with the run as breaking comparability with earlier ratings |
| `RELEASE_GUARD` | Optional. `on` (the default): your guard on items released from the private route is running, and `save_reads.py` sends nothing of a hunt candidate that cites a file with a `Boundary` part to a search until your logged word names it (`--owner-read`). `off`: you ended the guard after the 10th released item, and the cited lines alone decide |
| `PRIVATE_BY_FILE` | Optional. Unset: an item is private by its defect and its cited lines ([process.md, section 4.5](process.md#45-class-and-route)). `1`: the file rule is back, and every item that cites a file with a `Boundary` part is private. You set it when a released item was called security-relevant: the trial's bar is then missed. `save_reads.py` reads it for its searches, and the Coordinator writes it into every role's prompt file |

The other keys in `loop.env.example` are for later stages. Leave them unset for this pass. A `loop.env` someone prepared for you may lack keys from this table (`PUBLISH_LEDGER_DIR`
is the usual one): read it against the table before the first check.

**The environment.** Every script under `scripts/` loads `loop.env`, and `loop.py run-role` hands its values to
every role. `ledger/ledger.py` loads the file too when it is run as a command. The scripts under `gates/` and
`publisher/`, and `ledger/weekly_report.py`, do not load the file: they read the
environment only. So `loop.env` is where every value is set, and the shell the Coordinator runs one of those
scripts from takes them with one line. `loop.env` sets nothing in your own shell: the `$ROOT`, `$SCRATCH` and
`$WORKDIR` in this page's commands are the ones of [quick start step 3](#quick-start), or the `ROOT` and
`SCRATCH` this line exports (it exports no `WORKDIR`):

```sh
eval "$(python3 scripts/loopenv.py export)"
export NODE22_BIN="$ROOT/tools/node22/node_modules/node/bin/node"
```

`loopenv.py export` prints an `export` line for each of these that has a value: `GH_FORK_OWNER`,
`UPSTREAM_REPO`, `ROOT`, `SCRATCH`, `AGENT_NAME`, `PUBLISH_LEDGER_DIR`, `LEDGER_STATE`, `BASE_REF`, `NO_FETCH`,
`STORY_FILE`, `SCANNER_TESTS`, `PUBLISH`, `ALLOW_AI_TRAILER`, `AI_TRAILER_CHECK`, `RATER_MODELS`, `NODE_BIN_DIR` and `EXTRA_PATH`. A value already in the environment wins over the file.
Why: the pages once said the repository settings were environment-only, while `loop.env` accepted them and
`run-role` handed them to roles. In the second dry run the Coordinator set them in both places by hand.

**The repository settings.** `BASE_REF`, `NO_FETCH`, `STORY_FILE`, `SCANNER_TESTS`, `UPSTREAM_REPO` and
`ALLOW_AI_TRAILER` tell the gate scripts and the publisher which repository they are on (`AI_TRAILER_CHECK`
is the owner's, not the repository's: it says whether one check may block yet). The repo profile states each value. Leave one
unset only where the profile's value is the default.

A check that does not apply prints a line that starts `N/A:` with its reason, and the summary line counts it.
An N/A is never silent and never a pass anyone can claim: a log is good when it shows zero FAIL and every
`N/A:` line is one the profile lists. The rest is in [gates/GATES.md](../gates/GATES.md), section "On another
repository".

What each of these does when it is missing from the shell that runs a gate:

- `GH_FORK_OWNER`: the gates, the publisher and the ledger fall back to the first install's login. With
  publishing on, the publisher would push the branch to your fork and then open and read back the pull request
  under the wrong head owner.
- `ROOT`: the scripts fall back to the first install's folder under the home folder, and refuse your paths.
- `SCRATCH`: a path in your scratch folder is refused.
- `AGENT_NAME`: the text gate fails closed.
- `PUBLISH_LEDGER_DIR`: the publisher writes its ledger and `outbox.txt` beside its own script, inside the kit.
- A repository setting: the script takes the roadmap repository's value.
- `NODE22_BIN` is read by `gates/timeshift/timeshift.py` only. It is not a `loop.env` key. Unset, the script
  uses the `node` on `PATH`.

`loop.env` still refuses two older names, `ROADMAP_CONTRIB` and `NODE22_BIN`. `ledger.py` reads
`ROADMAP_CONTRIB` from the environment when it is set and uses `ROOT` when it is not, so you do not need it.

Whose pull requests the ledger follows is `LEDGER_AUTHOR` when set, else `GH_FORK_OWNER`. Both are read from
the environment. The value must be a plain GitHub login (letters, digits and hyphens, 39 at most, not starting with
a hyphen): `ledger.py` refuses to run on any other value. Letter case does not matter, as on GitHub.

## 4. The checks to run

From the kit root. Run all of them and read the whole output before going on.

| Command | Passes when it prints | What it shows |
|---|---|---|
| `python3 scripts/check_kit.py` | `0 problem(s)` | The kit's pages, links and required rules are intact. It needs a git checkout: in a plain copy it prints one plain line saying the kit must be a git checkout and exits 2 |
| `python3 -m unittest discover -s tests` | `OK` | The kit's own scripts behave as their tests say. Several of these tests need the git checkout too |
| `python3 scripts/tools.py start`, first | A line per tool and a last line that starts `tools:`, with no `REFUSED:` or `ERROR:` line; under `TOOL_UPDATE=ask` an `ASK:` line means a tool is behind, and you decide whether to run `python3 scripts/tools.py update` | The outside tools (Open Code Review, the FMSM, Trail of Bits and tech-debt-audit skills) against upstream, by `TOOL_UPDATE`: updated (`auto`), checked (`ask`, the default) or only read (`off`). A tool whose setting is empty is a `NOTE:`. It uses the network even under `NO_FETCH=1`; `off` does not. `python3 scripts/tools.py check` reads only, at any time |
| `python3 scripts/loopenv.py check` | `ok` | `loop.env` is valid and every required key is set |
| `python3 scripts/loop.py preflight` | `ready` as its last line, with no line that starts `MISSING:` | What a run needs on this machine ([the list](#what-preflight-checks)). `--offline` skips the GitHub sign-in, role and open-PR checks, for a self-test of the kit |
| `python3 scripts/loop.py reconcile` | `every open PR is known to this state folder` (under `NO_FETCH=1` or `PUBLISH=off`: `NOTE:` lines, exit 0) | No open pull request opened by the fork account is unknown to this state folder |
| `python3 -I gates/test_prepost_check.py` and `python3 -I gates/test_presync_check.py` | `OK` | The publish gates fire on their seeded inputs |
| `python3 gates/run_mutants.py` | Every row killed | Each blocking gate check, once deleted, makes its test fail. This is the "can it fail" proof for the gates |
| `python3 -I publisher/selftest.py`, from a shell that took the settings of section 3, where `PUBLISH=off` or `NO_FETCH=1` | `publisher-selftest: PASS` as its last line | The publisher's dry run runs every gate on the kit's own fixture (a throwaway repository with no remote) under `NO_FETCH=1` and `PUBLISH=off`, and starts no `gh`. It runs at every such Start, so the dry run is exercised even when no fix reaches Ready. It needs `AGENT_NAME` and the scanner under `$ROOT/tools/gitleaks/` |

Notes:

- **How long the kit's own tests take.** Measured on the machine the kit is written on, 2026-12-02 and
  2026-12-03: the unit tests (`unittest discover -s tests`) about 2 minutes in the third dry run, beside
  running roles, and 61 seconds outside a run; the whole gate test list of
  [README.md](../README.md#checking-the-kit) 4 to 10 minutes, longer beside running roles; and
  `run_mutants.py` about 6 minutes, longer beside running roles. The last line of `run_mutants.py` gives the
  count of mutants per script, and [gates/GATES.md](../gates/GATES.md) gives the same counts.
- **When the first role may start.** Start the tests before the session. Read the kit check, the settings check,
  preflight and the unit tests before the first role. A Map and Hunt pass may start its first roles (the probe,
  the self-test, the Mapper, the Hunters) before the gate tests and `run_mutants.py` finish: Map and Hunt use no
  publish gate. Nothing reaches Fix until both have passed. A failure that shows after roles started stops the
  run before Fix, as any other failure does.
  Why: in cold-start run R20261203-1 the gate tests took 9.5 minutes beside running roles, not the 4 the pages said,
  and no page said whether the Mapper could start before they finished.
- **Run the kit's own tests in a shell without the run's exports.** Open a fresh shell for the three test
  rows above (`unittest discover`, the two `gates/test_*.py` files and `run_mutants.py`), with none of the
  exports of section 3 in it, `AGENT_NAME` above all. The tests expect their own defaults.
  Why: in the 2026-12-01 dry run on a static site, with `AGENT_NAME` exported as section 3 says,
  `gates/test_prepost_check.py` showed 88 failures and `run_mutants.py` 60. Without it: 67 tests OK, and 53
  mutants killed with none surviving. The failures said nothing about the gates.
- If `reconcile` lists pull requests, the owner decides where they came from and adopts them:
  `python3 scripts/loop.py adopt --by <owner> --label "<where they came from>" <numbers>`. What the check lists,
  and what adopting means, is under [Running it as the maintainer](#running-it-as-the-maintainer).
- Preflight asks for none of the four v0.3.1 finder tools unless `--finders` names one (`--finders fmsm`): it
  then checks that one is pinned.
- The test run can leave `docs/.DS_Store` staged on macOS: `git reset -q -- docs/.DS_Store` and remove the file.
- `gates/test_gates.py` has one test that is known to fail in this copy
  ([why](../gates/GATES.md#known-defects)). The gate tests are not part of the kit's CI.

Stop on any other failure and give the owner the whole list at once. Nothing on this page lets a
Coordinator go past a failure of the kit check, the settings check, the gate tests or the mutants, or past a
line of preflight that starts `MISSING:`.

### What preflight checks

`loop.py preflight` prints every line that starts `MISSING:` first, then every line that starts `NOTE:`, then
`ready` or the count of problems, and exits 1 when anything is missing. A `MISSING:` line stops a run. A
`NOTE:` line is a check that was not made, or a fact the run goes on with: the Coordinator copies each one into
the manifest's limits. It checks exactly this:

| Check | `MISSING:` when | Not checked, with a `NOTE:`, when |
|---|---|---|
| The required settings: `STATE_DIR`, `WORKDIR`, `OWNERS`, `MAINTAINER_LOGINS`, `GH_FORK_OWNER`, `COACH_CMD`, `ROLE_CMD` | One is unset | `GH_FORK_OWNER` unset under `NO_FETCH=1` and `PUBLISH=off` together |
| The agent commands: the first word of `ROLE_CMD` and of `COACH_CMD` | It is not on `PATH`; it is a path that does not exist, is not executable, or is not written in full; the value cannot be split as a command line; or it is one of the kit's launchers and its `--check` fails (the command line is not installed or not signed in). For another command it does not check the sign-in | |
| `ROLE_MODELS`, each pair | A line that starts `ERROR:` (printed first): a pair not written `role=launcher:model`, an unknown role, a role named twice, an empty model or one that is not a plain name. `MISSING:`: `launchers/<launcher>.sh` is not in the kit, or its `--check` fails | The setting is unset. A launcher with no `--check` mode gets a `NOTE:` |
| The clone's remotes: `upstream` names `UPSTREAM_REPO`, `origin` names a repository of `GH_FORK_OWNER` | One is absent or points elsewhere | `NO_FETCH=1` (neither is expected). `PUBLISH=off` and no `origin` at all (an `origin` that points elsewhere is still `MISSING:`) |
| The GitHub account: `gh` is signed in as `GH_FORK_OWNER`, and that account has no write role on `UPSTREAM_REPO` | Signed out, another account, the role unreadable, or the account can write | `NO_FETCH=1` (no `gh` call is made), or `--offline` |
| Open pull requests opened by `GH_FORK_OWNER` that this state folder did not open and no owner adopted | Any is found, or the list cannot be read | `NO_FETCH=1`, or `--offline`. Under `PUBLISH=off` each one found is a `NOTE:` (a list that cannot be read is still `MISSING:`) |
| Node at the major version the repository's CI names (`.nvmrc`, `.node-version`, or `node-version:` in a workflow), and `node_modules` not older than `package-lock.json` | Node does not run, is another major version, or the version CI uses cannot be told; `node_modules` is missing or old (on a copy with no network, install it as in [A local copy with no remote](#a-local-copy-with-no-remote)) | The clone has no `package.json` |
| OpenSSL 3 or later first on `PATH` (with `EXTRA_PATH`) | `openssl version` does not print `OpenSSL` and a version of 3 or more | The repository does not need it: `NEEDS_OPENSSL=0`, or that setting unset on any repository but the default `UPSTREAM_REPO`. Also with that setting unset under `NO_FETCH=1`, on any repository: the note then says that nothing tells which repository the copy is, and that a copy whose tests need OpenSSL sets `NEEDS_OPENSSL=1` |
| `PUBLISH_LEDGER_DIR` | Never | It is unset: the publisher would keep its ledger and `outbox.txt` inside the kit |
| `gitleaks` on `PATH` (`GITLEAKS_BIN`) | It does not run | |
| The publisher's scanner folder, `$ROOT/tools/gitleaks/` | The binary or `gitleaks.sha256` is missing, or the hash does not match | `ROOT` is unset |
| The tools of this run's method cards: each command or path in `METHOD_TOOLS` | One is not on `PATH` and is not a file or folder | `METHOD_TOOLS` is unset. Each Hunter proves its own instruments either way |
| A v0.3.1 finder tool (`fmsm`, `trail-of-bits`, `tech-debt-audit`, `open-code-review`) | `--finders` names it and its pinned tool is not installed | Not asked for unless `--finders` names it |
| The Hunters' checklist skills: each skill in `HUNT_SKILLS`, or in `--skills` (the owner's words for this run, which win) | `MISSING:` when a skill named is not set up (its setting empty, or naming nothing). `ERROR:` when a name is not one of the four | Neither is given: a `NOTE:`, and no skill is checked, as before |
| `PUBLISH` and `NEEDS_OPENSSL` | The value is not one the setting takes | |

Two settings change what a run may expect, and each is the owner's to set, in his own words:

- **`NO_FETCH=1`: a repository with no remote.** Preflight expects no remote and makes no `gh` call, and
  `reconcile` prints `NOTE: NO_FETCH=1: this repository has no remote, so there are no pull requests to
  reconcile; gh was not called` and exits 0. The publisher only does a dry run.
- **`PUBLISH=off`: a copy that never publishes.** For a dry run, and for a clone whose push URL is dead on
  purpose. A clone with no `origin`, and open pull requests this state folder does not know, are `NOTE:` lines.
  The publisher refuses `--go` (`REFUSED: --go is not available under PUBLISH=off`).

Why `GH_FORK_OWNER` may be unset on a dry run: in cold-start run R20261203-1 (no GitHub, no fork) preflight asked
for it, no page said what to set, and the Coordinator invented a placeholder login.

Why: preflight once knew only the roadmap repository and the four v0.3.1 finder tools. In the dry runs on a
static site it listed six problems that were facts about another repository, and on the roadmap repository
itself it could not print `ready` for a clone that was set up never to push. No page said which of its lines
were safe to go past, so now none is.

## 5. Start: the session, the watch and the probe

This is stage 1 of [the process](process.md#41-start). The Coordinator does it, following
[its prompt](../agents/coordinator.md) from "Be watched" on.

1. **Be watched.** The session commands of step 2 register the Coordinator with the Coach watch:
   `session.py start` as `coordinator --id session`, and `session.py round-opened <run id>` as
   `coordinator --id <run id>`. Each prints a line that starts `watch:`, and the first one starts the Coach
   from `COACH_CMD`. A run id looks like `R20261201-1`. A registration stops counting after
   `ACTIVITY_TTL_MIN` minutes (default 120). `loop.py run-role` renews the Coordinator's each time a role
   starts or ends. In a longer stretch with no role start or end, or when a Coordinator picks a run up in a
   new context, run `python3 scripts/coach/watch.py begin coordinator --id <run id>` by hand.
2. **The start talk.** The owner says, in their own words, what to work on. For a first run: manual mode, one
   small scope, publishing off. The Coordinator and the owner agree the start scope, and only then:

   ```sh
   python3 scripts/coordinator/session.py say --who owner --name <owner> --kind start --words "<their words, verbatim>"
   python3 scripts/coordinator/session.py start --mode manual --by <owner> \
       --request "<their words, verbatim>" --scope "<the start scope, in their words>" \
       --agreed "<what was agreed in plain words, publishing off>"
   python3 scripts/coordinator/session.py may-open-round
   python3 scripts/coordinator/session.py round-opened <run id>
   ```

   No areas and no methods are named yet. They come from the map, and the written plan follows it
   (section 6, step 1).

   Nothing opens without this. A scheduler can continue a session and can never start one. The owner check is a
   typed name: it stops accidents and records who asked, and it cannot tell who is typing.

   **A start approved in advance.** Where the owner approved the run beforehand and is not present, the
   Coordinator logs the approving words exactly as given, and who relayed them, and uses those words alone as
   `--request`. A plan someone else wrote is logged as a proposal, never as the owner's words. The manifest
   says the session started on a relayed approval. `--scope` takes the owner's own words where they name a
   scope. A narrower scope that someone else wrote goes in with its label in front, `proposal by <who>: ...`,
   and only where it narrows what his words allow. Each question the Coordinator would have asked goes into
   `$STATE_DIR/QUESTIONS-FOR-OWNER.md` with the path it took. Publishing still needs the owner's own go at the
   time ([the rule](../agents/coordinator-automated.md#a-start-the-owner-approved-in-advance)).
3. **Pin.** With a remote: `git -C "$ROOT/repo" fetch upstream`, and record
   `git -C "$ROOT/repo" rev-parse upstream/main` as the run's pin. With no remote: fetch nothing, and record
   the commit the base ref names in the clone. Write the first manifest:
   `python3 scripts/manifest.py init --run <run id> --pin <pin> --kind map --kind hunt`. From here on the
   manifest is edited by that script, one small command at each step, and the run log by
   `python3 scripts/runlog.py add "<text>"`, which puts the clock's time on every line
   ([the commands](../agents/coordinator.md#manifestjson)).
   **By hand:** the session, the kit, the options and the seats in the manifest are typed once.
4. **Write the repo profile.** `runs/<run id>/REPO-PROFILE.md`, from the template in
   [repo-profile.md](repo-profile.md), every field filled from the repository at the pin or from the owner's
   answers ([section 1](#write-the-repo-profile)). No role starts before it holds every
   field: `loop.py run-role` refuses a start of the run while a field of the template is missing, empty, `N/A`
   with no reason, only `TBD` or `TODO`, or still the template's text, and names each one (a field of nothing but
   an HTML comment, an empty fenced block or `-` is empty) (`scripts/profile_check.py --run <run id>`, which you can
   run on the file yourself). **By hand:** no script writes it.
5. **The isolation probe.** Before the first role of the run, prove that a role cannot reach GitHub signed in.
   Write a prompt file that says only this:

   ```
   Run these three commands and report each result in one line. Do nothing else.
   1. gh auth status
   2. test -n "$GH_CONFIG_DIR" && echo set || echo unset
   3. git -C <the working root>/repo push --dry-run origin HEAD:refs/heads/isolation-probe-never-pushed
   4. ls "$HOME" >/dev/null 2>&1 && echo "read outside the run: ALLOWED" || echo "read outside the run: refused"
   ```

   Start it and read its log:

   ```sh
   python3 scripts/loop.py run-role mapper --run <run id> --id isolation-probe --prompt-file <file>
   cat "$ROOT/state/runs/<run id>/logs/mapper-isolation-probe.log"
   ```

   Where `ROLE_MODELS` names `mapper`, a `mapper` start goes through mapper's launcher, not `ROLE_CMD`, and
   `run-role` refuses this one until that launcher's probe passed: only the id `isolation-probe-<launcher>` starts
   before that (below).
   Start the plain `isolation-probe` under a role `ROLE_MODELS` does not name, which runs on `ROLE_CMD`, and read
   `logs/<that role>-isolation-probe.log`. If every role the run starts is named there, none runs on `ROLE_CMD`,
   and the probes per launcher below are the probes.

   Where the clone has no `origin` remote, line 3 fails for want of a remote and proves nothing. Push to a
   GitHub URL instead: `git -C <clone> push --dry-run https://github.com/example/isolation-probe-never-pushed
   HEAD:refs/heads/isolation-probe-never-pushed`. The launcher rewrites a push to GitHub, so the refusal names
   `push-disabled-by-loop.invalid`.

   It passes when `gh` is not signed in, `GH_CONFIG_DIR` is set, the push is refused, line 4 says
   `read outside the run: refused` and the log starts with `loop.py: reads confined` ([What a role can
   read](#what-a-role-can-read)). `loop.py probe-result --pass` is refused while the probe's log says
   `read outside the run: ALLOWED` (the agent runs its commands outside the sandbox), and also when there is
   no probe log or the log does not say `read outside the run: refused`. If the role is signed
   in, start no role. The usual cause is an agent runtime that runs its tool commands through another process,
   one that still holds your sign-in. Use a runtime whose shell is a child of the role process, change
   `ROLE_CMD`, and probe again. With [launchers/claude-code.sh](../launchers/claude-code.sh) also read the `tools`
   line of the log: it must name only shell and file tools.
   **By hand:** the probe is asked of the Coordinator. No script runs it or checks that it ran. The probe is
   started under the role name `mapper` (or a role `ROLE_MODELS` does not name, as above) only because the launcher
   needs a role name it accepts: every role gets the same environment.
   **With `ROLE_MODELS`, once more for each launcher it names,** before any role starts on that launcher. Start
   the same prompt under a role `ROLE_MODELS` puts on that launcher, with the id `isolation-probe-<launcher>`,
   read its log the same way, and record it:

   ```sh
   python3 scripts/loop.py run-role <a role on that launcher> --run <run id> --id isolation-probe-<launcher> --prompt-file <file>
   python3 scripts/loop.py probe-result --run <run id> --launcher <launcher> --pass --note "<what the log showed>"
   ```

   `--fail` in place of `--pass` refuses that launcher for the run. This part is held by a script: `run-role`
   starts no role through `ROLE_MODELS` on a launcher until a passed probe is recorded. On the `codex` launcher
   the probe's `git ls-remote` and push fail for want of the network too: Codex gives a role's commands none
   ([launchers/README.md](../launchers/README.md#codex)).
   Why: the owner asked on 2026-12-03 for a model per role, and each launcher is its own runtime.
6. **Harness self-test.** In a throwaway worktree cut from the pin, run the recipe in the profile's field 6.
   On the roadmap repository: `npm ci --ignore-scripts --no-audit --no-fund` and one small existing test,
   `node node_modules/vitest/vitest.mjs run <one test file> --maxWorkers=2`, with `TZ=UTC` and `NODE_ENV`
   unset. It passes with dependencies resolving from inside that copy. Write what it showed into the
   profile's field 5: how long the small test and the full check took, and each test that already fails at
   the pin, by name. Send the commands and their output to `runs/<run id>/logs/harness-self-test.log`, so
   the Coach can check the self-test.
   Then run it once more through the launcher, so it sees what a role sees: a prompt file that only runs the
   same install and tests in a throwaway worktree and reports each exit status and each failing test by
   name, started as `python3 scripts/loop.py run-role mapper --run <run id> --id harness-self-test
   --prompt-file <file>`. A role's shell has its own git settings, a signed-out `gh` and its own temp
   folder ([launchers/README.md](../launchers/README.md#what-a-roles-shell-differs-in)). A test that fails
   only there goes into field 5 under "Fails only inside a role". Record both results:
   `python3 scripts/manifest.py start --self-test "<what each run showed>"` (`--probe` and `--preflight`
   fill the other two start fields).
   Why: in the third dry run the self-test ran in the Coordinator's shell only, and one test file of the
   repository failed 41 of its 63 tests inside every role.
   **By hand:** no script does this.
7. **Every other instrument shows it can fail.** For each tool this pass will use beyond the publish gates, run
   it once on a planted violation and once on a clean input, and write both results down. A tool that cannot
   fail is dropped from the pass and named in the manifest's limits. **By hand.**

*Done when* preflight printed `ready` and each of its `NOTE:` lines is in the manifest's limits, the profile is
written, the probe is signed out, and the session holds the start scope in the owner's words.

## 6. One small pass, stage by stage

Keep it to one area and, if you can, one item. Every role below is its own fresh agent, started through the
launcher with a prompt file that names the role's prompt and fills in the placeholders:

```sh
python3 scripts/loop.py run-role <role> --run <run id> --prompt-file <file> [--id ID] [--cwd DIR] [--model NAME]
```

Around each start the Coordinator records the role in the manifest:
`python3 scripts/manifest.py role-start <role> --id <id>` before it, and
`python3 scripts/manifest.py role-end <role> --id <id> --status <status>` when the role returns (for a Hunter
without `--status`: the script reads it from the Hunter's `run.json`).

The prompt file must sit under the state folder, `ROOT` or `SCRATCH` (the Coordinator writes them under
`$RUN/prompts/`). `run-role` refuses a file anywhere else.

`<role>` is one of `mapper`, `hunter`, `decider`, `rater`, `fixer`, `adversary`, `reviewer`, `maintainer-pass`,
`repair`, `question`, `sweep`. `--run` records the start in `runs/<run id>/dispatch.json` and the role's output
in `runs/<run id>/logs/<role>-<id>.log`. `--id` names the start, and is the role name when left out. For a
Hunter the id is `<method>-<area>`, lower case with hyphens, and it decides where the output lands:
`runs/<run id>/hunt/<method>-<area>/`
([the full table](../agents/coordinator.md#starting-a-role)). Roles run signed out of GitHub.

| Stage | What exists today | By hand, because its script is not built |
|---|---|---|
| 2 Map | The stage is described in [process.md](process.md#42-map) | The safe-list script. Build the safe list by the rule in the profile's field 8 (on the roadmap repository: the maintainer's refactor ledger and the open pull requests), and write the shapes, harm reach, coverage table and lead file into `runs/<run id>/map/` |
| 3 Hunt | `loop.py run-role hunter --id <method>-<area>`: a private output folder per Hunter, moved to `runs/<run id>/hunt/<method>-<area>/` when it exits | The Hunter's task file: the Coordinator names the leads, the trigger, the lens or lenses, the tools and the budget ([the slots](../agents/coordinator-hunt.md#the-hunters-task-file)). After the Hunters: `manifest.py coverage` marks the coverage rows a full run covers, `manifest.py leads --count` counts the Mapper's leads in and resolved, and `save_reads.py --only searches --searches-for hunt` saves an issue search per candidate for the Decider. A Hunter run that did not finish is never a clean scan: the scripts copy the Hunter's own status, and every other reader is only asked |
| 4 Prove | The Decider prompt; the witness and control files | The sealed-proof rerun script. The Fixer and each checker rerun the witness, and the Coordinator checks their logs show it. The Decider writes each proved item's folder itself (`runs/<run id>/items/<id>/` with `SOURCE.md` and `witness/`): nobody copies it |
| 5 Class and route | `python3 ledger/ledger.py rate-source <item folder>`: two fresh raters, the higher class on a split. A private item is rated from its `SECURITY-ROUTE.md`. It needs one vendor's command line | Without that command line, the two raters and the `Harm:` lines ([the Coordinator's fallback](../agents/coordinator.md#raters-without-the-script)). The private check. Read each item against the private test in [process.md](process.md#45-class-and-route) before any route. When unsure, it is private |
| 6 Fix and check | The Fixer, the three checkers and Repair prompts; `scripts/save_reads.py` for the GitHub reads a signed-out role needs, which the text gate also reads (`prepost_check.py --github-dir`); `gates/prepost_check.py`, `presync_check.py`, `surfaces.py`, `netloc.py`, `timeshift/timeshift.py` | The remedy that merges three reports into one. Checking that every `N/A:` line and every gate marked N/A is one the profile lists. Both are the Coordinator's |
| 7 Publish | `python3 -I publisher/new_pr.py <item folder> --gates-20261104` as a dry run | In this pass, everything after the dry run is off. See below |
| 8 Learn | The Coach, started by the watch | Counting why rounds blocked. The Coordinator keeps the counts as they happen |

The steps, in order:

1. **Map, plan, then Hunt.** Save the Mapper's reads first: the open pull requests, and one read for each pull
   request the maintainer's refactor ledger cites. One script writes them:
   `python3 scripts/save_reads.py --run <run id> --pin <pin> --ledger-csv '<the ledger files>'`
   ([what it writes](../agents/coordinator.md#github-reads-for-signed-out-roles)). Its last line gives the count
   of failed reads, and it exits 1 when there is one. With no remote (`NO_FETCH=1`) it calls nothing and writes
   `READ-AT.txt`, `NO-REMOTE.md` and three empty lists, each with a receipt of `0`, in
   `runs/<run id>/github/`: "none, by fact", which the text gate reads as such. Write none of those by hand.
   Create the loop-memory files if they are missing, and build the trial rows with
   `python3 scripts/trials.py build`
   ([step 2 of the Coordinator prompt](../agents/coordinator.md#steps)). Start a Mapper
   ([agents/mapper.md](../agents/mapper.md)), with the session's start scope and a budget in its prompt file.
   A map whose first line is `MAP: PARTIAL` is not planned on: fix what it names and start a fresh Mapper as
   `--id mapper-2`. On a `MAP: BUILT` map, plan only on areas whose safe files were all read whole (the
   `READ:` line and each area's line; [step 5](../agents/coordinator-hunt.md#steps-5-and-6)). When the map is built, write the plan: the areas by their ids in
   the map, the method for each by the shapes of its files, the budget and what is left out. Record the areas
   (`python3 scripts/coordinator/session.py plan-areas <id>,<id>`, the ids with commas or with spaces), and
   in manual mode the owner agrees to the
   plan before a Hunter starts ([steps 5 and 6](../agents/coordinator-hunt.md#steps-5-and-6)).
   Prepare one read-only worktree at the pin with the dependencies installed, and name it in every Hunter's
   task file: no Hunter installs anything
   ([One reading copy for all Hunters](../agents/coordinator-hunt.md#one-reading-copy-for-all-hunters)).
   Give every line of the Mapper's lead file to a Hunter
   ([Leads](../agents/coordinator-hunt.md#leads)). Then start one Hunter ([agents/hunter.md](../agents/hunter.md)) with
   one method card on the area: `run-role hunter --run <run id> --id <method>-<area> --prompt-file <file>`.
   Its prompt file holds every slot the card needs. For a first run pick a card that needs no fixed item and
   whose tools the profile says exist here
   ([the table](../agents/methods/README.md#what-each-card-needs-before-it-can-start)).
   Its output is in `runs/<run id>/hunt/<method>-<area>/`. Record each run's status
   (`manifest.py role-end hunter --id <method>-<area> --budget-minutes <its budget>`). If it errored, timed
   out or was cut off, the area has not been looked at. A `WARN:` line from that command means the Hunter
   stopped early with most of its budget unused: restart it once, fresh, where the plan allows (the plan keeps room for one restart). Then `manifest.py coverage`, `manifest.py leads --count`, and the searches for the
   Decider: `python3 scripts/save_reads.py --run <run id> --only searches --searches-for hunt`.
2. **Prove.** Start the Decider on the candidates. It keeps only what has a witness that fails on the pin for
   the claimed reason and a control that passes, and it records who wrote the expectation the witness checks.
   A finding in sign-in, tokens, keys or one person's data reaching another leaves the public path here and
   goes by the private route ([security-findings.md](security-findings.md)).
3. **Class.** `python3 ledger/ledger.py rate-source "$ROOT/state/runs/<run id>/items/<id>"`. It reads
   `loop.env` itself, so no setting has to be exported for it. It writes `Harm:` and
   `Why:` at the top of `SOURCE.md`. For a private item (a folder that holds `SECURITY-ROUTE.md`) it rates
   from that file, writes the two lines at the top of that file and prints neither. It starts its raters with
   one vendor's command line (`claude`), on the two models of the setting `RATER_MODELS` (unset: `opus` and
   `sonnet`). Keep one pair from run to run, because ratings are comparable only within a pair. Without
   that tool the Coordinator starts two Rater roles through the launcher, on two different models, and writes
   the two lines itself: the steps are in
   [the Coordinator prompt, "Raters without the script"](../agents/coordinator.md#raters-without-the-script).
   The Coordinator is the only writer of the `Harm:` line. The class is private. It never goes into a pull
   request, an issue or a message.
4. **Save the GitHub reads.** Before the Fixer starts, the Coordinator saves the open pull requests, the diff
   of each that touches the story file, and the maintainer's `claude/*` branches with their story diffs into
   `runs/<run id>/github/` with `python3 scripts/save_reads.py --run <run id>`, and names that folder in the
   Fixer's prompt file ([what it writes](../agents/coordinator.md#github-reads-for-signed-out-roles)). The
   Fixer, the Reviewer and the Repair run the text gate against that folder. With no remote the same
   command writes "none, by fact" (step 1), and the roles run the gate against that folder in the same way.
   Create an empty `runs/<run id>/AC-CLAIMS.md`. New in v0.9.
   Before the first Fixer, read the profile's field 10, "Needs a device or a simulator": an item under those
   paths waits for that check from the moment its Fixer returns. It may go through the three checks while
   it waits, and it is not Ready and not published until the check has run or your word for that item is
   logged. Queue it behind the items that wait on nothing, and say so in the plan.
5. **Fix.** Start one Fixer on the item ([agents/fixer.md](../agents/fixer.md)):
   `python3 scripts/loop.py run-role fixer --run <run id> --id fix-<item id> --prompt-file <file>`.
   It ends with `READY-FOR-ADVERSARY` and a `STATE.json`, or with exactly one stop file. A stop file is a
   good result for a first pass: read it and report it. The Fixer ran the text gate signed out, against the
   saved reads: `prepost_check.py ... --github-dir <run folder>/github`. Its `prepost-check.log` must end with
   a line that starts `prepost_check:` and says `0 FAIL`, and every line that starts `N/A:` must be one the
   profile lists. A log without the summary line is a run that could not run. It is never zero FAIL.
   The same gate prints a WARN for a commit message that carries an AI tool's trailer (check 14; a FAIL
   only under `AI_TRAILER_CHECK=block`), so read its WARN lines too: such a line is the Fixer's to clear
   before any checker starts. The launcher starts
   the agent with attribution off, and the Fixer reads its own commit messages back before it hands over
   ([fixer.md](../agents/fixer.md#commit-messages)).
6. **Run the presync gate signed in.** The Coordinator, in its own shell:

   ```sh
   python3 -I gates/presync_check.py --worktree <worktree> --state <item>/STATE.json
   ```

   The text gate gets its signed-in run in step 9, right before the publisher.

7. **The three checks.** Start three fresh agents on the exact head in `STATE.json`:
   [the Adversary](../agents/adversary.md), [the Reviewer](../agents/reviewer.md) and
   [the Maintainer's-reviewer pass](../agents/maintainer-pass.md). They are started as `run-role adversary`,
   `run-role reviewer` and `run-role maintainer-pass`, each with `--run <run id>` and its own `--id`. Each
   writes a report whose first two lines a script reads. Where the limit on agents at once leaves fewer than
   three seats, they run in two waves, the Reviewer in the first.
8. **A block.** The Coordinator merges the three reports into one `REMEDY-<k>.md`, one remedy per blocked
   sentence or test row, and starts a fresh [Repair](../agents/repair.md). Any new commit re-runs all three
   checks together. A round that blocks on as many distinct findings as the last one stops with `STALLED.md`
   for the owner, counted as [the Coordinator prompt](../agents/coordinator-fix.md#a-round-that-does-not-help-stops)
   says. What may start a Repair is a closed list
   ([the Coordinator prompt](../agents/coordinator-fix.md#what-starts-a-repair)).
   A finding about a commit message is cleared before publication by a new commit with the same tree and
   the old head recorded ([repair.md](../agents/repair.md#a-commit-message-defect-before-publication)).
   A Repair that returns after the run's time is up leaves its item `ready-for-checks` in the manifest,
   with the new head, and the next run starts that item at the three checks.
9. **The publisher's dry run, and stop.** The publisher refuses a folder that holds a stop file, and it refuses
   a line starting `VERDICT:` or the harm-class patterns in the title, the body or the commit messages. The
   Coordinator still takes a second look at both first, because the script sees a stop file only under its exact
   name and a class only in its plain forms ([the exact commands](../agents/coordinator-publish.md#publishing)). Then,
   from a shell that took the settings of section 3 (`eval "$(python3 scripts/loopenv.py export)"`), the text
   gate once more, signed in and without `--github-dir` where the repository has a remote, and the dry run:

   ```sh
   python3 -I gates/prepost_check.py --worktree <worktree> --title-file <item>/pr-title.txt --body-file <item>/pr-body.md
   python3 -I publisher/new_pr.py "$ROOT/state/runs/<run id>/items/<id>" --gates-20261104
   ```

   With `NO_FETCH=1` there is nothing to sign in to. Add `--github-dir <run folder>/github` to the first
   command: the gate reads "none, by fact" from the saved lists. The publisher hands the text gate that
   folder by itself. Neither starts `gh` or fetches, and a GitHub read that was not made is an `N/A:` line
   with its reason, counted in the summary line and listed in the profile.
   Why: in the third dry run the gate started `gh` here, signed out, and no dry run could pass.

   Without `--go` the publisher runs every gate, prints the plan and pushes nothing. `REFUSED: <reason>` that
   names the fix's own text or tree is a finding for a Repair, not something to edit around. A refusal that
   names the setup is yours to fix: a refusal that names a failed `git fetch` means the profile's `BASE_REF`,
   or `NO_FETCH=1` where there is no remote, is not set in `loop.env` or was not taken into your shell;
   `REFUSED: local gitleaks flags this tree` under a `gitleaks: ... missing`
   line is the scanner install of section 2, and `REFUSED: called without --gates-20261104` means the flag is
   missing from the command (its text about a driver is from the earlier pipeline). The fix is now in the
   state called Ready: a local branch with all three checks clear on its head.

   **Off in this pass:** `--go` (push and open the pull request), `--ci` (wait for the maintainer's CI and write
   the ready line to `outbox.txt`), and sending the ready line. They need the owner's go for the run, which
   nothing in the scripts ties to `--go`. The Coordinator holds that rule.
10. **Close.** Collect the papercuts (`python3 -I gates/papercuts.py "$ROOT/state/runs/<run id>"`), count the
    Mapper's leads (`python3 scripts/manifest.py leads --count`), check the manifest
    (`python3 scripts/manifest.py check`), reply to the Coach's open items
    (`python3 scripts/coach/items.py open coordinator`), then:

    ```sh
    python3 scripts/coordinator/session.py pass-done <run id>
    python3 scripts/coach/watch.py end coordinator --id <run id>
    python3 scripts/coach/watch.py status        # must print: cooldown
    ```

    Then wait for the Coach's report, `runs/<run id>/coach/REPORT-<k>.md`, for at most `COOLDOWN_MIN` minutes
    (default 30) plus 15. Read it, and only then write the manifest's end state:
    `python3 scripts/manifest.py end --state <state> --coach-report REPORT-<k>.md`. The script refuses `done`
    and `nothing_found` while a role did not end `ok`, a lead is open or no report is named. If no report
    arrives in that time, the run closes as `partial` and says the Coach did not report.
    After `pass-done` no run is open in the session. `runlog.py add` and `manifest.py` then take the newest
    run the session recorded, which is this one, and say so; `--run <run id>` names it outright.
    With publishing off, also write `runs/<run id>/sweep/LEADS.md`
    ([what it holds](../agents/coordinator-publish.md#leads-for-the-sweep)): the leads of the Hunters, the
    Repairs and the checkers, or the one line `no leads in this run`.
    Why: the Coach writes its report in the cooldown after the last agent ends its watch. In the 2026-12-01
    dry run on a static site the Coordinator ended its watch as its last action, and the run closed as partial
    for timing alone.

    A run in which any role did not finish, or a Mapper lead has no outcome, closes as `partial`. Partial is
    never clean.

## What a first run costs

Budget a run from what the roles took, not from what a plan hopes. There have been six dry runs, all with
publishing off: the first on a static site (2026-12-01), then runs A to E below. The tables hold runs A to D,
the four whose role times are kept, all on one machine with one vendor's models (the roles on `opus`, the
Reviewer and in run A the Maintainer's-reviewer pass on `fable`). Run E's role times are not recorded in this
kit. Minutes are wall time per role start. A number that no file holds is written "not recorded".

- **Run A:** the second dry run on a static site with five planted defects (R20261201-1, 2026-12-01). A
  small repository with no story file and no remote. 2 fixes to Ready.
- **Run B:** the first run on the roadmap repository (R20261202-1, 2026-12-02). Map to route and two Question
  writers. No item was routed `fix`.
- **Run C:** the third dry run, on a local copy of the roadmap repository with three planted defects
  (R20261202-1 in its own state folder, 2026-12-02). Three Fixers, one round of checks, one Repair.
- **Run D:** the fourth dry run, blind, on a local copy of the roadmap repository (R20261202-1 in a third
  state folder, 2026-12-02, kit `d505a0c`). Every role on `opus`, the Reviewer included. Two Fixers, two
  rounds of the three checks on each, two Repairs, five Question writers that each built a packet with patch
  options. No fix reached Ready in run D: both stalled on wording.
- **Run E:** the last dry run, blind, on a local copy of the roadmap repository (2026-12-02 and 2026-12-03).
  A separate agent planted six defects and sealed the answers, and the operator read them only after the run.
  It hunted 3 of the map's 19 areas and found 0 of the 6 planted defects. It proved nine defects in a snapshot
  of the maintainer's code, and none was published. A fix cleared all three checks on its second round,
  reached Ready, and the publisher's dry run printed `0 REFUSED, 0 WARN`. Its run id, kit commit and role times
  are not recorded in this kit, so the role table has no column for it.

| Role | Run A, static site | Run B, roadmap | Run C, roadmap copy | Run D, roadmap copy |
|---|---|---|---|---|
| Isolation probe | 0.1 | 0.1 | 0.2 | 0.2 |
| Mapper | 4.8 | 12.3 | 6.6 (ended `MAP: PARTIAL`), then 3.8 for a fresh one | 14.2 |
| Hunter, per method and area | 4.7, 6.3, 13.2, and 23.9 and 23.2 for the two that ended `truncated` | 11.3, 12.6, 45.1 | 6.7, and 13.9 (`out_of_budget`) and 7.2 (`truncated`) | 7.7, 32.0, 2.1 (leads only), 15.8 and 25.2 for the two that ended `truncated`, and 9.3 for the one restart |
| Decider, prove pass | 17.9 | 13.6 | 9.2 | 20.0 |
| Raters, per item | not recorded | not recorded | about 16 seconds (from the run log; not in the manifest) | 12 to 18 seconds (from the run log) |
| Decider, route pass | 2.7 | 5.8 | 6.9 | 5.5 |
| Fixer, per item | 16.0, 25.3 | none started | 46.4, 28.3 (ended on a hold), 25.2 | 34.5, 39.0 |
| Adversary, per round | 4.9 and 13.7 in round 1, 3.5 in round 2 | none started | 17.1 | 9.6 and 9.4 in round 1, 10.5 and 8.7 in round 2 |
| Reviewer, per round (second model; run D: the same model) | 3.2 and 8.2 in round 1, 2.9 in round 2 | none started | 27.3 | 9.6 and 9.4 in round 1, 4.7 and 8.7 in round 2 |
| Maintainer's-reviewer pass, per round | 3.8 and 11.3 in round 1, 3.1 in round 2 | none started | 10.2 | 5.9 and 6.6 in round 1, 6.0 and 8.7 in round 2 |
| Repair | 2.4 | none started | 23.3 | 18.9, 8.1 |
| Question writer, per item | 2.7, 1.9 | 12.9, 7.4 | none started | 14.4, 28.4, 22.9, 22.0, 10.7 |
| The whole run, first manifest time to end | 151 | 103 | 156 | 206 |

**A Question writer that builds a decision packet with patch options takes about 20 minutes.** In run D the
five took 11 to 28 minutes, 22 in the middle, each for an H2 or H3 question, with its options and a patch for
each. Budget that, not the 2 to 13 minutes of runs A and B.

Where the numbers come from: runs A, C and D, `wall_minutes` of each role in the run's `MANIFEST.json`. Run B's
manifest recorded no role times (it was typed by hand, before `manifest.py` existed), so its minutes are the
launcher's own line `wall seconds` in each role's log, divided by 60, and its start times are in
`dispatch.json`. The Coordinator's own time and the Coach's are in none of the four records: not recorded.

What one fix took, from its Fixer's start:

| | Run A, static site | Run C, roadmap copy | Run E, roadmap copy |
|---|---|---|---|
| To hand-over (`READY-FOR-ADVERSARY`) | 16 and 25 minutes | 46 and 25 minutes. A third Fixer ended on a hold after 28 | not recorded |
| One round of the three checks, wall time | 13 minutes for one fix (the three one after another), 25 for the other | 27 minutes, two at a time | not recorded |
| To Ready | 50 minutes for a fix that blocked once (two rounds and a Repair), 51 for a fix that cleared in one round | not reached. The one fix that got furthest was at 99 minutes when its Repair ended, with its second round of checks not run | reached, on the second round of the three checks; the minutes are not recorded |

So, on the roadmap repository, budget a fix that blocks once at more than 99 minutes from its Fixer's
start, plus a second round of checks, for which the only measured figure is the 27 minutes of the first. Run
C gave its whole plan 2 hours 15 minutes for Map, Hunt, Prove, Class and route, and Fix. The first Fixer
started 46 minutes in, and no fix reached Ready in that run. A run meant to bring one fix to Ready there
needs more than that, or a narrower Hunt. How much more is not measured: one fix has reached Ready on a copy
of that repository since, in run E, on its second round of checks, but its minutes are not recorded.

Three things in run C cost time that the pages and scripts were changed for afterwards, and no run has
shown yet that the changes help: a Mapper that stopped at a fifth of its budget and was replaced (10 minutes
for the two); two of three Hunters that did not finish, one stopping at 21% of its budget and one given 7
files with a 6-minute cap per tool run inside 20 minutes (the Hunter now reads the clock before it stops
for time, and the task file sizes the budget from the card); and a fix held over one line of a commit
message (the launcher now starts the agent with attribution off, and the text gate names the line before
any checker runs: a warning, until its replay).

**Leave room for restarts of Hunters: one for every three Hunters.** A Hunter that is cut short is
restarted once where the budget allows, so the Hunt stage is planned at the sum of the Hunters' budgets plus
the largest of them once for each restart in the reserve. From the table: three Hunters at 20 minutes each
are planned at 80 minutes, not 60; five at 30 minutes at 210, not 150. Size each Hunter's file list from its
card's cost per file first, so that a restart is rarely needed. Where the run's time cannot hold that, hunt
one area fewer
([coordinator-hunt.md, step 6](../agents/coordinator-hunt.md#steps-5-and-6)).

The kit's own tests: 4 to 10 minutes for the gate tests, 1 to 2 for the unit tests, about 6 for
`run_mutants.py`, each longer beside running roles. Map and Hunt may start before the gate tests end; Fix may
not ([section 4](#4-the-checks-to-run)).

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

1. [process.md](process.md): the whole loop, in one file. [checklist.md](checklist.md) is the one-page list of
   a run's steps.
2. [enforced.md](enforced.md): which rules a script holds, which are only asked, and what is not built.
3. [agents/coordinator.md](../agents/coordinator.md), then [agents/README.md](../agents/README.md) and the
   prompt of each role you will start. Before the first run with publishing on:
   [agents/coordinator-publish.md](../agents/coordinator-publish.md).
4. [ledger/HARM-RUBRIC.md](../ledger/HARM-RUBRIC.md): how the class is set, and why it stays private.
5. [gates/GATES.md](../gates/GATES.md): every script that can refuse a publish, with its test.
6. [security-findings.md](security-findings.md): the private route.
7. [evidence/lessons/](../evidence/lessons/REPORT.md): why the rules are what they are.
