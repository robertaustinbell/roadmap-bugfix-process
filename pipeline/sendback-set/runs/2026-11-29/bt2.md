# bt2: blind backtest of the 2026-11-29 rules on two heads

Heads:
- **publish-guides-unescape**: #2255 first head `1d8d30df362aad902360176c831f60b3032122ac`, base `4f3820b2b` (merge-base with upstream/main = its parent). 6 files, +96/−8.
- **lab-history-own-key** (control, merged with no send-back): #2238 head `fe1930a930d595cca0cb305dea793681745cc9ce`. `git merge-base <head> upstream/main` returns the head itself (it is already on main), so the base used is its only parent `9c86b76be`. 5 files.

How I stayed blind:
- Inputs used: RULES.md, the two SOURCE.md files, and the code at each head and base (`git archive` into `$SCRATCH/bt2/`).
- Not read: fixes-20261126-pipeline/, BACKTEST-KEY.md, END-REPAIRS*, PR comments, chat, and every commit after either head. I ran `git log` only on the head SHAs themselves, to get their parents.
- `docs/review-format.md` was read at the **head**, not upstream/main. upstream/main may hold later rounds, so reading it there would break blindness. Universal checks 1–12 are the same text in both heads; the files differ only in the "Lessons on review rounds" section.
- Fixer artifacts (NOTES.md, edges.md, claims.md, probes.log, PREREQ.md) are not in either commit or in the packets. Rules that check those files were judged against the commit message, the AC text and the code. Where that makes a result unverifiable, the row says so.

Environment:
- Node 22.23.4, TZ=UTC. Load stayed under 7 the whole run.
- `npm ci --ignore-scripts` was run inside both exports. Symlinking the shared clone's node_modules gave a zod `config is not a function` load error, which is an environment mismatch, not a finding.
- Only related test files were run, never the full suite.
- fast-check, yaml and js-yaml were installed in `$SCRATCH/bt2/fc`, which is not a repo dependency.

---

## Head 1: publish-guides-unescape (#2255 first head 1d8d30df)

### Own view (written from SOURCE.md + diff, before anything else)
1. **Other front-matter readers still use the old quote strip.** The bug report names build-guide-html; any other reader (another builder, a test, an index script) would still keep the backslashes. → Found one: PG-1.
2. **The new rule changes a shipped page.** Every live guide is double-quoted, so if `unquote` changes their output, the next `--publish` rewrites live articles. → Probed: all 10 guides build byte-identical, base vs head. Clean.
3. **`unquote` disagrees with YAML on valid input.** The risk is escape order: `\\"`, a trailing `\\`, `\\\\\"`. → Property-tested against js-yaml: agrees on 3×50k runs. Clean.
4. **Malformed quoted values are published, not refused.** For example an unterminated `"abc\"`, or an unescaped inner quote. → Confirmed: PG-2.
5. **The dry run and the JSON-LD still read different lines.** `front()` searches the whole file; the builder's `meta` reads front matter only. So "the two agree" can still fail. → Confirmed: PG-3.

What the fixer had already covered (judged from the commit and AC3a, since no notes are in the packet):
- Item 2: covered, by the commit's statement that every shipped guide builds byte-identical.
- Item 3: covered in part, by test cases 1–2 (`\\`) and the Limits on other escapes and comments.
- Items 1, 4 and 5: not covered.

### Findings

**PG-1. Same quote-strip rule left in the topic-master builder**
- Rule: TRIAL: rerun the sweep
- File: `scripts/build-master-html.mjs:73`
- Evidence: `if (i > 0) meta[line.slice(0, i).trim()] = line.slice(i + 1).trim().replace(/^"|"$/g, '');` is the exact rule this PR deletes from build-guide-html.
- Sweep commands:
  - `grep -rn -E 'replace\(/\^"\|"\$/|\^"\(\[\\s\\S\]\*\)"\$' --include=*.mjs --include=*.ts ...` hits `scripts/guide-front-matter.mjs:6`, the line being fixed (at base it hits `build-guide-html.mjs:40`), plus `scripts/build-master-html.mjs:73`.
  - The other two hits are SQL-set parsers in tests and are not front matter.
