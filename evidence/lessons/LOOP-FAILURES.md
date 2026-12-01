# What went wrong in the big fix loop (evidence set, 2026-11-26/28 run)

Sources (private run folder, not published): the run's send-back log, go and publish ledgers, the per-slug folders (adversary*.md, review*.md, brad-adversary*.md, REPAIR-*.md), and two side reviews in the same folder. Each send-back below is a code-level paraphrase; the PR numbers are public.

Send-backs by Brad's agent after our three checks cleared the PR:
- F1 #2253: count flags must be digits only, reuse search-knowledge's /^\d+$/ (existing helper not reused).
- F2 #2253: a count past the safe integer range ('1'+309 zeros) loops paid calls (edge input).
- F3 #2255: two front-matter readers instead of one shared module (same rule in two places); later also a third reader in app/lib/frontmatter.ts left behind.
- F4 #2255: reader edges: empty front-matter block lets the body supply title/slug; a colon-less line overwrites a key; slug unescaped in an href (edge inputs; old defects in touched code).
- F5 #2260: an impossible date skipped the unit check, so the model was not told the edit failed (check order; the path that skips the new check).
- F6 #2262: widget src imported standalone (boundary the repo states).
- F7 #2262: stale clause in US-12 AC4a (docs not updated with behaviour).
- F8 #2262: blank title gives no accessible name; closing did not restore the host page's inline overflow (edge data; cleanup of shared state).
- F9 #2235: docs/reference.md and the story summary not matched to the IPv6 /64 rule (docs; our review called it optional).
- F10 #2242: a disabled Send in Chrome drops focus (browser behaviour seen on another PR 9 days earlier, not swept).
- F11 #1968: the test checked a copy of the message, not the real class; Brad asked for the exact ruled sentence.
- F12 #2235: owner ruling deletion-first: we patched the hidden field instead of deleting it (missed an existing owner preference).
- F13 #2248: blocked on a prerequisite (chat-edits/setDate) we had not seen; engine-path question not checked first.
- F14 #2228: AC wording claimed more than the code (only `constructor` hit an inherited key).
- F15 #2257: net prod-LOC misstated; TMPDIR not canonicalised in a pre-check.
Process failures inside our loop:
- F16 #2262 CI red after three clean checks: repo-wide scanner test (declared-dependencies) never run locally.
- F17 #2262 conflicted with a main that moved an hour earlier; #1968 repair agent found its worktree 3 commits behind.
- F18 repair rounds: #2262 five rounds (one more import form each round); W2 three rounds on one comment; lz-merge-batch-header three rounds (one more exit-2 case each round); about 199 wording findings, 48 on our own local notes.
- F19 claims wider than tests (several PRs; prepost universal-claim check added 11-28).
- F20 scan counts copied without re-counting (ms-get-article-heading SOURCE said 5/8, truth 4/9).
- F21 a fixer's shell script started the whole test suite by accident (bash 3.2 lacks mapfile); a mutant was left in a file until restored.
- F22 security-path wording drafted for a public PR before reading SECURITY.md.
- F23 asking Austin twice about things the notes already allowed.
- F24 overnight: ~9 agent runs dropped and slow test files timed out at 3 agents on an 8-core Mac (load ~91).
Rules already added 2026-11-28 (so an idea that only restates these is DROP): edges.md and edge probes; claim from the test + universal-claims check; presync_check (fetch, live head, merge-tree, scanner tests, import boundary); security routing first; read authority notes before asking; class fix on second repeat and round-3 severity bar; exact replacement text; docs follow behaviour; local-only wording is a note; stop when a round does not help; real content not one example; every hint must work; zero findings is fine; same rule elsewhere; flip every new condition.
