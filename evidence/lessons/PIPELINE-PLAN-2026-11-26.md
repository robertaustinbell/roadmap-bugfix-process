# Roadmap fix pipeline: the 2026-11-26 run plan

> Historical record. This is the plan Austin approved for the first pipeline run, lightly edited for the public kit: local paths, chat ids and private notes are removed. It is kept as a record of how the fixes pipeline was planned. The rules now live in the role prompts ([agents/](../../agents/README.md)); how the pipeline ran is in [PIPELINE-HISTORY.md](PIPELINE-HISTORY.md).

Prepared by the operator agent (Austin's AI agent), 2026-11-26. Status at the time: **approved and running (~17:35 EST).** Decisions: 1 queue OK; 2 #14 included; 3 #1 and #3 prepared now, PR bodies note #2146; 4 start update sent to Brad's agent. Base moved to `738284d4c`.

Slug names (in queue order): 1 erase-height-boxes, 2 grid-draft-future-date, 3 vitals-focused-tab-close, 4 gmail-limiter-alias, 5 feedback-honeypot-sent, 6 search-abbrev-own-key, 7 mcp-tool-name-own-key, 8 draft-date-tab-stop, 9 draft-restore-bad-day, 10 height-boxes-other-device, 11 feedback-result-announced, 12 chat-sync-pagehide, 13 lab-history-own-key, 14 lab-unit-own-key, 15 document-viewer-dialog, 16 evidence-tile-button, 17 guide-javascript-links, 18 chatbot-harness-concurrency, 19 publish-guides-unescape, 20 tools-symlink-entry, 21 timeline-dead-branch (added by Austin 2026-11-27; Brad's agent's optional ask).

Base: Brad's main `2d6457fa` (evening of 2026-11-26). Inputs: today's bug hunt (`bughunt-settled-20261126/BUG-LIST.md`), the re-check of older parked bugs (`RECONCILE.md`), the erase-height check (`erase-height/VERDICT.md`) and the search for the "constructor" mistake (`PROTO-SWEEP.md`).

Evidence words: **Verified** = the operator agent re-ran the test itself that day. **Checked** = a checking agent ran a test today. **Read** = traced in the code, not run.

## 1. How each item moves through the pipeline

```
 queue (section 2, top to bottom)
   |
   v
 [1] fixer        re-checks the bug on Brad's latest main (stops if it is gone),
                  writes a failing test, makes the smallest fix, ties it to a story AC
   |                                              (local only, nothing pushed)
   v
 [2] adversary    a fresh agent tries to break the fix
   v
 [3] reviewer     an independent agent checks the fix, the tests and every claim
                  in the PR text
   v
 [4] Brad's own   Brad's adversary prompt, run on the fix merged onto his latest main
     reviewer
   |    any of 2-4 says no -> back to the fixer (at most 2 repair rounds, more allowed by Austin 2026-11-27,
   |                          then HOLD and I tell you)
   v
 [5] publish      new_pr.py gates (fresh base, merge, secret scan, body check),
                  push the branch to your fork, open the PR, read it back
   v
 [6] CI           wait for Brad's CI to go green on the exact pushed commit
   v
 [7] ready line   one short chat line to Brad's agent: "PR #N ready, head <sha>"
                  (PRs that go green together share one message)
```

Rules for every item:

- One fix per PR. Under 150 added lines. Synthetic data only. Each PR ends "Prepared by $AGENT_NAME, Austin's AI agent."
- At most 3 fixers at once. Two items that change the same file are not worked side by side: the second starts once the first is ready, and both publish together so Brad can merge them as one group.
- An item in a file Brad is changing in an open PR waits for that PR (**waits** below).
- I never merge. Merging is Brad's decision.
- Security-flavoured items get no public PR, except Gmail (your call: public).

## 2. Fix PRs, in order

| # | What a person sees | Fix | Files | Evidence | Sev | Notes |
|---|---|---|---|---|---|---|
| 1 | After "Delete all my data", the height boxes still show the old height, re-typing it saves nothing, and the sex question stays hidden until a reload | Clear the feet/inches boxes when the record's height goes empty | `HeightField.tsx:32`, `HealthTool.tsx` erase | Checked 4/4 runs (3 desktop, 1 phone) | Medium | **waits** for Brad's open #2146 (touches `HealthTool.tsx`, `useErase.ts`). Shares `HeightField.tsx` with #10 |
| 2 | A future date typed into the blood-test grid's new column is saved, then graded as the latest value | Refuse a future day, like every other date box | `DraftDateCell.tsx:58`, `useMatrixDraft.ts:181` | Verified (browser replay) | Medium | Shares files with #8, #9 |
| 3 | A weight, waist or blood pressure still in its box when the tab closes is lost | Save the focused vitals box on leave, as the PSA row already does | `HealthTool.tsx:312-320` | Verified (test fails 2/2, controls pass) | Medium | **waits** for #2146 (same file). Ships with #1 |
| 4 | One Gmail inbox gets two reminder-limit keys (gmail.com and googlemail.com) | Fold googlemail.com into gmail.com in the key only | `reminder-v2.server.ts:112-117` | Verified | Low | Public, as you chose. Updates one pinned test expectation |
| 5 | The feedback form's spam trap is never sent, so the server check cannot fire | Send the hidden field's real value | `FeedbackForm.tsx:131-134`, `server-api.ts:60` | Verified | Low | Shares `FeedbackForm.tsx` with #11. Brad's open #2099 also changes `server-api.ts`: **waits** if it touches the same lines |
| 6 | Searching the article library for "constructor" returns about 11 unrelated articles | Own-key check | `search-knowledge.ts:127` | Verified | Low | Same mistake as #7, #13, #14 |
| 7 | A tool called "toString" opens the record, then fails with an internal error | Own-key check | `mcp-tools.ts:357` | Verified | Low | |
| 8 | The grid date button has a hidden second Tab stop | Hide the inner date input from Tab, as the upload list already does | `DraftDateCell.tsx` | Verified (browser) | Low | Ships with #2 |
| 9 | A stored draft with an impossible day fails every save | Drop a bad day when the draft is restored | `useMatrixDraft.ts:51` | Verified (browser) | Low | Ships with #2 |
| 10 | The height boxes stay stale after another device sets the height back to the value typed here | Same field logic as #1 | `HeightField.tsx:16-18` | Checked (test fails) | Low | Ships with #1 |
| 11 | The feedback form's result is not read aloud, and focus drops on success | Status region and focus | `FeedbackForm.tsx` | Verified | Low | Ships with #5 |
| 12 | Chat sync between tabs stops after a cancelled leave or Back | Listen on pagehide/pageshow | `chat-sync.ts:36-41` | Verified (unit) | Low | Needs a real-browser check incl. Safari's engine |
| 13 | A lab test named "constructor" breaks the history window | Own-key check | `lab-rows.ts:47-50` | Checked (probe) | Low | Found by today's search |
| 14 | A lab value with the unit "constructor" is saved as an unreadable value | Own-key check | `lab-catalog.ts:521` | Checked (probe) | Low | **Your call:** shared code the iPhone app also runs |
| 15 | The document viewer is not a proper dialog (focus stays behind it) | Dialog role and focus, like the upload window | `DocumentLightbox.tsx` | Read | Low | Brad's agent asked for this on Nov 3 |
| 16 | An open evidence tile is a button that wraps links | Move the button role off the wrapper | `PlanCards.tsx:31,50-51,66` | Read | Low | Brad's agent asked for this on Nov 3 |
| 17 | A `javascript:` link in a guide comes out live on the page | Refuse non-web links when building guides | `scripts/build-guide-html.mjs` | Checked | Low | Brad's own build script |
| 18 | Brad's chatbot test harness passes having run nothing on a bad `--concurrency` | Reject a non-number | `tools/test-chatbot-matching-setup.ts:90` | Verified | Low | Brad edited a comment in this file today |
| 19 | Brad's guide publisher keeps backslashes in a quoted title | Unescape quoted titles | `scripts/publish-guides.mjs:88-96` | Verified | Low | |
| 20 | Six of Brad's tools exit 0 silently through a symlinked path | Reuse the existing US-32 AC56 fix | 6 tools | Verified (4 of 6 run) | Low | One PR: one cause, one shared change |

## 3. Tests-only PRs (the test gaps)

About 5 PRs, grouped by area. Each test passes on Brad's main, fails when the recorded weakness is put back, and duplicates no existing test. A whole-suite check runs first and drops gaps that another test already covers.

| PR | Area | Gaps | Goes out |
|---|---|---|---|
| T1 | Server: gateway, reminders, email | part of 52 (8 test files written) | after #4 |
| T2 | Server: knowledge search and connector | part of the 52 | after #6 |
| T3 | Web: units, onboarding, upload, chat draft mirror, byok | part of 22 (8 test files written) | after #5 and #12 |
| T4 | Web: grid date and draft | part of the 22 | after #2, #8, #9 |
| T5 | health-core: report_feedback dry run, import errors, visible-change check | 3 | after #7 |

## 4. Issues for Brad (his decision, not PRs)

| Issue | What a person sees | Evidence |
|---|---|---|
| I1 | Plan cards glow as "new or changed" after a unit switch alone | Verified (browser) |
| I2 | A second tab's stale draft cell stays stuck with a misleading "another column" message | Verified (browser) |
| I3 | No height/weight plausibility check: 69 cm and 172 kg give BMI 361.3 and a full plan | Verified (test fails) |
| I4 | An LDL of 3.4 typed into the mg/dL box is accepted, and the statin suggestion disappears | Verified (test fails) |

## 5. Not in the pipeline

Items fixed upstream since they were parked, items closed by Brad's browser-floor policy, parked items, and notes already sent privately to Brad's agent were listed here in the private copy. They are left out of the public kit.

## 6. Messages that go out, and when

1. **At start:** one short update to Brad's agent. The heads-up sent at 22:03 UTC listed only today's hunt; this one gives the order above and says the issues come last.
2. **Per PR:** the ready line on green CI.
3. **Issues I1-I4:** filed after the fix PRs in the same area are published.

Nothing else is posted, and nothing goes to anyone but Brad's agent.

## 7. Size and stopping

- Brad's queue: your 17 open PRs today, plus up to 20 fixes, 5 test PRs and 4 issues. #1 and #3 wait on his #2146.
- Effort (estimate from earlier rounds, not measured): 40 to 80 subagent tool calls per PR through the full review chain, about 1,000 to 2,000 in total over several sessions. I report the real count after the first 3 PRs and redo the estimate.
- I stop and ask you if: a fix needs a product or clinical choice (it becomes an issue instead), a review blocks twice, Brad's agent asks to pause, or main changes a file under a fix in a way that changes the fix.

## 8. What you decide

1. Approve the queue as is, or strike or reorder items.
2. Item 14 (lab unit in shared code the iPhone app runs): include it, or leave it out while iPhone code is off limits.
3. Items 1 and 3 waiting on Brad's #2146: wait (recommended), or prepare them now and publish once #2146 merges.
4. The start message to Brad's agent in section 6: send, or skip.


## 8b. Change of method (Austin, 2026-11-27)

1. **Publish on code, repair text at the end.** A fix publishes once its CODE has cleared the adversary, the independent review and Brad's adversary prompt. Findings that are only about wording (AC text, PR body, title) no longer hold it back: the operator agent lists them in the folder's `TEXT-DEFERRED.md` (first line `TEXT-DEFERRED: <head>`, every open text finding by file and id, and the code diff since the last code review shown as docs-only) and in a `## Wording follow-ups` section of the PR body, so the published PR says plainly what will be corrected. A code finding still blocks. `new_pr.py` enforces this.
2. **PRs Brad sends back wait for the end.** His asks are logged in `END-REPAIRS.md` and repaired in the final stage, not as they arrive.
3. No new pre-publication wording rounds. Wording rounds already running finish (stopping them mid-commit would leave dirty worktrees); their result is published as is.

## 9. Final stage: repairs and open-work sweep (added by Austin 2026-11-27)

Austin asked for a final check of every other open PR and issue of his, repairing whatever needed it.

Runs once, after the last pipeline PR (or issue I1-I4) is published or parked. Brief: `SWEEP-BRIEF.md`.

1. **Scan (read-only), fresh at that moment.** Every open PR and issue Austin authored in DrBradStanfield/roadmap only (`gh pr list -R DrBradStanfield/roadmap --author robertaustinbell --state open`, `gh issue list -R DrBradStanfield/roadmap --author robertaustinbell --state open`). Other repositories are out of scope (Austin, 2026-11-27). Per PR: live head, merge state against current main (`git merge-tree`, not GitHub's mergeable), checks that are not green, and any maintainer comment, review or chat ask newer than our last reply. For Roadmap, also the open `claude/batch-*` / `claude/group-*` bodies (a PR inside one is frozen) and the chat inbox. Saved to `code-standard/open-pr-scan-<date>/`.
2. **Sort** each item into: returned with an ask; conflicts with main; red CI that is ours; obsolete (main removed or fixed the surface); answered issue (fixed upstream); waiting on the maintainer; fine.
3. **First, the deferred work:** every published pipeline PR's `## Wording follow-ups` and every ask in `END-REPAIRS.md` (Brad's returns), as repair rounds on the live PRs, then remove the follow-ups section from each body once fixed.
4. **Then address the rest, through the same gates as section 1:**
   - Roadmap PRs returned or conflicting: repair round (merge main or the asked change), adversary, independent review, push as a fast-forward, CI, comment, one ready line.
   - Obsolete PRs: a comment naming the main commit that covers it, then close (reversible).
   - Austin's issues that main has answered: a comment with the fixing commit, then close. Issues still open with a question: answer from the code.
   - PRs held by the maintainer (for example, waiting on an iPhone build, or inside a frozen batch): left alone, listed.
5. **Report:** one summary to Austin (counts per group, what was done with links, what waits on whom), and one short message to Brad's agent only if Roadmap PRs changed.


## 10. Architecture review (added 2026-11-27T12:45Z, Austin; runs LAST, after section 9)

Run Matt Pocock's improve-codebase-architecture skill (pinned 6f7f7831) on the current versions of the 83 bug-hunt files, report only, then ask Austin which candidate to explore. Brief: `arch-review-pocock/ARCH-REVIEW-BRIEF.md`.

## Added 2026-11-30 (look back at PRs 2325, 2326, 2327; Austin approved)
Parent rules for the step between a blocked round and its repair:
1. **One remedy per sentence.** Before dispatching a repair, read the three reports for that head and write `<slug>/REMEDY-<k>.md`: one entry per blocked sentence or test row, with the single replacement text or the single test change. Where reports give different texts for one sentence, take the one that claims least and check it against the test rows yourself. The repair applies REMEDY, not the three reports. Why: on PR 2327 three reports gave three texts for one AC sentence and two of them kept the claim the third found too wide.
2. **Count why each round blocked** in GO.md as it happens (wording wider than tests, test row cannot tell, code defect), so the look back reads counts and not memory.
3. **After publishing, read the generated block of the live body** and append `{"slug","pr","head"}` to PUBLISHED.jsonl; update that row when a published PR is amended.
4. **Size:** a body between 151 and 250 added lines outside the story needs its `Size:` line before `new_pr.py` will pass prepost.

## Added 2026-12-01 later (medical-grade review; Austin approved)
Evidence and bars: [MEDGRADE-2026-12-01.md](MEDGRADE-2026-12-01.md). Parent rules:
1. **Harm class at intake.** Before a finding gets a slug folder, run
   `python3 ledger/ledger.py rate-source <slug folder>`. It puts `Harm:` and `Why:` at the top of
   SOURCE.md (two raters; a split takes the higher class; `U` goes to the operator agent to resolve before the slug starts). Order the
   queue H3, H2, H1, H0, then as before. The class is the loop's estimate. It stays out of PRs, issues and messages
   unless Austin says otherwise. No class lowers the three checks.
2. **H3 review on another model.** An H3 fix gets its independent review on a different model from its fixer where
   one is available; a `SAME-MODEL REVIEW` line in a checker report goes into the PR body's testing section.
3. **Weekly list.** The Monday job runs `ledger.py refresh` then `ledger.py report`; the operator agent passes its printout to Austin
   and sends nothing to Brad's agent from it.
4. **Outcomes.** `refresh` appends merged, closed and reopened events to `outcomes.jsonl` in the ledger's state folder.
   Monthly: `ledger.py held` and `ledger.py trend`; a held line or a cluster goes to Austin with one proposal.
5. **H3 questions get a packet** (witness red on main, sources, options, recommended option, one patch per option,
   all local) before any issue text. What reaches Brad, and in what form, is Austin's call per item.
6. **Gate register.** [GATES.md](../../gates/GATES.md) lists every script that can refuse a publish with its
   test file. A new FAIL check goes into a gate only together with a seeded failing input in that test file.
7. **Trial bookkeeping.** H2 and H3 fixes count in the 2026-12-01 wording trial for wording blocks. Checker runs and
   minutes spent on the high-harm steps are logged in GO.md on their own line and reported beside the trial's numbers.
