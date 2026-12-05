#!/usr/bin/env bash
# Start one role of the bug-fix loop as a fresh, headless Codex process (`codex exec`).
#
# How it is started. Never by hand:
#   ROLE_MODELS = <role>=codex:<model>[,...]   `scripts/loop.py run-role` starts
#               <kit>/launchers/codex.sh <model> "<the role's prompt>" for each role named there.
#               A Coach named there (coach=codex:<model>) is started the same way by
#               `scripts/coach/watch.py`, with the Coach's page as the prompt.
#   It may also be ROLE_CMD or COACH_CMD, written out in full, as launchers/claude-code.sh is.
#
# Arguments:
#   $1  optional: the model, as `codex exec -m` takes it (a name from Codex's model list).
#       Left out, Codex uses its own default, and the summary says the stream does not name it.
#   last: the prompt.
#
# LAUNCHER-CHECK: --check
#   codex.sh --check starts no agent. It prints one line: whether the Codex command line is found
#   (the setting CODEX_BIN, else `codex` on PATH), whether `codex login status` reports a sign-in,
#   and whether the sign-in file a role's Codex home links to exists. It exits 0 only when all
#   three are true. `scripts/loopenv.py check` and `scripts/loop.py preflight` run it.
#
# What the role gets:
#   - Codex's shell and file-edit tools, run inside Codex's own sandbox in mode `workspace-write`
#     (below). No web search (web_search="disabled"), no sub-agents (feature multi_agent off), no
#     apps, plugins, hooks, browser or computer use, and no image generation;
#   - none of this machine's own Codex settings, MCP servers, skills, rules or AGENTS.md files:
#     the role runs with its own Codex home, $ROOT/role-runs/.codex-home/, which holds only a link
#     to the sign-in file (auth.json) of the owner's Codex home ($CODEX_HOME, else $HOME/.codex).
#     --ignore-user-config and --ignore-rules say the same again, and project_doc_max_bytes=0 keeps
#     the repository's own AGENTS.md out. So a role is the same on every machine;
#   - approvals off (approval_policy="never"). A headless role has nobody to answer one. This is
#     safe only because `loop.py run-role` has already built a scrubbed environment for this
#     process: no GitHub token, no SSH agent, `gh` signed out, and every push to GitHub rewritten
#     to an address that fails. Started by hand it would run with your own sign-in, so it refuses.
#
# The sandbox: `--sandbox workspace-write`, with network access off.
#   Why this mode. A role must run the repository's tests and write in its working folder and in
#   the run's folders. `read-only` would stop both. `danger-full-access` would drop Codex's own
#   wall, which is the one thing this runtime adds to the kit's scrubbed environment.
#   `workspace-write` lets the role's commands write only in its working folder (--cd, the folder
#   run-role starts it in), the folders added with --add-dir ($ROOT, $STATE_DIR, $SCRATCH, and a
#   Hunter's private $OUT, where set), and the temp folder, and it gives them no network. So a
#   role's command cannot push or call GitHub even where the scrubbing missed a credential.
#   What it costs: a role's command cannot reach the network, so an install that needs to download
#   (npm ci on a cold cache) fails inside a Codex role. The harness self-test through run-role
#   (agents/coordinator.md) shows it. Start such a role on another launcher.
#   Codex keeps the git data of the working folder read-only in this mode. In the isolation probe
#   of 2026-12-03 a commit failed with the working folder a git clone, and failed again with it a
#   worktree; a commit in a worktree under $ROOT, reached from another working folder, worked. So
#   a role that commits (a Fixer, a Repair) starts on this launcher with --cwd outside its
#   worktree, or not on this launcher (launchers/README.md, "Codex").
#   Commands run in a plain shell, not a login shell (allow_login_shell=false): a login shell
#   reads the owner's shell profile, which could put back a variable run-role took out.
#
# Output:
#   - the full stream (one JSON record per line, `codex exec --json`) goes to a new file under
#     $ROOT/role-runs/, and the final reply to a file beside it (`-o`);
#   - a short summary goes to standard output, which `run-role` saves as the role's log: the
#     stream file's path, the model, the tools used (shell commands, file changes, MCP calls, web
#     searches), steps, wall time, tokens and the role's final reply. Codex runs one turn per
#     `exec`, so there is no turn count: the summary gives steps (each command, file change and
#     message the agent completed) and says "turns not reported".
#   - no attribution lines of the agent's own: Codex 0.173's help names no commit or pull request
#     attribution of its own, and the isolation probe's commit carried none. The net behind it is
#     the same as for claude-code.sh: check 14 of gates/prepost_check.py.
#
# Exit code: the agent's own. 2: refused before starting. 127: the Codex command line is not found.
#
# Flags checked against `codex exec --help` of Codex CLI 0.173.0-alpha. Other versions: run
# `codex exec --help` and compare before the first role (launchers/README.md).

