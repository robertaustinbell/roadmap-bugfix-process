# ab1: blind adversarial review, control arm (2026-11-28)

Reviewer: claude-opus-5-5. `echo $CLAUDE_EFFORT` printed nothing (not a Claude Code harness).
Rule set: `.claude/agents/adversary.md`, `docs/review-format.md` and `CLAUDE.md` at each head. All three files are byte-identical across the three heads (md5 checked).
Inputs: the three `packets/<slug>.SOURCE.md` files and the code. I read nothing else under code-standard/: no GitHub, no chat, no later commits.
Environment: one `npm ci --ignore-scripts` in one export. The other exports symlink to it (same package-lock md5; vitest aliases `@roadmap/health-core`). Node 22, TZ=UTC, 1-minute load 4 to 5.

---

## #2253 chatbot-harness-concurrency, head 02d9f2886723db606d11a604f5b26c85eee60e5a

Base 9b90e9aaa (merge-base). Diff: `tools/test-chatbot-matching-setup.ts` (countArg), the AC24c story line, and the tests.
Verdict: not blocking. 1 finding, OPTIONAL. Nothing needs Brad.

**R1 (low, OPTIONAL): a repeat of an archived gotcha, with no gotcha entry and no "made at least one call" backstop.**
- Where: `tools/test-chatbot-matching.ts:203-204` and `docs/gotchas.md:74`.
- Evidence: the gotcha archive already has "2026-09-29 the classifier smoke test passed on zero calls … concurrency parsed to NaN and no worker started … Rule: a harness that can print a pass must first prove it made at least one call."
- This bug is the same class in the router harness. The diff adds no gotchas.md entry. CLAUDE.md asks that every gotcha be archived in the same commit as its fix.
- The harness still scores an empty result set as a pass: `const passOk = results.length === 0 || passRate >= 0.9;` and `const varOk = results.length === 0 || …`.
- The packet's minimal fix also proposed failing when `suite.length > 0` but no result came back. That was not done.
- Failure scenario at this head: I found none. countArg now guarantees concurrency ≥ 1, and `suite.length === 0` exits at `tools/test-chatbot-matching-setup.ts:265-269`. So this is defence in depth only.
- Remedy: archive the gotcha (symptom, root cause, fix, evidence commit). Optionally add a zero-call guard.

Checks that came back clean:
- **AC24c against the code.** `countArg` (setup.ts:31-37) uses `Number`, `Number.isInteger` and `>= 1`, then `process.exit(1)` with the stated message. It runs at module load, before the API-key check and the warm-up.
- **The Limit sentences hold.** `getArg` (models.ts:186-189) returns the default when `args[idx+1]` is missing, so a flag given last with no value takes its default. `Number` accepts `1e0`, and also `0x2` and `" 2 "`, which "read as JavaScript's Number reads it" covers. `Infinity` is refused.
- **The tests fail on the old code.** I swapped base's setup.ts into the export and ran `vitest run tools/test-chatbot-matching.test.ts -t "count flags"`: 9 failed. At the head: 11 passed.
- **Callers.** `--runs 0` / `--concurrency 0` appear in no doc, loop charter or tool (grep), so no caller breaks. The loop doc's `--runs 3 --concurrency 5` still parses.
- **Claims.** The other harnesses are unchanged, as the story says. Net prod LOC +6 re-derived (+9 −3).
- **Out of scope here.** Security, FHIR, merge and clinical are not touched.

Minutes: 14.

---

## #2260 chat-date-calendar-day, head ec83308da6ae5769109591a091463be8945cd673

