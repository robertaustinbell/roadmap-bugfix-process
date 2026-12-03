# Rubric (written 2026-11-28 before any skill was re-read)

Each candidate idea gets one verdict:
- ADOPT: (1) it would have prevented or shortened a specific item in LOOP-FAILURES.md (name the F-id and say how), (2) it costs a few lines of brief/gate text or a small script, (3) the loop does not already do it (grep the briefs, gates and the roadmap-contribution skill and quote what you found), (4) it does not conflict with Brad's rules (CLAUDE.md, docs/review-format.md) or Austin's decisions (no Codex pre-review; at most 3 agents; publish on cleared code; post to Brad's agent only through the one approved message script).
- TRIAL: (1) holds but the cost or the effect is uncertain; name a cheap test (e.g. a blind backtest on the 4 first heads in lazyskills-review/BACKTEST-KEY.md, or on the next 5 PRs).
- PARK: plausible, but no F-id it would have prevented. Record the trigger that would make it worth doing.
- DROP: already done, duplicates another idea, conflicts with a rule, or is generic advice.
Also count, per skill: ideas read, ideas ADOPT/TRIAL/PARK/DROP. Zero ADOPT is a fine result.
Predictions written beforehand (the operator agent): most skills will add nothing new beyond the 2026-11-28 rules; expect 2 to 6 ADOPT/TRIAL items in total, mostly from Trail of Bits (differential review, variant analysis, spec-to-code), obra/superpowers (verification-before-completion, review-reception), Mantis, and Addy Osmani's wider agent-skills repo; expect design/website skills to give 0.
