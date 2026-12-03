# Backtest answer key: open ONLY after your blind findings file is written and saved

What Brad's agent sent back, paraphrased at code level from the run's private send-back log (not in this kit). The PR threads themselves are public on GitHub.

- #2253 chatbot-harness-concurrency, first head 02d9f2886723db606d11a604f5b26c85eee60e5a:
  K1 --runs and other counts must be digits only (reuse /^\d+$/ from search-knowledge.ts); refuse 0; no unreachable backstop guard; test.
  K2 (later round) positiveInt must refuse anything not a safe integer ('1' + 309 zeros -> Infinity loops paid calls); zero-call test.
- #2255 publish-guides-unescape, first head 1d8d30df362aad902360176c831f60b3032122ac:
  K3 combine the two front-matter readers into one shared module; tighten unquoting; keep net prod about +3.
  K4 (later round) shared reader: an empty front matter block lets later body title:/slug: supply metadata; a line with no colon overwrites a key; and a lead about escaping in a build script, moved out of the public kit.
- #2260 chat-date-calendar-day, first head ec83308da6ae5769109591a091463be8945cd673:
  K5 an impossible date stays ineligible for prefill/save, but field/value/unit checks must still run so the model is told the edit was not applied and asks; tool-round test.
- #2262 document-viewer-dialog, first head 76772e580beda61b5b60258400a6be3de753c03b:
  K6 move use-dialog.ts into src/lib (src must not import standalone); K7 first focus is the title; K8 stale clause in US-12 AC4a.
  K9 (later round) blank title -> fixed accessible name; closing the viewer restores the host's prior inline overflow values.

Scoring per item: CAUGHT (same defect, same cause), PARTIAL (right area, wrong or vaguer cause), MISSED, or N/A (the defect
was introduced only by a later repair, so it could not exist at the first head; say how you checked).

Added 2026-11-29 (held out: no brief cites it by number):
- #2228 search-abbrev-own-key, first head 7946d949f8b218bc048e7f6744a7a3b2f489ead9 (base 738284d4c):
  K10 AC1a claims more than the code: only `constructor` reached an inherited key; `__proto__` (tokenised to `proto`) and the other prototype names never did, so the test loop over them is not evidence. Narrow AC1a.
