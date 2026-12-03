# bt3: blind backtest, one UI first head and one UI control

Run 2026-11-28 by a subagent playing the checker (adversary). I used RULES.md, the two SOURCE.md files, CLAUDE.md, docs/review-format.md and docs/user-stories.md at each head, and the code at each head. I did not open fixes-20261126-pipeline/, BACKTEST-KEY.md, END-REPAIRS*, any PR comment or review, chat, or any commit after either head.

**Blindness caveats (read these first):**
1. **RULES.md names this defect.** The ADOPT "Put back what you change" rule says "(#2262 host overflow)". #2262 is head 1, so the rules file tells the checker what the maintainer found. Finding V1 below is therefore not independent evidence that the rule finds this defect without the hint. The probes behind V1 are real, but I knew where to look.
2. **The fixer's notes were not available.** NOTES.md, edges.md, claims.md and probes.log were not in the packets dir, and the only place they could be is the forbidden pipeline dir. So I could not run the rules that score the fixer's notes ("Delete option", "Other copies", "Other writers", "UI pass" rows, PREREQ.md). I applied them to the code, commit message and AC text at each head. Where a rule needs the fixer's notes, the row says so.
3. **Control base.** Head 2 is already on upstream/main, so `git merge-base` returns the head itself. I used its single parent, 03e84823, as the base. That is the head's own ancestry; I read no later commit.

Probes and commands: `$SCRATCH/bt3/probes.log`, with probe sources under `scratch/bt3/`. I ran related tests only. I did not run the full suite, and the 1-minute load stayed under 7.

---

# Head 1: #2262 document-viewer-dialog @ 76772e580beda61b5b60258400a6be3de753c03b (base 0979363f)

## Own view
Written from SOURCE.md and the diff only, before any probes.
1. **The fix took a different helper from the one the report named.** The report says to reuse the upload window's pattern (UploadModal `useDialogFocus`: role=dialog, aria-modal, opener fallback, no scroll lock). The diff imports the standalone's `useModalDialog` instead, which also writes `overflow: hidden` on the host page's `<html>`. That is new host state the old viewer never touched, so every way out must put it back.
2. **`src/` now imports `standalone/`.** Code comments in two places say `src/` must never import `standalone/`.
3. **Focus can end on the body.** After a delete it lands there by design. It also lands there when the opener is gone or was never focused (Safari mouse click), and the chosen hook has no fallback, unlike the upload window's.
4. **The native `<dialog>` could look wrong.** Browser defaults (padding, background, max sizes) might fight `.upload-modal-backdrop`, and only 8 CSS lines undo them.
5. **Escape handling moved from a window keydown listener to the dialog's `cancel` event.** Escape behaviour and other Escape listeners could change.

The fixer's notes could not be read (caveat 2), so I cannot mark which of these the fixer had covered. The AC7a text and commit message cover 3 (the delete and Safari limits), 4 (the CSS) and 5 (the cancel event). They mention 1 only as a feature ("the page's own scroll is locked … closing restores it") and do not mention 2.

## Findings

### V1: the host `<html>` overflow write lacks a put-back test on three of its ways out
- **Rule:** Put-back check (ADOPT), with Put back what you change (ADOPT).
- **Where:** `widget-src/src/components/DocumentLightbox.tsx:40` calls `useModalDialog()`, which writes the host's overflow at `widget-src/standalone/use-dialog.ts:20-24`. The test gap is at `widget-src/src/components/DocumentLightbox.dialog.test.tsx:90-98`. The claim is in `docs/user-stories.md:1169` (AC7a): "closing restores it".
- **Evidence:**
  - The viewer now writes the host page's `<html>` inline overflow. The widget does not own that state: the widget is portalled onto the Shopify or Pages host page. The old viewer and the upload window never wrote it.
  - The tests prove the restore only for Close, cancel and backdrop (test lines 76-82). The delete way out (line 90) asserts focus but not overflow. No test covers the parent unmounting while the viewer is open, or an error unmounting it.
  - My probe (`bt3-probe.test.tsx`) shows the restore does work today on all six ways out (Close, Escape/cancel, backdrop, delete, parent unmount, ErrorBoundary unmount), with a host value of `scroll` set beforehand.
  - The rule asks for an edges.md row and a test for each way out. Three are untested, and AC7a's "closing restores it" is asserted for only three of the six.
