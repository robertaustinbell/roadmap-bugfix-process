# bt-ember: Arm A (candidate rules), search-abbrev-own-key

Head: 7946d949f8b218bc048e7f6744a7a3b2f489ead9. Base: 738284d4c (given).
Diff: 3 files, +19 −2. `app/lib/search-knowledge.ts:127` (one line), `docs/user-stories.md` (AC1a and the Tests line), `tools/search-knowledge.test.ts:82-96` (one new test).
Load at start: 8.79 (1-min). Only the related file was run. No full suite.

## Own view (written from the bug report and diff only, before the rules were applied)

1. **Other prototype lookups in the same path.** The search core, the MCP knowledge server or the CLI may index a plain object with user text somewhere else. *Fixer covered it in part:* the commit says the stop word and unit lists are already Sets. My sweep found no other copies (see below).
2. **`Object.hasOwn` support.** It needs ES2022. *Fine:* `tsconfig.json` has lib and target ES2022, the runtime is Node 22, `tsc --noEmit` shows no errors in search-knowledge, and `product-events.server.ts:257` already uses it.
3. **The test might pass without the fix.** *Covered:* I put back `abbreviations[w] ?` in scratch and the new test fails with `AssertionError: expected [ { handle: 'kidney-function', …(4) } ] to deeply equal []` (1 failed, 34 passed). With the fix restored: 35 passed.
4. **The shipped-index check is tied to today's content.** `search(buildIndex(loadBlogIndex()), 'constructor', 8)).toEqual([])` (test line 94) starts failing once any real entry uses the word "constructor". *The fixer saw this:* the AC1a Limit says "The shipped-index check assumes no entry contains the word `constructor`." → O1.
5. **AC over-claim for the other prototype names.** The tokenizer lower-cases words and keeps only `[a-z0-9']`, so `toString` becomes `tostring` and `__proto__` becomes `proto`. Neither is a prototype key. On base, only `constructor` could ever reach `Object.prototype`. The loop over `Object.getOwnPropertyNames(Object.prototype)` therefore only really tests `constructor`; the other names pass on base too. AC1a does not claim they were broken before, only that they don't expand, and that is true by construction. Not a finding under check 10.

## Rules applied

| Rule | Result | Evidence |
|---|---|---|
| Delete before repair / Delete-first check (ADOPT) | N/A | The code is live and used: the 30-key abbreviation expansion works (`htn` → hypertension, test line 95). This repairs one wrong lookup. It is not dead code. The commit still says "Net prod-LOC: 0 … Nothing else was deletable". |
| Prerequisites stop the build / Prerequisite check (ADOPT) | PASS | The AC1a Limit names test scope only ("checks only the result after the change…"). It does not depend on another PR or rule landing first. No PREREQ.md needed. |
| Put back what you change / Put-back check (ADOPT) | N/A | A pure function. It writes no overflow, focus, listener, timer, storage or global state. |
| TRIAL: record/rerun the sweep | PASS (own sweep); fixer's `## Other copies` **not visible** | The fixer's NOTES.md and edges.md are not in the head tree (they live in pipeline folders, which this blind run may not read), so I could not rerun their commands. My commands: `grep -rnE "abbreviations\[" app tools` → only `app/lib/search-knowledge.ts:127` (the fixed line, so the search is valid). A bracket-lookup sweep over `app/lib/mcp-knowledge.server.ts`, `tools/search-knowledge.ts`, `tools/search-knowledge-eval.ts` and `app/routes/mcp*.ts` → only numeric array indexes (`argv[i]`, `bodies[i]`) and test files. `byHandle` is a `Map` (`mcp-knowledge.server.ts:215`). `VARIANTS[...]` is only used with a literal key (`search-knowledge.ts:78`). No unlisted hit. |
| TRIAL: other writers | N/A | `abbreviations` is a static JSON import (`search-knowledge.ts:7,44`). Nothing writes it at runtime: no import, sync, migration, iPhone engine or chat path. |
| TRIAL: generator probe | Done by the adversary | fast-check is not in deps, so I used a seeded LCG property in a scratch test (seed 20261129, about 3,000 random `[a-z0-9']` words plus every `Object.prototype` name, lower-case and as is, plus `constructor's`, `Constructor` and `CONSTRUCTOR`). Index = one entry per expansion word and per word of each prototype value's source text (title+summary only). Property: a word that is not an own key and not a corpus token finds nothing, and `htn <word>` finds the same handles as `htn`. Every own key finds ≥1 entry. **Head: 1 passed. Fix reverted: fails at `constructor`.** |
| TRIAL: read changed files whole | Done | Read all of `app/lib/search-knowledge.ts` (175 lines). Base defects [base]: none worth listing. |
| TRIAL: UI pass | N/A | No UI. |
| One full run per head | PASS (adversary side) | Only `tools/search-knowledge.test.ts` was run: 35/35 at head, which matches the doc's new "35" count. |
| TRIAL: own view first | Done | See above. Fixer notes were not readable, so "covered" is judged from the commit messages and the diff. |

## Findings

- **O1 · OPTIONAL · ~5 min.** Rule: none (own view 4). `tools/search-knowledge.test.ts:94`: `expect(search(buildIndex(loadBlogIndex()), 'constructor', 8)).toEqual([]);` ties a regression test to library content, so a future article that uses the word "constructor" will fail this test for no code reason. The Limit already states the assumption. A sturdier assertion would be that every shipped hit for `constructor` contains the token `constructor`, which tests the same bug and survives content changes.

No BLOCKING findings.

## Universal checks (docs/review-format.md, upstream/main)

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | ACs are the spec | PASS | The new US-41 AC1a covers exactly this behaviour. The diff matches AC1 ("30 entries" expand) and does not contradict any other US-41 AC. |
| 2 | Test cites US-id, exercises behaviour | PASS | "US-41 AC1a: a built-in object name…". It fails with the fix reverted (kidney-function hit). |
| 3 | Cross-impact | PASS | `queryTerms` is private and feeds `search` and `bestSection`. Callers are `mcp-knowledge.server.ts:18`, `tools/search-knowledge.ts:22` and `tools/search-knowledge-eval.ts:29`. Behaviour changes only for `constructor`. The 35 tests pass. |
| 4 | Security checklist | PASS | No new dependency, no eval or HTML, no telemetry change. |
| 5 | FHIR / append-only | N/A | No health data rows. |
| 6 | Clinical three-file sync | N/A | No thresholds, formulas or suggestion rules. |
| 7 | Screening round-trip | N/A | No screening type. |
| 8 | Deletion-first | PASS | The commit a087ad22b says "Net prod-LOC: 0 … Deleted: the plain truthy lookup". Nothing is orphaned. |
| 9 | Properties before the screen | N/A | No screen. |
| 10 | AC claims only what tests prove, with a Limit | PASS | Each AC1a sentence maps to an assertion (lines 87-95). A Limit sentence is present. The "11 before" claim was removed (4cf028083). |
| 11 | No new behaviour after a merge verdict | PASS | The two later commits are docs only (the code and test lines are unchanged since a087ad22b). |
| 12 | Over 100 files | PASS | 3 files. |

## Minutes
About 25 min total: diff and reading 6, sweep 4, test and mutation 5, probe 7, write-up 3.

Scratch `$SCRATCH/fc29-bt-ember` has been deleted.