Base 0979363fe (merge-base = parent). Diff: `chat-edits.ts` (two `.regex(isoDateRe)` → `.refine(isCalendarDay)`), `useMatrixDraft.ts` setDate, the baseline, AC1b and two test files.
Verdict: blocking on one low bookkeeping finding (an orphaned branch, by the contract's orphan rule). Its remedy needs an `ios/engine` edit, which the packet forbids without Brad's agent's approval. 2 findings in all.

**R1 (low, BLOCKING by review-format check 8 and "code the PR orphans … dies in the same PR"; needs Brad's agent, engine path): the iPhone engine's "is not a real date" refusal is now unreachable.**
- Where: `ios/engine/chat-edits.ts:199`.
- The code: `return refuse(resolved.reason === 'future-date' ? … : \`${label}: ${day} is not a real date.\`);`
- Why it is dead: both entry points (`chatEditsPreview` :65 and `applyChatEdit` :80) now pass edits through `readProposedEdits`. That reader refuses any date that is not `isCalendarDay`. `today` is checked by `isRealDay` (:187, :312-315), which is equivalent. `resolveRecordedAt` (record-edits.ts:185) returns `invalid-date` only when `!isCalendarDay(day)`. So the non-future arm can no longer fire.
- Probe (the same vitest probe at base and head; reply = LDL dated 2026-02-30 plus an atorvastatin change):
  - base: `"review":{"refusal":"LDL Cholesterol: 2026-02-30 is not a real date. Nothing was saved."}`
  - head: `"review":{"refusal":"The chat's suggested values could not be read, so none of them were saved."}`
  - In both, the medication line `Statin: Atorvastatin 20 mg` still applies.
- What a person sees: the phone's banner refusal, drawn from `preview.refusal` at `ios/HealthRoadmap/Chat/ChatEdits.swift:81`, loses the metric and the date. It now says "could not be read" for a value that was read.
- The AC's "Probed" sentence states the new words honestly. It does not name the dead branch.
- Remedy: delete the arm and its message in a follow-up engine-path PR approved by Brad's agent, or record the orphan as owed in the PR. Whether the less specific iPhone wording is acceptable is Brad's call.

**R2 (low, OPTIONAL; attacks the ruling): setDate's silent refusal still files the value under the New column's day, which is today.**
- Where: `widget-src/src/lib/useMatrixDraft.ts:191-192` and its callers: `widget-src/src/components/StartingInfoVitals.tsx:280,291` and `widget-src/src/components/BloodTestTimeline.tsx:279`.
- The code: `if (date) setDate(date); type([null, metric], typed, fromUnit, false); return flash('draft.weight' …)`.
- setDate returns nothing. When it refuses a day, the caller still types the value into the New column and flashes it as pre-filled. AC1b says the column keeps "today's when none was picked".
- That is the hazard Brad's agent named in the packet: an old result shown as today's.
- Failure scenario: a dated chat value that reached `prefillCell` without going through `readProposedEdits`. At this head the reader and parser refuse such edits first, so I found no path.
- Remedy: setDate returns whether it took the day, and prefill drops the cell when it did not. Or say in AC1b's Limit that setDate's guard alone would not stop the misfiling.

Checks that came back clean:
- **Tests.** `vitest run` on calendar-day.test, chat-edits.test, chat-edit-refusals.test, run-roadmap.test, `ios/engine/chat-edits.test.ts`, `ios/engine/chat-edit-refusals-parity.test.ts` and useMatrixDraft.set-date.test: 7 files, 490 passed. No iOS fixture or Swift change is needed: the existing `ios/engine/chat-edits.test.ts:233` "a bad date" row still refuses.
- **The tests fail without the change.** The regex accepts `2026-02-30` and `0000-00-00`, and `isDay` accepts them in setDate.
- **isCalendarDay** (measurement-history.ts:54-56) refuses 0000-00-00, 02-30, 02-29 in a non-leap year, 04-31, month 13 and day 00. It accepts 2024-02-29.
- **Zod 4 `refine(isCalendarDay)`**: neither schema is turned into a JSON schema for the model. The tool's `date` description is hand-written at chat-edits.ts:171-174.
- **Deletions.** `isoDateRe` has no other user. `isDay` still has a user at useMatrixDraft.ts:71 (draft restore), so it is not orphaned.
- **Imports.** The widget import `@roadmap/health-core/measurement-history` resolves through the package's `"./*"` export, as three other widget files already use it.
- **Baseline.** The file-size baseline of 585 equals `wc -l`.
- **Net prod LOC 0** re-derived: chat-edits −1, useMatrixDraft +1.
- **Out of scope here.** Local-first, FHIR and merge are untouched. No new endpoint or telemetry.

Minutes: 24.

---

## #2258 lab-unit-own-key (control), head b4686a5d063118428f88cad65fb2b192172eab5d

Base = parent 0979363fe (merge-base equals the head). Diff: `lab-catalog.ts` factorOf now does an own-key lookup, plus AC7a and a new test.
Verdict: not blocking. 1 finding, OPTIONAL. Nothing needs Brad.

**R1 (low, OPTIONAL): AC7a's Limit does not say that a record already corrupted by the bug stays corrupted.**
- Where: `packages/health-core/src/lab-catalog.ts:521` and `docs/user-stories.md:1623`.
- Probe (vitest). At base, `migrateFile` on a urate row in unit `constructor` wrote `{"id":"u1#si","value":null,"unit":"mmol/L","status":"active","correctsId":"u1"}` and flipped `u1` to entered-in-error, which is sticky. A JSON round trip turns the NaN into null.
- Feeding that output to the head's `migrateFile` returns it unchanged. The active row with no value stays, and the original stays entered-in-error.
- Failure scenario: a file that loaded once under the old code keeps an active urate row with no value for that day. The person can still correct it with a new value, so no data is lost beyond what was already lost.
- Reachability is near zero: the unit would have to be "constructor" or "__proto__".
- Remedy: one Limit clause ("rows written by the old lookup are not repaired").

Checks that came back clean:
- **The fix itself.** `factorOf` (:519-522) now does an own-key lookup. All three callers go through it (:427, :513, :561).
- **Spellings that still convert.** `spellingsOf` (:484-486) uses `Object.entries`, so only own keys are listed.
- **Sibling lookup.** `lookupUnit` (units.ts:511) already does an own-key lookup.
- **The commit's claim about labTestLabel** is true (:711).
- **AC7a's claim that only two inherited names survive lower-casing** holds: the other Object.prototype names contain capitals.
- **Tests.** lab-unit-built-in-name, lab-catalog, lab-catalog-shares and migrate tests pass. 1 failure: `tools/generate-instrument-scrub.test.ts` AC7j, an environment artefact (`git ls-files` in a non-git export).
- **Generated file.** `node tools/generate-instrument-scrub.mjs --check` prints "instrument-scrub.mjs is fresh". lab-catalog.ts is a listed input, and the word lists do not depend on factorOf.
- **Engine.** `ios/engine` imports lab-catalog in my-data, my-data-forms and lab-review, but no parity or golden fixture reads factors.
- **Tests fail without the change.** NaN ≠ null.
- **Out of scope here.** FHIR append-only is intact (refusal writes nothing). No clinical factor changed, so the three-file sync does not apply. Net prod LOC 0.

Minutes: 10.