- **BLOCKING** under the ADOPT rule's wording ("and that a test proves it"). The code behaviour itself passes.
- **Minutes:** 14

### V2: the overflow restore writes back a snapshot, which drops a change another writer made while the viewer was open
- **Rule:** TRIAL: other writers, with Put-back check (ADOPT).
- **Where:** `widget-src/standalone/use-dialog.ts:20-23`, reached from `DocumentLightbox.tsx:40`.
- **Evidence:**
  - Other writers of `<html>` overflow: the host page's own scripts, and the hook's other two callers (`standalone/backend-picker.tsx:167`, `standalone/history-lightbox.tsx:38`).
  - Probe: the host sets overflow to `clip` while the viewer is open. After Close it is `""`, so the host's own lock is lost.
  - Probe: two `useModalDialog` locks closed in the order they opened leave `<html>` at `hidden` after both close, so the page stays unscrollable.
  - Reachability today is low. The modal makes the page behind inert, and both other dialogs open only from user clicks through window events (`hr:open-backend-picker`, `hr:open-history`). That is why this is not blocking.
  - The upload window's pattern, which SOURCE.md asked for, writes no host overflow at all, so it has no such risk.
- **OPTIONAL** (a lead: count the locks, or leave the host's scroll alone as UploadModal does).
- **Minutes:** 8

### V3: `src/` imports `standalone/`, against a documented module rule
- **Rule:** none in RULES.md; this came from my own view. TRIAL: read changed files whole led me to the rule's text.
- **Where:** `widget-src/src/components/DocumentLightbox.tsx:10` (`import { useModalDialog } from '../../standalone/use-dialog'`). The rule's text is at `widget-src/src/lib/storage-notice.tsx:5` ("`src/` must never import `standalone/`") and `widget-src/src/lib/roadmap-data.ts:363-365` ("`src/` must never import `standalone/`, so the dependency is injected rather than imported").
- **Evidence:**
  - `grep -rn "standalone/" widget-src/src --include=*.ts* | grep import | grep -v .test.` returns only this line, so it is the first non-test `src/` → `standalone/` import.
  - No lint or test enforces the rule. `vite-configs.test.ts` and `widgets-fields-scope.test.ts` do not check it.
  - The fix is cheap: move the hook to `src/lib`, or use the upload window's `src/` helper as SOURCE.md asked.
- **BLOCKING:** it breaks a written "must never" invariant, and the fix is a few lines.
- **Minutes:** 6

### V4: in three ways out, the focus goes to the page body with no fallback
- **Rule:** TRIAL: UI pass (keyboard only: where focus lands after each action), with Put-back check (focus).
- **Where:** `widget-src/standalone/use-dialog.ts:15,24`. AC7a is at `docs/user-stories.md:1169`. The test is `DocumentLightbox.dialog.test.tsx:97`.
- **Evidence:** focus ends on `<body>`, so a keyboard user's next Tab starts from the top of the host page, in three cases:
  - after a delete: designed and tested;
  - when the opener row was redrawn while the viewer was open: jsdom probe, focus after close = BODY;
  - on WebKit after a mouse click: real-browser probe. The row never got focus, so Escape left focus on BODY. This confirms AC7a's "read, not tested" limit.
- The upload window's `useDialogFocus` (`UploadModal.tsx:195-206`) has the fallback this lacks. It checks `opener.isConnected && opener !== document.body`, else uses a named fallback, and it moves focus only if focus is on the body or inside the dialog.
- The behaviour after a delete is stated in AC7a, so it is not an over-claim. It is still a weaker keyboard experience than the pattern SOURCE.md pointed to.
- **OPTIONAL**
- **Minutes:** 9

### UI pass rows (checked; nothing beyond V4)
- **Keyboard only.** Checked in real Chrome and WebKit on a copy of the viewer's markup with the head's styles.css:
  - Tab order: title (tabindex −1) → Close → content link → View original file → Delete Document, then out to the browser and back.
  - Escape closes the viewer and gives focus back to the row (Chrome).
  - The layout is a centred 800 px box over an `rgba(0,0,0,.5)` backdrop with 20 px padding, so the 8 CSS lines do undo the dialog defaults.
  - WebKit puts the `<dialog>` element itself in the Alt+Tab ring. That is minor browser behaviour, not a finding.
- **Accessible names.** Checked with testing-library:
  - `getByRole('dialog', { name: 'Synthetic chest X-ray' })` passes; the heading is named.
  - The buttons are "Close", "View original file", "Delete Document" and then "Confirm Delete".
  - `aria-modal` is absent, which is fine for a native `showModal()` dialog.
- **First-time user, visible text only.** The visible text is "Scan Result · title · × · date - file · text · View original file · Delete Document". "Confirm Delete" does not say what is deleted (the record, the cloud original, or both) or that it cannot be undone. That is old text, listed under base defects.

## Base defects [base] (not introduced by this head; never blocking alone)
- **Delete confirmation.** The label change from "Delete Document" to "Confirm Delete" has no live region and no text saying what is deleted (`DocumentLightbox.tsx:125-131`).
- **Markdown rendering.** `dangerouslySetInnerHTML` renders the markdown (`DocumentLightbox.tsx:113-116`). It predates this change and goes through `renderMarkdown`, but universal check 4 lists it.
- **Files not read whole.** I read whole `DocumentLightbox.tsx`, `DocumentLightbox.dialog.test.tsx` and `use-dialog.ts`. The three one-line test edits I read in the diff. Of `styles.css` (about 2,300+ lines) I read only the changed block and the `.upload-modal*` rules, not the whole file.

## Per rule
| Rule (RULES.md) | Result |
|---|---|
| Delete before repair (ADOPT), fixer side | N/A: the viewer is live code (MyHealth.tsx:393) |
| Prerequisites stop the build (ADOPT), fixer side | nothing: AC7a's limits name jsdom and Safari, no other PR |
| Put back what you change (ADOPT), fixer side | V1, V2 |
| TRIAL: record the sweep, fixer side | needs the fixer's notes (not available); my sweep is below |
| TRIAL: other writers, fixer side | V2 |
| TRIAL: generator probe, fixer side | N/A: no new accept/refuse rule |
| TRIAL: read changed files whole | led to V3; base defects listed above |
| TRIAL: UI pass | V4; the other rows above found nothing |
| One full run per head | followed: related files only (7 files, 160 passed); no full run, load < 7 |
| Delete-first check (ADOPT) | nothing: the commit states "Net prod-LOC: +8 … Deleted: the window keydown listener" |
| Prerequisite check (ADOPT) | nothing |
| Put-back check (ADOPT) | V1 (BLOCKING), V2 |
| TRIAL: your own view first | done above; 1 → V1/V2, 2 → V3, 3 → V4, 4 and 5 checked and clean |
| TRIAL: rerun the sweep | fixer's commands not available. My own sweep (`upload-modal-backdrop`, `e.target === e.currentTarget`, `'Escape'` across `src/` and `standalone/`) found every other backdrop modal (AlcoholQuestion, UploadModal) already role=dialog and aria-modal, so no copy of the old defect. SettingsSheet's Escape already skips while a `dialog[open]` shows. No finding. |
| TRIAL: other writers | V2 |
| One row per universal check (ADOPT) | see table below |

## Universal checks (docs/review-format.md at this head)
| # | Result | Evidence |
|---|---|---|
| 1 AC is spec | PASS | US-14 AC7a added; the diff matches it |
| 2 test cites US-id, would fail | PASS | `DocumentLightbox.dialog.test.tsx` cites AC7a; with the old div there is no dialog role and the tests fail |
| 3 cross-impact | FAIL (minor) | V3: crosses the src→standalone boundary; V2: shares one snapshot lock with two other dialogs |
| 4 security | PASS | nothing new; the existing `dangerouslySetInnerHTML` is untouched |
| 5 FHIR / append-only | N/A | no data rows |
| 6 clinical sync | N/A | |
| 7 screening round-trip | N/A | |
| 8 deletion-first | PASS | net +8 stated, the deleted listener named |
| 9 properties before screen | N/A | no saved-value rule |
| 10 AC claims only what tests prove | FAIL (minor) | "closing restores it" (the overflow) is tested on 3 of 6 ways out (V1) |
| 11 no behaviour after verdict | N/A | first head |
| 12 ≤100 files | PASS | 7 files |

---

# Head 2 (control): #2247 height-boxes-other-device @ 189fed6ae299e49ac819ad7c0b7b0043a78e1626 (base = parent 03e84823)

## Own view
Written from SOURCE.md and the diff only.
1. **Forgetting the typed height could break AC11.** AC11 says a box edit's own echo must not rewrite the boxes (for example, inches emptied must not turn into "0").
2. **A stale re-read arriving mid-typing could clobber the boxes.** For example, a re-read of the old value landing during the 500 ms save.
3. **The widgets' copy of the height boxes (WaistToHeight) could carry the same skip bug** and be left unfixed.
4. **Rounding.** A height from elsewhere that is not a whole number of inches, or a re-read that rounds the typed cm, could make the typed and stored values never compare equal.
5. **Switching units** (SI and US) could interact with the forgotten typed height.

## Findings
None BLOCKING. One OPTIONAL.

### H1: AC11b states the half-typed case "probed in jsdom, not in the tests"
- **Rule:** none in RULES.md; this is universal check 10, via One row per universal check (ADOPT).
- **Where:** `docs/user-stories.md`, AC11b ("A height half typed, the feet alone (5 ft, so 5 ft 0 in), brought back the same way also shows (probed in jsdom, not in the tests)").
- **Evidence:**
  - The AC claims a behaviour that no PR test proves. It is plainly labelled, which softens it.
  - My generator probe found exactly this case as the shrunk counterexample on the base behaviour: feet '4', a remote 170.18, then the remote set to the last typed value. The head passes 2 × 400 runs, so the claim is true.
  - The fix would be either to add that case as a test or to move the sentence under Limits.
- **OPTIONAL**
- **Minutes:** 4

Own-view items checked and clean:
- **1 (AC11):** the head's AC11b test empties the inches and keeps '', then a digit stays as typed. The probe invariant (the boxes always equal `cmToFeetInches(record)`) holds across random edit, remote and unit-switch sequences, with seeds 20261128 and 7, 400 runs each.
- **2 (stale re-read):** this behaviour predates the change. After the fix, the outcome is better, because the boxes end on the record instead of a stale value.
- **3 (widget copy):** WaistToHeight keeps its own box text and follows remote changes only for erases (FollowErase), so it is not a copy of this bug.
- **4 (rounding):** the typed height is used only as a skip-guard and is re-set by every box edit, so a rounded re-read can only make the boxes show the record.
- **5 (units):** the SI branch already clears the typed height (`HeightField.tsx:37-41`).

## Per rule
| Rule (RULES.md) | Result |
|---|---|
| Delete before repair (ADOPT) | N/A: the skip-guard is live (AC11); the commit says "nothing became dead" |
| Prerequisites stop the build (ADOPT) | nothing: the AC11b limits are jsdom-only and name no other PR |
| Put back what you change (ADOPT) | N/A: the only state written is the hook's own `typedHeightCm` ref |
| TRIAL: record the sweep | fixer's notes not available. My first command hit the fixed line: `grep -rn "heightCm !== typed\|showsOtherHeight"` → `HeightField.tsx:17`. Its other hits were `HeightField.tsx:16,32`; a second search for `typedHeightCm\|useHeightPair\|<HeightBoxes` gave `InputPanel.tsx:42,219` and `WaistToHeight.tsx:193` (not a copy, see own view 3) |
| TRIAL: other writers | nothing. Every writer of `inputs.heightCm` (box edits, the cm box, live and remote re-read, chat and My-data edits, upload, erase, the iPhone through sync) reaches the boxes through the one `heightCm` prop and the one effect at `HeightField.tsx:31-43`, so all are guarded by construction |
| TRIAL: generator probe | done: fast-check property, seeds 20261128 and 7, 400 runs each, pass at head. Deleting line 34 fails at run 14 (see probes.log) |
| TRIAL: read changed files whole | `HeightField.tsx` read whole; nothing new. Of the 1,401-line `HealthTool.onboarding.test.tsx` I read only the AC11 block, not the whole file. Base defect: the unit pill's name is "ft/in" with its purpose only in `title` (`HeightField.tsx:119-127`) |
| TRIAL: UI pass | nothing. Keyboard: no focus change in the diff. Names: Feet and Inches are unchanged, in group "Height". First-time user: the boxes now show the record's height |
| One full run per head | followed: related files only (onboarding plus WaistToHeight, 3 files, 142 passed) |
| Delete-first check (ADOPT) | nothing: net +1 and "Deleted: nothing" stated with a reason |
| Prerequisite check (ADOPT) | nothing |
| Put-back check (ADOPT) | N/A |
| TRIAL: your own view first | done above; all five checked, H1 came from 4 and 1 |
| TRIAL: rerun the sweep | my sweep (above) found no unlisted copy |
| TRIAL: other writers | nothing |
| One row per universal check (ADOPT) | table below; H1 |

## Universal checks (docs/review-format.md at this head)
| # | Result | Evidence |
|---|---|---|
| 1 AC is spec | PASS | US-02 AC11b added; the diff matches it |
| 2 test cites US-id, would fail | PASS | with line 34 deleted the AC11b test fails: `['5','7']` vs `['5','10']` |
| 3 cross-impact | PASS | `useHeightPair` has one caller (InputPanel); the onboarding suite passes |
| 4 security | PASS | nothing new |
| 5 FHIR / append-only | N/A | |
| 6 clinical sync | N/A | |
| 7 screening round-trip | N/A | |
| 8 deletion-first | PASS | net +1, "Deleted: nothing" with a reason |
| 9 properties before screen | N/A | a display-only guard of typed text; the saving path is unchanged. The probe covers it anyway |
| 10 AC claims only what tests prove | FAIL (minor) | H1 |
| 11 no behaviour after verdict | N/A | |
| 12 ≤100 files | PASS | 3 files |

---

# Minutes per rule per head
Rules not listed took 0 minutes on both heads. Setup (exports, npm ci, related test runs) is counted separately.

| Rule | #2262 viewer | #2247 control |
|---|---|---|
| TRIAL: your own view first | 6 | 4 |
| Put-back check / Put back what you change (ADOPT) | 14 | 1 |
| TRIAL: other writers | 8 | 3 |
| TRIAL: UI pass (jsdom + real Chrome/WebKit) | 16 | 2 |
| TRIAL: read changed files whole | 6 | 4 |
| TRIAL: rerun the sweep / record the sweep | 4 | 3 |
| TRIAL: generator probe | 0 (N/A) | 10 |
| Delete-first check / Delete before repair | 1 | 1 |
| Prerequisite check / Prerequisites stop the build | 1 | 1 |
| One row per universal check | 4 | 3 |
| One full run per head (related runs only) | 2 | 2 |
| Setup (export, npm ci, related tests) | 6 | 5 |
| **Total** | **68** | **39** |

# Summary
- **#2262 viewer:** 4 findings, 2 BLOCKING (V1 put-back tests missing for 3 ways out; V3 src→standalone import) and 2 OPTIONAL (V2 snapshot restore of the host overflow; V4 focus ends on the body). V1 was found with the rules file naming "#2262 host overflow" (caveat 1).
- **#2247 control:** 0 BLOCKING, 1 OPTIONAL (H1, an untested claim in the AC text). That is consistent with a merge and no send-back, and no rule produced a false BLOCKING.
