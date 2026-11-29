# Loop lessons: consolidated result (the operator agent, 2026-11-29)

Read: Group A 31 sources, 141 ideas; Group B 10 sources, 128 ideas; Group C about 20 sources plus Austin's two prompts, 138 ideas. Total 407 method ideas. Most were DROP because they repeat a rule the loop already has. Details and exact proposed text: explore/group-a.md, group-b.md, group-c.md.

## ADOPT (deduplicated across groups)
1. Test the real module, not a mock (F11). If a changed test mocks a module the same diff changes, one assertion must run on the real module; prepost_check warns (diff against the merge-base). Sources: ToB property-based-testing (tautology), mattpocock tdd/mocking.md, superpowers writing-good-tests. Backtest: group B ran the warning on 47 heads, flagging only #1968's pin test (the one Brad sent back); group A's version also flagged arch-s3 and two false hits from stale bases, so the merge-base diff is required.
2. Delete-first and prerequisites before code (F12, F13). Fixer writes the delete option and its cost before the repair option and stops with PREREQ.md when another rule (e.g. an engine rule) must land first; the Brad's-reviewer pass writes one row per universal check in docs/review-format.md (only 20 of 57 passes this run mentioned check 8, deletion-first; 3 mentioned check 9). Sources: unclebob ub-mode (subtract before you add), superpowers preflight rows, Austin's senior-architect prompt (must-fix checklist before development).
3. Put back what you change (F8). State the change writes but does not own (host page overflow, focus, listeners, storage) returns to its earlier value on every exit, with a test. Source: ToB post-patch-validation.
4. Gate hole (side finding, verified by the operator agent): publish-gates/gates.py gitleaks_if_present() returns True when the local gitleaks binary is missing, and the binary lives in scratch, which is pruned daily. Fix: keep a checksum-verified gitleaks outside scratch and fail closed when it is missing.

## TRIAL (cheap test named)
5. Record the sweep (F1, F3): log the exact "other copies" searches and every hit; the first search must hit the line being fixed; checkers rerun them. ToB variant-analysis. Test: blind backtest on #2253/#2255 first heads.
6. Generator probe for each new accept/refuse rule (F2, F4, F14): a local fast-check property, not committed unless useful. ToB property-based-testing, fast-check docs. Test: #2253/#2255 first heads.
7. Every other writer of the guarded state (F5, F13). grim-prompter, cloudflare. Test: #2260/#2248.
8. Read changed files whole; old defects in them reported as [base], never blocking alone (F4). danygiguere audit-skills. Test: #2255 first head plus two clean controls.
9. UI changes get a keyboard-only, screen-reader and first-timer pass (F8, F10). Austin's break-it prompt, ui-ux-pro-max. Test: #2262 and #2242 first heads.
10. Checkers form their own view before reading the fixer's notes (F12, F13). MengTo iterate-until-verified, superpowers. Test: next 5 PRs.
11. Rulings for minor calls, one batched ask (F23). superpowers. Test: next run's ask count.
12. Host-load threshold before heavy steps; one test rerun per head, not three (F24). k6 thresholds, superpowers reviewer prompt. Test: next overnight run.

## Prediction check (RUBRIC.md, written before reading)
- Predicted 2 to 6 ADOPT/TRIAL in total: got 4 ADOPT and 8 TRIAL. Wrong, too low.
- Predicted sources Trail of Bits, superpowers, Mantis, Addy: ToB and superpowers right; Mantis and Addy's wider repo gave nothing new. Unpredicted contributors: ub-mode, Pocock's tdd skill, audit-skills, grim-prompter, k6, MengTo, Austin's two prompts.
- Predicted design skills give 0: wrong; ui-ux-pro-max and MengTo fed two trials.
