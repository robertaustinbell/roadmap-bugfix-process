# Sweep brief: final stage of the 2026-11-26 pipeline (open-work sweep)

Trigger: after the last pipeline PR/issue is published or parked (see PIPELINE.md section 9). Do not start earlier.
Procedure source: $SKILLS/software-development/roadmap-contribution/references/review-round-repairs.md step 8a (health check of every open PR) and repair-rounds.md, plus PIPELINE.md section 9.
Scanner role is READ-ONLY and writes code-standard/open-pr-scan-<date>/SCAN.md (table: repo, number, kind, state, head, behind_by, conflict files, non-green checks, newest maintainer ask and whether answered, group/batch freeze, proposed action). Repairs then run as normal repair rounds (adversary + independent review + Brad's adversary prompt for Roadmap code changes; adversary + review for merge-main/wording rounds), each in its own folder, pushed only as fast-forwards by the operator agent.
Scope: DrBradStanfield/roadmap only (Austin, 2026-11-27). Do not scan or touch other repositories.
Never act on: PRs Brad's side has held (for example, waiting on an iPhone build), PRs inside an open claude/batch-* or group-*, anything needing a product or clinical choice (ask Austin).

- Lead from #17 review (2026-11-27): scripts/build-privacy-page.mjs:31 builds markdown links without safeHref. Check whether its input can carry an author-supplied href; if so, propose the same one-line safeHref reuse as #17.

- Lead (adversary on #19, 2026-11-27): `scripts/build-guide-html.mjs:218` puts the guide `slug` into an `href` without HTML-escaping. Pre-existing on main; reachable only while REPO_PUBLIC is false. Candidate small fix alongside the build-privacy-page.mjs:31 safeHref lead.

- Lead (brad-adv on #19): two docs/blog topic masters have an escaped-quote title; scripts/build-master-html.mjs and app/lib/frontmatter.ts still keep the backslashes. Possible review-note issue or small fix.

## Added 2026-11-27 (Austin approved T42)
- **T42 glossary enforcement PR.** Brad's lead `docs/untangle/state-leads/T42.csv` (filed 2026-11-27): `scripts/glossary-words.mjs` compares retired-word counts with `scripts/glossary-words-baseline.json`, but nothing runs it on a push (its test uses fixtures only; no workflow or package.json script calls it). Build one small PR: a test that runs the check over the tracked files (so CI's test shards run it), with an AC in the glossary story, plus one CLAUDE.md line telling agents to check copy/docs/code names against docs/glossary.md. Follow the file-size / explicit-any baseline pattern. Before building, re-read T42.csv and recent main: if Brad's agent has started or done it, skip and record why. Normal pipeline gates (fixer, adversary, review, Brad-adversary, CI, ready message). Verified 2026-11-27 on main 0979363f: `node scripts/glossary-words.mjs` exits 0.
- Not approved (do not send): the suggestion to split/group docs/glossary.md Pocock-style. Austin answered only T42.
