# Trials (started 2026-11-29; Austin approved)

Written before any trial result. A trial is kept only if it meets its end condition; otherwise it is cut or changed. The brief text is in the "Added 2026-11-29" section of each brief. The briefs left the tree when the v0.9 role prompts replaced them. They are in git history (`pipeline/briefs/` at the commit `scripts/rule_trace.py` names as `SOURCE_REF`).

## Stage 1: blind backtest (now)
Each agent gets the first published head of a PR Brad sent back and applies only the new trial rules, then writes its findings before anyone opens the key. The heads are #2253 02d9f288, #2260 ec83308d, #2255 1d8d30df and #2262 76772e58, and the key is lazyskills-review/BACKTEST-KEY.md (K1-K9; the same items are in [../sendback-set/KEY.md](../sendback-set/KEY.md)). Each agent also gets one control: a PR Brad merged first time (#2258 b4686a5d, #2238 fe1930a9, #2247 189fed6a). The controls measure noise.
The operator agent scores each K item as CAUGHT, PARTIAL, MISSED or N/A, and credits it to the rule that produced it.
A rule passes stage 1 if it catches at least one K item or gives at least one finding a reviewer would act on, and if it has no more than 1 blocking-grade false finding on its control.

| # | Trial | Failures | Stage-1 bar | Stage-2 bar (next 5 PRs) |
|---|---|---|---|---|
| 5 | Record the sweep | F1, F3 | catches K3, or names a real copy the fix missed | no send-back for a missed copy of the rule |
| 6 | Generator probe | F2, F4, F14 | catches K2 or K4 | each new accept/refuse rule has a probes.log line |
| 7 | Other writers | F5, F13 | catches K5, or a real unguarded writer | no send-back for an unguarded writer |
| 8 | Read changed files whole | F4 | one or more real [base] defects, 0 blocking-grade on controls | [base] lines reach a lead, not a block |
| 9 | UI pass | F8, F10 | catches K7 or K9 | no focus or name send-back on UI PRs |
| 10 | Checkers' own view first | F12, F13 | n/a (needs live checker runs) | at least 1 of 5 PRs has an own-view item the fixer missed |
| 11 | Rulings for minor calls | F23 | n/a | asks per run fall; Austin is not surprised by a ruling |
| 12 | Load check, one full run per head | F24 | n/a | no time-limit failures from load overnight |

Cost: I will report each rule's added minutes per PR from the agents' own timing. If a rule adds more than 15 minutes per PR and catches nothing, I cut it.

## Stage-1 results (2026-11-29): [SCORE-stage1.md](../sendback-set/runs/2026-11-29/SCORE-stage1.md) and [SCORE-ablation.md](../sendback-set/runs/2026-11-29/SCORE-ablation.md)
- 5 Record the sweep: PASS (PG-1, LH-1; the ablation arm found neither).
- 6 Generator probe: PASS (K1; the ablation arm called the same code clean).
- 7 Other writers: NOT SHOWN. The ablation arm found the same #2248 hazard without the rule. Stage 2 decides.
- 8 Read changed files whole: PASS (PG-3 PARTIAL on K3/K4, which the ablation arm missed).
- 9 UI pass: FAIL (missed K7 and the K9 name). The text was widened on 2026-11-29 to cover focus on open and names for blank data; the next UI PR re-tests it.
- 10-12: stage 2 only.
- New on 2026-11-29: written-rule breach is BLOCKING; PAPERCUTS.md; the standing send-back set ([../sendback-set/](../sendback-set/README.md)). Austin approved all three.

## Added 2026-11-29 evening: Meta catching-tests paper (arXiv 2601.22832), backtested on the send-back set
Score: [SCORE.md](../sendback-set/runs/2026-11-29-jit/SCORE.md). The plan (metrics and decision rule) was written before any agent ran; the agent prompt is [arms/jit-paper.md](../sendback-set/arms/jit-paper.md).
- ADOPT one row per case / per-case base check (FIX, ADVERSARY, REVIEW, BRAD-ADVERSARY). Evidence: caught the held-out K10, which the baseline arm saw and ruled "not a finding"; 0 false BLOCKING on 3 controls (one OPTIONAL note on #2238, which Brad merged as is).
- ADOPT [gates/netloc.py](../../gates/netloc.py): the generated block prints net prod-LOC, and prepost_check check 12 FAILs on a stated number that differs. Evidence: it matches Brad's own number on #2257 (+8), #2244 (+1) and #2235 (-4); #2255 counts +4 where Brad said "about +3"; it flags #2255 (+7 stated) and #2262 (+8 stated, +5 counted) at their first heads.
- TRIAL 13 wrong-fix mutants (FIX, ADVERSARY). Did not meet the adoption bar (K2 and K9 were N/A at the first heads), but found the exact test gaps the two later regressions came through. Stage-2 bar (next 5 PRs): at least one survivor leads to a test the fixer would not otherwise have written, at no more than 10 added minutes per PR; otherwise cut.
- DROP: behaviour inventory and risk tests as separate steps (no item the baseline missed); implementation-coupled test-smell warnings (6 flagged PRs, all merged as is, 0 send-backs); changing which checkers run (every checker had catches no other checker made).
- PARK: questions to Brad's agent as before/after sense-checks. Trigger: the next question the pipeline sends him.