- Probe: `node blogtitles.mjs` compares this rule with `yaml.parse` over `docs/blog/*.md`. 4 fields differ:
  - `current-evidence-does-not-support-zone-2-training.md` title → `\"Current Evidence…\"` (backslashes kept)
  - `no-evidence-to-support-the-use-of-collagen-supplements.md` title → same
  - `120-years-of-exercise-history.md` summary → `\"best\"`
  - `multivitamins-are-no-longer-expensive-urine.md` → single-quoted; this matches the stated Limit
- Impact today: `meta.title` reaches only a stderr line (`:413`), and `meta.summary` is unused. Nothing wrong is published.
- Severity: **OPTIONAL** (a lead: real data, harmless only by accident)
- Time: 6 min

**PG-2. No refusal of malformed quoted values**
- Rule: TRIAL: generator probe
- File: `scripts/guide-front-matter.mjs:6-7`
- Evidence: `unquote` accepts every value. Malformed values are published in a changed form, with no refusal.
- Probe command: `node prop3.mjs …/guide-front-matter.mjs <seed>`, seeds 20261128, 7, 424242, 50,000 runs each. The oracle is js-yaml on a two-line front matter. Stated Limits (` #` comments, escapes other than `\"` and `\\`) are skipped. Log: `$SCRATCH/bt2/fc/probes.log`.
- Result on valid YAML: **pass** on all three seeds (~24.8k valid values each).
- Result on invalid YAML: of the values js-yaml **refuses** (~22.6k per seed), 100% come out of `unquote` changed and would be published. Examples:
  - `": b\"` → `: b\`: unterminated, yet published with a trailing backslash
  - `""a#"` → `"a#`
  - `"\<em dash>"` → `\<em dash>` (an em dash after the backslash; written out here)
- Not worse than main: base had no refusal either.
- Severity: **OPTIONAL**
- Time: 14 min (includes swapping out the `yaml` package, which is lenient on unterminated scalars at EOF)

**PG-3. AC3a over-claims that the two readers read the fields "one way"**
- Rule: One row per universal check (ADOPT), check 10. Also TRIAL: read changed files whole (a [base] defect).
- Files: `scripts/publish-guides.mjs:91-94` vs `scripts/build-guide-html.mjs:32-43`
- Claim: AC3a says title and description "are read one way by publish-guides.mjs … and by the page's JSON-LD". Only the value transform is shared. Line selection differs:
  - `front()` matches `^key:` anywhere in the file (multiline flag) and keeps the first match.
  - `meta` reads front matter only, and `Object.fromEntries` keeps the last duplicate.
- Probe: synthetic `docs/guides/dup.md` in a scratch copy, stubbed shop, dry run. Front matter had `title: "First"` and `title: "Second"`; the body had a line `description: a body line, not front matter`.
  - Dry run: `title rendered: "First"`, `summary rendered: "<p>a body line, not front matter</p>"`
  - JSON-LD: `"headline":"Second"`, no `description`
- No shipped guide triggers it: none has a duplicate key or a body line starting with `title:`, `description:` or `slug:` (checked with awk).
- Severity: **OPTIONAL** (base defect; only the over-claim is new)
- Time: 7 min

**PG-4. No deletion option weighed**
- Rule: Delete-first check (ADOPT), citing docs/review-format.md check 8
- File: `scripts/guide-front-matter.mjs:1-8` (new module, net +7 prod LOC)
- Evidence: the code being repaired (escaped inner quotes) never worked, and nothing uses it. 0 of 10 guides have a backslash in title or description (`grep -n '^\(title\|description\):.*\\' docs/guides/*.md` → none). The SOURCE also calls the bug latent.
- Gap: neither the commit nor AC3a weighs deleting the handling against repairing it. A refusal of `\` in those two fields is one alternative.
- What is satisfied: check 8's literal duty is met. The commit states net LOC and what it deleted, and nothing is orphaned.
- Caveat: unverifiable whether NOTES.md had a `## Delete option`; it is not in the packet.
- Severity: **OPTIONAL**
- Time: 4 min

