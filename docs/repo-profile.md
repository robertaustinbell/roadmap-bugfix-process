# The repo profile

A repo profile is one file, `$RUN/REPO-PROFILE.md`, that states the facts about the repository this run works
on. Every role reads it first and takes repository facts from it: where the clone is, what the base is, where
expected behaviour is written, how to test, what never to run, which gates apply. The role prompts say how a
role works. The profile says what is true of this repository.

Why: in the 2026-12-01 dry run on a static site the prompts stated the health app's facts as if they held
everywhere (a story file, an `upstream` remote, one test runner, a refactor ledger). 16 workarounds were logged,
and most of them were one missing fact that a profile would have carried.

## The rules

- **The Coordinator writes it at Start, before the first role, for every repository.** That includes the
  roadmap repository: its profile is the worked example below, checked against the pin and copied. The step is
  in [first-run.md](first-run.md#write-the-repo-profile) and in the
  [Coordinator prompt](../agents/coordinator.md#steps), step 2.
- **Every prompt file names it.** A role that finds no profile at `$RUN/REPO-PROFILE.md` stops and says so in
  its final reply. It does not guess the facts.
- **Facts come from the repository at the pin and from the owner.** Each fact names the file and line it was
  read from, or the owner's answer. A fact nobody could establish is written `unknown`, with what was tried.
  `unknown` is never read as "none".
- **A profile never loosens [process.md, section 3](process.md#3-rules-that-never-change).** It cannot allow a
  merge, a push by a role, real data, a public security finding, or a fix without a witness. Where a profile
  and a role prompt differ on what a role may do, the prompt wins. Where they differ on a repository fact, the
  profile wins.
  Why: the profile is text a role reads, and text never widens a role's authority (process rule 7).
- **The profile is written once per run and not edited by a role.** A role that finds a fact wrong says so in
  its notes and its final reply. The Coordinator corrects the profile, logs the change in `RUN-LOG.md`, and
  starts later roles with the corrected file.
- **It holds no credentials, no harm class of any item and no security detail.**

## The settings the gate scripts read

Five settings tell the gate scripts and the publisher which repository they are on. The profile states each
value. They are set in `loop.env`, which every script under `scripts/` loads and `loop.py run-role` hands to
each role. The gate scripts themselves read the environment only, so whoever runs one by hand first takes
the values into that shell with `eval "$(python3 $KIT/scripts/loopenv.py export)"`
([first-run.md, section 3](first-run.md#3-settings)). The rest is in
[gates/GATES.md](../gates/GATES.md), section "On another repository".

| Setting | Default | Meaning |
|---|---|---|
| `BASE_REF` | `upstream/main` | The ref a fix is cut from and compared with |
| `NO_FETCH` | unset | `NO_FETCH=1`: the repository has no remote. Nothing is fetched. The publisher's dry run runs every gate and says the push step is not available |
| `STORY_FILE` | `docs/user-stories.md` | The file that holds the stories. The word `none` means there is no story file, and each story-id check prints an `N/A:` line |
| `SCANNER_TESTS` | the scripts' own default | The repository's repo-wide scanner tests. `none` means there are none |
| `UPSTREAM_REPO` | `DrBradStanfield/roadmap` | The maintainer's repository on GitHub, as `owner/name`. The scripts refuse any other form, the word `none` among them: with no remote, leave it unset. It is never read under `NO_FETCH=1` |

Two more settings say what a run on this machine needs: `METHOD_TOOLS` (the tools of the method cards, from
field 11) and `NEEDS_OPENSSL` (from field 5). `loop.py preflight` reads them
([first-run.md, section 4](first-run.md#what-preflight-checks)).

A check that does not apply prints a line that starts `N/A:` with its reason, and the summary line counts it.
An N/A is never silent and never a pass anyone can claim. A gate log is good when it shows zero FAIL and every
`N/A:` line is one the profile lists under "Gates".

## The template

Copy this into `$RUN/REPO-PROFILE.md` and fill in every field. These are the fields the roles read. Keep the
headings as they are: the prompts name them.

```
# Repo profile: <repository>, run <run id>, pin <full sha>

## 1. Clone and worktrees
Clone: <path of the clone. Read only for every role>
Worktrees: <the command that cuts one, and the folder they go in>

## 2. Base and remote
BASE_REF: <the base ref; default upstream/main>
Remote: <yes: the remote names and what each is | no: NO_FETCH=1>
UPSTREAM_REPO: <owner/name on GitHub | no remote: the setting is left unset>
GitHub reads: <saved under $RUN/github/ | none exist, by fact: there is no remote>

## 3. Where expected behaviour is written
STORY_FILE: <path | none>
Other sources, in order of weight:
  1. <spec pages>
  2. <design pages>
  3. <the stated intent of the maintainer's tests>
  4. <the owner's answers, with where each is recorded>
Not a source: <audit tool output, general best practice, anything the repository does not cite>

## 4. How a new requirement is recorded
<With a story file: the line format, how an id is picked and claimed.>
<With none: the fix is tied to the spec line or the test intent it restores, by file and line. No id is
invented.>

## 5. Tests
One small test: <the exact command, as it ran in the harness self-test, and how long it took>
The full local check: <command, how long it takes, and whether a role may run it>
Type checks: <commands | none>
Environment: <runtime version, time zone, variables to set or unset; whether the tests need OpenSSL (NEEDS_OPENSSL)>
Known failures at the pin: <each test that fails before any fix, by name, with why and what it needs | none>
Never run: <commands and scripts, each with its reason>

## 6. Harness self-test
<The recipe: cut a throwaway worktree at the pin, install with this command, run this one test.>

## 7. Review contract
<The maintainer's own review prompt and report format, by path, if the repository has them.>
<Else: the owner's rule pages, by path, and what the Maintainer's-reviewer pass reads in their place.>

## 8. Safe list
<The refactor ledger, by path, if one exists and the method that reads it.>
<Else: every tracked production file at the pin, minus the files the owner names as in flight.>
In flight, named by the owner: <paths | none>
Not production code: <tests, fixtures, generated folders, docs>

## 9. Bug-class families
<The kit's defaults (code-standard.md section 3) | a mapping from them | a replacement list. Say which.>

## 10. Gates
Applies: <each gate that runs here>
Does not apply: <gate>: <one-line reason>. In its place: <the repository's own check>
File-size ratchet: <applies: the baseline file and its test | does not apply: no baseline file in this repository>
Clock-shift per fix: <timeshift.py (vitest) | the shifter for this runner, with its --cmd and --probe-cmd | does not apply: reason>
Complexity tool reads: <file types, and which functions in them>. For anything else the Fixer counts by hand
Mutation tool reads: <file types, and which functions in them>. For anything else the Fixer mutates by hand
Could not run on this machine: <gate>: <the missing tool>. Stand-in: <what the gate's own page allows | none: the item is held>
N/A lines expected in gate logs: <each, word for word where known>

## 11. Hunting methods
<For each method card: its tools exist here | missing tool: what to do instead, or do not start it>
METHOD_TOOLS: <the commands and paths those tools are, for loop.env, so preflight checks them>

## 12. Security route
Private findings go to: <who, on which channel | held for the owner>

## 13. People and harm
Seen by a person: <the screens, pages, messages and stored values a person meets>
High harm here: <what a defect could do to a person on this repository>

## 14. Never do
<The repository's own never-do list, each with its source line.>
```

Field notes:

- **Field 3.** The order matters. The Decider and the Fixer take the highest source that speaks to the
  behaviour. A clinical expectation is never the loop's own on any repository (process rule 10).
- **Field 4.** Why: in the dry run there was no story file, Fixers named the broken expectation by file and
  line, and that worked. An invented id has no owner and no review.
- **Field 5.** Write the commands as they ran in the harness self-test, with their times, not as you expect
  them to run. A known failure is named so that no role takes it for its own, with what it depends on (a
  test that reads the Git history fails in a copy with no `.git`).
  Why: in the second dry run the obvious small-test command failed at import, the right one was found by
  trial, and one test failed at the pin for a reason only the profile could carry.
- **Field 8.** In flight means the owner or the maintainer is changing the file now. With no ledger and no
  named files, the owner is asked once, and the answer is logged.
- **Field 9.** The kit's default families are the health app's. A profile that keeps them on another
  repository says which fit and which do not.
- **Field 10.** See [Gates that do not apply](#gates-that-do-not-apply). Fill every line: a gate with no line
  is a gate each Fixer decides alone. Say what the complexity and mutation tools reach. It was reported in the
  second dry run, and not checked against the tools' source, that both read only named top-level functions, so
  a script wrapped in one anonymous function got no score and "0 mutation sites" with exit 0. That is not a
  result: the Fixer counts and mutates by hand there.
- **Field 11.** The Coordinator copies each method's line into that Hunter's task file
  ([Coordinator prompt](../agents/coordinator-hunt.md#the-hunters-task-file)).

## Gates that do not apply

A gate that applies and could not run still means `HOLD.md`: that rule is unchanged
([quality-gates.md](quality-gates.md#rules-that-apply-to-every-gate)).

A gate the profile lists under "Does not apply", with its reason, is different:

- It is recorded as `N/A` with that reason, in the item's `gates.md` and in the report to the owner.
- The repository's own check that the profile names stands in, and its result is recorded beside the N/A.
- Nobody writes a pass, a fail or a count for a check that did not run.

The complexity gate is a special case. Its tool reads some file types and not others. The profile says which
it reads. For a changed function in a file type the tool cannot read (shell, markup), the Fixer counts the
complexity by hand, before and after, and shows the count in `gates.md`. The Reviewer recounts.

Why: in the 2026-12-01 dry run on a static site a one-line shell fix was put on hold because the complexity
tool cannot read shell, and a markup-only fix beside it was handed over as "nothing in scope". One rule now
covers both.

A profile cannot list a gate as not applying to make a failing fix pass. The reason is a fact about the
repository (no story file, no remote, a file type), never about one fix.

**A tool that is missing on the machine is not such a fact.** A skill that is not installed, or a browser
that is not there, says nothing about the repository, so the gate is never N/A. It is could-not-run. The
profile lists it under "Could not run on this machine", with the missing tool and the stand-in that the
gate's own page allows. Today one page allows one:
[code-standard.md, section 4](code-standard.md#4-per-pr-gates) says a Reviewer without the audit skill says
so in its report. Where no page allows a stand-in, the line reads "none: the item is held", and an item that
needs that gate carries `HOLD.md` until the tool is installed or the owner says to go on without it.
Why: in the second dry run the review skill was missing from the machine, and neither "does not apply" nor
`HOLD.md` fitted the pages as they stood.

## Worked example: the roadmap repository

This is the default case, written down once. It is drawn from [repo-guide.md](repo-guide.md) and the role
prompts. The Coordinator checks each line against the pin before it copies it, because the repository moves.

```
# Repo profile: DrBradStanfield/roadmap, run <run id>, pin <full sha>

## 1. Clone and worktrees
Clone: $ROOT/repo. Read only for every role
Worktrees: git -C $ROOT/repo worktree add --detach $ROOT/worktrees/<name> $PIN  (absolute path)

## 2. Base and remote
BASE_REF: upstream/main
Remote: yes. upstream is the maintainer's repository, origin is the owner's fork
UPSTREAM_REPO: DrBradStanfield/roadmap
GitHub reads: saved under $RUN/github/ by the Coordinator

## 3. Where expected behaviour is written
STORY_FILE: docs/user-stories.md
Other sources, in order of weight:
  1. The algorithm doc (health_roadmap_algorithm.md) for the clinical engine
  2. CLAUDE.md and docs/review-format.md at the pin
  3. The maintainer's tests and his dated comments
  4. His answers, read with session.py answers
Not a source: an audit skill's opinion, a general best practice

## 4. How a new requirement is recorded
One acceptance-criterion line in docs/user-stories.md, with a letter suffix on the violated AC where one
exists. The id is free on the pin, on fresh main, in every open PR's story diff and in the maintainer's
recent claude/* branches, and is claimed in $RUN/AC-CLAIMS.md first.

## 5. Tests
One small test: node node_modules/vitest/vitest.mjs run <one test file> --maxWorkers=2
The full local check: none by default. CI runs the full suite on the pushed head. A role runs it only when
  its task says so
Type checks: four at the 2026-12-02 pin: widget-src, health-core, tsconfig.server and tsconfig.engine (CI
  runs them as npm run typecheck:all). Check the list in package.json at the pin
Known failures at the pin: none known. Check at the self-test
Environment: Node 22 first on PATH, TZ=UTC, CI=1, NODE_ENV unset
Never run: shopify app dev (the dev preview overrides production); the server app (app/) locally (the shell
  may hold real service keys); any call to a live service or a real account

## 6. Harness self-test
A throwaway worktree at the pin, npm ci --ignore-scripts --no-audit --no-fund, then the one small test above.
Dependencies resolve from inside that copy.

## 7. Review contract
.claude/agents/adversary.md (his adversary prompt), docs/review-format.md (his report format and checks) and
CLAUDE.md, each read from current main.

## 8. Safe list
The refactor ledger under docs/untangle/, read by the method in agents/mapper.md.
In flight, named by the owner: none beyond the ledger and the open PRs
Not production code: tests and specs, helpers, fixtures, snapshots, docs/, Markdown, baseline JSON, .github/

## 9. Bug-class families
The kit's defaults: PRIV, SEC, TRUTH, EDGE, ONE, TIME, ONCE, TEST, GATE, SHIP (code-standard.md section 3).

## 10. Gates
Applies: every gate in gates/GATES.md and every per-PR gate in code-standard.md section 4
Does not apply: none
File-size ratchet: applies: scripts/file-size-baseline.json and scripts/file-size-ratchet.test.ts
Clock-shift per fix: timeshift.py (vitest)
Could not run on this machine: none, when the audit skill and a browser are installed. Check at Start
Complexity tool reads: the TypeScript and JavaScript the coverage run covers. Hand counts for shell and
  markup
N/A lines expected in gate logs: none

## 11. Hunting methods
Every card's tools exist or can be pinned. Preflight checks each tool listed in METHOD_TOOLS, and an outside
finder tool when --finders names it. The
clock-shift script runs this repository's test runner. The structure card's untangle skill is in the
repository at the pin.

## 12. Security route
Private findings go to: the maintainer's agent on the private channel he named. With none, GitHub private
vulnerability reporting on his repository (security-findings.md).

## 13. People and harm
Seen by a person: the plan card, reminders, saved health values read back, every screen of the app
High harm here: wrong clinical advice, a lost or wrong stored health value, safety content withheld, one
  person's data reaching another, a failed erase or consent

## 14. Never do
The repo rules in repo-guide.md, "Repo rules that never change", and process.md section 3.
```

## What the roles read from it

| Role | Fields it leans on most |
|---|---|
| Coordinator | All. It writes the file |
| Mapper | 1, 2, 8, 13 |
| Hunter and method cards | 1, 3, 5, 11, 12, 14 |
| Decider | 1, 2, 3, 5, 9, 12 |
| Fixer, Repair | 1 to 5, 7, 9, 10, 14 |
| Adversary, Reviewer | 3, 4, 5, 7, 10 |
| Maintainer's-reviewer pass | 2, 5, 7 |
| Question writer | 2, 3, 12 |
| Sweep | 2 |
| Coach | 9, 10, 11 |
