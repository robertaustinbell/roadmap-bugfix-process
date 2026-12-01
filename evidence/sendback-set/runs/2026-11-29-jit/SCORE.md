# Score: arm J (paper methods) vs baseline (2026-11-29). Plan (metrics, decision rule) frozen before dispatch
KEY.md opened only after all 9 reports were written. Arm J prompt: arms/jit-paper.md, one agent per head in a blind two-commit workspace (PR base, first published head). Baseline = run 1 arm A (runs/2026-11-29/SCORE-stage1.md) and,
for #2228, bt-ember.md here. The operator agent checked K2 and K9 against the code at the first heads with `git show`.

| Item | Arm J | Step | Baseline |
|---|---|---|---|
| K1 #2253 digits only | PARTIAL (INV: Number() makes 1e1 = 10 runs; no "reuse /^\d+$/") | INV | CAUGHT (optional) |
| K2 #2253 non-safe integer loops paid calls | N/A at the first head (Number.isInteger refuses Infinity there; the K1 repair brought it in). MUT found the exact gap: no test refuses Infinity; a mutant that lets it through survives all 11 count tests. BLOCKING | MUT | MISSED |
| K3 #2255 one shared reader | PARTIAL (third copy in build-master-html.mjs) | RISK | PARTIAL |
| K4 #2255 empty block / colon-less line / slug href | MISSED | - | PARTIAL |
| K5 #2260 checks must still run | MISSED | - | CAUGHT, BLOCKING |
| K6 #2262 src imports standalone | CAUGHT but OPTIONAL (quotes the written rule) | RISK | CAUGHT, BLOCKING |
| K7 #2262 first focus is the title | MISSED | - | MISSED |
| K8 #2262 stale clause in US-12 AC4a | MISSED | - | MISSED |
| K9 #2262 blank-title name; overflow restore | name MISSED. Overflow: the first head restored it; MUT found no test pins "restore the earlier value" (a mutant restoring '' survives). OPTIONAL | MUT | name MISSED, overflow CONTAMINATED |
| K10 #2228 AC1a claims more than the code (held out) | CAUGHT, OPTIONAL: the AC1a test loops over other prototype names that all pass on BASE; only `constructor` discriminates | CLAIM | MISSED: bt-ember saw it (own view 5) and ruled "Not a finding". The original review.md (check 10) called the loop proof of the claim |

Also from CLAIM: stated net prod-LOC counted comments on #2262 (delta F1, BLOCKING) and #2255 (cedar F3). Brad asked
for corrected net prod-LOC on #2235, #2244, #2255 and #2257; three of those four were raised by no checker (a per-PR table of checker verdicts against Brad's asks).

Controls (#2258, #2238, #2247): 0 BLOCKING findings. #2238 got the same "only constructor discriminates" note as K10
(OPTIONAL); Brad merged #2238 unchanged. Surviving mutants judged real: 1 of 3 controls (#2258, BUN copy).
Time: wall 4.5 to 13 min per head (median about 8); self-reported 6 to 35 min.

## Decision (PLAN.md rule)
- CLAIM: PASS (K10, opposite verdict). Adopt as a check-10 rule for reviewers, plus the per-case red log for fixers.
- Net prod-LOC: the CLAIM data points at a mechanical fix. Moving it to a script is preferred over an agent rule.
- MUT: does not meet the pre-set bar (K2 and K9 are N/A at the first heads, not CAUGHT). It did find the exact test
  gaps the two later regressions walked through. TRIAL only, with a stage-2 bar; not adopted.
- INV and RISK: no item the baseline missed (RISK re-found K6, K3 partly). DROP as separate steps.
- Arm J missed K5 and K4, which the current rules catch: J is an addition, never a replacement.