### Other checks run (no finding)
- Tests prove the change: with base `publish-guides.mjs` and `build-guide-html.mjs` copied into a head export, `guide-front-matter.test.ts` fails 6 of 10 cases (0, 1, 2, 6, 7, 8). At head it passes.
- Related files at head (`guide-front-matter`, `build-guide-html`, `write-gate`, `build-plugin-zip` tests): 4 files, 60 tests passed.
- Byte-identity: all 10 guides render identically at base and head, with the per-build nonce masked.

### Per rule (head 1)
| Rule | Result |
|---|---|
| Delete before repair (ADOPT) | PG-4. The fixer's NOTES.md is not in the packet, and no delete option appears in the commit or AC. |
| Prerequisites stop the build (ADOPT) | nothing. The Limits are scope limits (other escapes, single quotes, comments, no `--publish` test); none depends on another rule landing. |
| Put back what you change (ADOPT) | nothing. The prod change writes no state it does not own. The test's tmp dir is removed in `afterAll`, which vitest runs even if `beforeAll` fails. |
| TRIAL: record the sweep | PG-1. No `## Other copies` is visible; my sweep, whose first command hits the fixed line, finds one copy that is not mentioned. |
| TRIAL: other writers (fixer) | nothing. The guarded state is the Shopify article title/summary and the JSON-LD. The only code writer is publish-guides (`grep` for `/articles` writers: only `scripts/publish-guides.mjs`). Shopify admin edits by hand are outside the repo and get compared and overwritten. |
| TRIAL: generator probe | PG-2. Agreement with YAML on valid input passes. |
| TRIAL: read changed files whole | PG-3 (base defect). Also read whole: `build-guide-html.mjs`, `publish-guides.mjs`, the new module, the test. No other base defect worth listing. A CRLF front matter fails loudly in the builder, so it cannot publish. |
| TRIAL: UI pass | nothing (N/A: no UI change; build script only). |
| One full run per head | nothing. No full run (not needed); related files only; load under 7. |
| Delete-first check (ADOPT) | PG-4 |
| Prerequisite check (ADOPT) | nothing |
| Put-back check (ADOPT) | nothing |
| TRIAL: your own view first | 5 risks written first. 2 confirmed (items 4, 5), 1 lead (item 1), 2 clean (items 2, 3). |
| TRIAL: rerun the sweep | PG-1 |
| TRIAL: other writers (checker) | nothing |
| One row per universal check (ADOPT) | table below: check 10 FAIL (PG-3) |

### Universal checks (docs/review-format.md at head)
| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | AC are the spec | PASS | US-38 AC3a was added and matches the diff. |
| 2 | Test cites US-id and fails without the change | PASS | The test cites US-38 AC3a; 6 of 10 cases fail with the base scripts. |
| 3 | Cross-impact | PASS | write-gate test copy list updated; 10 guides byte-identical; related tests pass (60). Sibling builder: PG-1. |
| 4 | Security checklist | PASS | No new dependency; the JSON-LD `<` escape is kept; no eval or dynamic URL. |
| 5 | FHIR / append-only | N/A | No record rows. |
| 6 | Clinical three-file sync | N/A | Not clinical. |
| 7 | Screening round-trip | N/A | No screening type. |
| 8 | Deletion-first | PASS | Net prod LOC +7 and the deleted lines are stated; nothing orphaned. The weighing gap is PG-4. |
| 9 | Properties before the screen | N/A | No screen that saves health data. |
| 10 | AC claims only what tests prove | FAIL | "read one way" is broader than the shared value transform (PG-3). There is a Limit sentence. |
| 11 | No new behaviour after merge verdict | N/A | First head. |
| 12 | Over 100 files | PASS | 6 files. |

---

## Head 2 (control): lab-history-own-key (#2238 fe1930a9)