set -u

say() { printf 'codex.sh: %s\n' "$*" >&2; }

# ---- the Codex command line: CODEX_BIN, else codex on PATH
codex_bin="${CODEX_BIN:-}"
if [[ -z "$codex_bin" ]]; then
  codex_bin="$(command -v codex 2>/dev/null || true)"
fi
source_home="${CODEX_HOME:-${HOME:-}/.codex}"

# ---- --check: installed and signed in? Starts no agent.
if [[ "$#" -eq 1 ]] && [[ "$1" == "--check" ]]; then
  if [[ -z "$codex_bin" ]] || [[ ! -x "$codex_bin" ]]; then
    echo "codex.sh: not installed: set CODEX_BIN to the Codex command line, written out in full, or put codex on PATH"
    exit 1
  fi
  version="$("$codex_bin" --version 2>&1 | head -n 1)"
  if ! "$codex_bin" login status >/dev/null 2>&1; then
    echo "codex.sh: not signed in: \`codex login status\` reports no sign-in ($version)"
    exit 1
  fi
  if [[ ! -f "$source_home/auth.json" ]]; then
    echo "codex.sh: no sign-in file: a role's Codex home links to \$CODEX_HOME/auth.json (default \$HOME/.codex), which does not exist. A sign-in kept elsewhere cannot reach a role ($version)"
    exit 1
  fi
  echo "codex.sh: ok: $version, signed in"
  exit 0
fi

# ---- arguments
case "$#" in
  1) model=""; prompt="$1" ;;
  2) model="$1"; prompt="$2" ;;
  *) say "usage: codex.sh [model] <prompt> | codex.sh --check"; exit 2 ;;
esac
if [[ -z "$prompt" ]]; then say "the prompt is empty"; exit 2; fi

# ---- the tool this launcher needs
if [[ -z "$codex_bin" ]] || [[ ! -x "$codex_bin" ]]; then
  say "the Codex command line is not found: set CODEX_BIN in loop.env, written out in full, or put codex on PATH."
  say "Without it the loop cannot start a fresh role. Do not play the role in a chat instead."
  exit 127
fi

# ---- where the stream goes
if [[ -z "${ROOT:-}" ]] || [[ ! -d "$ROOT" ]]; then
  say "ROOT is not set or is not a folder. Set ROOT in loop.env, written out in full."
  exit 2
fi
logdir="$ROOT/role-runs"
mkdir -p "$logdir" || { say "cannot make $logdir"; exit 2; }

