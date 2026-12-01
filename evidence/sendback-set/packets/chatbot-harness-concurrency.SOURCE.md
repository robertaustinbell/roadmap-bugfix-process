# SOURCE: chatbot-harness-concurrency (BUG-LIST L11)
Pin of the hunt: adb93837e. Batch PIN: see FIX-BRIEF.md. Files: tools/test-chatbot-matching-setup.ts. Shares files with: -.
Saved witness (rerun by the operator agent 2026-11-26, reproduces): `code-standard/bughunt-settled-20261126/witness/tools-TL-1.test.ts`
BUG-LIST row: `code-standard/bughunt-settled-20261126/BUG-LIST.md` row L11

## TL-1 (from parts/r2-tools.json)
```json
{
 "id": "TL-1",
 "known_id": null,
 "title": "Router harness exits 0 having run zero queries when --concurrency is not a number",
 "severity": "Low",
 "evidence_level": "confirmed-executed",
 "security": false,
 "pr_merit": "yes",
 "needs_brad": "no",
 "files": [
  "tools/test-chatbot-matching-setup.ts:90",
  "tools/test-chatbot-matching-calls.ts:228 (consequence)",
  "tools/test-chatbot-matching.ts:202-203,272 (consequence)"
 ],
 "trigger": "`npx tsx tools/test-chatbot-matching.ts --concurrency x`, or a flag with its value left out followed by another flag (`--concurrency --verbose`): getArg returns the next token, parseInt gives NaN, and Math.max(1, NaN) is NaN, not 1.",
 "what_a_person_sees": "After the one paid warm-up call the run prints 'Concurrency: NaN', 'Total: 0', and exits 0: runAll starts Array.from({length: Math.min(NaN, n)}) = 0 workers, results is empty, and passOk/varOk are true when results.length === 0. A person or loop that reads the exit code sees a green router run that scored nothing. (--runs, --answer-check-runs and --variance-threshold NaN fail loudly instead; only --concurrency fails open.)",
 "minimal_fix": "Parse the integer flags with a helper that refuses a non-finite or <1 value (exit 1 naming the flag), and in test-chatbot-matching.ts fail when suite.length > 0 but no result came back.",
 "regression_test": "Spawn the harness with a fetch stub (as the witness does) and assert --concurrency x exits 1 with a usage message; keep the --concurrency 1 control.",
 "verification": "Witness $ROOT/code-standard/bughunt-settled-20261126/witness/tools-TL-1.test.ts, run in the scratch copy: `TZ=UTC node node_modules/vitest/vitest.mjs run --maxWorkers=2 witness/tools-TL-1.test.ts` -> 3 passed. Control `--category citation-integrity --runs 1 --concurrency 1` with a stub router returning an empty handles list: 'Total: 1', 'Failing: 1', exit 1. Witness `--concurrency x`: 'Concurrency: NaN', 'Total: 0', exit 0; `--concurrency --verbose`: 'Total: 0', exit 0. fetch is a preload stub (throws on any host but api.anthropic.com and never reaches it); child env built from scratch with a fake ANTHROPIC_TEST_API_KEY."
}
```