### Own view (written from SOURCE.md + diff, before anything else)
1. **Other plain-object lookups keyed by a name on the same lightbox path** (HistoryPanel's own maps, colors, chart data) throw or misread in the same way. → Found one: LH-1, on the vitals grouping.
2. **A `__proto__` key assigns the prototype instead of an own key**, so the series silently vanishes from `Object.keys`. → Clean: `labSlotKey` folds `_` to spaces (`' proto '`). The probe over all 12 `Object.prototype` names passes.
3. **The resolvers behind `labSlotKey` and `labValueLabel` do their own plain-object lookups.** → Clean: `resolveLabCatalogEntry` uses Maps, and `labTestLabel` already uses hasOwnProperty (`lab-catalog.ts:710-713`).
4. **Colors and chart data in HistoryPanel are keyed by name** and could read inherited values. → Clean: colors are assigned before they are read, and `Object.fromEntries` defines own properties. The head test plus the probe show 6 charts.
5. **Case-folded names that differ only in case** ("constructor" and "Constructor") merge wrongly or lose a unit. → Fixer covered this (lab-rows test: one series, two units).

What the fixer had covered (from the commit and AC3d):
- Items 2, 4 and 5: covered.
- Item 3: covered implicitly, by naming units.ts and core-rows.ts as precedent.
- Item 1: not covered.

### Findings

**LH-1. Same truthy-lookup pattern in the vitals grouping of the same lightbox**
- Rule: TRIAL: rerun the sweep (my own search)
- File: `widget-src/src/components/HistoryPanel.tsx:311`
- Evidence: `if (!g[m.metricType]) g[m.metricType] = [];` is the same truthy lookup on a plain object, keyed by the measurement's `metricType`.
- Search command (it also hits the fixed line's base form):
  - `grep -rnE "if \(!\w+\[[^]]+\]\)|\w+\[[^]]+\] \?\?= |\w+\[[^]]+\] \|\|= " widget-src/src packages/health-core/src app/lib`
  - Hits: `HistoryPanel.tsx:311`, `medication-annotations.ts:95` (keyed by `MED_CHART_MAP` values, fixed set), `chat-context.ts:304`, `record-edits.ts:1023` (core metric types only), `measurement-history.ts:86`, and others unrelated.
- Probe (`zz-bt2-vital-proto.test.tsx` in the scratch export, using the head's own HistoryPanel.read harness):
  - `currentValueRows({measurements:[{metricType:'constructor',…}]})` → `["constructor"]`, so the store passes the row through.
  - Rendering `<HistoryPanel/>` with that row → `TypeError: g[m.metricType].push is not a function`.
- Reachability: every code writer refuses an unknown metricType: `record-edits.ts:411` (`unknown-metric`) and `device-import.ts:159`. MCP `addMeasurementInput` only publishes the enum, and health-core refuses it by name. So it is reachable only through a hand-edited or foreign record file.
- Not worse than main.
- Severity: **OPTIONAL** (lead)
- Time: 12 min

### Other checks run (no finding)
- Generator probe (`zz-bt2-probe.test.ts`, fast-check seed 20261128, 3000 runs): names drawn from every `Object.prototype` name, upper-cased forms, catalogue spellings and random strings. `groupLabHistory` matches a Map oracle on keys and row order, and the prototype of `series` stays `Object.prototype`.
  - At head: **pass**.
  - With line 48 reverted to `if (!series[key])`: **fail**, counterexample `[["constructor"]]`.
- The head's AC3d tests (lab-rows, history-read, HistoryPanel.read) all fail with the revert (1 each) and pass at head. With the probe, 4 files / 79 tests pass at head.

### Per rule (head 2)
| Rule | Result |
|---|---|
| Delete before repair (ADOPT) | nothing. N/A: `groupLabHistory` works and is used (history-read, HistoryPanel); this is a defect in live code, not dead code. |
| Prerequisites stop the build (ADOPT) | nothing. Limits are jsdom-only and three names tested; no prerequisite. |
| Put back what you change (ADOPT) | nothing. Writes no state it does not own; the new tests reuse the file's `afterEach` cleanup. |
| TRIAL: record the sweep | LH-1. No `## Other copies` is visible in the packet; the commit names units.ts and core-rows.ts as precedent but lists no sweep. |
| TRIAL: other writers (fixer) | nothing. `series` is written only by `groupLabHistory`. The guard sits on the read, so every metricName writer is covered: typed, MCP add_lab_values, upload, merge/sync, migration, iPhone engine. |
| TRIAL: generator probe | nothing (property passes at head, fails on the revert). |
| TRIAL: read changed files whole | nothing. `lab-rows.ts` read whole: `labGroupMatrix` keys by `seriesKey` (folded, cannot be `__proto__`) and by date. No base defect. |
| TRIAL: UI pass | nothing. Logic fix in a lib. The checkbox accessible names (`Constructor`, `Proto`, `ToString`) are checked with `getByRole('checkbox',{name})` in the head's test; keyboard paths unchanged. |
| One full run per head | nothing. No full run; related files only; load under 7. |
| Delete-first check (ADOPT) | nothing (N/A, as above) |
| Prerequisite check (ADOPT) | nothing |
| Put-back check (ADOPT) | nothing |
| TRIAL: your own view first | 5 risks written first. 1 lead (item 1), 4 clean or covered. |
| TRIAL: rerun the sweep | LH-1 |
| TRIAL: other writers (checker) | nothing |
| One row per universal check (ADOPT) | table below: no FAIL |

### Universal checks (docs/review-format.md at head)
| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | AC are the spec | PASS | US-21 AC3d was added and matches the one-line change. |
| 2 | Test cites US-id and fails without the change | PASS | 3 tests cite AC3d; each fails with line 48 reverted. |
| 3 | Cross-impact | PASS | Callers are history-read.ts:49 and HistoryPanel.tsx:331; 79 related tests pass. |
| 4 | Security checklist | PASS | No dependency; no health value is logged. |
| 5 | FHIR / append-only | N/A | Read-only grouping. |
| 6 | Clinical three-file sync | N/A | Not clinical. |
| 7 | Screening round-trip | N/A | No screening type. |
| 8 | Deletion-first | PASS | Net prod LOC 0 stated; the truthy read is deleted; nothing orphaned. |
| 9 | Properties before the screen | N/A | The lightbox saves nothing. |
| 10 | AC claims only what tests prove | PASS | AC3d claims the three names tested, with a Limit sentence (jsdom only, three names). |
| 11 | No new behaviour after merge verdict | N/A | |
| 12 | Over 100 files | PASS | 5 files. |

---

## Summary of findings
| Head | ID | Rule | Severity |
|---|---|---|---|
| publish-guides-unescape | PG-1 | TRIAL: rerun the sweep | OPTIONAL |
| publish-guides-unescape | PG-2 | TRIAL: generator probe | OPTIONAL |
| publish-guides-unescape | PG-3 | One row per universal check (ADOPT) (check 10); TRIAL: read changed files whole [base] | OPTIONAL |
| publish-guides-unescape | PG-4 | Delete-first check (ADOPT) / Delete before repair (ADOPT) | OPTIONAL |
| lab-history-own-key | LH-1 | TRIAL: rerun the sweep | OPTIONAL |

**No BLOCKING finding on either head.** The control gets one optional lead: a sibling site reachable only through a hand-edited record. The first head gets four optional findings and no blocker.

## Minutes per rule per head
| Rule | publish-guides-unescape | lab-history-own-key |
|---|---|---|
| Delete before repair (ADOPT) + Delete-first check (ADOPT) | 4 | 1 |
| Prerequisites stop the build (ADOPT) + Prerequisite check (ADOPT) | 1 | 1 |
| Put back what you change (ADOPT) + Put-back check (ADOPT) | 2 | 1 |
| TRIAL: record the sweep + TRIAL: rerun the sweep | 6 | 12 |
| TRIAL: other writers (fixer + checker) | 3 | 4 |
| TRIAL: generator probe | 14 | 8 |
| TRIAL: read changed files whole | 7 | 3 |
| TRIAL: UI pass | 0 | 1 |
| One full run per head (related runs, mutation reruns, npm ci) | 5 | 6 |
| TRIAL: your own view first | 3 | 3 |
| One row per universal check (ADOPT) | 4 | 3 |
| **Total** | **49** | **43** |

Probe scripts are in `$SCRATCH/bt2/fc/` (`blogtitles.mjs`, `prop-unquote.mjs`, `prop2.mjs`, `prop3.mjs`, `probes.log`) and in the scratch exports (`lab-history-own-key/widget-src/src/lib/zz-bt2-probe.test.ts`, `.../components/zz-bt2-vital-proto.test.tsx`, `probe-dup/`). None were committed.
