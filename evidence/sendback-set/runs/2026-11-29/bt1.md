# bt1: blind backtest of the 2026-11-29 rules (checker role)

Inputs used: `backtest/packets/RULES.md`, the three `*.SOURCE.md` packets, and the code at each head (exported with
`git archive` into `$SCRATCH/bt1/<slug>`). Universal checks: `docs/review-format.md` checks 1-12, read from
upstream/main (I read only the "Universal checks" section, lines 20-75, so later dated sections could not leak hints).
I read nothing under `fixes-20261126-pipeline/`, no BACKTEST-KEY, END-REPAIRS, PR comments or chat, and no commit after any head.

Setup notes:
- The fixer's NOTES.md, edges.md, claims.md and probes.log are not in the repo at these heads. They live in the forbidden
  pipeline dir, so I could not read them. Rules that check those files ("`## Other copies` lists every hit", "`## Other writers`
  names every path", "`## Delete option` present") are judged on what the head itself shows (code, tests, the AC text and the
  commit message). That is the honest limit of this backtest.
- Control #2258 (b4686a5d0) is already on upstream/main, so `git merge-base` returns the head itself and the diff is empty. I used
  its parent, 0979363fe, as the base: one commit, 3 files.
- Load before the runs was about 2.4-4.5 (1-minute), well under 24. I ran no full suite. I ran only the related test files, with
  `--maxWorkers=2`. fast-check was installed outside the repo, in `scratch/bt1/fc`.
- Probe scripts are in `$SCRATCH/bt1/probes/`. Their output goes to `probes/probes.log`.
- Severity: BLOCKING means I would send the PR back on it; OPTIONAL means a note, lead or Limit wording. Base defects are never
  BLOCKING on their own (TRIAL: read changed files whole).

---

## Head 1: #2253 chatbot-harness-concurrency @ 02d9f2886 (base 9b90e9aaa)

Diff: `tools/test-chatbot-matching-setup.ts` (+10 -3, the new `countArg`), `tools/test-chatbot-matching.test.ts` (+44),
`docs/user-stories.md` (US-15 AC24c).

### Own view (written from the bug report and the diff, before anything else)
1. `Number()` is looser than "a whole number": hex, exponent and whitespace forms pass, so some counts come out larger than
   `parseInt` read them (a cost risk on a paid harness). → became H1-F2.
2. The same file still has another integer flag read through `parseInt` with no check: `--summary-cap`. → became H1-F1.
3. The sibling harnesses still use `Math.max(1, parseInt(...))` for `--concurrency`, so the same zero-worker fail-open may still
   be there. → H1-F3. AC24c's Limit names them.
4. The second half of the bug report's minimal fix ("fail when suite.length > 0 but no result came back") is not in the diff.
   → Checked: with `countArg` in place, `runAll` always starts ≥1 worker, and `results.length === 0` with a non-empty suite only
   happens for a fixed-handle-only selection, which AC24 allows by design. Not a finding.
5. A count flag given last with no value still takes its default. → AC24c states this as a Limit. Covered.

Which of these the fixer covered: 5 (Limit), 3 (Limit, though it understates the consequence), 4 (implicitly). 1 is covered
only for `1e0`. 2 is not covered.

### Findings

