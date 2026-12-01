# Harm rubric for problem reports (draft 1, frozen 2026-12-01 before any rating)

Purpose: order work and scale checking by the harm a defect could do to a person. This is the
loop's own estimate. It is not a clinical judgment and not Brad's severity; he owns those.

Rate the **defect described**, as if it is real and reaches a person using the product.
Rate the **worst credible outcome**. Do not lower the class because the case looks rare; rarity
goes in `reach`. For a fix PR, rate the defect it fixes, not the size of the change.

| Class | Name | The defect could plausibly lead to |
|---|---|---|
| H3 | Serious | (a) a clinical recommendation, screening or follow-up schedule, medication suggestion, threshold result or safety warning that is wrong, missing, hidden, or contradicts another surface, in a way a person could act on (false reassurance or a wrong action); (b) a stored or shown clinical value that is wrong (unit, size, date, person) while presented as valid; (c) safety or crisis content dropped or bypassed, or an age, pregnancy or contraindication gate that fails open; (d) health data or credentials reaching anyone but the person, a record read, changed or erased by someone else, or health data in a public place; (e) erased data coming back, or consent not honoured. |
| H2 | Moderate | (a) a reminder or follow-up that silently does not happen, or disagrees with the plan, with no wrong clinical instruction shown (care delayed); (b) health data the person entered is lost or not saved; (c) clinical wording that is inconsistent, uncited or out of date but does not change what the plan tells the person to do; (d) a privacy or security promise worded wider than the behaviour with no exposure shown, or a hardening gap that needs unusual preconditions. |
| H1 | Low | A defect a person can see, with no plausible health or privacy harm: accessibility, layout, navigation, non-clinical labels, speed, friction, a feature that plainly does not work. |
| H0 | None | No effect on a person using the product: developer tools, test harness, CI, internal docs, refactors, tests-only changes, agent instructions. |
| U | Undetermined | The text does not let you choose. Say which fact is missing. |

Other fields:
- `axis`: clinical, privacy, security, data-integrity, availability, or none.
- `reach`: common (an ordinary person on an ordinary path), unusual (odd but real input, timing or device), contrived (needs a hand-edited file, an attacker, or a developer).
- `why`: one sentence naming the outcome that set the class.

Tie rules: between two classes, take the higher and say so in `why`. An accessibility barrier is H1
unless it blocks a safety action (then H2). A test or tool defect is H0 unless it can let a wrong
clinical or privacy change ship unnoticed (then H2, axis by what it guards).
