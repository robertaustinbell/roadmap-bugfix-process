#!/usr/bin/env bash
# Start one role of the bug-fix loop as a fresh, headless Claude Code process.
#
# How it is started. Never by hand:
#   ROLE_CMD  = <kit, written out in full>/launchers/claude-code.sh [model]
#               `scripts/loop.py run-role` adds the role's prompt as the last argument.
#   COACH_CMD = <kit, written out in full>/launchers/claude-code.sh [model] "<the Coach's prompt>"
#               `scripts/coach/watch.py` starts it as written.
#
# Arguments:
#   $1  optional: the model, as `claude --model` takes it (an alias such as opus or sonnet,
#       or a full model name). Left out, Claude Code uses its own default.
#   last: the prompt.
#
# LAUNCHER-CHECK: --check
#   claude-code.sh --check starts no agent. It prints one line: whether `claude` is on PATH and
#   whether `claude auth status` reports a sign-in, and exits 0 only when both are true.
#   `scripts/loopenv.py check` and `scripts/loop.py preflight` run it for every launcher that
#   ROLE_MODELS names, and preflight for this file in ROLE_CMD or COACH_CMD.
#
# What the role gets:
#   - shell and file tools only (Bash, Read, Edit, Write, Glob, Grep). No web tool and no
#     tool that starts a sub-agent, because neither is on that list;
#   - no MCP servers (--strict-mcp-config) and none of this machine's own skills, hooks,
#     plugins or CLAUDE.md files (--safe-mode), so a role is the same on every machine;
#   - permission prompts off (--dangerously-skip-permissions). A headless role has nobody
#     to answer a prompt. This is safe only because `loop.py run-role` has already built a
#     scrubbed environment for this process: no GitHub token, no SSH agent, `gh` signed
#     out, and every push to GitHub rewritten to an address that fails. That is why this
#     script must only be started through `scripts/loop.py run-role` (or, for the Coach,
#     through `scripts/coach/watch.py`). Started by hand it would run with prompts off
#     and your own sign-in, so it refuses.
#
# Output:
#   - the full stream (one JSON record per line, as it happens) goes to a new file under
#     $ROOT/role-runs/;
#   - a short summary goes to standard output, which `run-role` saves as the role's log:
#     the stream file's path, the model, the tools the role got, turns, wall time, and
#     the role's final reply. Turns and wall time are summed over every result record of the
#     stream (one stream can hold several); the reply is the last record's.
#
#   - no attribution lines of the agent's own: no `Co-Authored-By:` trailer on a commit and no
#     "Generated with" line in a pull request text. The setting `attribution`, with an empty
#     `commit` and an empty `pr`, is handed over with --settings. A repository's own rules can
#     forbid such a line, and a role's commit is read by three checkers before anyone could
#     take the line out again. gates/prepost_check.py (check 14) names a commit message that
#     carries one all the same (a WARN, or a FAIL under AI_TRAILER_CHECK=block), so a version
#     that reads the setting another way is seen.
#
# Exit code: the agent's own. 2: refused before starting. 127: `claude` is not on PATH.
#
# Flags checked against `claude --help` of Claude Code 2.1.331. The `attribution` setting was
# read in the settings description that version carries ("Attribution text for git commits,
# including any trailers. Empty string hides attribution."). No agent was started to check it.
# Other versions: run `claude --help` and compare before the first role (launchers/README.md).

set -u

say() { printf 'claude-code.sh: %s\n' "$*" >&2; }

# ---- --check: installed and signed in? Starts no agent.
if [[ "$#" -eq 1 ]] && [[ "$1" == "--check" ]]; then
  if ! command -v claude >/dev/null 2>&1; then
    echo "claude-code.sh: not installed: claude is not on PATH"
    exit 1
  fi
  version="$(claude --version 2>&1 | head -n 1)"
  if claude auth status >/dev/null 2>&1; then
    echo "claude-code.sh: ok: claude $version, signed in"
    exit 0
  fi
  echo "claude-code.sh: not signed in: \`claude auth status\` reports no sign-in (claude $version)"
  exit 1
fi

# ---- arguments
case "$#" in
  1) model=""; prompt="$1" ;;
  2) model="$1"; prompt="$2" ;;
  *) say "usage: claude-code.sh [model] <prompt>"; exit 2 ;;
esac
if [[ -z "$prompt" ]]; then say "the prompt is empty"; exit 2; fi

