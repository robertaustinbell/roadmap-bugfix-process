# Launchers

A launcher is the command the kit uses to start one role as a fresh agent. `scripts/loop.py run-role`
takes the command from the setting `ROLE_CMD`, adds the role's prompt as the last argument, and runs
it in a scrubbed environment. `scripts/coach/watch.py` starts the Coach from `COACH_CMD` as written.

This folder holds two launchers: [claude-code.sh](claude-code.sh), for Claude Code, and
[codex.sh](codex.sh), for the Codex command line. Who reads this page: the person who fills in `loop.env`, and the
Coordinator, which picks each role's model.

- **One agent for every role:** set `ROLE_CMD` and `COACH_CMD` to one launcher, as below.
- **A launcher and a model per role:** set `ROLE_MODELS` as well ([A model per role](#a-model-per-role)). A role it
  does not name keeps `ROLE_CMD`.

Why it exists: `loop.env.example` names an agent command and gives no working value for it. A bare
`claude -p` stops at its first permission prompt, and it has web tools and sub-agents that no role
may use.

## What you need

1. The Claude Code command line, on `PATH` as `claude`, signed in. Check both without starting an agent:

   ```sh
   claude --version
   claude auth status
   ```

2. Python 3.9 or later as `python3`, and `bash`. The kit needs both already.

*Done when* both commands answer and `claude auth status` shows a sign-in.

## Point the settings at it

In `loop.env`, with the kit's path written out in full. `loop.env` expands no variables, and a role
that is started with `--cwd` would not find a relative path.

```
ROOT=<the working root, in full>
ROLE_CMD=<kit path, in full>/launchers/claude-code.sh <model A>
COACH_CMD=<kit path, in full>/launchers/claude-code.sh <model B> "Read and follow <kit path, in full>/agents/coach.md exactly."
```

- `<model A>` and `<model B>` are what `claude --model` takes: an alias (`claude --help` of version
  2.1.331 names `fable`, `opus` and `sonnet`) or a full model name. Leave the model out and Claude Code
  uses its own default, which the role's log then names.
- A default pair, which the owner can change: `opus` for `ROLE_CMD` (model A) and `sonnet` for `COACH_CMD`
  (model B). Two models of one vendor, recorded as weaker ([below](#two-models-from-one-vendor)). Keep one pair
  from run to run, and log a change in `$STATE_DIR/config-changes.md`.
  Why: in cold-start run R20261203-1 no page named a model per seat, and the Coordinator chose this pair.
- `ROOT` must be set in `loop.env`, not only exported. The launcher writes under `$ROOT/role-runs/`
  and refuses to start without it.
- With `ROLE_MODELS` set, a role it names starts from its own launcher and model, and `ROLE_CMD` starts the rest
  ([A model per role](#a-model-per-role)).
- `ROLE_PASS` stays unset when Claude Code is signed in through `claude auth login`: the sign-in is
  kept under the home folder (on macOS, in the keychain), and a role gets `HOME`. With an API key, set
  `ROLE_PASS=ANTHROPIC_API_KEY`. A login held in a variable whose name ends in `TOKEN` cannot reach a
  role today: `run-role` refuses such a name ([enforced.md](../docs/enforced.md), the not-built list).
- The file must be executable (`chmod +x launchers/claude-code.sh` if a copy lost the bit). Preflight
  checks that the first word of each command can be run, and runs `claude-code.sh --check`, which starts no
  agent and says whether `claude` is installed and `claude auth status` shows a sign-in.

*Done when* `python3 scripts/loopenv.py check` prints `ok` and
`python3 scripts/loopenv.py show` shows the three lines with full paths.

## Start a role, and only this way

```sh
python3 scripts/loop.py run-role <role> --run <run id> --prompt-file <file> [--id ID] [--cwd DIR]
```

Never start `claude-code.sh` by hand. It turns permission prompts off, because a headless role has
nobody to answer one. That is safe only inside the environment `run-role` builds: no GitHub token, no
SSH agent, `gh` signed out, every `git push` to a network remote refused. Started any other way the
script refuses and exits 2. The Coach's start by `scripts/coach/watch.py` is let through only with the
one-time start record watch.py writes for it and names in `COACH_START`; the launcher checks the record
and removes it. A start that sets `COACH_TRIGGER` without one is refused, exit 2.
Why: prompts off plus your own sign-in is an agent that can push.

What a role gets: the shell and file tools (Bash, Read, Edit, Write, Glob, Grep), no web tool, no
sub-agent, no MCP server, and none of this machine's own skills, hooks, plugins or `CLAUDE.md` files.

### No attribution lines

The launcher starts the agent with `--settings '{"attribution":{"commit":"","pr":""}}'`. Claude Code by
default ends a commit message with a `Co-Authored-By:` trailer that names it, and a pull request text with a
"Generated with" line. With both texts empty it adds neither.

- Checked on Claude Code 2.1.331: `claude --help` lists `--settings <file-or-json>`, and that version's own
  description of the `attribution` setting reads "Attribution text for git commits, including any trailers.
  Empty string hides attribution." No agent was started to check it, so the first Fixer commit of a run is
  its first real check. `tests/test_launcher.py` checks, with a stand-in for `claude`, that the launcher
  hands the setting over.
- On another version, look for `--settings` in `claude --help` and for `attribution` in that version's
  settings reference before the first role. The older setting `includeCoAuthoredBy` is marked deprecated in
  2.1.331, and the launcher does not use it.
- The net behind it is the text gate: check 14 of `gates/prepost_check.py` names a commit message between
  the base and `HEAD` that carries an AI tool's trailer, unless the profile sets `ALLOW_AI_TRAILER=1`. It is a
  WARN line until the check has been replayed on real history, and a FAIL under `AI_TRAILER_CHECK=block`
  ([GATES.md](../gates/GATES.md)). And
  the Fixer reads its own commit messages back before hand-over
  ([fixer.md](../agents/fixer.md#commit-messages)).

Why: in the third dry run (2026-12-02) one of three Fixers added the co-author line the runtime asked for.
The repository's own rules forbid it. The fix was blocked in round 1, and the Repair then held it, because
taking the line out meant rewriting a commit three checkers had read.

### What a role's shell differs in

`loop.py run-role` builds the role's environment, and three things in it can change what a repository's own
tests do. Name each test they break in the profile's field 5, under "Fails only inside a role".

- **Git settings come in as command-line config.** The credential helpers are turned off, every push to
  GitHub is rewritten to fail, and `core.hooksPath` names a folder whose only hook, `pre-push`, refuses every
  push to a network remote (any URL but a local path or a `file:///` URL) and every push through a remote
  whose config names a remote helper (`remote.<name>.vcs`) or a receive-pack command (`remote.<name>.receivepack`), through `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_<n>` and `GIT_CONFIG_VALUE_<n>`.
  `git config --show-origin` shows them as "command line", and neither `GIT_CONFIG_GLOBAL` nor
  `GIT_CONFIG_NOSYSTEM` switches them off. A repository test that reads `credential.helper`, pushes to a
  network remote (a server it starts on 127.0.0.1 included), pushes through its own remote helper or
  receive-pack command, or relies on the repository's own hooks can fail inside every role and pass in
  your shell. On the roadmap repository that is `tools/loop-push.test.ts` (41 of 63 tests in the third dry run).
- **Your own global and system git config are not read.** `GIT_CONFIG_GLOBAL` names a file of the role's own
  that holds only your `user.name` and `user.email`, and `GIT_CONFIG_NOSYSTEM` is set. An alias, a default
  branch name or any other setting from your `~/.gitconfig` is missing inside a role.
- **`gh` is signed out,** through an empty `GH_CONFIG_DIR`.
- **The temp folder is `$SCRATCH/tmp`** where the setting `SCRATCH` is set, so a tool's temp files land
  where the role pages allow.

So the harness self-test runs once in the Coordinator's shell and once through `run-role`
([coordinator.md](../agents/coordinator.md#instruments-and-the-harness)). The launcher does not narrow the
git rewrite to leave such a test alone: the rewrite is what keeps a role from pushing.

Where the output goes:

| What | Where |
|---|---|
| The summary: stream file path, model, tools, turns (Codex: steps), wall seconds, the final reply, the exit code | The role's log, `$RUN/logs/<role>-<id>.log`, written by `run-role` |
| The full stream, one JSON record per line, as it happens | `$ROOT/role-runs/<UTC time>-role-<pid>.jsonl` (`-coach-` for the Coach) |

The Coordinator takes each role's model, turns and wall time for the usage table from the summary.
A stream can hold several result records (the agent goes on after a background task ends): `claude-code.sh`
sums turns and wall time over every one of them, and prints `not reported` for a count that one of them
lacks, never a smaller sum. The reply and `ended as` are the last record's.

**The first start of a run is the isolation probe**
([first-run.md, section 5](../docs/first-run.md#5-start-the-session-the-watch-and-the-probe)). Read its
summary as well as its three answers: the `tools` line must name only the six tools above. A web tool,
or a tool that starts an agent, on that line means this version of Claude Code reads the flags another
way. Start no role, and tell the owner.
Why: the flags were checked against `claude --help` of version 2.1.331 and against a stand-in for
`claude`. No agent was started when this launcher was written, so the probe is its first real run.

On another version, compare first: `claude --help` must list `--print`, `--model`, `--tools`,
`--strict-mcp-config`, `--safe-mode`, `--settings`, `--dangerously-skip-permissions`, `--output-format` and
`--verbose`. The launcher sets no turn limit: that version's help lists no flag for one. The
Coordinator's wall-time cap on each role is the budget.

## A model per role

The setting `ROLE_MODELS` names, for any role, which launcher starts it and on which model:

```
ROLE_MODELS=hunter=codex:gpt-5.6-terra,fixer=claude-code:opus,coach=claude-code:fable
```

- **The form.** Comma-separated `role=launcher:model` pairs. `role` is a name `loop.py run-role` takes (`mapper`,
  `hunter`, `decider`, `rater`, `fixer`, `adversary`, `reviewer`, `maintainer-pass`, `repair`, `question`, `sweep`),
  or `coach`. `launcher` is the name of a file `launchers/<launcher>.sh` in this kit: `claude-code` or `codex` today.
  `model` is what that launcher takes as its model (`claude --model` for one, `codex exec -m` for the other).
- **A role not named keeps today's way.** It starts from `ROLE_CMD`, and the Coach from `COACH_CMD`. Both stay
  required settings.
- **`--model` still wins for one start.** `run-role <role> --model <name>` hands the role's launcher that model in
  place of the one in `ROLE_MODELS`.
- **Checked before the run.** `python3 scripts/loopenv.py check` and `python3 scripts/loop.py preflight` print a
  line that starts `ERROR:` for a pair written wrong (an unknown role, a role named twice, an empty model) and
  `MISSING:` for a launcher file that is not in this folder, or whose `--check` fails: its command line is not
  installed or not signed in. Each line stops a run.
- **One isolation probe per launcher, in every run.** `run-role` refuses to start a role through `ROLE_MODELS` on
  a launcher until a probe of that launcher is recorded as passed in the run
  ([coordinator.md](../agents/coordinator.md#the-isolation-probe)). A launcher whose probe shows a GitHub sign-in
  or a push that works is refused for the run.
- **Recorded.** `dispatch.json` holds the launcher, the model and which setting chose them (`via`) for every start,
  and `manifest.py role-end` copies the launcher and the model into the role's entry in the manifest.

Why: the owner asked on 2026-12-03 to use a different model in each role, for example one vendor's model for the
Hunters, another for the Fixer and a third for the Coach.

**Two vendors are allowed, and encouraged for the checks.** The three checkers (the Adversary, the Reviewer and
the Maintainer's-reviewer pass) may each run on a different launcher and model. Checks on models of one family are
weaker evidence than checks on two families ([process.md, section 4.6](../docs/process.md#46-fix-and-check)), and
the manifest now says which model each check ran on.

## Codex

[codex.sh](codex.sh) starts a role as `codex exec`, headless. It keeps every guarantee of `claude-code.sh`: it
refuses to run unless started by `run-role` or `watch.py`, it writes the stream under `$ROOT/role-runs/`, and it
prints a summary (model, tools used, steps, wall time, tokens, the final reply) that `run-role` saves as the role's
log.

1. **Install and sign in** the Codex command line. Where `codex` is not on `PATH` (on macOS a Codex that came
   inside a desktop app sits in that app's bundle), set `CODEX_BIN` in `loop.env` to its full path. Check without
   starting an agent:

   ```sh
   <codex command> --version
   <codex command> login status
   <kit path>/launchers/codex.sh --check
   ```

   *Done when* the last prints `codex.sh: ok: ...`.
2. **Name it in `ROLE_MODELS`**, for example `hunter=codex:<model>`. `<codex command> debug models` lists the
   models the sign-in offers.
3. **Probe it** in the run, before any role on it ([coordinator.md](../agents/coordinator.md#the-isolation-probe)).

What a Codex role gets, and why:

- **The sandbox `workspace-write`, with no network.** A role's commands may write only in its working folder, in
  `$ROOT`, `$STATE_DIR`, `$SCRATCH`, a Hunter's private folder and the temp folder, and they cannot reach the
  network. `read-only` would stop a role from running tests or writing its files; `danger-full-access` would drop
  the one wall Codex adds to the scrubbed environment. The model call itself is Codex's, outside the sandbox.
  Why: in the isolation probe of 2026-12-03 `git ls-remote` to GitHub failed for want of the network, and the push
  was refused twice over.
- **Approvals off** (`approval_policy="never"`), as `claude-code.sh` turns prompts off: a headless role has nobody to
  answer one.
- **No web search, no sub-agents, no apps, plugins, hooks, browser, computer use or image generation,** and
  commands run in a plain shell, not a login shell that would read your shell profile.
- **A Codex home of its own for each start,** `$ROOT/role-runs/.codex-home/<stamp>/`, holding only a link to the
  sign-in file of your Codex home (`$CODEX_HOME`, else `$HOME/.codex`), and removed when the agent ends. So no
  role gets this machine's Codex settings, MCP servers, skills or AGENTS.md, and no role sees state an earlier
  role left there. The repository's own AGENTS.md is kept out too (`project_doc_max_bytes=0`), as `--safe-mode`
  keeps `CLAUDE.md` out of a Claude Code role.
  Why: the probe showed Codex keeps a goals list, a queue and thread state in its home, and `codex debug
  prompt-input` on a made-up home showed no flag keeps the home's own skills out.

What it costs, from the probe of 2026-12-03:

- **No install that downloads.** `npm ci` on a cold cache fails inside a Codex role. The harness self-test through
  `run-role` shows it. Run a role that must install on another launcher.
- **No commit in the working folder's own git.** With the working folder a clone or a worktree, `git commit`
  failed ("Operation not permitted" on `index.lock`): Codex keeps that git data read-only. A commit in a worktree
  under `$ROOT`, with the working folder elsewhere, worked. So a Fixer or a Repair on Codex is started with `--cwd`
  set to its item folder, never to its worktree, and the launcher prints a `NOTE:` line in the log when the working
  folder holds `.git`.
- **No turn count.** Codex runs one turn per `exec`. The summary gives steps (each command, edit and message the
  agent completed) and says `turns not reported`, so the manifest's `turns` stays null and the usage table says
  "turns not reported".
- **A sign-in kept only in the keychain cannot reach a role.** The role's home links to `auth.json`; `--check`
  says when there is none. A refreshed sign-in that Codex writes over the link is kept, and the launcher says so.
- **No attribution setting.** Codex 0.173's help names none, and the probe's commit carried no trailer. The text
  gate's check 14 stays the net.

Flags checked against `codex exec --help` of Codex CLI 0.173.0-alpha. On another version compare first: the help
must list `--json`, `--sandbox`, `--skip-git-repo-check`, `--ephemeral`, `--ignore-user-config`, `--ignore-rules`,
`-c`, `--disable`, `-C`, `--add-dir`, `-m` and `-o`.

## Adding a launcher

A launcher for another agent (a Gemini command line, say) is one new file here, `launchers/<name>.sh`, and nothing
else in the kit changes: `ROLE_MODELS` finds it by its name. It must:

1. take `[model] <prompt>` as `claude-code.sh` does, the model optional and first, the prompt last;
2. refuse to start unless the environment is the one `run-role` builds, or `COACH_TRIGGER` is set and
   `COACH_START` names a fresh start record from `watch.py` (check it and remove it as the two launchers here do,
   `coach_start_taken`; refuse when it does not), and then scrub itself as they do;
3. give the role no web tool, no sub-agent and none of this machine's own settings, and turn the agent's own
   attribution lines off where it has any;
4. write the stream under `$ROOT/role-runs/` and print a summary with the model, the tools, turns or their
   nearest equivalent (a line `<name>.sh: turns N | wall seconds S` when it counts turns), the wall time and the
   final reply, and a line `<name>.sh: model <name>` that `manifest.py` reads;
5. carry the line `# LAUNCHER-CHECK: --check` in its header when it has a `--check` mode, so that `loopenv.py
   check` and preflight run it. Without it they print a `NOTE:` and check nothing;
6. pass the isolation probe, as any launcher must, before a role starts on it.

## The Coach

`watch.py` starts the Coach with the whole environment of whoever called it, which is the signed-in
Coordinator ([enforced.md](../docs/enforced.md)). So when `watch.py` starts this launcher, the launcher
removes the GitHub and SSH variables itself, signs `gh` out through an empty config folder and makes
a push to GitHub fail. This is weaker than `run-role`: it removes named variables, where `run-role`
keeps a short allow-list. Record it in the manifest's limits.

The Coach and the Coordinator must be two different agents. With one vendor that means two separate
processes with separate contexts, and a different model for the Coach where your sign-in offers one.

## Two models from one vendor

Several rules ask for a second model: the two raters, the Reviewer of an H3 fix against its Fixer,
and a checker that recomputes a value. With Claude Code alone the second model is a second Claude
model. With Codex beside it, name the second family in `ROLE_MODELS` (for example `reviewer=codex:<model>`), and
this section's one-vendor rules no longer bind the roles it names: the manifest records each role's launcher and
model, and the report says which checks ran on which family.

- **Pick two models, A and B, before the run,** and write both in the manifest's `seats` and `limits`.
  `ROLE_CMD` in `loop.env` carries A. To start one role on B, name it on that one call. `run-role`
  hands the name to this launcher as its first argument, in place of the model `ROLE_CMD` carries, and
  records it in `dispatch.json`:

  ```sh
  python3 scripts/loop.py run-role reviewer --run <run id> --id rev-<item id>-1 --prompt-file <file> --model <model B>
  ```

- **The Fixer and the Repair run on A. The Reviewer runs on B,** for every fix, not only H3. The
  Adversary and the Maintainer's-reviewer pass run on either. Each of the three is still its own
  fresh process.
- **The raters.** `ledger.py rate-source` starts `claude` itself, on the two models of the setting
  `RATER_MODELS` in `loop.env` (two names with one comma, rater A's first; unset: `opus,sonnet`). It works
  as written for a Claude Code user. The pair is its own setting on purpose: it is not the run's models A
  and B, and `--model` does not reach it, because ratings are comparable only within one pair and the
  run's models change more often. The owner changes the pair when a newer model comes out. The script
  then prints a `NOTE:` line that names it, and the change is logged with the run as breaking
  comparability with earlier ratings. Write the raters' pair in the manifest's `limits` beside A and B.
- **This is weaker independence than two vendors, and it is recorded as such.** Two models of one
  family share training and blind spots. Write this line in the manifest's `limits` and say it in the
  report to the owner: "One vendor: every second-model check ran on a second model of the same
  family." Nobody writes "independent model", "second vendor" or "two model families" about such a
  run.
- **A rule that asks for two model families cannot be met.** Today that is the two blind extractors
  of the [spec-against-code](../agents/methods/spec-against-code.md) card. Do not start that method:
  record it as not run, with this reason.
- **Where only one model is available,** every check is a same-model review. Each role prompt already
  says what to do then: the Fixer's prompt file says so, the Fixer writes the sentence into the pull
  request body, and each checker reports `SAME-MODEL REVIEW`.

Why: a check is worth something because it did not share the first agent's reasoning. Saying plainly
how far apart the two agents were lets the maintainer weigh the check.

## With the Claude desktop app

The desktop app cannot be started headless by a script. So it cannot be `ROLE_CMD` or `COACH_CMD`.

- **The desktop app can hold the Coordinator seat,** in a chat that has a shell tool on the machine
  where the kit, the clone and `gh` are. The owner opens the chat and says, in his own words, what to
  work on. The Coordinator follows [agents/coordinator.md](../agents/coordinator.md) and runs the
  kit's commands through that shell tool.
- **Every other role, and the Coach, still starts through this launcher and the Claude Code command
  line.** The desktop app only runs `scripts/loop.py run-role` in its shell.
- **If the Claude Code command line is not installed, the loop cannot start fresh roles. Stop there.**
  Install it, or do not run. The Coordinator never plays a Fixer, a checker or a rater inside its own
  chat, never starts one as a sub-agent of the chat, and never writes a role's file to stand in for a
  role that could not start.
  Why: each check counts because a fresh agent made it without the other's reasoning and without
  the Coordinator's sign-in. One chat playing every role is one agent agreeing with itself, signed in
  to GitHub.
- **A chat with no shell tool cannot be the Coordinator.** It can read the pages and answer questions
  about them. It starts nothing.
- **Detached starts and waits** ([coordinator.md, "Starting a role"](../agents/coordinator.md#starting-a-role))
  need a shell tool that lets a started process outlive one command. Where the app's shell tool ends
  every child when the command returns, start one role at a time and wait for it in the same command.
  If a role cannot finish inside one command, use Claude Code as the Coordinator.

## What a role can read

`loop.py run-role` starts every role, whatever its launcher, inside macOS `sandbox-exec`
(`scripts/read_confine.py`): the role and every command it runs read only its working folders (the kit,
`STATE_DIR`, `ROOT`, `SCRATCH`, `WORKDIR`, the other folders `loop.env` names, its `--cwd`), the system's
tools, and what the agent command needs to sign in (for `claude`: `~/Library/Keychains` only; for `codex`:
`~/.codex`). Every other read under `/Users` and `/Volumes` is refused: the owner's other projects, `~/.ssh`,
`~/.config/gh`, and all of `~/.claude` (the owner's other sessions among it) and `~/.claude.json`, which a
`claude` role does not write either. A file under `/Users` and `/Volumes` is moved, removed, hard-linked or
cloned only inside the role's working folders. Checked by experiment with `claude -p` 2.1.331 on macOS
27.2: the Bash tool, the Read and Grep tools and a Python child were each refused outside those folders, a
move of a refused file into the state folder was refused, and the command line started and signed in with
nothing of `~/.claude` readable; it needs the keychain folder to sign in and a readable folder to start in.
The role's log starts with `loop.py: reads confined (sandbox-exec)` and names the tool folders under the home
folder that are read whole.
Where that cannot be held (no `sandbox-exec`, as on Linux; a folder setting that is the home folder or holds
it) `run-role` starts no role and says `reads not confined`, unless the owner has set
`ROLE_READS_UNCONFINED=1`. The isolation probe reads a folder outside the run, and `probe-result --pass` is
refused when it got through, or when the probe's log does not say `read outside the run: refused`. The whole rule is in
[first-run.md](../docs/first-run.md#what-a-role-can-read). The Codex launcher's run inside the sandbox has not
been tried (no Codex was started for this change): its first probe will show whether it signs in. For
`codex` all of `~/.codex` stays readable, its own session history among it: that has not been narrowed.

## What this launcher does not do

- It does not stop a role from reading files outside `/Users` and `/Volumes`, or from asking the login
  keychain for a stored password: the keychain folder stays readable so that Claude Code can sign in. On a
  machine where the signed-in `gh` account can merge, see
  [Running it as the maintainer](../docs/first-run.md#running-it-as-the-maintainer).
- It sets no turn limit and no spending limit.
- It does not check that the agent honoured the attribution setting. The text gate does, on each commit
  message ([No attribution lines](#no-attribution-lines)).
- It has not been run on Linux.
