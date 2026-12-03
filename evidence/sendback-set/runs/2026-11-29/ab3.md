# ab3: blind adversarial review, control arm

Model: claude-opus-5-5. `echo $CLAUDE_EFFORT` printed nothing (empty), so the effort the harness applied is unknown.
Rule set: `.claude/agents/adversary.md`, `docs/review-format.md` and `CLAUDE.md` at each head (byte-identical at both heads). No other rules read.

---

## Head 1: #2262 document-viewer-dialog, 76772e580beda61b5b60258400a6be3de753c03b

Base 0979363fe1021f0f4012d3e190c2b4c87d9b89e7 (merge-base). Diff: `git diff base...head`, 7 files.

**Verdict: not blocking. 2 findings, both low and OPTIONAL. Nothing needs Brad.**

### Optional

**R1 (low, OPTIONAL): `src/` now imports `standalone/`, which two documented boundaries forbid.**
- File: `widget-src/src/components/DocumentLightbox.tsx:10` `import { useModalDialog } from '../../standalone/use-dialog';`
- Evidence: `widget-src/src/lib/storage-notice.tsx:5` says "`src/` must never import `standalone/`". `widget-src/src/lib/roadmap-data.ts:363-364` says "`src/` must never import `standalone/`, so the dependency is injected rather than imported". A grep of non-test files under `widget-src/src` finds this as the only production import from `standalone/`. Others appear only in tests.
- Scenario: none breaks today. `use-dialog.ts` imports only React, and both builds that ship the viewer already bundle `standalone/` (`vite.config.shopify-prod.ts:49` takes `standalone/app.tsx` as input). So this is not a correctness defect. But the next `src/` entry that pulls in `MyHealth` gets a dependency the boundary says cannot exist. The bug report also asked the PR to reuse the upload window's helper (`UploadModal.tsx:195` `useDialogFocus`).
- Remedy: move `use-dialog.ts` into `src/lib/`, with `standalone/` importing it from there, or say in the commit why the boundary no longer holds.

**R2 (low, OPTIONAL): `styles.css` is over 500 lines and still grows.**
- File: `widget-src/src/styles.css:2324-2330` (+8 lines; 5953 → 5961 lines).
- Evidence: `CLAUDE.md:68`: "a file over 500 never grows (split it first)". The stated net prod-LOC (+8: 18 added, 10 deleted) re-derives correctly from `git diff --numstat`, but the commit does not mention the budget. It is not clear whether the rule covers CSS ("Production code" plus "no explicit `any` in TypeScript"), so this is bookkeeping only.

### Checks that came back clean
- **AC check:** US-14 AC7a was added (`docs/user-stories.md:1169`), and the diff meets each clause:
  - `<dialog>` + `showModal` via `useModalDialog`
  - `aria-labelledby` set to the title's `useId`
  - `data-initial-focus` on the h3
  - `onCancel` calls preventDefault, then onClose
  - backdrop click checks `target === currentTarget`
  - scroll lock and focus return come from the hook
- **Callers:** the only caller, `MyHealth.tsx:393`, opens the viewer from `<button>` rows, so the opener capture is real.
- **Limit sentences:** present for the jsdom stub and the Safari mouse-click opener.
- **Tests:**
  - At the head, `DocumentLightbox.dialog.test.tsx`, `.on-screen.test.tsx` and `DocumentLightbox.test.tsx` pass (28/28).
  - With the base `DocumentLightbox.tsx` swapped in, the new file fails 7 of 8. The delete/body-focus case passes on the base too; it guards the stated regression, so this is expected.
- **Cross-impact:**
  - Every test that opens the viewer has a `showModal` stub: `HealthTool.onboarding` (added here), and `record-text-attributes` and `delete-reachable` (already had one).
  - `SettingsSheet.tsx:34` already skips its Escape while `dialog[open]` exists, so Escape on the viewer no longer also closes the sheet. That is an improvement.
  - The removed window keydown listener has no other dependent.
- **Real Chromium probe** (headless shell 1254, using the PR's CSS rules):
  - The dialog covers the viewport at 1280×800 and 390×844, with padding 20px and margin 0, and keeps the class's rgba backdrop.
  - A point outside the box hits the dialog, so backdrop click closes it; the centre hits the box.
  - The non-passive "View original" download (`<a download>` appended to `<body>`, outside the modal) still downloads while `showModal` is active, so the inert page does not break US-14 AC3/AC14 in Chromium.
  - WebKit could not be probed: the installed builds do not match this Playwright's protocol.
- **Browser floor:** `<dialog>` needs Safari 15.4, below the AC41 16.4 floor.
- **Not touched:** local-first, FHIR, merge, three-file clinical sync, screening round-trip, endpoints, CORS and HMAC. The `dangerouslySetInnerHTML` at `:115` predates the PR and is not changed.
- **Modes:** no new mode boolean, ref or timer. The hook's `opener` is a one-time capture, not a mode.

Minutes spent: ~32 (including probes and test runs).

---

## Head 2: #2247 height-boxes-other-device, 189fed6ae299e49ac819ad7c0b7b0043a78e1626

The merge-base with upstream/main equals the head, so the base is its parent, 03e848230750722ac7329892e10c187dae2525ca. 3 files.

**Verdict: not blocking. 0 findings. Nothing needs Brad.**

### What I checked (zero findings on a 1-line prod change)
- **AC check:** US-02 AC11b was added (`docs/user-stories.md:79`). The fix at `widget-src/src/components/HeightField.tsx:34` clears `typedHeightCm` once the effect writes another height into the boxes. It does what AC11b says, and AC11 and AC11a still hold.
- **Box edits:** every box edit (`HeightField.tsx:241-245`, `:254-258`) sets the ref before `updateField`, so the boxes' own echo still matches and skips. There is no "0" write-back.
- **Edge cases traced by hand, no regression found:**
  - half-typed feet
  - clearing the inches after a sync
  - re-typing the same digits over a synced height
  - a cm↔ft/in unit switch
  - erase (heightCm undefined)
  - a stale echo of an earlier save; the fix now also shows the later value
- **Callers:** `useHeightPair` has one caller (`InputPanel.tsx:219`). The widget `HeightBoxes` path (`widgets/boxes.ts`) keeps its own state and is unaffected.
- **Tests:**
  - At the head, `HealthTool.onboarding.test.tsx` and `HeightField.erase.test.tsx` pass in full (80/80).
  - With the parent's `HeightField.tsx` swapped in, the new AC11b test fails. It cites the US-id and exercises the remote-change path.
- **Claims:** net prod-LOC +1 matches the diff (one added line, one comment reworded). The AC11b Limit sentence states jsdom-only and the untested half-typed case.
- **Modes:** no new ref, boolean or timer. The existing ref's meaning is narrowed and the comment at `:26` was updated.
- **Not touched:** FHIR, merge, clinical, security and telemetry.

Minutes spent: ~12.