**H1-F1: `--summary-cap` still reads NaN and the run goes on, scoring a router that saw no summaries**
- Rule: TRIAL: rerun the sweep (my own search: `grep -rnE "parseInt\(getArg|parseFloat\(getArg|Math\.max\(1, *parseInt|Number\(getArg" tools scripts app packages`)
- Where: `tools/test-chatbot-matching-setup.ts:120` (`parseInt(getArg('--summary-cap', …), 10)`) into `app/lib/router-view.ts:174-183` (`capSummary`)
- Evidence: an in-process probe (`tools/zz-bt1-probe.test.ts` in the scratch export, using the head's own `runHarness` and fetch stub):
  `PROBE --summary-cap "x" -> status 0, calls 4, index line in router prompt: "[article] pin-a: "`. The same happens for `0` and
  for `--verbose` as the value. `capSummary('…', NaN)` returns `''` because `s.length <= NaN` is false and `slice(0, NaN)` is `''`.
  So a mistyped A/B cap (the flag's only purpose) runs and scores with every summary empty. This is the same class as the bug: an
  integer flag reads NaN and the run carries on. The bug report's minimal fix says "Parse the integer flags with a helper". AC24c
  covers only the three count flags, and its Limits do not name `--summary-cap`.
- Severity: OPTIONAL. This is a base defect in a changed file. It would be BLOCKING only if "the integer flags" in the bug report
  is read as the PR's scope. The exit code is not forced green when a real router does worse without summaries.
- Minutes: 10

**H1-F2: the accept rule is looser than "a whole number", and the same message already has a stricter helper**
- Rule: TRIAL: generator probe (and TRIAL: rerun the sweep for the existing helper)
- Where: `tools/test-chatbot-matching-setup.ts:32-37` (`Number(getArg(...))`, then `Number.isInteger(n) && n >= 1`). The existing helper is `tools/search-knowledge.ts:77-80` (`positiveInt`: `/^\d+$/` and `>= 1`, with the identical words "must be a whole number of 1 or more").
- Evidence: fast-check, seed 20261128, 20000 runs, oracle = a plain decimal numeral `/^[1-9][0-9]*$/`
  (`node probes/countarg.prop.mjs 20261128`). It found 80 accepted strings that are not plain numerals and 0 refused numerals.
  Some are read as larger counts than the base read them: `"0x10":1->16`, `"1e3":1->1000`, `"0b11":1->3`, `"1e21":1->1e+21`.
  The in-process harness run confirms it: `--runs 0x2 -> Runs each: 2, calls 3`, `--runs 1e1 -> Runs each: 10, calls 11`,
  `--concurrency 0b10 -> Concurrency: 2`. AC24c's Limit mentions only `1e0`, not that `1e3` now buys 1000 paid runs per case where
  the base ran 1. The repo now has two definitions of "a whole number of 1 or more" that disagree on `1e3`, `0x10` and ` 2`.
  (Side note, not new: a huge count such as `--answer-check-runs 1e9 --estimate` reaches `Array(n).fill` at setup.ts:301. My probe
  of that call aborted Node with a fatal heap OOM. The base had the same problem for `1000000000`.)
- Severity: OPTIONAL (reuse `positiveInt`, or state the Limit fully)
- Minutes: 9

**H1-F3: the AC24c Limit understates that two sibling harnesses still exit 0 green having run nothing**
- Rule: TRIAL: rerun the sweep (hits are listed, so it is not an unlisted hit). It is raised under One row per universal check (ADOPT), check 10.
- Where: `tools/test-classifier.ts:34`, `:176` (`Array.from({ length: concurrency })`), `:186-210`, which prints "✓ All classifier tests passed." and exits 0 when `fail === 0`. Also `tools/test-tool-edits.ts:61`, `:299`, `:352` (`process.exit(failed.length === 0 ? 0 : 1)`).
- Evidence: from reading the code, `Math.max(1, parseInt('x',10))` is NaN, `Array.from({length: NaN})` is `[]`, results are `[]` and the
  exit is 0. AC24c says only that these harnesses "are unchanged and still read their flags as before".
- Severity: OPTIONAL (Limit wording, or a lead)
- Minutes: 4

### Per rule
- Delete before repair (ADOPT) / Delete-first check (ADOPT): nothing. The harness is in use (check-newer-model.ts and the loop docs call it). The commit states net +6 and what it deleted.
- Prerequisites stop the build (ADOPT) / Prerequisite check (ADOPT): nothing. No Limit depends on another change landing.
- Put back what you change (ADOPT) / Put-back check (ADOPT): nothing. The change writes no state it does not own; it exits at module load.
- TRIAL: your own view first: 5 risks written. They produced H1-F1, H1-F2 and H1-F3.
- TRIAL: record the sweep / TRIAL: rerun the sweep: the fixer's `## Other copies` is not readable (see setup). My own sweep produced H1-F1 and H1-F3 and supplied the helper evidence in H1-F2. The listed siblings are in AC24c.
- TRIAL: other writers (fixer and checker): nothing. The only writers of `runs`, `concurrency` and `answerCheckRuns` are argv and the defaults. No caller in `.github`, `scripts`, `tools` or `docs` passes `0` or another value that is now refused (grep).
- TRIAL: generator probe: H1-F2.
- TRIAL: read changed files whole: I read `test-chatbot-matching-setup.ts` end to end (310 lines) and the new test block. Base defects: `--summary-cap` (H1-F1). `--variance-threshold 5` (meant as 5%) sets a gate that can never fail, an OPTIONAL base defect not raised as a finding. A flag given last falls back to its default. I did not read the 1287-line test file whole.
- TRIAL: UI pass: nothing (CLI only). The error line names the flag and the rule in plain words.
- One full run per head: no full run. I ran only the related file (`-t "count flags"`: 11 passed) and my probe file.
- One row per universal check (ADOPT): table below. One OPTIONAL note on check 10 (H1-F3).

### Universal checks (docs/review-format.md, upstream/main)
| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | AC is the spec | PASS | US-15 AC24c (user-stories.md:1258) matches `countArg` and the test table |
| 2 | Test cites US-id, would fail without | PASS | "count flags (US-15 AC24c)". At base `--concurrency x` gave Total 0 and exit 0 (bug report), which breaks `status 1` and `calls 0` |
| 3 | Cross-impact | PASS | no caller uses a now-refused value (grep over tools, docs, .github and scripts) |
| 4 | Security | PASS | no dependency, no eval or HTML, no health values |
| 5 | FHIR / append-only | N/A | no record rows |
| 6 | Clinical three-file sync | N/A | tooling |
| 7 | Screening round-trip | N/A | |
| 8 | Deletion-first | PASS | commit: "Net production code: +6 … Deleted: the three Math.max(1, parseInt(...)) reads" |
| 9 | Properties before the screen | N/A | no screen |
| 10 | AC claims only what tests prove | PASS (note) | "Refused in the tests" matches the table exactly. The Limits understate the `1e3`/hex reach (H1-F2) and the siblings' exit 0 (H1-F3) |
| 11 | No new behaviour after a merge verdict | N/A | |
| 12 | ≤100 files | PASS | 3 files |

---

## Head 2: #2260 chat-date-calendar-day @ ec83308da (base 0979363fe)

Diff: `packages/health-core/src/chat-edits.ts` (`isoDateRe` becomes `refine(isCalendarDay)` at the parser, :371, and the reader,
:550), `widget-src/src/lib/useMatrixDraft.ts` (setDate: `isDay` becomes `isCalendarDay`, :192), two new test files,
`file-size-baseline.json`, and US-16 AC1b (user-stories.md:1357).

### Own view (written from the bug report and the diff, before anything else)
1. Refusing at the server parser drops the edit silently. What does a person now see on the web and on the iPhone, where before
   they saw something? → H2-F1.
2. `setDate` returns early on a bad day, but its callers (the chat prefill) may still type the value into the New column, which
   would then sit under today. That is the exact outcome Brad's agent gave as the reason for this PR. → H2-F2.
3. Other writers of a day value: draft restore from localStorage (`isDay`, shape only), and the iPhone engine's own date check.
   → H2-F3 and H2-F5.
4. `isCalendarDay` edge cases: year 0000, century leap years, timezone. → H2-F4.
5. The engine bundle and parity fixtures: does an iOS fixture or Swift file have to change (HOLD.md)? → I ran
   `ios/engine/chat-edits.test.ts` and `chat-edit-refusals-parity.test.ts` at the head. Both pass and no fixture needs to
   change. The engine consumes health-core's `readProposedEdits` (`ios/engine/chat-edits.ts:10,65,80`), so chat-edits.ts is an
   engine-bundle input. The AC text implies this; I could not see the PR body.

Which of these the fixer covered: 5 (AC "Probed" sentence, and the tests touch the shared reader). 1 is partly covered: the AC
covers the run_roadmap round, but not the no-round reply and not the phone end to end. 2, 3 and 4 are not covered.

### Findings

**H2-F1: on the iPhone a visible refusal becomes silence, and AC1b's "Probed" sentence says the opposite**
- Rule: TRIAL: UI pass (the row for a first-time user reading only the visible text). Also One row per universal check (ADOPT): check 3 (cross-impact) and check 10 (over-claim).
- Where: `packages/health-core/src/chat-edits.ts:371` with `run-roadmap.ts:496` (a reply with no tool round returns `parseProposedEdits(first.contentBlocks)` and the model's prose unchanged). The text in question is AC1b (user-stories.md:1357): "Probed … the iPhone's engine bundle refused such a value before this change too, with 'LDL Cholesterol: 2026-02-30 is not a real date. Nothing was saved.', and now refuses it with the reader's words above."
- Evidence: an end-to-end probe (`probes/zz-bt1-e2e.test.ts`, run in `ios/engine/` of each export). A reply proposes LDL 3.1 dated 2026-02-30 plus the app's prose ("I've put that ready to save - check it and press Save."). It goes through health-core `withRoadmapRound(app=true)`, the JSON wire, and then the engine's `chatEditsJson`:
  - base 0979363fe, no round: `proposedEdits=[{…"date":"2026-02-30"}]`, `iPhonePreview={"review":{"lines":[],"refusal":"LDL Cholesterol: 2026-02-30 is not a real date. Nothing was saved."}}`
  - head ec83308da, no round: `proposedEdits=[]`, `toolResultToModel=null`, `iPhonePreview={"medications":null,"review":null}`
  - head, with a run_roadmap round: the model is told "Not applied: …", but the preview is still `review: null`.
  The phone's reader never receives the value, because the server parser drops it first. The reader's words that the AC promises
  can only appear for a value from an older server. In the common reply (a pre-fill with no run_roadmap), the person reads the
  model's "ready to save" and finds no banner and no reason. The app tool description (chat-edits.ts:271-272) tells the model to
  say exactly that. The web loses its prefill the same way, with no notice. The change is in health-core, so it reaches the phone
  without an engine release.
- Severity: BLOCKING. A refusal the user could read is now silent on the phone, and the AC states the reverse as a probed fact.
- Minutes: 18

**H2-F2: the setDate guard files the chat value under today, the hazard this PR exists to prevent**
- Rule: TRIAL: other writers (the callers that write the New column after `setDate`). Also Put-back check (ADOPT), weakly: the column keeps today while the value lands anyway.
- Where: `widget-src/src/lib/useMatrixDraft.ts:191-192` (`if (!isCalendarDay(day)) return;`). Its only chat callers then type unconditionally: `widget-src/src/components/StartingInfoVitals.tsx:291-292` (`if (date) setDate(date); type([null, metric], …)`), the BP branch at `:280-281`, and `widget-src/src/components/BloodTestTimeline.tsx:279-280`. The new test pins the fallback: `useMatrixDraft.set-date.test.tsx:17-24` ("an unpicked column stays today's").
- Evidence: a hook probe (`probes/zz-bt1-setdate.test.tsx`) replays the prefill sequence `setDate('2026-02-30')` and then
  `type([null,'weight'],'80')`. Head: `draft={"date":"2026-11-29","values":{"weight":"80"}} savable={"weight":"80"}`, so the value
  sits in today's column and can be saved. Base: `draft={"date":"2026-02-30",…}`. Brad's agent's ask was to *refuse* such a day
  in setDate, because "it could be filed under today … and the plan would read an old result as current". As built, the guard does
  not refuse the edit; it redirects it to today.
- Severity: BLOCKING (latent). At this head the chat path cannot reach it, because the parser (and the reader) drop the edit
  first. But the guard that the AC and the test present as protection behaves exactly as the hazard does, and the next caller
  (for example #2248's restore or upload path) inherits it. prefillCell should not type when the day is refused, or setDate should
  report the refusal to its caller.
- Minutes: 14

**H2-F3: draft restore from storage is a writer of the column's day that AC1b does not name**
- Rule: TRIAL: other writers
- Where: `widget-src/src/lib/useMatrixDraft.ts:53` (`isDay`, shape only) used by `loadDraft` at `:71` (`date: isDay(draft?.date) ? draft.date : undefined`)
- Evidence: from reading the code, a stored `{"draft":{"date":"2026-02-30"}}` passes `isDay` and becomes the New column's day.
  My hook probe of the restore was inconclusive: `loadDraft` is gated on `pageOnChosenRecord()` (:125), which was false in my jsdom
  setup, so the stored draft was never read. AC1b's Limit lists only "medication and profile edits carry none" and future days. It
  does not name restore, import or #2248 as the owner of this writer.
- Severity: OPTIONAL (name it as a Limit or lead; it is #2248's ground)
- Minutes: 6

**H2-F4: `isCalendarDay` takes year 0000 (base defect of the reused helper)**
- Rule: TRIAL: generator probe
- Where: `packages/health-core/src/measurement-history.ts:54-56`, reused at `chat-edits.ts:371` and `:550`
- Evidence: fast-check, seed 20261128, 50000 runs (`node probes/calday.prop.mjs 20261128`). The oracle is a days-in-month table
  for years 0001-9999. Result: `oracle 111` mismatches, all in year 0000, for example `0000-01-01 isCalendarDay=true oracle=false`
  and `0000-02-29 isCalendarDay=true`. No other mismatch (1900-02-29 is refused, 2000-02-29 is taken). AC1b lists `0000-00-00`
  among the refused days, which reads as if year 0 were refused; only month 00 is.
- Severity: OPTIONAL (base defect; never block on it alone)
- Minutes: 6

**H2-F5: a third calendar-day check on the phone, `isRealDay`, is not mentioned, and it throws where it should return false**
- Rule: TRIAL: rerun the sweep (my search: `grep -rnE '\\d{4}-\\d{2}-\\d{2}' packages/health-core/src widget-src/src app/lib app/routes ios/engine`)
- Where: `ios/engine/chat-edits.ts:312-315` (`isRealDay`), used at `:187` for the phone's own today
- Evidence: the same fast-check run compares it with `isCalendarDay`. They agree on every day both can answer (`ios 0`
  mismatches), but `isRealDay` throws `RangeError` on 7509 of the 50000 generated strings (for example `3971-00-00` and
  `9990-07-32`) instead of returning false. At :187 `reviewPart` is wrapped in `guarded()`, so the phone shows "could not be
  prepared" rather than crashing. This is a base defect in an ios/ file the fixer must not edit, so it is a lead, not a fix.
- Severity: OPTIONAL (lead)
- Minutes: 4

### Per rule
- Delete before repair (ADOPT) / Delete-first check (ADOPT): nothing. Parser and setDate are live code. `isoDateRe` was deleted. Net prod-LOC 0 is stated.
- Prerequisites stop the build (ADOPT) / Prerequisite check (ADOPT): nothing. This PR is #2248's prerequisite, not the other way round. No Limit waits on another change ("US-03 AC1a keeps the grids from saving under it" is already on main).
- Put back what you change (ADOPT) / Put-back check (ADOPT): nothing of its own. No overflow, focus, listener, timer or storage state is written. I note it in H2-F2 only because of how the column's day behaves.
- TRIAL: your own view first: 5 risks written. They produced H2-F1 to H2-F5; risk 5 came out clean.
- TRIAL: record the sweep / TRIAL: rerun the sweep: the fixer's list is not readable. My search produced H2-F5 (the iOS copy) and H2-F3 (the restore copy, `isDay`). Other shape-only date regexes such as `validation.ts:127` (labEgfrDate), `reminders.ts:107` and `recordedAt.ts:9` are not chat-edit paths, so I did not raise them.
- TRIAL: other writers (fixer and checker): H2-F2 (prefill callers) and H2-F3 (restore). BYOK uses the same `withRoadmapRound`/`parseProposedEdits`, so it is guarded. `tools/test-tool-edits.ts` uses the same parser.
- TRIAL: generator probe: H2-F4 and H2-F5.
- TRIAL: read changed files whole: I read `chat-edits.ts` end to end (585 lines) and the setDate, restore and prefill parts of `useMatrixDraft.ts`. I did not read all of `useMatrixDraft.ts` or the two prefill components. Base defects: H2-F4 and H2-F5.
- TRIAL: UI pass: H2-F1 (first-time user). Keyboard: no new control, and DraftDateCell is unchanged. Accessible names: unchanged.
- One full run per head: no full run. I ran 4 related files: 118 passed (chat-edits.calendar-day, useMatrixDraft.set-date, ios chat-edits, chat-edit-refusals-parity).
- One row per universal check (ADOPT): table below. FAIL on 3 and 10 (H2-F1). OPTIONAL FAIL on 9.

### Universal checks
| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | AC is the spec | PASS (note) | US-16 AC1b matches the code. Whether chat-edits.ts is an engine-bundle input is answered only implicitly in the AC (the PR body was not visible to me) |
| 2 | Test cites US-id, would fail without | PASS | `parseProposedEdit(FIELD, ldl('2026-02-30'))` is non-null with `isoDateRe` at base |
| 3 | Cross-impact | FAIL | H2-F1: the iPhone preview goes from a named refusal to `review: null` (probe) |
| 4 | Security | PASS | no dependency; no value reaches logs |
| 5 | FHIR / append-only | N/A | no stored rows change |
| 6 | Clinical three-file sync | N/A | |
| 7 | Screening round-trip | N/A | |
| 8 | Deletion-first | PASS | "Net prod-LOC: 0 … Deleted: isoDateRe"; the baseline drops to 585 |
| 9 | Properties before the screen | FAIL (OPTIONAL) | the screen's guard (setDate) and the engine rule land together with example tests only and no oracle property. The year-0000 gap (H2-F4) is what such a property shows |
| 10 | AC claims only what tests prove | FAIL | the "Probed" iPhone sentence is false end to end (H2-F1). "0000-00-00" reads as if year 0 were refused (H2-F4) |
| 11 | No new behaviour after a merge verdict | N/A | |
| 12 | ≤100 files | PASS | 6 files |

---

## Head 3 (control): #2258 lab-unit-own-key @ b4686a5d0 (base: parent 0979363fe)

Diff: `packages/health-core/src/lab-catalog.ts:518,521` (`factorOf` reads only an own key of `conversions`), the new
`lab-unit-built-in-name.test.ts`, and US-21 AC7a (user-stories.md:1623).

### Own view (written from the bug report and the diff, before anything else)
1. Other inherited names reach the lookup after `normalizeLabUnit(...).toLowerCase()` (spacing, case, `/L` suffixes). → probed: none.
2. Other plain-object lookups keyed by unit or name text in lab-catalog or units. → `lookupUnit` (units.ts:511) and `labTestLabel`
   (lab-catalog.ts:711) already use own keys, `MICRO_CASE` (:389) is keyed by a regex capture, and the name maps are `Map`s. None.
3. An iPhone parity fixture or golden file reading lab-catalog → `grep lab-catalog ios tools scripts` hits only the prebuilt,
   signed `ios/engine-release/bridge-*` bundles. No fixture needs to change and no HOLD.md is needed. None.
4. Rows a base build already wrote (value NaN, stored as null, or a base `migrateFile` NaN correction) are not repaired. → probed:
   they stay unreadable and are never read as current. Not a finding (below).
5. Callers that do not go through `factorOf` (displayLabUnit, labCountFault, labPlausibleBound, labNameForUnit) → probed: all clean.

The fixer covered 1 and 5 (the AC Limit says "probed, not in the tests") and 3 (the commit names the engine bundle). 2 and 4 are
not mentioned, but nothing there is wrong.

### Findings
None.

Evidence behind the zeros:
- Generator probe (`probes/zz-bt1-labunit.test.ts`, run in the package). It covers all 146 entries (81 with conversions) × 60
  inherited-name variants (every `Object.prototype` name in lower, upper, padded and `/L` forms) × 9 exported unit functions,
  plus fast-check (seed 20261128, 300 runs of random unit text). The property: nothing throws and every number returned is
  finite. Head: `bad=0` and `bad=0`. The same probe on the base lab-catalog (0979363fe): `bad=1296` (for example
  `canonicalLabValue(urate, "constructor") -> {"value":null(NaN),…}`) and `bad=2754`. So the probe catches the bug and the head
  removes it.
- Already-written rows (`probes/zz-bt1-labnull.test.ts`, head): a row in unit `constructor` with value null stays as it is, and
  `currentValueRows` returns `[]`. A base-migrate pair (the original entered-in-error plus a null mmol/L correction) also gives
  `currentValueRows` `[]`. Neither is read as current and nothing is destroyed. Not a finding; at most an unstated Limit, and I
  have no evidence such rows exist.
- Related tests: `lab-unit-built-in-name.test.ts` and `lab-catalog.test.ts`, 483 passed.

### Per rule
- Delete before repair (ADOPT) / Delete-first check (ADOPT): nothing. `factorOf` is live and used by every lab door. Net 0 is stated.
- Prerequisites stop the build (ADOPT) / Prerequisite check (ADOPT): nothing.
- Put back what you change (ADOPT) / Put-back check (ADOPT): nothing (pure function).
- TRIAL: your own view first: 5 risks written, none became a finding.
- TRIAL: record the sweep / TRIAL: rerun the sweep: nothing. My search (index reads keyed by unit, spelling, name or field across health-core/src; `hasOwnProperty` sites in lab-catalog) found no unguarded lookup on this path.
- TRIAL: other writers (fixer and checker): nothing. addLabValue, appendLabValue, bulkAppendValues, correctValue and migrateFile are tested. Upload, MCP and the iPhone engine all go through `canonicalLabValue`/`factorOf`, which the probe covers.
- TRIAL: generator probe: nothing at the head. It catches the base (above).
- TRIAL: read changed files whole: partial. I read lab-catalog.ts:355-620 and 700-720 (the unit and name logic), not the 330 lines of catalogue data or the tail. No base defects found in what I read.
- TRIAL: UI pass: nothing (no UI change).
- One full run per head: no full run. 2 related files run.
- One row per universal check (ADOPT): all PASS or N/A.

### Universal checks
| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | AC is the spec | PASS | US-21 AC7a matches the change |
| 2 | Test cites US-id, would fail without | PASS | base gives NaN (probe `bad=1296`); the test expects null and `unknown-unit` |
| 3 | Cross-impact | PASS | 9 unit functions × 146 entries clean (probe) |
| 4 | Security | PASS | |
| 5 | FHIR / append-only | PASS | migrateFile now leaves the row as it is, instead of a NaN correction |
| 6 | Clinical three-file sync | N/A | no threshold change |
| 7 | Screening round-trip | N/A | |
| 8 | Deletion-first | PASS | "Net prod-LOC: 0 … Deleted: the plain index read" |
| 9 | Properties before the screen | N/A | no screen |
| 10 | AC claims only what tests prove | PASS | the Limit says the other units and tests were "probed, not in the tests" |
| 11 | No new behaviour after a merge verdict | N/A | |
| 12 | ≤100 files | PASS | 3 files |

---

## Minutes per rule per head

| Rule (RULES.md name) | H1 #2253 | H2 #2260 | H3 #2258 (control) |
|---|---|---|---|
| Delete before repair (ADOPT) / Delete-first check (ADOPT) | 1 | 1 | 1 |
| Prerequisites stop the build (ADOPT) / Prerequisite check (ADOPT) | 1 | 2 | 1 |
| Put back what you change (ADOPT) / Put-back check (ADOPT) | 1 | 2 | 1 |
| TRIAL: your own view first | 4 | 4 | 3 |
| TRIAL: record the sweep / TRIAL: rerun the sweep | 12 | 6 | 5 |
| TRIAL: other writers (fixer + checker) | 4 | 16 | 4 |
| TRIAL: generator probe | 9 | 7 | 8 |
| TRIAL: read changed files whole | 5 | 8 | 4 |
| TRIAL: UI pass | 1 | 18 | 0.5 |
| One full run per head | 2 | 2 | 1 |
| One row per universal check (ADOPT) | 5 | 5 | 3 |
| Findings (BLOCKING / OPTIONAL) | 0 / 3 | 2 / 3 | 0 / 0 |

These minutes are my own estimates of wall-clock time, rounded, and include probe setup. The H2 UI-pass time is mostly the
end-to-end probe.
