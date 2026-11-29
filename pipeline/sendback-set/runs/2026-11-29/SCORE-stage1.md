# Stage-1 score (the operator agent, 2026-11-29). Key: lazyskills-review/BACKTEST-KEY.md, which I opened after bt1-3 were written.
I checked the evidence for K1, K5, PG-1, V3 and LH-1 myself with `git show` at each head. The other findings are as the agents reported them.

## Send-back items (first-round items, then later-round items)
- K1 (#2253 digits only, reuse /^\d+$/): CAUGHT by H1-F2 (generator probe). countArg used Number(), and positiveInt in search-knowledge.ts already had /^\d+$/. **The agent marked it OPTIONAL, but Brad blocked on it.**
- K3 (#2255 one shared front-matter reader): PARTIAL. PG-3 found that the two scripts read title and description differently, and PG-1 found a third copy. Neither asked for a single shared module.
- K5 (#2260 checks must still run, model told the edit was not applied): CAUGHT, BLOCKING, by H2-F1 (UI pass plus universal checks 3 and 10). The zod refine on date drops the whole edit.
- K6 (#2262 src imports standalone): CAUGHT, BLOCKING, by V3. This is credited to the existing 2026-11-28 import-boundary rule and presync 4b, not to a new rule.
- K7 (#2262 first focus is the title): MISSED.
- K8 (#2262 stale clause in US-12 AC4a): MISSED.
- K2 (later round, #2253 non-safe integers): MISSED. The 80 strings it accepted did not include Infinity.
- K4 (later round, #2255 body lines supplying metadata): PARTIAL. PG-3 shows a body 'description:' line becoming the Shopify summary. It missed the colon-less line and the slug href.
- K9 (later round, #2262 blank title name; host overflow restore): name MISSED. The overflow finding (V1) is CONTAMINATED, because RULES.md cites "#2262 host overflow". V2 found a snapshot-restore defect next to it.

New rules overall: 2 CAUGHT (K1, K5) and 2 PARTIAL (K3, K4). K6 was caught by an older rule. 3 were missed (K7, K8, K2), and K9 was missed or contaminated. The loop at the time published all of these heads with CLEAR gates. That history is the baseline, but it is not a fair control, so I am running an ablation arm.

## Controls (merged first time)
#2258: 0 findings. #2238: 1 OPTIONAL. LH-1 is a real latent bug that is still on main at HistoryPanel.tsx:311; it is reachable only through a hand-edited record file, so I logged it as a lead. #2247: 1 OPTIONAL wording point under check 10. **0 false BLOCKING findings.**

## Per-trial verdict against the TRIALS.md stage-1 bar
- 5 Record the sweep: PASS. Real missed copies: PG-1 (build-master-html.mjs:73) and LH-1.
- 6 Generator probe: PASS with a caveat. It caught K1, not the K2 or K4 the bar named.
- 7 Other writers: PASS. H2-F2 found the prefill-under-today hazard, which became #2248's send-back.
- 8 Read changed files whole: PASS. PG-3 and V3; nothing blocking on controls.
- 9 UI pass: FAIL. It missed K7 and K9's name item. I changed the rule text (focus on open, blank-data names) and will re-test it on the next UI PR.
- ADOPT delete-first: PG-4 is a plausible optional finding (escape handling that never worked and that no guide uses).
- ADOPT put-back: no clean evidence (contaminated).
- ADOPT prerequisite: no case among these heads.

## New lesson (proposed, not applied)
The checker found K1 but rated it OPTIONAL, although it breaks our own "reuse an existing canonical helper" rule. Proposal: a finding that breaks a written rule (our brief or Brad's docs) is BLOCKING, not OPTIONAL.
