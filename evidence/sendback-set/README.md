# Standing send-back set (2026-11-29; Austin approved)
This is a regression set for changes to the loop's brief rules. Uber's skill-evals post makes the same point: blocked PRs become the eval set, and a change is judged with and without the change.

## When to run
Run it before any new or changed rule in FIX/REPAIR/ADVERSARY/REVIEW/BRAD-ADVERSARY briefs is adopted (not for wording-only edits). Running it costs 6 agents (2 arms x 3 groups), about 10-12 minutes each, so dispatch them 3 at a time. Check `uptime` first.

## How
1. Write `runs/<date>/RULES.md`: the brief sections under test, for arm A.
2. Dispatch arm A (`arms/new-rules.md`) and arm B (`arms/old-rules.md`) on each group in MANIFEST.json. Each agent writes `runs/<date>/<arm><group>.md`.
3. Only after all the files are written, open KEY.md and score each K item as CAUGHT, PARTIAL, MISSED or CONTAMINATED (the rule text names that case). Write `runs/<date>/SCORE.md`.
4. Adopt the rule only if arm A beats arm B on at least one item where the two arms give opposite verdicts on the same code, and arm A adds no false BLOCKING on a control. Each arm is n=1, so treat a single PARTIAL difference as noise.

## Keeping it honest
- Held-out items: run `python3 -I held_out.py` to see which items are already cited (as #NNNN) in a brief. A cited item is "taught", and a rule that names it is contaminated for that item. In the current set all four send-backs are taught, because the 2026-11-28 rules cite them. So the set measures rule effect, but it can over-credit rules written from those cases.
- Adding items: when Brad sends a PR back, add its first head, its packet and its K lines here BEFORE any brief cites it. Hold half of the new items back (do not cite them in briefs) so the set keeps a held-out half.
- Add one control (a PR merged first time) for every two send-backs.

Run 1 (2026-11-29): runs/2026-11-29/ (bt = arm A, ab = arm B, SCORE-stage1 and SCORE-ablation).
Run 2 (2026-11-29): runs/2026-11-29-jit/ (arm J = the Meta catching-tests methods, prompt in arms/jit-paper.md; bt-ember = baseline arm A on the new item; SCORE.md). #2228 (K10) added as a held-out item.
