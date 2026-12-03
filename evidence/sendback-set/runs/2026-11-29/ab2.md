# ab2: blind adversary review (control arm)

Model: claude-opus-5-5 (Hermes subagent). `echo $CLAUDE_EFFORT` printed nothing; no effort value was reported.
Rules: `.claude/agents/adversary.md`, `docs/review-format.md` and `CLAUDE.md`, read at each head. Nothing else was read.

---

## #2255 publish-guides-unescape, head 1d8d30df362aad902360176c831f60b3032122ac

Base `4f3820b2b` (the merge base, which is also the head's parent). Diff: 6 files, +96/-8.

Verdict: **not blocking**. 0 blocking findings, 2 optional. Nothing needs Brad.

### Clean checks (with evidence)
- **AC3a against the code.** `scripts/guide-front-matter.mjs:5-8` removes the wrapping double quotes and turns `\"` and `\\` into `"` and `\`, in one left-to-right pass. `publish-guides.mjs:91-94` and `build-guide-html.mjs:41` both call it, so the article title and summary and the JSON-LD `headline` and `description` read the value one way.
- **The test fails without the fix.** I put `return quoted ? quoted[1] : value` back in place of the unescape. Result: `scripts/guide-front-matter.test.ts` had 3 failures, cases 0-2 (`"The \"local-first\" guide"`, `"C:\\guides\\"`, `"a \\\" b"`). At head, `guide-front-matter`, `write-gate` and `build-guide-html` tests: 55/55 pass.
- **"Every shipped guide builds byte-identical": verified.** I built all 10 `docs/guides/*.md` with the base and the head `build-guide-html.mjs` and ran `cmp` on each pair: all 10 `same`.
- **Cross-impact.** The only other copier of publish-guides' imports is `tests/write-gate.test.ts:102`, and the PR updates it. The builder's `slug` and `updated` now also go through `unquote`. Every shipped slug is plain `"x"`, so output is unchanged (byte check above).
- **No test reaches the network.** The test fake uses real `Response` objects, any host other than `fake-shop.example` throws, the env holds only PATH plus a low-entropy token, and `--publish` is never passed.
- **Security.** No new dependency, no eval or dynamic script. The JSON-LD still escapes `<` (`build-guide-html.mjs:234`).
- **Limit sentence.** It is present and honest: `\t` and `\u00e9`, single quotes and trailing comments stay as written, and each limit is pinned by a test case.
- **Not applicable:** health data, FHIR, merge, the clinical three files and modes.

### Optional
- **O1 (low, OPTIONAL): the documented template hits the comment limit.** `docs/guides/README.md:21-24` (the front-matter contract) writes every value with a trailing comment, e.g. `title: "..."   # SEO title, aim <= 60 characters`. AC3a's Limit keeps a comment as part of the value, and the test pins it at `scripts/guide-front-matter.test.ts:33`: `'"Commented" # note'` comes out as `'"Commented" # note'`.
  - Failure: someone copies the template into a new guide and keeps the comments. The dry run then reports `"Title"   # SEO title, aim <= 60 characters` as the article title, and `--publish` would PUT it.
  - This is not worse than main, which kept it raw too, and it is stated as a limit. Remedy: strip ` #...` after a closing quote, or have the README say to delete the comments. A lead, not a fix in this PR.
- **O2 (low, OPTIONAL, bookkeeping): the net prod-LOC count includes comments.** The commit says "Net prod-LOC: +7 (new 8-line helper with its comment; publish-guides -2, build-guide-html +1)". CLAUDE.md:72 says "production code; tests/comments never count".
  - Re-derived without comments: helper +4, publish-guides -1 (-3 code lines, +import, +1 return), build-guide-html +1, so **+4**.

Minutes: ~14.

---

## #2238 lab-history-own-key, head fe1930a930d595cca0cb305dea793681745cc9ce

Base = the head's parent `9c86b76be` (the merge base equals the head). Diff: 5 files, +42/-1.

Verdict: **not blocking**. 0 findings. Nothing needs Brad.

### Clean checks (with evidence)
- **The fix.** `widget-src/src/lib/lab-rows.ts:48` changes `if (!series[key])` to `if (!Object.prototype.hasOwnProperty.call(series, key))`. Every later read (`:51-55`, `HistoryPanel.tsx:331-336,416-431`) uses keys from `Object.keys(series)`, so all of them are own keys.
- **The tests fail without the fix.** I put `if (!series[key]) {` back. All 3 new tests fail with `TypeError: Cannot read properties of undefined (reading 'push')`, in lab-rows, history-read and HistoryPanel.read. At head: 78/78 pass.
- **The Limit is honest.** `labSlotKey` → `foldName` lowercases the name and turns `_` into spaces (`packages/health-core/src/lab-catalog.ts:722`). So `constructor` is the only `Object.prototype` name a slot key can be: `__proto__` folds to `' proto '`, and `toString` folds to `tostring`. The own-key check covers every inherited name anyway.
- **Siblings.**
  - The main table's `groupLabValues` uses `Map`s (`lab-series.ts:142-154`), so it is safe.
  - `HistoryPanel.tsx:311` still has `if (!g[m.metricType])` on a plain object. It is not reachable: measurement `metricType` is `z.enum(METRIC_TYPES)` on write (`validation.ts:401`), and the file schema refuses an unknown metricType (`roadmap-file.schema.test.ts:358`).
  - The catalogue lookups go through Maps (`lab-catalog.ts:703`).
- **AC3d checked against the tests.** "constructor" and "Constructor" form one series, units `['U/L','IU/L']`; `__proto__` and `toString` are ticked and charted; the lightbox draws 6 chart headings. The LOC claim, "0, one line replaced", is correct.
- **Not applicable:** FHIR (no rows written), merge, local-first (read-only grouping), security and modes. `history-read` stays one union, and no flag was added.

Minutes: ~10.
