# Launchers

A launcher is the command the kit uses to start one role as a fresh agent. `scripts/loop.py run-role`
takes the command from the setting `ROLE_CMD`, adds the role's prompt as the last argument, and runs
it in a scrubbed environment. `scripts/coach/watch.py` starts the Coach from `COACH_CMD` as written.

This folder holds one launcher, for an operator whose only agent is Claude Code:
[claude-code.sh](claude-code.sh). Who reads this page: the person who fills in `loop.env`, and the
Coordinator, which picks each role's model.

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
- `ROLE_PASS` stays unset when Claude Code is signed in through `claude auth login`: the sign-in is
  kept under the home folder (on macOS, in the keychain), and a role gets `HOME`. With an API key, set
  `ROLE_PASS=ANTHROPIC_API_KEY`. A login held in a variable whose name ends in `TOKEN` cannot reach a
  role today: `run-role` refuses such a name ([enforced.md](../docs/enforced.md), the not-built list).
- The file must be executable (`chmod +x launchers/claude-code.sh` if a copy lost the bit). Preflight
  checks that the first word of each command can be run. It does not check that `claude` is installed
  or signed in: step 1 above does.

*Done when* `python3 scripts/loopenv.py check` prints `ok` and
`python3 scripts/loopenv.py show` shows the three lines with full paths.

## Start a role, and only this way

```sh
python3 scripts/loop.py run-role <role> --run <run id> --prompt-file <file> [--id ID] [--cwd DIR]
```

Never start `claude-code.sh` by hand. It turns permission prompts off, because a headless role has
nobody to answer one. That is safe only inside the environment `run-role` builds: no GitHub token, no
SSH agent, `gh` signed out, every push to GitHub rewritten to fail. Started any other way the script
refuses and exits 2.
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

- **Git settings come in as command-line config.** The credential helpers are turned off and every push to
  GitHub is rewritten to fail, through `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_<n>` and `GIT_CONFIG_VALUE_<n>`.
  `git config --show-origin` shows them as "command line", and neither `GIT_CONFIG_GLOBAL` nor
  `GIT_CONFIG_NOSYSTEM` switches them off. A repository test that reads `credential.helper`, or pushes to a
  local remote of its own, can fail inside every role and pass in your shell. On the roadmap repository
  that is `tools/loop-push.test.ts` (41 of 63 tests in the third dry run).
- **`gh` is signed out,** through an empty `GH_CONFIG_DIR`.
- **The temp folder is `$SCRATCH/tmp`** where the setting `SCRATCH` is set, so a tool's temp files land
  where the role pages allow.

So the harness self-test runs once in the Coordinator's shell and once through `run-role`
([coordinator.md](../agents/coordinator.md#instruments-and-the-harness)). The launcher does not narrow the
git rewrite to leave such a test alone: the rewrite is what keeps a role from pushing.

Where the output goes:

| What | Where |
|---|---|
| The summary: stream file path, model, tools, turns, wall seconds, the final reply, the exit code | The role's log, `$RUN/logs/<role>-<id>.log`, written by `run-role` |
| The full stream, one JSON record per line, as it happens | `$ROOT/role-runs/<UTC time>-role-<pid>.jsonl` (`-coach-` for the Coach) |

The Coordinator takes each role's model, turns and wall time for the usage table from the summary.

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
model.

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

## What this launcher does not do

- It does not stop a role from opening files under the home folder by path, a `gh` sign-in among
  them. Nothing in the kit does ([enforced.md](../docs/enforced.md)). On a machine where the signed-in
  `gh` account can merge, see
  [Running it as the maintainer](../docs/first-run.md#running-it-as-the-maintainer).
- It sets no turn limit and no spending limit.
- It does not check that the agent honoured the attribution setting. The text gate does, on each commit
  message ([No attribution lines](#no-attribution-lines)).
- It has not been run on Linux.