# ---- the tool this launcher needs
if ! command -v claude >/dev/null 2>&1; then
  say "claude is not on PATH. Install the Claude Code command line and sign it in."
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

# ---- the environment must already be scrubbed
if [[ -n "${COACH_TRIGGER:-}" ]]; then
  # Started by watch.py as the Coach (its start record was checked and removed above). watch.py does not scrub (docs/enforced.md says so),
  # so do the same here: drop the GitHub and SSH variables, sign gh out through an empty
  # config folder, turn every credential helper off and make a push to GitHub fail.
  # This removes named variables. It is weaker than run-role, which keeps only a short
  # allow-list. Files under the home folder stay reachable in both cases.
  # One name ending in TOKEN is kept: Claude Code's own model login, which is not a
  # GitHub credential and without which a Coach on a token login could not start.
  for name in $(env | sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p'); do
    case "$name" in
      CLAUDE_CODE_OAUTH_TOKEN) ;;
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
    say "Permission prompts are off in a role, so it may only run in the scrubbed environment run-role builds."
    exit 2
  fi
  if [[ -n "${GH_TOKEN:-}${GITHUB_TOKEN:-}${SSH_AUTH_SOCK:-}" ]]; then
    say "refused: a GitHub token or an SSH agent is in this environment. Start no role, and tell the owner."
    exit 2
  fi
  kind="role"
fi

# A role on a token login: run-role refuses to pass any variable whose name ends in TOKEN,
# Claude Code's own included (docs/enforced.md, the not-built list). Such a role fails at
# sign-in, and the stream log says so. Sign the command line in another way for now.

# ---- start the agent
log="$logdir/$(date -u +%Y%m%dT%H%M%SZ)-$kind-$$.jsonl"
printf 'claude-code.sh: stream log %s\n' "$log"

# The agent adds no attribution line to a commit or a pull request text (see the top of this file).
no_attribution='{"attribution":{"commit":"","pr":""}}'

set -- -p --tools "Bash,Read,Edit,Write,Glob,Grep" --strict-mcp-config --safe-mode \
       --settings "$no_attribution" \
       --dangerously-skip-permissions --output-format stream-json --verbose
if [[ -n "$model" ]]; then set -- "$@" --model "$model"; fi

# The prompt goes in on standard input, so a prompt that starts with a dash is never
# read as a flag.
claude "$@" <<<"$prompt" >"$log" 2>&1 &
child=$!
trap 'kill -TERM "$child" 2>/dev/null' TERM INT HUP
wait "$child"; rc=$?
# A signal ends `wait` early. Wait again so the exit code is the agent's own.
while kill -0 "$child" 2>/dev/null; do wait "$child"; rc=$?; done
trap - TERM INT HUP

# ---- the summary for the role's log
python3 -I - "$log" <<'PY' || { say "could not read the stream log; its last lines follow"; tail -n 5 "$log"; }
import json, sys
# A stream can hold several result records: the agent goes on after a background task ends, and each record counts
# only its own part. Turns and time are summed over every result record; a count that one of them does not report
# is printed as not reported, never as a smaller sum. The end and the reply are the last record's.
first, last, results = None, None, []
for line in open(sys.argv[1], encoding='utf-8', errors='replace'):
    try:
        rec = json.loads(line)
    except ValueError:
        continue
    if not isinstance(rec, dict):
        continue
    if rec.get('type') == 'system' and rec.get('subtype') == 'init' and first is None:
        first = rec
    if rec.get('type') == 'result':
        last = rec
        results.append(rec)


def total(key):
    vals = [r.get(key) for r in results]
    ok = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals)
    return sum(vals) if ok and vals else None
if first:
    print('claude-code.sh: model', first.get('model', 'not reported'))
    print('claude-code.sh: tools', ', '.join(first.get('tools') or []) or 'not reported')
else:
    print('claude-code.sh: model and tools not reported')
if last:
    turns, ms = total('num_turns'), total('duration_ms')
    print('claude-code.sh: turns', 'not reported' if turns is None else turns,
          '| wall seconds', 'not reported' if ms is None else round(ms / 1000),
          '| ended as', last.get('subtype', 'not reported'))
    print()
    print(last.get('result') or '(no final reply in the stream)')
else:
    print('claude-code.sh: the stream has no result record: the role did not finish')
PY

printf 'claude-code.sh: agent exit code %s\n' "$rc"
exit "$rc"