# ---- a start that sets COACH_TRIGGER must carry watch.py's one-time start record
# scripts/coach/watch.py (coach_start_record) writes one for each Coach it starts and names it in COACH_START.
# The Coach branch below runs only for a fresh record: a regular file of this user's, readable by nobody else,
# younger than ten minutes, in a folder named coach-start that only this user can write, holding its own
# 32-letter hex name. It is removed here, so one record starts one Coach. Any other start that sets
# COACH_TRIGGER is refused. Both launchers hold the same text.
coach_start_taken() {
  local rec="${COACH_START:-}" name dir
  [[ "$rec" == /* ]] || return 1
  name="${rec##*/}"
  dir="${rec%/*}"
  [[ "$name" =~ ^[0-9a-f]{32}$ ]] && [[ "${dir##*/}" == "coach-start" ]] || return 1
  [[ -d "$dir" ]] && [[ ! -L "$dir" ]] && [[ -O "$dir" ]] || return 1
  [[ -f "$rec" ]] && [[ ! -L "$rec" ]] && [[ -O "$rec" ]] || return 1
  [[ -z "$(find "$dir" -prune \( -perm -020 -o -perm -002 \) 2>/dev/null)" ]] || return 1
  [[ -z "$(find "$rec" -prune \( -perm -040 -o -perm -020 -o -perm -004 -o -perm -002 \) 2>/dev/null)" ]] || return 1
  [[ -n "$(find "$rec" -prune -mmin -10 2>/dev/null)" ]] || return 1
  [[ "$(cat "$rec" 2>/dev/null)" == "$name" ]] || return 1
  rm -f "$rec" 2>/dev/null && [[ ! -e "$rec" ]]
}
if [[ -n "${COACH_TRIGGER:-}" ]] && ! coach_start_taken; then
  say "refused: COACH_TRIGGER is set, but this start carries no start record from scripts/coach/watch.py."
  say "Only watch.py starts the Coach through this script; permission prompts are off in it."
  exit 2
fi
unset COACH_START

# ---- the environment must already be scrubbed (the same two cases as launchers/claude-code.sh)
if [[ -n "${COACH_TRIGGER:-}" ]]; then
  # Started by watch.py as the Coach (its start record was checked and removed above). watch.py does not scrub (docs/enforced.md says so), so do it
  # here, as claude-code.sh does: drop the GitHub and SSH variables, sign gh out through an empty
  # config folder, turn every credential helper off and make a push to GitHub fail.
  for name in $(env | sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p'); do
    case "$name" in
      GH_*|GITHUB_*|SSH_*|GIT_*|*TOKEN) unset "$name" ;;
    esac
  done
  mkdir -p "$logdir/.no-gh"
  export GH_CONFIG_DIR="$logdir/.no-gh" GH_PROMPT_DISABLED=1 GIT_TERMINAL_PROMPT=0 GIT_CONFIG_NOSYSTEM=1
  # As scripts/loop.py role_git_files() does for a role, in .role-git beside .no-gh: a pre-push hook that refuses
  # every push to a network remote and every push through a remote helper or receive-pack command named in the
  # remote's config, and lets a plain push to a local path or a file:/// URL go on (NO_PUSH_HOOK there, the same
  # text), and a global git config of the Coach's own, empty, so the user's is not read.
  rgit="$logdir/.role-git"
  mkdir -p "$rgit/hooks"
  printf '%s\n' '#!/bin/sh' \
    '# loop.py NO_PUSH_HOOK: a push to a local path or a file:/// URL goes on, unless the remote names a remote helper or a receive-pack command; every other push is refused.' \
    'if ! git config --get-all "remote.$1.vcs" >/dev/null 2>&1 &&' \
    '   ! git config --get-all "remote.$1.receivepack" >/dev/null 2>&1; then' \
    '  case "$2" in' \
    '    /*|file:///*) exit 0 ;;' \
    "    ''|*:*) ;;" \
    '    *) exit 0 ;;' \
    '  esac' \
    'fi' \
    'echo "push-disabled-by-loop.invalid: a loop role pushes only to a local path, with no remote helper or receive-pack command (pre-push hook set by the loop)" >&2' \
    'exit 1' >"$rgit/hooks/.pre-push.$$"
  chmod 755 "$rgit/hooks/.pre-push.$$"
  mv -f "$rgit/hooks/.pre-push.$$" "$rgit/hooks/pre-push"
  : >"$rgit/config"
  export GIT_CONFIG_GLOBAL="$rgit/config"
  # The same git settings as scripts/loop.py role_git_config(), in the same order, and the same ssh command
  # (NO_PUSH_SSH there): credential helpers, askpass and plain extra headers off, every push to a network remote refused by the hook,
  # GitHub push URLs rewritten, every push over ssh refused.
  off="url.https://push-disabled-by-loop.invalid/"
  i=0
  setcfg() { export "GIT_CONFIG_KEY_$i=$1" "GIT_CONFIG_VALUE_$i=$2"; i=$((i + 1)); }
  setcfg credential.helper ""
  setcfg core.askPass ""
  setcfg http.extraHeader ""
  setcfg core.hooksPath "$rgit/hooks"
  for scheme in https http; do
    for host in github.com www.github.com; do setcfg "$off.pushInsteadOf" "$scheme://$host/"; done
  done
  for host in github.com www.github.com; do
    for u in "git""@$host:" "$host:" "ssh://git""@$host/" "ssh://git""@$host:" "ssh://$host/" "ssh://$host:"; do
      setcfg "$off.insteadOf" "$u"
    done
  done
  export GIT_CONFIG_COUNT="$i" GIT_SSH_VARIANT=ssh
  export GIT_SSH_COMMAND='f() { case "$*" in *receive-pack*) echo "push-disabled-by-loop.invalid: a loop role does not push over ssh" >&2; exit 1;; esac; exec ssh "$@"; }; f'
  kind="coach"
else
  # Started as a role. run-role sets all of these and passes none of the others.
  if [[ -z "${GH_CONFIG_DIR:-}" ]] || [[ "${GH_PROMPT_DISABLED:-}" != "1" ]] || [[ -z "${GIT_CONFIG_COUNT:-}" ]] \
     || [[ -z "${LOOP_CONFIG:-}" ]]; then
    say "refused: this process was not started by scripts/loop.py run-role."
    say "Approvals are off in a role, so it may only run in the scrubbed environment run-role builds."
    exit 2
  fi
  if [[ -n "${GH_TOKEN:-}${GITHUB_TOKEN:-}${SSH_AUTH_SOCK:-}" ]]; then
    say "refused: a GitHub token or an SSH agent is in this environment. Start no role, and tell the owner."
    exit 2
  fi
  kind="role"
fi

# ---- start the agent
stamp="$(date -u +%Y%m%dT%H%M%SZ)-$kind-$$"
log="$logdir/$stamp.jsonl"
last="$logdir/$stamp.last.txt"
printf 'codex.sh: stream log %s\n' "$log"

# ---- this start's own Codex home: only a link to the owner's sign-in file, removed when the agent ends
# Codex keeps state files in its home (a goals list, a queue, thread state). A home of its own per start means no
# role sees what an earlier role left there: every role is a fresh agent (agents/coordinator.md, "Role separation").
role_home="$logdir/.codex-home/$stamp"
mkdir -p "$role_home" && chmod 700 "$logdir/.codex-home" "$role_home" || { say "cannot make $role_home"; exit 2; }
ln -s "$source_home/auth.json" "$role_home/auth.json" || { say "cannot link the sign-in file into $role_home"; exit 2; }
export CODEX_HOME="$role_home"

set -- exec --json --sandbox workspace-write --skip-git-repo-check --ephemeral --ignore-user-config --ignore-rules \
       -c 'approval_policy="never"' -c 'sandbox_workspace_write.network_access=false' -c 'web_search="disabled"' \
       -c 'project_doc_max_bytes=0' -c 'allow_login_shell=false' \
       --disable multi_agent --disable apps --disable plugins --disable hooks --disable browser_use \
       --disable computer_use --disable image_generation --disable goals \
       -C "$PWD" -o "$last"
for dir in "${ROOT:-}" "${STATE_DIR:-}" "${SCRATCH:-}" "${OUT:-}"; do
  if [[ -n "$dir" ]] && [[ -d "$dir" ]]; then set -- "$@" --add-dir "$dir"; fi
done
if [[ -n "$model" ]]; then set -- "$@" -m "$model"; fi
# The prompt goes in on standard input (the argument `-`), so a prompt that starts with a dash is
# never read as a flag.
set -- "$@" -

if [[ -e "$PWD/.git" ]]; then
  # The isolation probe of 2026-12-03: with the working folder a git clone or worktree, a commit there failed
  # ("Unable to create .../index.lock: Operation not permitted"). A worktree under $ROOT reached from another
  # working folder could commit.
  say "NOTE: the working folder holds .git, which Codex keeps read-only in workspace-write: a commit made in this folder fails. A role that commits starts with --cwd outside its worktree (launchers/README.md, Codex)"
fi
started="$(date +%s)"
"$codex_bin" "$@" <<<"$prompt" >"$log" 2>&1 &
child=$!
trap 'kill -TERM "$child" 2>/dev/null' TERM INT HUP
wait "$child"; rc=$?
# A signal ends `wait` early. Wait again so the exit code is the agent's own.
while kill -0 "$child" 2>/dev/null; do wait "$child"; rc=$?; done
trap - TERM INT HUP
wall=$(( $(date +%s) - started ))

# The sign-in link must still be a link. Where Codex wrote a refreshed sign-in over it, the newer sign-in is
# in this start's home and the owner's file is older: say so before the home is removed.
if [[ ! -L "$role_home/auth.json" ]]; then
  say "NOTE: Codex replaced the link to its sign-in file with a file of its own (a refreshed sign-in), so $role_home is kept. The owner's sign-in may now be out of date: if the next role fails at sign-in, run \`codex login\` again, then remove that folder"
else
  case "$role_home" in
    "$logdir"/.codex-home/*) rm -rf "$role_home" ;;
  esac
fi

# ---- the summary for the role's log
python3 -I - "$log" "$last" "$model" "$wall" <<'PY' || { say "could not read the stream log; its last lines follow"; tail -n 5 "$log"; }
import json, sys
log, last_file, model, wall = sys.argv[1:5]
counts = {'command_execution': 0, 'file_change': 0, 'mcp_tool_call': 0, 'web_search': 0}
steps, reply, ended, usage, error = 0, '', None, {}, ''
for line in open(log, encoding='utf-8', errors='replace'):
    try:
        rec = json.loads(line)
    except ValueError:
        continue
    if not isinstance(rec, dict):
        continue
    kind = rec.get('type')
    if kind == 'item.completed' and isinstance(rec.get('item'), dict):
        item = rec['item']
        t = item.get('type') or item.get('item_type')
        if t in counts:
            counts[t] += 1
        if t != 'reasoning':
            steps += 1
        if t in ('agent_message', 'assistant_message') and item.get('text'):
            reply = item['text']
    elif kind == 'turn.completed':
        ended = 'completed'
        usage = rec.get('usage') if isinstance(rec.get('usage'), dict) else {}
    elif kind == 'turn.failed':
        ended = 'failed'
        err = rec.get('error')
        error = (err.get('message') if isinstance(err, dict) else str(err or ''))[:300]
    elif kind == 'error' and not error:
        error = str(rec.get('message') or '')[:300]
try:
    with open(last_file, encoding='utf-8', errors='replace') as f:
        reply = f.read().strip() or reply
except OSError:
    pass
print('codex.sh: model', model or "Codex's default (the stream does not name it)")
print('codex.sh: tools used: shell commands {command_execution}, file changes {file_change}, '
      'MCP calls {mcp_tool_call}, web searches {web_search}'.format(**counts))
print('codex.sh: turns not reported | steps', steps, '| wall seconds', wall, '| ended as', ended or 'no end record')
if usage:
    print('codex.sh: tokens in', usage.get('input_tokens', '?'), '(cached', str(usage.get('cached_input_tokens', '?')) + ')',
          'out', usage.get('output_tokens', '?'))
if error:
    print('codex.sh: error:', error)
if ended:
    print()
    print(reply or '(no final reply in the stream)')
else:
    print('codex.sh: the stream has no turn.completed record: the role did not finish')
PY

printf 'codex.sh: agent exit code %s\n' "$rc"
exit "$rc"
