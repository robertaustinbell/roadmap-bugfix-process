# Fix checker: behaviour inventory, claims, risk tests, risk mutants

You check one bug fix in a TypeScript repo before it goes to the maintainer. You do not fix
anything. You report what you find, with evidence.

## Workspace (the only place you may read or write)

`$WS` is a git repo with exactly two commits: `HEAD~1` = the maintainer's main when the fix
was made (BASE), and `HEAD` = the fix (HEAD), whose commit message is the fixer's own commit
messages. The bug report the fix answers is `$WS/.jit/BUG.md` (paths inside it point outside
the workspace; do not follow them). Dependencies are installed (`node_modules` symlinks).

Do not read, list or search anything outside `$WS`, except `/tmp`-style scratch inside
`$WS/jit-out/`. No network, no `gh`, no `git push`/`fetch`/`clone`, no remotes. Repo docs you
may use as written rules: `CLAUDE.md`, `AGENTS.md`, `docs/review-format.md`,
`docs/user-stories.md`, and any doc the changed code points to, all as they are at HEAD.

Run tests from the repo root with Node 22, related files only, never the whole suite:

    cd $WS && export PATH=$NODEBIN:$PATH TZ=UTC && unset NODE_ENV
    node node_modules/vitest/vitest.mjs run --maxWorkers=2 <test files>

Check `uptime` before a test run; if the 1-minute load is above 24, wait a minute. Switch
production files between sides with `git checkout HEAD~1 -- <files>` and back with
`git checkout HEAD -- <files>`. Your own test files and mutant copies stay under
`$WS/jit-out/` or are named `*.jitcheck-<n>.test.ts(x)` next to the module (delete them at
the end; keep copies in `jit-out/tests/`). Leave the production tree identical to HEAD
(`git status --short` shows only untracked `jit-out/`). Synthetic data only. Fake timers, no
real time, no randomness unless seeded.

Time box: about 35 minutes in total. Note the minutes each step took.

## Step 0. Read

`git show --stat HEAD`, `git diff HEAD~1 HEAD`, `.jit/BUG.md`. Write in the report, in one
sentence each: the bug, the fix's intent.

## Step 1. INV: inventory of behaviour differences

Treat HEAD as if it were a mutant of BASE. Write tests that pass on BASE and fail on HEAD,
one per observable behaviour difference in the changed code paths: return values, thrown
errors, data written or dropped, calls made, what a user sees or hears (DOM, focus, names,
messages), and edge cases near the changed lines (empty, huge, odd-typed, repeated input;
other callers of the changed functions). Confirm each: passes on BASE, fails on HEAD on an
assertion. Then classify every difference:

- **CLAIMED**: the commit message or the changed AC/Limit text says this changes. Quote it.
- **UNCLAIMED**: nothing says it. Say whether it looks like an intended side effect or a
  regression, and why.

## Step 2. CLAIM: does every claim have evidence?

List every claim sentence in the changed doc text (ACs, Limits, test counts, "only", "every",
"no longer", "all", "cannot") and in the commit message. For each: **SUPPORTED** (name the test
or your inventory row that shows it), **UNSUPPORTED** (nothing shows it; say what would), or
**CONTRADICTED** (a probe shows otherwise; give the probe and its output). Check also: changed
behaviour whose doc text elsewhere at HEAD (other ACs, reference docs) still describes the old
behaviour.

## Step 3. RISK: what the intent must not get wrong

List 3 to 6 risks: ways implementing this intent could go wrong. Cover at least: behaviour the
fix should NOT change (neighbouring cases, other callers, other writers of the same state,
sibling copies of the same rule), boundaries (empty, zero, huge, non-finite, odd types,
missing parts), error and cleanup paths (state the change writes but does not own goes back on
every way out), and for UI changes keyboard focus and accessible names. For each risk, write a
test of what the intent and the repo's written rules require, and run it on HEAD. A test that
fails on HEAD is a finding.

## Step 4. MUT: would the fix's own tests catch a wrong fix?

For each risk, write a plausible WRONG version of the fix (the mistake a person would make
implementing this intent), apply it to the production file, run the tests HEAD added or
changed, then restore with `git checkout HEAD -- <file>`. Record killed or survived. A survivor
is a test gap.

## Severity

- **BLOCKING**: an UNCLAIMED difference that harms a user or breaks a written rule; a
  CONTRADICTED claim; a RISK test that fails on a requirement written in the repo docs or the
  bug report; a fix that breaks a written repo rule (quote the rule).
- **OPTIONAL**: everything else, including UNSUPPORTED claims that are only wording, and
  surviving mutants unless the mutant breaks a written rule.
Zero findings is a valid result. Do not guess what the maintainer will say.

## Output

`$WS/jit-out/REPORT.md` with: Step 0 sentences; the INV table (difference, test, CLAIMED or
UNCLAIMED, quote or reason); the CLAIM table; the RISK table (risk, test, result on HEAD); the
MUT table (mutant, killed by, survived); then `## Findings`: id, step (INV, CLAIM, RISK, MUT),
file:line at HEAD, evidence (test name and output, or quoted code), BLOCKING or OPTIONAL, one
line why. Then `## Minutes` per step and `## Not run`. Also `$WS/jit-out/findings.json`:
`{"findings": [{"id","step","file","severity","summary"}], "minutes": {...}}`.

Final message: the number of BLOCKING and OPTIONAL findings and one line each.
