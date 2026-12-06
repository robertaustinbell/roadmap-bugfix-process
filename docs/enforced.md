# What is enforced, and what is only asked

A rule in a prompt is a request. A rule in a script is a wall. This page says which is
which for every rule in [the process](process.md), so nobody trusts a wall that is not
there. It is checked against the scripts each release.

Three states:

- **Script**: a named script refuses or fails. The check has a test with an input that
  trips it and one that does not, unless the last column says otherwise. The last column
  also says where the wall ends: a row marked Script is true only inside that limit.
- **Asked**: a role prompt says it. Another role may check it. Nothing stops a role that
  ignores it.
- **Not built**: the process names it and nothing does it yet. A role does the work by
  hand from its prompt until a script exists.

Moving a row from Asked to Script is always a win. It follows the gate rule in
[process.md, section 8](process.md#8-how-a-rule-changes): tested, then attacked on real
history before it may block.

## Start

| Rule | State | By | Limit |
|---|---|---|---|
| No work opens without a session an owner started | Script for `session.py`'s own commands (`may-open-round`, `round-opened`, `gate`). Asked everywhere else | `scripts/coordinator/session.py` | The owner check is a typed name. It stops accidents and records who asked. It cannot tell who is typing. `loop.py run-role` and `publisher/new_pr.py` never ask the session, so a role or a publish can start with none: the Coordinator prompt holds that |
| A scheduler continues a session and never starts one | Script | `session.py gate` | |
| Tools, settings and Node version are checked before a run | Script | `scripts/loop.py preflight` prints each problem as `MISSING:` and each check it did not make as `NOTE:` ([the list](first-run.md#what-preflight-checks)) | It checks the tools of the method cards only when the setting `METHOD_TOOLS` lists them, and nothing checks that list against the cards or the profile. It checks that the first word of `ROLE_CMD` and `COACH_CMD` exists, not that the agent is signed in. OpenSSL is checked only where a setting says the repository needs it, or on the default repository with a remote: under `NO_FETCH=1` an unset `NEEDS_OPENSSL` is not checked, and a `NOTE:` says so. An unset `PUBLISH_LEDGER_DIR` is a `NOTE:`, not a problem. With `ROOT` unset the publisher's scanner folder is not checked. It reads settings, never the repo profile. Copying the `NOTE:` lines into the manifest is Asked |
| The outside tools are brought up to date at Start, before any role, and the run records old and new (v0.9.2) | Script, when the Coordinator runs it. Running it at Start, and asking the owner under `ask`, are Asked | `scripts/tools.py start` by `TOOL_UPDATE` (`auto` updates, `ask` checks, `off` reads only, with no network); `update` refuses a clone with local changes or a copy that differs from its commit, and refuses inside a role (`LOOP_ROLE`, set by `run-role`); it writes `$STATE_DIR/tools/LAST.json` and a `config-changes.md` line per change; `manifest.py tools` copies the record into the manifest | Homebrew's "latest" is as of Homebrew's last update until `brew upgrade` runs. A command not installed by Homebrew, and a folder that is neither a clone nor a copy with a `PROVENANCE-*.md`, are reported and never changed. A role can still change a tool's files by path: the refusal is in the script, not in the file system. That the report names each changed tool is Asked |
| A copy of the loop that must not publish cannot | Script | `PUBLISH=off`: `publisher/new_pr.py` refuses `--go` after every gate has run, and a value that is neither `on` nor `off` refuses too | The setting is read from the environment of whoever runs the publisher. A Coordinator that sets `PUBLISH=on` in its own command gets past it: not doing so is Asked. `--ci` is not refused |
| The signed-in GitHub account has no write role on the maintainer's repo | Script | `loop.py preflight` | Skipped with `--offline`, and under `NO_FETCH=1`, where the publisher cannot push at all |
| A role's environment holds no GitHub token and no SSH agent; `gh` is signed out; every `git push` a role makes to a network remote is refused | Script | `loop.py run-role`: a pre-push hook in a role-owned folder, named by `core.hooksPath` as command-line config (which wins over a repository's own), refuses every push to a network remote (any URL but a local path or a `file:///` URL; any scheme, host:path form or `helper::address` URL) and every push through a remote whose config names a remote helper (`remote.<name>.vcs`) or a receive-pack command (`remote.<name>.receivepack`), set in any config file or with `git -c`, whatever the remote is called; a plain push to a local bare repository, as the kit's own tests make, goes on. git reads a role-owned global config (`GIT_CONFIG_GLOBAL`: the user's name and address only) and no system config, so the user's own URL rewrites, headers and helpers do not apply. Credential helpers, askpass programs and plain `http.extraHeader` values are cleared. Behind the hook: a push to an http(s) `github.com` or `www.github.com` URL and every use of an ssh one (an explicit push URL included) is rewritten to an address that fails, and every push over ssh is refused whatever the host is called (`GIT_SSH_COMMAND`). The launchers' Coach branches set the same, with an empty global config | Only for roles started through it. A push that skips the hook gets past it: `git push --no-verify`, or git's plumbing run directly (`git send-pack`, or a remote helper such as `git remote-https`). The hook sees only the remote's name, the URL and git's config: a receive-pack command given on the `git push` command line (`--receive-pack`, also spelled `--exec`) is not seen, so, as with `--no-verify`, it is not refused. The hook runs after git has connected and read the remote's refs, so a remote helper or receive-pack command named in the config has already started when the hook refuses the push; the hook stops the refs and pack. Then an https URL the rewrites do not name (another spelling of the host, a user part, a port, an explicit https push URL) fails only for want of credentials, and two sources are not cut off: `~/.netrc`, which git's http transport reads from `$HOME` (kept, for the agent CLI's own login), and a URL-scoped `http.<url>.extraHeader` in a repository's own config. A role running as the same user can change its own environment or git's command-line config, rewrite the hook file, and open credential files by path. Only a separate user account or a container stops that. The same git settings reach a repository's own tests as command-line config: a test that reads them, pushes to a server it starts on 127.0.0.1, or relies on the repository's own hooks can fail only inside a role. `gates/presync_check.py` and `gates/surfaces.py` drop `GIT_CONFIG_GLOBAL` and `GIT_CONFIG_NOSYSTEM` for the commands they start, so there the user's global and system config are read again; the hook and the other command-line settings still apply |
| A role's temp files land under scratch, and a file a role wrote into another run's folder is seen | Script, in part | `loop.py run-role`: where `SCRATCH` is set the role's `TMPDIR` is `$SCRATCH/tmp`; after a v0.9 role exits, a folder under `runs/` that appeared while it ran and is not this run is printed as a `NOTE:` line and added to the role's log | A role can still write anywhere by a path it types, `/tmp` included. Only a new folder directly under `runs/` is seen: a stray file inside this run's folder, or anywhere else, is not. Another run opened at the same time gives the same line. Reading the line, and auditing the rest, is Asked |
| The role's agent adds no attribution line to a commit or a pull request text | Script hands the setting over. That the agent honours it is not checked there | `launchers/claude-code.sh` starts Claude Code with `--settings '{"attribution":{"commit":"","pr":""}}'`; `tests/test_launcher.py` checks the arguments with a stand-in for `claude` | Read from `claude --help` and the settings description of version 2.1.331. No agent was started to check it. Another agent command than this launcher gets nothing. Behind it is check 14 of the text gate, which warns and does not block yet (Fix and check table) |
| A session that starts on an approval given in advance keeps the owner's words apart from any proposal, and its questions go to a file with the path taken. A start scope someone else wrote is allowed only where it narrows the owner's words, and is logged as a proposal. With the owner away, 1 Fixer at a time unless his approval names a number (Austin decided 2026-12-02) | Asked | Coordinator prompt | `session.py` records whatever words it is given under whatever name it is given, and cannot tell a narrower scope from a wider one. `max_fixers` is typed into the manifest, and no script counts running Fixers against it |
| The repo profile is written before the first role, and every role reads it first | Asked | Coordinator prompt; every role prompt | No script writes it, checks its fields or checks that a prompt file names it. A profile cannot loosen a script's wall, and nothing but the prompts stops one from claiming to loosen an asked rule |
| The kit runs from a git checkout at the approved release. Until there is a tagged release of v0.9, a dry run (publishing off) uses the head of the kit's branch, logged with its full sha (Austin decided 2026-12-02). The first tagged release of v0.9 was v0.9.1 (2026-12-03), so every run now needs the owner's approval of the commit | Asked | Coordinator prompt; first-run.md | `check_kit.py` needs git to list files. In a plain copy, or in a folder that is not the top of a checkout, it checks nothing, prints one line that says the kit must be a git checkout at the approved release, and exits 2. It does not compare `HEAD` with the approved release |
| The isolation probe runs before the first role | Asked | Coordinator prompt | The probe exists because a runtime can run tool commands outside the scrubbed process |
| A launcher that `ROLE_MODELS` names is probed in the run before any role starts on it, and a launcher whose probe failed is refused (v0.9.2) | Script holds the record. Running the probe and reading its log are Asked | `loop.py run-role` starts no role through `ROLE_MODELS` (a `--run` start) on a launcher until `loop.py probe-result --pass` is recorded for it in `$RUN/probes/<launcher>.json`; the newest result counts, and `--fail` refuses the launcher. Only the id `isolation-probe-<launcher>` naming the launcher that start uses starts before the record | The script trusts the Coordinator's `--pass`: it does not read the probe's log. `ROLE_CMD` and `COACH_CMD` stay Asked, as before. A Coach named in `ROLE_MODELS` is started by `watch.py`, which checks no probe record: the launcher scrubs itself for the Coach, as `claude-code.sh` does |
| Each role starts on the launcher and model `ROLE_MODELS` names; the run records which (v0.9.2) | Script | `loop.py run-role` (and `watch.py` for the Coach) take the pair from `ROLE_MODELS`; `loopenv.py check` and `loop.py preflight` print `ERROR:` for a pair written wrong and `MISSING:` for a launcher file not in `launchers/` or whose `--check` fails; `dispatch.json` holds `launcher`, `model` and `via`; `manifest.py role-end` copies the launcher and model into the manifest | `--check` asks the agent command line whether it is signed in; it does not check that the model name exists or that the sign-in may use it: a wrong model fails at the role's start, in its log. A launcher with no `--check` mode is a `NOTE:` only |
| A Codex role's commands run sandboxed, with no network, in a Codex home of their own (v0.9.2) | Script | `launchers/codex.sh`: `--sandbox workspace-write`, network off, approvals off, no web search, no sub-agents, no login shell, a home per start holding only a link to the sign-in file | Codex's own sandbox, checked by one probe on Codex CLI 0.173 (2026-12-03). It keeps the working folder's git data read-only, so a role that commits starts with `--cwd` outside its worktree: Asked. It cannot stop a role from reading files under the home folder |
| Harness self-test in every role's workspace, once in the Coordinator's shell and once through `run-role` | Asked | Coordinator prompt | No script runs it. In the third dry run it ran in the Coordinator's shell only, and one test file that fails only inside a role was found by a Fixer |
| The publisher's dry run is exercised in every run with publishing off, whether or not a fix reaches Ready (2026-12-02) | Script, when the Coordinator runs it at Start | `publisher/selftest.py` builds a repository with no remote from `publisher/fixture/` and runs `new_pr.py`'s dry run on it under `NO_FETCH=1` and `PUBLISH=off`, with a `gh` that records every call; `PASS` needs `0 REFUSED` and no call (`tests/test_publish_selftest.py`) | Running it at Start is Asked. It proves the gates run on a clean folder, not that a real item would pass. Not yet used in a run |
| A decision log, a candidate list or a verdict file fits its schema in `templates/` (2026-12-02) | Script, when the role runs it | `scripts/validate_json.py [--each] <schema> <file>`: the standard library only; it checks every keyword the kit's schemas use and refuses a schema with any other (`tests/test_validate_json.py`) | The Decider is asked to run it on `decisions.json`; nothing runs it for the role. `format` is not checked |
| Every instrument shows it can fail before its results count | Script for the publish gates. Asked for every other tool | `gates/run_mutants.py` removes each blocking check and a test must fail (the count of checks is in [the register](../gates/GATES.md); the publisher's own are among them) | Every refusal of the publisher's dry run and `--go` has a seeded test and a mutant. `new_pr.py --ci` has neither ([register](../gates/GATES.md)) |
| The Coordinator is watched from its first step | Script, from `session.py start` on. Ending the watch at close is Asked | `scripts/coordinator/session.py`: `start` begins the marker `coordinator--session`, `round-opened <run>` begins `coordinator--<run>` and ends the session one, and `stop` ends the session one. Each prints whether the watch took it. `scripts/coach/watch.py` counts a `begin` for `ACTIVITY_TTL_MIN` minutes (default 120); `loop.py run-role` renews the Coordinator's when a role starts and when it ends | A Coordinator that resumes in a new context after its marker lapsed begins again by hand, and so does one started by a scheduler tick. While a marker counts, `session.py gate` does not pass. The script starts the Coach command. It cannot make the Coach read. No real run has used it yet: in the first run on the roadmap repository registering was by hand and came 6 minutes 45 seconds late |
| The run manifest is kept current and fits its shape | Script, when the Coordinator uses it. Using it at each step is Asked | `scripts/manifest.py`: `init`, `start`, `role-start`, `role-end`, `item`, `held-private`, `released`, `leads`, `limit`, `next`, `end`, `check`. Every time is the clock's. An edit that would break the shape of `templates/manifest.json` is not written. With no run open it takes the newest run the session recorded and says so | The file can still be edited by hand, and `session`, `kit`, `options`, `seats`, `go` and `last_item_settled` are typed. It checks that a status, a route or a state is an allowed word, not that it is true. A value that looks like a harm class is a `WARN:` line of `check`, not a refusal. Used as written in the third dry run (2026-12-02); `start`, the state `ready-for-checks` and the fallback to the newest run were added after it and have tests only |
| A role that says its budget ran out, with most of the budget unused, is flagged | Script warns, when the Coordinator gives the budget. Restarting the role is Asked | `scripts/manifest.py role-end --budget-minutes <n>` prints a `WARN:` line for a role that ended `out_of_budget` or `truncated` on less than 80% of that budget | A cut-short Hunter is restarted once, where the budget allows, and the plan's Hunt budget leaves room for one restart (the Hunters' budgets plus the largest once more; Austin decided 2026-12-02): both are Asked of the Coordinator, and no script reads a plan. The budget is typed by the Coordinator from the task file: no script records it at the start. A role that ends `ok` early is not flagged. The Hunter and Mapper pages ask the role to read the clock before it stops for time, and nothing checks that it did |
| A run-log line carries the time it was written, and the log has one home | Script, when the Coordinator uses it | `scripts/runlog.py add` appends to `$STATE_DIR/runs/<run>/RUN-LOG.md` with the UTC time from the clock, and marks a workaround with `WORKAROUND:`. With no run open (after `session.py pass-done`) the line goes to the newest run the session recorded, and a second output line says which | It does not read the text. The run log holds no harm class: no class, `Harm:` line or `Why:` line beside an item id, and a checker's note about a class is logged as an ask for a second rating and its outcome, never with the class. The class stays in the item's `SOURCE.md` and the owner's report. That is Asked, of the Coordinator ([its page](../agents/coordinator.md#the-run-log) and [coordinator-fix.md](../agents/coordinator-fix.md#the-three-checks) say the same), and so is keeping a private detail and a credential out. A line typed into the file by hand is not stopped. In the third dry run three run-log lines carried a class |
| One role can run on a second model | Script | `scripts/loop.py run-role --model <name>` hands the name to the launcher as its first argument and records it in `dispatch.json` | It checks that the name is a plain name. It does not check that the model exists, or that it differs from another role's. Which roles get it is Asked: the Reviewer, rater B in the fallback and a recomputing checker. The Decider stays on the Hunters' model (deferred by the owner, 2026-12-02). There is no one table of roles and models ([parked](open-questions.md#parked)). The harness self-test and its log (`logs/harness-self-test.log`) are by hand |

## Map and Hunt

| Rule | State | By | Limit |
|---|---|---|---|
| The safe list is rebuilt every run from the refactor ledger and open PRs | Not built | | Done by hand from the Mapper prompt |
| Each file has a shape and a harm reach | Asked | Mapper prompt | A judgment, checked by Learn against where bugs were found |
| Coverage has three states and "not looked at" is never clean | Script marks the rows a finished Hunter run covers, when the Coordinator runs it. The rest is Asked | `scripts/manifest.py coverage`: only a run whose `run_status` is `ok` or `empty_valid` and whose `run.json` names the files it read changes a row, to `looked-at` with the files read N of M, or to `finding` when the decision log builds an item with a folder on its candidate. A `leads-<area>` run never gives `looked-at`. Since 2026-12-02 it reads a run with the others of its method and area at its pin, under `hunt/` and `hunt-superseded/` (a run cut short and its restart, or the parts of a split area), and gives `looked-at` only when together they cover the area's files in `map/areas.json` | It trusts what the Hunter wrote in `run.json`. The next run's Mapper still builds its table from the run records, by hand. Used once, in dry run R20261202-1, before the combining was built |
| A Hunter cannot read another Hunter's output while both run | Script | `loop.py run-role hunter` (a private output folder and its own copy of `known.json` per Hunter, moved to `runs/<run>/hunt/<id>/` when it exits; the same for a v0.3.1 finder) | Only for a Hunter started through it under the role name `hunter`. The folder is hidden by its unguessable name in the temp folder, not by file permissions. `<id>` is whatever `--id` the Coordinator gave: the prompts read `hunt/<method>-<area>/`, and nothing checks the id has that form |
| A Hunter run that did not finish is never a clean scan | Script for the manifest and the coverage rows, when the Coordinator uses it. Asked for every reader | `scripts/manifest.py role-end hunter` copies the status from `run_status` in the Hunter's `run.json` and refuses a different one (the Coordinator's own two, `timeout` and `empty_invalid`, excepted); with no `run.json` that parses the status is `empty_invalid`. `manifest.py end` refuses `done` and `nothing_found` while a role has no end, a status is not `ok` (or `empty_valid` for a Hunter), a lead is open or no Coach report is named | The Decider, the Mapper and the Coach read the status themselves. A manifest edited by hand passes no check until `manifest.py check` is run |
| Every Mapper lead reaches a Hunter and ends with an outcome; a lead with none makes the run partial | Script counts them, when the Coordinator runs it. Giving each lead to a Hunter is Asked | `scripts/manifest.py leads --count`: leads in from the two lead files, leads resolved from each Hunter's `run.json` and the `blocked` lines, the open ones listed, and `end` then refuses a clean end state | A public lead is matched to its outcome by the `file:line` at the start of the lead text, so a lead a Hunter reworded counts as open. Private leads are matched by count only. More outcomes than leads is refused, and so is a row that names a public lead's `file:line` without being its one outcome row (a second row, a row for a blocked lead, a reworded row): such a row is never counted for a private lead |
| A Hunter's task file names what its card needs (leads, trigger, lenses, tools, budget) | Asked | Coordinator prompt; each method card | A card tells its Hunter to stop when a slot it needs is missing |
| Every Hunter of a run reads one worktree the Coordinator prepared, with dependencies installed, and changes nothing in it | Asked | Coordinator prompt (coordinator-hunt.md); Hunter prompt | No script cuts or checks it. The Coordinator checks `git status` in it after the last Hunter. Not yet used in a run |
| A Hunter writes each candidate to disk as it finds it, so a run that is cut off loses none | Asked | Hunter prompt, steps 1 and 5 | Nothing checks when a candidate was written |
| A new method is a trial with a bar set first | Asked | Coach prompt; `memory/trials.md` | |
| A checklist-audit Hunter runs one of the run's skills, set up here, and the run records which (v0.9.2) | Script, for a Hunter whose `--id` starts `checklist-audit-` | `loop.py hunt-skills` writes the run's list (`--skills`, the owner's words, else `HUNT_SKILLS`, else all four) to `$RUN/hunt-skills.json`; `run-role` refuses a task file whose `Skill:` line names a skill off that list or not set up, or that names none where the run chose its list; `dispatch.json` and the manifest's `roles` hold the skill; preflight names a skill named but not set up | That the owner's words reached `--skills` is Asked. With neither `HUNT_SKILLS` nor the run file, a task file with no `Skill:` line still starts, as before. A Hunter on the card under another id (a `leads-<area>` run) is not checked |
| The unwritten-rules sweep runs with no trigger only on a plan area never swept, on trial: 1 proved bug of its own per 2 such sweeps, otherwise back to trigger-only (Austin decided 2026-12-02) | Asked. Script builds the trial row | The method card, Coordinator and Coach prompts; `scripts/trials.py` finds the card's mark | No script checks that an area was never swept, counts the sweeps or their proved bugs, or stops the card when the bar is missed. The Coach counts by hand from each run's `bounds` |
| Every rule on trial has a row in `memory/trials.md`, with its bar word for word | Script builds the rows. The check warns only and never blocks | `scripts/trials.py build` and `check` | A mark is the word `Trial` followed by `(`, a comma, a full stop or `on the next`, and in a method card the `Standing:` line with the word trial. Another wording is not found. A method card carries no bar, and the row says so. Results are written by hand, on the owner's word |
| A Hunter that drives a browser reaches nothing outside the machine | Asked | The break-it card: a block on the browser context, proved on a plant | No script blocks the network. In the second dry run a block set on one page let a second tab load one live script (a read, nothing posted) |

## Prove, class and route

| Rule | State | By | Limit |
|---|---|---|---|
| The witness fails on fresh `main` and the control passes | Asked | Decider prompt; rerun by the Fixer and by each checker | |
| The sealed proof is rerun by a script in a clean copy | Not built | | The Fixer and three checkers rerun it by hand |
| The expectation source is recorded, and a clinical expectation is never loop-inferred | Asked | Decider prompt; checked by the Reviewer on high-harm fixes | |
| Two raters class an item | Script when someone runs it on that item. That every item was classed is Asked | `ledger/ledger.py rate-source`. A private item is rated from `SECURITY-ROUTE.md`, and its lines go to the top of that file only | Run as a command, `ledger.py` reads `loop.env` itself, so the bare command works (tested with a stand-in rater). Nothing checks that every item was classed. The raters run outside the launcher, as `claude` processes with the Coordinator's whole environment and read and write tools only: nothing scrubs them as `loop.py run-role` scrubs a role. The private path has tests with stand-in raters: no test shows what a real rater writes. Its refusal of a file that already has a `Harm:` line has no test. It starts its raters with one vendor's command line. The raters' two models are the setting `RATER_MODELS` (two plain names with one comma, checked before they reach the command; default `opus,sonnet`, two models of one family; tests for the default, another pair and a bad value). For a pair that is not the default the script prints one `NOTE:` line. Keeping one pair from run to run, changing it only on the owner's word, and logging a change with the run as breaking comparability with earlier ratings are Asked: the script does not record which pair made a `Harm:` line in an item folder, only (from now on) the model of each cached rating of `refresh`. Without that command line the Coordinator starts two raters and writes the line by hand, which is Asked |
| The private check runs before any route: an item is private by its defect and its cited lines, not by its file | Asked | Hunter, Decider and Coordinator prompts; [process.md, section 4.5](process.md#45-class-and-route) | The v0.8 design made this a script. It is not built. No script judges whether a defect meets the security test, reads which lines an item cites, or compares a decision record's lines with the map's `Boundary` ranges. The one script that reads the ranges is `save_reads.py`, for searches only (next row) |
| Nothing of a private candidate or item is sent to a GitHub search | Script, when the Coordinator runs it, for what a script can read | `scripts/save_reads.py --searches-for`: it leaves out a candidate marked `security_sensitive`; a candidate one of whose cited lines (the `line` of a `locations` entry, a `<path>:<line>` in `trace`) is inside the line range `map/areas.json` gives a `Boundary` shape in that file; a candidate with a location or a trace step in such a file and no line number (a cited path is read after `./`, `//` and `a/../` are folded, and an absolute, `~/`, `../` or Windows path names every `Boundary` file it ends in; a repo-relative path names every `Boundary` file it is the tail of, segment by segment, so a bare file name or a short path counts; in a step that names a `Boundary` file, a later line written `L<n>`, `:<n>` or in a comma list is a line of that file); an item folder that holds `SECURITY-ROUTE.md` or `RELEASED-AWAITING-OWNER.md`; and every folder named `private`. A `Boundary` shape with no `lines`, or with `lines` in a form other than `L<a>-L<b>`, makes the whole file Boundary. With `PRIVATE_BY_FILE=1` every file with a `Boundary` part is Boundary as a whole. While the owner's guard on released items runs (`RELEASE_GUARD`, `on` unless it says `off`), `--searches-for hunt` also holds back a candidate in a file with a `Boundary` part all of whose cited lines are outside the range, by the same test the file rule uses, until `--owner-read <id>` names it; the script takes an id only when a line of `owner-talk.jsonl` with `"who": "owner"` holds it, and refuses the whole call otherwise (Austin decided 2026-12-02; tests for the hold, the release, a refused id and both guard values) | With `RELEASE_GUARD=off`, a candidate in a file with a `Boundary` part elsewhere, all of whose cited lines are outside the range, is searched (the line rule, Austin approved 2026-12-02). The script reads that the owner's line names the id, not what it says: passing an id only after his yes is Asked of the Coordinator. `owner-talk.jsonl` is written by `session.py`, whose owner check is a typed name. Setting `RELEASE_GUARD=off` only when the owner ended the trial is Asked. The script does not read a candidate's `claim`, `smallest_test` or title for lines, and does not know which lines a fix would change: those parts of the rule are Asked of the Hunter, who marks the candidate. `--search` and `--phrases` send whatever words they are given. It has tests with a stand-in `gh` only |
| An item released from the private route is recorded and counted | Asked of the Decider. Script counts, when the Coordinator runs it | Decider prompt: `released_from_private: true` and `release_reason` in the record, which `templates/decision.schema.json` describes. `scripts/manifest.py released --count` counts the records marked so in `decider/decisions.json`, writes the count into the manifest and names the item folders that still hold the hold file | No script validates a decision log against the schema, and none marks a record: a released record the Decider did not mark is not counted. The Coach compares each record's sites with the map, by hand |
| A released item is not published before the owner has read it (a trial: the first 10 released items) | Script for a new pull request through `new_pr.py`, and for the item's words in a derived search. Asked for an issue, a comment, a message, and for every step around the file | `publisher/new_pr.py` refuses a folder that holds `RELEASED-AWAITING-OWNER.md`, in a dry run and with `--go` (seeded test and a mutant that takes the name off the list). `save_reads.py --searches-for items` leaves such a folder out, and `--searches-for hunt` holds back every candidate in a file with a `Boundary` part until the owner's logged word names it (the row above) | The file is the whole wall for an item. Writing it is Asked of the Decider, and of the Coordinator where the Decider did not. Deleting it only on the owner's logged word for that item is Asked of the Coordinator: no script ties the deletion to a line in `owner-talk.jsonl`. No script posts an issue or a comment, so holding those is Asked. `new_pr.py --ci` does not look at the file. Counting the 10, and the return of the file rule on one miss, are Asked of the Coach and the Coordinator; `PRIVATE_BY_FILE=1` is set by the owner by hand, and only `save_reads.py` reads it. The hunt-stage hold is by candidate id: `--search` and `--phrases` still send whatever words they are given, so a phrase a role asks for about a held candidate is the Coordinator's to refuse. Not yet used in a run |
| Until the maintainer names a channel for private findings, a private item is held for the owner and nothing is sent (Austin decided 2026-12-02) | Asked | Coordinator prompt; [security-findings.md](security-findings.md#procedure); the profile's field 12 | No script sends a private report, on any channel, so the hold is the absence of a step. The manifest counts held items (`manifest.py held-private`) with the number the Coordinator gives it |
| The harm class never appears in public text | Script for a new PR's title, body and commit messages. Asked everywhere else | `gates/prepost_check.py` check 13, which `publisher/new_pr.py` runs on every publish | It refuses `Harm: H0` to `Harm: H3` and the words "harm class". A class written another way is not seen. It does not read the diff (comments, test titles, story lines), and no script here posts issues, questions or comments, so those stay asked. Replayed on 8,883 commit messages of the maintainer's `main`: 0 refused |
| A high-harm question goes out only with the owner's word for that item | Asked | Coordinator prompt | |

## Fix and check

| Rule | State | By | Limit |
|---|---|---|---|
| The Fixer and checkers push and post nothing | Script when started through `loop.py run-role`; otherwise Asked | `run-role` takes the v0.9 role names and `--run` (the start is recorded in `runs/<run>/dispatch.json`) | The same limit as the Start row: files under the user's home stay reachable |
| Every surface is listed | Script lists them | `gates/surfaces.py` (from `STATE.json`, or from `--worktree`, `--base`, `--head`, `--title-file`, `--body-file` before that file exists; `--since` lists what a Repair changed) | It warns and never blocks. It may not block until it has been attacked on about 200 real commits |
| A wording remedy narrows or deletes and imports no clause; a later round judges the words the Repair changed; the stall rule counts distinct findings, with findings in the last remedy's words and first-round misses counted apart (2026-12-02) | Asked | `agents/coordinator-fix.md` (the remedy and the count), `agents/checker-common.md` (the scope and the labels), `agents/repair.md` (each clause proved or dropped) | No script counts findings or decides a stall. `surfaces.py --since` lists the scope. The labels are the checkers' own, and the Coordinator labels a finding that has none |
| `claims.md` exists, and universal words in the PR text have a proof row | Script | `gates/prepost_check.py` | It checks the section exists, not that each proof is sound. The Adversary does that |
| A stated count or net line total matches the script's own count | Script | `prepost_check.py` with `netloc.py` | A newest commit message that states no number is a WARN, not a FAIL |
| Size: over 250 added lines outside the story fails; 151 to 250 needs a stated reason | Script | `prepost_check.py` | |
| The GitHub reads for signed-out roles are saved whole, with receipts | Script, when the Coordinator runs it. Running it before each stage is Asked | `scripts/save_reads.py`: under `NO_FETCH=1` it reads nothing and writes `NO-REMOTE.md`, `READ-AT.txt` and three empty lists, each with a receipt of `0`, which the text gate reads as "none, by fact"; file lists past 100 are paged, a failed read gets a receipt that is not `0` and no empty file, and the exit status is 1. Issue searches are saved for every public candidate (`--searches-for hunt`) and item (`--searches-for items`) and for the phrases a role asked for (`--phrases`), open and closed, each with a receipt and a row in `searches/INDEX.json`. What is left out of a search as private has its own row below | Its tests use a stand-in `gh` and a local clone. Nothing checks that the save is newer than the pin, beyond the gate's own 240-minute warning, or that the searches were saved before the Decider or a Question writer started. It asks for 1,000 open pull requests and fails at that number. A derived search uses a candidate's symbols and its title's words: a duplicate raised in other words is not found. One search returns at most 100 hits, and the index marks such a search `may_be_cut`. No real run has used the search options yet. The no-remote lists were added after the third dry run, in which the Coordinator wrote them by hand. Cold-start run R20261203-1 used them as written |
| Story ids are free on `main`, in open PRs and in the maintainer's recent branches | Script | `prepost_check.py`: live reads for the Coordinator and the publisher, the Coordinator's saved reads for a signed-out role (`--github-dir`) | Six label shapes that do not occur in the real story file are not handled. A read that failed is a FAIL and never "none": a failed `git ls-remote` or `git fetch` of his branches, a list of 200 open pull requests (the number one read asks for, live and saved, so it may be cut short), a saved list whose receipt (`<file>.exit`) says the read failed, and an empty saved list with no receipt. With `--github-dir` the script trusts what the saved files and their receipts say, and the receipts are written by hand ([register](../gates/GATES.md)) |
| Under `NO_FETCH=1` no script under `gates/` or `publisher/` starts `gh` or fetches | Script | `prepost_check.py`, `presync_check.py`, `pr_facts.py`, `new_pr.py` and `gates.py`: each GitHub read prints an `N/A:` line with the reason, counted in the summary line, or is read from the saved lists (`--github-dir`, which the publisher passes by itself when `$RUN/github` holds them) | Seeded tests with a stand-in `gh` that records every call, and a mutant for each guard ([register](../gates/GATES.md)). The scripts under `scripts/` have their own rule (`save_reads.py`, `loop.py preflight` and `reconcile` make no call under `NO_FETCH=1`); `scripts/publish/driver.py` and `ledger/ledger.py refresh` are not covered, and no v0.9 step runs them on a repository with no remote. Not yet used in a run |
| No commit of a fix carries an AI tool's trailer, unless the repository allows it | Script warns. It blocks only under the setting `AI_TRAILER_CHECK=block`. Clearing the line is Asked until then | `gates/prepost_check.py` check 14: a `Co-Authored-By:` line naming an AI tool, a `Claude-Session:` line, or a line starting "Generated with" or "Generated by" that names one, in any commit message between the base and `HEAD`. `AI_TRAILER_CHECK` is `warn` unless it says `block` (Austin decided 2026-12-02): under `warn` each such line is a WARN and fails nothing, under `block` it is a FAIL, and any other value is refused. `ALLOW_AI_TRAILER=1` turns it into an `INFO:` line in both modes. Both modes have tests, and the mutant runs in block mode | **What flips it to block:** a replay of this check over the maintainer's history with 0 false refusals, recorded in [the register](../gates/GATES.md), and then the owner's word. Neither exists yet, so its false-refusal rate is unknown. Under `warn` a gate log with `0 FAIL` can hold such a commit: the Fixer's own read of its commit messages, and the checkers' read against the repository's commit rules, are Asked, and a checker blocks on one. A list of tool names and three line shapes: a line written another way is not seen. It does not read the pull request body |
| A commit message defect found before publication is cleared by a new commit with the same tree, with the old head recorded, without the owner's word; a published commit is never rewritten (kept, Austin decided 2026-12-02) | Asked | Fixer and Repair prompts; each checker compares the two heads; the Coordinator checks the diff is empty | No script makes the replacement or checks that only messages changed. The publisher pushes whatever head `STATE.json` names once the three checks cleared it |
| A check that needs a device or a simulator is run, or recorded `could_not_run` and held for the owner, never passed in silence. The item may go through the three checks while it waits, and is not Ready or published until the check has run or the owner's word for it is logged (Austin decided 2026-12-02) | Asked, up to the hold file. Script once `HOLD.md` is in the item folder | The profile's field 10; Fixer, Coordinator and checker prompts. The Coordinator records the wait in the manifest (`waits_on`) when the Fixer returns and writes `HOLD.md` when the three checks are clear. `publisher/new_pr.py` refuses a folder that holds `HOLD.md` | No script runs such a check (on the roadmap repository: the iPhone simulator check for a diff that touches the shared core) or reads `gates.md`. While the checks run nothing but their missing results stops the publisher, and no script writes the hold: an item whose checks are clear and whose `HOLD.md` was not written looks Ready to the publisher. The hold is not written earlier because the text gate FAILs on a folder that holds `HOLD.md`, and the Reviewer runs that gate. Deleting it only on the owner's logged word is Asked. Not yet used in a run |
| The files the Fixer's page names are in the item folder | Script warns | `prepost_check.py` prints one WARN naming each of `edges.md`, `surfaces.md`, `mutants.log`, `probes.log`, `timeshift.log` and `gates.md` that the folder lacks | A WARN, not a FAIL, until it has been replayed on the item folders of two past runs. It checks that a file exists, not what it holds |
| A gate run that could not check is never a pass | Script for `prepost_check.py`. Asked for the roles that read its log | Every way out of `prepost_check.py` prints a FAIL line and the summary line `prepost_check: N FAIL, ...` | A log with no summary line means the gate did not run. Reading the log that way is a prompt rule for the Fixer, the Reviewer, the Repair and the Coordinator. `presync_check.py` also ends with its summary line on every way out |
| A check that does not apply on the repository prints an `N/A:` line with its reason and is counted in the summary line | Script | The gate scripts and the publisher, by the settings `BASE_REF`, `NO_FETCH`, `STORY_FILE`, `SCANNER_TESTS` and `UPSTREAM_REPO` ([GATES.md](../gates/GATES.md), section "On another repository") | That every `N/A:` line is one the profile lists is Asked: no script reads the profile. The settings are read from the environment, so whoever runs the script must export them |
| A gate the profile lists as not applying is recorded N/A with its reason and a stand-in check; the complexity gate is counted by hand on a file type its tool cannot read | Asked | Fixer prompt; recounted by the Reviewer | No script reads `gates.md`. The complexity tool exits 0 with "No source files to analyze." on such a file |
| House prose rules on the PR text | Script | `prepost_check.py` | It checks one character, one phrase and the sign-off line, in the title, the body and the added story lines. Plain short sentences are Asked |
| Clock-shift over new and changed tests | Script exists. Running it is Asked | `gates/timeshift/timeshift.py` | `gates/test_timeshift.py` covers its exits, including the could-not-run exit 3. Other runners need `--cmd` and `--probe-cmd` and a runner that honours a clock setting. The publisher does not require its log. The Reviewer checks the log is newer than the head |
| Each claim is mutated and a test fails | Asked | Fixer prompt; rerun by the Adversary | |
| The high-harm steps | Asked | Fixer, Adversary and Reviewer prompts | On trial |
| Three checks, each on the exact head, and none can be waived | Script | `publisher/new_pr.py` (`folder_gates`): the newest `review*.md`, `adversary*.md` and `brad-adversary*.md` must each be clear with a `HEAD:` line naming the worktree's head. The two switch files that let a failing check through (`TEXT-DEFERRED.md`, `LEGACY-NO-FIRST-TRY`) are refused when present | It reads files. It cannot tell that the agent was fresh, or that a checker and not the Fixer wrote the file. The title and body files are not bound to the checked head: an edit after the checks is seen by no script, so the Coordinator compares their hashes by hand. The review's line 1 must be exactly `VERDICT: APPROVE` (since 2026-12-04); its `HEAD:` line needs only 7 or more characters of the sha |
| Each of the three checks is a fresh agent | Asked | Coordinator and checker prompts | |
| A checker names its model, and same-model review is disclosed | Asked | Checker, Fixer and Repair prompts | The Fixer writes the sentence when its task says so, and the Reviewer blocks when a same-model report meets a body without it |

## Publish and follow up

| Rule | State | By | Limit |
|---|---|---|---|
| Publish only on the owner's go | Asked | Coordinator prompt | `new_pr.py` is a dry run without `--go`. Nothing ties `--go` to the owner's words. `PUBLISH=off` refuses `--go` outright (Start table) |
| Stop files block publishing: `HOLD.md`, `NOT-REPRODUCED.md`, `DECISION-NEEDED.md`, `PUSH-REFUSED.md`, `PREREQ.md`, `SECURITY-ROUTE.md`, `STALLED.md`, `NO-TRIGGER.md`, `DUPLICATE.md`, `ALREADY-RULED.md`; and the hold on a released item, `RELEASED-AWAITING-OWNER.md` | Script | `new_pr.py` (all eleven); `prepost_check.py` (`HOLD.md` only) | The file's presence in the item folder is the refusal. A stop file under another name, or left outside the folder, is not seen. Deleting a stop file only on the owner's logged word is Asked of the Coordinator, also for a hold whose cause the Coordinator fixed itself (a missing tool, a missing saved read; Austin decided 2026-12-02): no script ties a deletion to a line in `owner-talk.jsonl`. `new_pr.py --ci` does not look at stop files. `PUSH-REFUSED.md` is written by no v0.9 role |
| Worktree clean and on the checked head; head merges with fresh `main`; scanner tests pass | Script | `new_pr.py`, `gates/presync_check.py` | "Clean" means tracked files: an untracked file is not seen |
| Secret-shaped text refused; the scan fails closed when its binary is missing | Script | `gates/gates.py`: `secret_check.mjs` on added lines, then gitleaks from `$ROOT/tools/gitleaks/` with its recorded hash, by the `.gitleaks.toml` and `.gitleaksignore` at the base, never the branch's own (a top-level `.gitleaksignore` that is not the base's is refused, and so is a base `.gitleaks.toml` whose `[extend]` names another rules file), over the worktree and, in a second run, over the branch's own commits with allow comments not honoured | The missing-binary case of the first scanner has a test. The gitleaks outcomes (missing folder, missing hash file, changed hash, a hit) are tested with a stand-in binary in `gates/test_other_repo.py`, and "could not run" and "flags this tree" are separate messages. Without the repository's own rules the kit's shape rules and gitleaks' default rules run, each with a WARN. No script installs or checks that folder ([first-run.md](first-run.md#the-publishers-secret-scanner)) |
| Two files of the earlier pipeline are still read | Script | `new_pr.py` (`WAIT-FOR-PUSH` holds a publish until named pull requests were pushed by a driver that is not in this kit); `gates/gates.py` (`LOCAL-SUITE` turns on the old local suite check) | No v0.9 role writes either. If one is found in an item folder, tell the owner. Neither waives a check |
| No `VERDICT:` line in anything posted | Script for a new PR's title, body and commit messages | `gates/prepost_check.py` check 13, run by `new_pr.py` on every publish; `scripts/publish/driver.py` in the v0.3.1 publisher | A line that starts with it, after spaces or `>` marks. No script in this kit posts a comment or an issue, so for those it stays asked |
| Never push to a pull request the maintainer is reviewing | Not built in this kit | `gates.py` has the guard (`in_review_guard`) and its tests | No script in this kit calls it: `new_pr.py` only opens new branches, and the repair push script is not published here |
| A pause file blocks a new publish until it is acknowledged | Script for a `new_pr.py` publish. Asked for every other post | `prepost_check.py`, which `new_pr.py` runs | The pause file is written by hand when his request is seen. `new_pr.py --ci`, a push by hand and a comment posted by hand are not stopped by it |
| The PR is read back and must match | Script | `new_pr.py`: author, base, head, title, body, open and not a draft | The author it expects is the setting `GH_FORK_OWNER`, which must be exported to the publisher; unset, it is the first install's login |
| The ready line waits for green CI on the exact commit | Script writes the line to an outbox, for a first publish only | `new_pr.py --ci` | `--ci` has no test. It refuses a head that is not the one the publisher first pushed, so it writes no line for a repaired head: that line, and the CI watch before it, are by hand. Sending any ready line is a separate, asked step |
| Posting never runs chained after an edit | Asked | Coordinator prompt | |
| Never merge or label on the maintainer's repo | Script, by access: the fork account has no write role there | `loop.py preflight` checks it | Skipped with `--offline` |
| Never approve or close on the maintainer's repo | Asked | Coordinator prompt | The account can still close or reopen its own pull requests and issues, comment, and leave an approving review. No access rule stops those |
| One ledger row per issue or pull request the owner has on the maintainer's repo; outcome events; the 30-day held check | Script, when run | `ledger.py refresh`, `held`, `trend` | Rows exist only for what is posted, and each refresh rebuilds them, so nothing typed into a row survives. An unpublished item's record is its `SOURCE.md` and its entry in `decisions.json`. `held` checks that test files from merged pull requests still exist, not a revert or a fix forward. `trend` reads the fix folders of the earlier pipeline and counts nothing in v0.9 item folders. Run by a schedule on the owner's machine, which this kit only shows as an example |
| The weekly high-harm list goes to the owner only | Script prints the list. Who receives it is Asked | `ledger/weekly_report.py` | The script only prints. Where the printout goes is the schedule's setting and the Coordinator's rule |

## Learn and the kit itself

| Rule | State | By | Limit |
|---|---|---|---|
| The Coach changes nothing | Asked | Coach prompt | It has more reach than any other role. `watch.py` starts it with the whole environment of whoever called the watch, which is usually the signed-in Coordinator, and nothing scrubs that environment as `loop.py run-role` does for other roles. Where `COACH_CMD` is `launchers/claude-code.sh`, that launcher removes the GitHub and SSH variables and signs `gh` out before the Coach starts: by a list of names, which is weaker than the launcher's allow-list, and with no test. Both kit launchers run that Coach branch only for a start that names, in `COACH_START`, a fresh one-time start record `watch.py` wrote for it, and remove the record; a start that sets `COACH_TRIGGER` without one is refused (`tests/test_launcher_coach_trigger.py`). Like the other checks in a launcher, this does not stop a process running as the same user that sets out to get past it. Its placeholders are not filled in for it either: it finds the run from the session file |
| The Coach is not the Coordinator's agent | Asked | Setting | |
| The Coach reports before the run closes | Asked | Coordinator and Coach prompts | `watch.py end` only records that the Coordinator stopped. It does not signal the Coach, which sees `cooldown` at its next poll. The Coordinator waits for the report file for `COOLDOWN_MIN` plus 15 minutes |
| Every papercut a role wrote reaches the Coach | Script, when the Coordinator runs it | `gates/papercuts.py` reads every `PAPERCUTS.md` and the `papercuts` list at the top level of every `run.json` under the run folder, and names a line or a file it could not read | It groups by the exact `tried` text. It reads no folder named `private` and not the Coach's own folder. A papercut written anywhere else (a role's notes, a final reply) is not collected |
| A prompt, model or tool change reruns the standing test set | Asked | `evidence/sendback-set/held_out.py --prompts` shows, per item and per v0.9 prompt, which test-set items a prompt already cites | For the v0.9 prompts the owner decided when (2026-12-02): one rerun, after the batch of that day has landed and before the live trial, not after each batch. It has not been run, and no script checks that it exists before a run that may publish. It sees a citation by PR number only. The old briefs folder has left the tree, so without `--prompts` it reads the v0.9 prompts too, unless `BRIEFS` names a folder of older briefs |
| Eleven named phrases stay under their headings, outside comments and code blocks | Script | `scripts/check_kit.py` | It proves only that a phrase sits under a heading: three in README, two in the scorecard page, six in v0.3.1 pages. None of the fourteen rules of process section 3 and no v0.9 prompt is on its list. Those are kept by review |
| No private path, name, phone number, address or house-style breach in the kit | Script | `scripts/check_kit.py` | Pattern checks. A person still reads each public change |
| Removing any publish gate of the v0.3.1 publisher fails a test | Script | `scripts/mutation_check.py` | |
| The running loop uses the release the owner approved | Asked. A script checks only that the skill names a pin | `scripts/check_kit.py` checks that the skill's `kit_ref` is a tag or a full sha | Stopping when `HEAD` differs from the pin is a sentence in the skill and in the Coordinator prompt. The skill's pin is still the v0.3.1 tag, so no pin names a v0.9 release |

## The not-built list, in the order it should be built

1. The safe-list script for the Map stage.
2. The clock-shift log as a publisher requirement.
3. The sealed-proof rerun script.
4. The private check as a script: one that reads the lines a decision record cites against
   the map's `Boundary` ranges and refuses a route that disagrees. Only the search step
   reads the ranges today.
5. Tying `--go` to a recorded owner approval for that run.
6. A repair push script that calls the in-review guard and puts the repaired text through
   `prepost_check.py`.
7. A test for `new_pr.py --ci` (the wait for CI and the ready line)
   ([register](../gates/GATES.md)).
8. The harm-class and `VERDICT:` check over the diff's own text (comments, test titles,
   story lines), after its own replay on history.
9. The gates, the publisher and `ledger/weekly_report.py` reading `loop.env` themselves.
   Today they read the environment only (`ledger/ledger.py` reads the file when run as a
   command). A role gets the values from `loop.py run-role`. A shell that
   runs one of those scripts by hand takes them with one line:

       eval "$(python3 scripts/loopenv.py export)"

10. A publisher refusal that says "scanner missing" when that is the cause. Preflight
    now checks the scanner folder (`$ROOT/tools/gitleaks/`).
11. The publisher binding the checked title and body to the checked head (a hash the
    checkers write and the publisher compares).
12. A session check in `loop.py run-role` and in `publisher/new_pr.py`.
13. `ledger.py rate-source` with a rater command setting, so it runs without one
    vendor's command line.
14. `ledger.py trend` reading v0.9 item folders, and one file for per-item facts before
    publication.
15. Scrubbing the Coach's environment in `watch.py`, as `loop.py` does for roles.
16. `session.py answer` accepting v0.9 item ids. Today the Coordinator writes `HR-`
    before the item id.

17. `check_kit.py` comparing the checkout's `HEAD` with the approved release. Today it
    says in one line when the kit is not a git checkout, and checks no commit.
18. Preflight reading the repo profile. Today it reads settings only (`NO_FETCH`,
    `PUBLISH`, `METHOD_TOOLS`, `NEEDS_OPENSSL`), which the Coordinator sets from the
    profile by hand.
19. `loop.py run-role` taking a second attempt for a Hunter id. Today the Coordinator
    moves the first folder to `hunt-superseded/` by hand. (Starting a role detached is built
    since 2026-12-02: `--pid-file P --detach`.)
20. `ledger.py rate-source` starting its raters through `loop.py run-role`, so both
    rating paths pick models the same way and both are scrubbed (with item 13).
21. `timeshift.py` on a test runner other than vitest, and a plain message when the
    runner is not vitest.
22. The complexity gate on shell and markup. Today the Fixer counts by hand and the
    Reviewer recounts.
23. `surfaces.py` listing commit bodies. Today a checker reads them by hand.
24. `papercuts.py` grouping lines about one tool. Today it groups by the exact `tried`
    text, so a papercut two roles met in other words shows as two.
25. A script that writes or checks the repo profile, and one that checks every `N/A:`
    line of a gate log against it.
26. A script that checks every line of the Mapper's lead files against `areas.json` (the
    area named holds the file). Today the Mapper checks it by hand, and the Coordinator
    goes by the file.
27. `watch.py end` asking the Coach for its report. Today the Coordinator waits for it.
28. `loop.py run-role` passing an agent's own model login when its variable name ends in
    `TOKEN` (for Claude Code, `CLAUDE_CODE_OAUTH_TOKEN`). Today `ROLE_PASS` refuses every
    such name, so a role cannot start on a token login.
29. The scripts refusing to run when `OWNERS`, `GH_FORK_OWNER` or `ROOT` is unset. Today
    `loop.py adopt` and `session.py` fall back to the first owner's name, and the gates, the
    publisher and the ledger to his login and folder.
30. Preflight checking that an agent command behind `ROLE_CMD` and `COACH_CMD` that is
    not one of the kit's launchers is signed in to its model. Today it checks that the first
    word exists; for a kit launcher with a `--check` mode (both, since v0.9.2) it runs that
    check, which asks the command line whether it is installed and signed in.
31. `loop.py run-role` writing the manifest's role entry itself (`manifest.py role-start`
    and `role-end`), and refusing a Decider or a Question writer while
    `github/searches/INDEX.json` is missing. Today both are steps the Coordinator runs.
32. `check_kit.py` reading `.sh` files. Today it reports `launchers/claude-code.sh` as an
    unknown file type and does not scrub it.
33. A check, with a real agent, that `launchers/claude-code.sh` keeps the agent from
    adding an attribution line. `tests/test_launcher.py` checks what the launcher hands to
    a stand-in for `claude` (the six tools, the flags, the attribution setting, the two
    refusals). No agent was started for it. (The launcher's first run with a real agent
    was the isolation probe of the first setup on the roadmap repository, 2026-12-02:
    signed out, push refused.)
34. `surfaces.py` listing test names, comments and docstrings of test files that are not
    JavaScript or TypeScript. Today a Fixer writes those rows by hand.
35. `ledger.py rate-source` tested with real raters on a private item.
36. A network block for a Hunter's browser that a script sets and checks.
37. Built 2026-12-05: `loop.py run-role` registers each role with the Coach watch under its own process id
    (`watch.py begin --pid`), so a role that runs longer than `ACTIVITY_TTL_MIN` still counts as working and a
    killed one stops counting at the watch's next read (`tests/test_loop_detach_watch.py`).
38. A harness self-test script that runs the profile's small test in each workspace and
    writes `logs/harness-self-test.log`. Today the Coordinator runs it and sends the output
    there by hand.
39. `manifest.py` filling `session`, `kit`, `options` and `seats` from the session file and
    git, and setting `go` and `last_item_settled`. Today those keys are typed.
40. `session.py start` writing the start exchange into `owner-talk.jsonl` itself. Today
    `session.py say` is a separate step, and the first run on the roadmap repository had
    no such file.
41. A recall measure: bugs planted in a snapshot, and a script that scores what each
    method found. None exists, on any repository. The design of the next planted run is
    decided (2026-12-02): 6 to 8 merged fixes rewound, the history squashed to one root
    commit, the answers held outside the workspace
    ([the design](scorecard-and-test-set.md#the-design-of-the-next-planted-run)). With it:
    a script that builds that copy
    ([why](scorecard-and-test-set.md#a-planted-copy-carries-no-history-of-its-plants)).

From the third dry run (2026-12-02, fixes on a local copy of the roadmap repository):

42. The replay of check 14 of `prepost_check.py` (an AI tool's trailer in a commit
    message) over the maintainer's history, as `replay_posted_text.py` does for check 13.
    Until it shows 0 false refusals and the owner has said so, the check warns and does
    not block (`AI_TRAILER_CHECK`, default `warn`; Austin decided 2026-12-02).
43. The replay of the Fixer-files WARN of `prepost_check.py` on the item folders of two
    past runs, after which it may fail; and a check that `edges.md` holds its sections.
44. A script that runs a check which needs a device or a simulator (on the roadmap
    repository the iPhone simulator check), or records that it could not.
45. `surfaces.py` listing the titles of `it.each` rows, and warning when the head in
    `STATE.json` is not the worktree's `HEAD` (with item 23). Today the Repair passes
    `--head`.
46. The AC-example WARN of `prepost_check.py` skipping a quoted "before" value and a name
    the AC's own Limit sentence says is not tested.
47. The harness self-test through `run-role` as a script (with item 38). Today the
    Coordinator writes a prompt file for it.
48. `loop.py run-role` recording each role's budget in `dispatch.json`, and
    `manifest.py role-end` reading it. Today the Coordinator types `--budget-minutes`.
49. A check of everything a role wrote outside its folder. Today `run-role` sees only a
    new folder directly under `runs/`.
50. A script that collects the leads of a run into `sweep/LEADS.md`. Today the
    Coordinator copies them by hand, and `papercuts.py` reads papercuts only.
51. Built 2026-12-02: the raters' two models are the setting `RATER_MODELS` (default
    `opus,sonnet`), read by `ledger.py`. Still not built: the `Harm:` line naming the pair
    that made it, so that a rating can be matched to its pair from the item folder alone.
52. A mutant for the `gh` guard in `gates.py`. `run_mutants.py` copies that file
    unmutated beside each mutant.
53. `publisher/new_pr.py` making check 14 in its own words check, before any fetch. Today
    only `prepost_check.py`, which the publisher runs, makes it.
54. `session.py start` taking a proposed scope apart from the owner's own. Today a
    proposal is passed in `--scope` with its label in front.
55. `scripts/publish/driver.py` (the v0.3.1 publisher) and `ledger/ledger.py refresh`
    refusing to start `gh` under `NO_FETCH=1`. No v0.9 step runs either on a repository
    with no remote.

Built in v0.9 and no longer on this list: the stop files `PREREQ.md`, `SECURITY-ROUTE.md`
and `STALLED.md` in the publisher, the gate that refuses a harm class or a `VERDICT:`
line in the title, body or commit messages, the text gate reading the Coordinator's
saved GitHub reads for a signed-out role (`prepost_check.py --github-dir`), seeded tests
and mutants for the six publisher refusals that had none (local suite, `WAIT-FOR-PUSH`,
story checks as called from the publisher, generated-facts error, full-suite mention,
branch already on `origin`), `check_kit.py` saying in one line that the kit is not
a git checkout, `scripts/save_reads.py` (the saved GitHub reads with their receipts),
preflight sorted into `MISSING:` and `NOTE:` with `NO_FETCH=1` and `PUBLISH=off`, the
scanner folder check in preflight, `loopenv.py export`, the Coordinator registered with
the Coach watch by `session.py`, `scripts/manifest.py` (the manifest in small checked
edits, the lead count, the coverage rows), `scripts/runlog.py` (run-log lines timed by the
clock), `scripts/trials.py` (the trial rows, and a warning for a mark with none), issue
searches in `scripts/save_reads.py`, `papercuts.py` reading each Hunter's `run.json`,
`loop.py run-role --model`, and `ledger.py` reading `loop.env`. In the third dry run
(2026-12-02, publishing off) `manifest.py`, `runlog.py`, `trials.py`, `save_reads.py`
under `NO_FETCH=1`, `papercuts.py`, `run-role --model` and `ledger.py rate-source` were
used as written. The search options of `save_reads.py` have tests only.

Built after that run, each with tests and none used in a run yet: no `gh` process and no
fetch under `NO_FETCH=1` in the gates and the publisher, with the publisher handing the
text gate the saved reads; `save_reads.py` writing "none, by fact" for a repository with
no remote; check 14 of the text gate (an AI tool's trailer in a commit message) and the
setting `ALLOW_AI_TRAILER` (the check was set to warn on 2026-12-02, below); the launcher starting the agent with attribution off, and a
test of what the launcher hands over; the WARN for a Fixer file the item folder lacks;
the item state `ready-for-checks`, `manifest.py start` and `role-end --budget-minutes`;
`runlog.py` and `manifest.py` falling back to the newest run after `pass-done`;
`session.py plan-areas` taking ids with spaces; a role's temp folder under scratch and
the `NOTE:` for a run folder that appeared beside this run; two preflight notes
(`PUBLISH_LEDGER_DIR`, OpenSSL under `NO_FETCH=1`); and `run_mutants.py` printing its
count per script.

On the owner's requests of 2026-12-03 (v0.9.2), each with tests: `ROLE_MODELS` and the
launcher's `--check` in `loopenv.py check` and preflight, `run-role` starting a role from
its pair and holding the probe record (`probe-result`), the launcher and model in
`dispatch.json` and the manifest, and `launchers/codex.sh`. Of these only the Codex launcher,
`run-role` through `ROLE_MODELS`, `probe-result` and the two checks have been run for real:
three isolation probes on Codex in a scratch folder (2026-12-03). No run has used them.
`HUNT_SKILLS` with `loop.py hunt-skills` and the `Skill:` check in `run-role`, and `scripts/tools.py` with
`TOOL_UPDATE` and `manifest.py tools`, have tests only, with a stand-in `brew` and local git remotes; `tools.py
check` was run once on this machine's Homebrew.

On the owner's decisions of 2026-12-02, each with tests and none used in a run yet: check 14
of the text gate warns unless `AI_TRAILER_CHECK=block`; the raters' pair is the setting
`RATER_MODELS`, and `ledger.py` says so in one line when it is not the default pair; and
while the owner's guard on released items runs (`RELEASE_GUARD`), `save_reads.py` holds
back every hunt candidate that cites a file with a `Boundary` part until `--owner-read`
names it and a line of `owner-talk.jsonl` written for the owner holds its id. The other
decisions of that day changed pages and prompts only, and their rows above say Asked.
