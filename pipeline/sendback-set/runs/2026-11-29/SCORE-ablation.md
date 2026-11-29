# Ablation arm (the Uber article's idea): the same 7 heads, the same blindness, with Brad's own review docs only and none of the 2026-11-29 rules
Files: ab1-3.md. Each arm was run once (n=1 per head), so a single difference is weak evidence. A difference is meaningful when an arm states the opposite verdict on the same code.

| Item | New rules (bt) | Old rules only (ab) |
|---|---|---|
| K1 #2253 digits only | CAUGHT (rated optional) | MISSED: it judged countArg's Number() clean ("the Limit sentences hold") |
| K5 #2260 edit dropped, model not told | CAUGHT, BLOCKING | PARTIAL, BLOCKING: same probe, framed as a dead refusal branch |
| K3 #2255 one shared reader | PARTIAL | MISSED |
| K4 #2255 body lines as metadata | PARTIAL | MISSED |
| K6 #2262 src imports standalone | CAUGHT, BLOCKING | CAUGHT but OPTIONAL (Brad blocked it) |
| K7, K8, K9 (name), K2 | MISSED | MISSED |
| #2248 prefill-under-today hazard | found (BLOCKING, latent) | found (OPTIONAL) |
| Real latent bug on control #2238 (HistoryPanel.tsx:311) | found | not found |
| False BLOCKING on controls | 0 | 0 |
| Wall time per agent | 10-12 min | 4-10 min |

## What this changes
- The new rules earn their place on K1, K3, K4 and the latent bug on the control. The clearest case is K1: the old-rules reviewer looked at the same code and called it clean.
- The other-writers rule's bonus find (the #2248 hazard) was not unique, because the old-rules reviewer found it too. Trial 7's stage-1 PASS rested partly on that find, so it is downgraded to "not shown"; stage 2 decides.
- K5 was mostly findable without the new rules. The new arm framed it the way Brad did.
- Severity: Brad blocked items that both arms marked OPTIONAL (K1 in the new arm, K6 in the old arm). Both breach a written rule: reuse the existing helper, and src never imports standalone. That is 2 data points for the proposed rule "a finding that breaks a written rule is BLOCKING".
- Cost: the new rules add a few minutes per head of agent wall time. That is under the 15-minute cut line.
