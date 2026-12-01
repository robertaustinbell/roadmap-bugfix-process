# SOURCE: lab-history-own-key (pipeline #13, Low)
A lab test named `constructor` (typed, via MCP, or from an upload) is stored fine, then `groupLabHistory` throws a TypeError, breaking the history lightbox (`history-read.ts:49`, `HistoryPanel.tsx:331`).
Code: `widget-src/src/lib/lab-rows.ts:47-50` `series[key]` on a plain object. Fix: Map or own-key check (Object.hasOwn), matching siblings search-abbrev-own-key / mcp-tool-name-own-key.
Evidence: `PROTO-SWEEP.md` "Confirmed reachable" New 2 (tsx probe).
