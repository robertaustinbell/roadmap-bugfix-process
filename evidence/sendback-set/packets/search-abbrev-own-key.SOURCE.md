# SOURCE: search-abbrev-own-key (BUG-LIST L1)
Pin of the hunt: adb93837e. Batch PIN: see FIX-BRIEF.md. Files: app/lib/search-knowledge.ts. Shares files with: tests-server.
Saved witness (rerun by the operator agent 2026-11-26, reproduces): `code-standard/bughunt-settled-20261126/witness/mantis-MAN-1.test.ts`
BUG-LIST row: `code-standard/bughunt-settled-20261126/BUG-LIST.md` row L1

## MAN-1 (from parts/mantis.json)
```json
{
 "id": "MAN-1",
 "known_id": null,
 "title": "Knowledge search treats the word 'constructor' as a clinical abbreviation (prototype lookup on the abbreviation table)",
 "severity": "Low",
 "evidence_level": "confirmed-executed",
 "security": false,
 "pr_merit": "yes",
 "needs_brad": "no",
 "files": [
  "app/lib/search-knowledge.ts:127",
  "app/lib/search-knowledge.ts:44"
 ],
 "trigger": "A search_knowledge query (hosted MCP when MCP_KNOWLEDGE_TOOLS=on, or the tools/search-knowledge CLI) containing the word 'constructor'. queryTerms does abbreviations[w] on a plain object, so Object.prototype.constructor is truthy and its source text ('function Object() { [native code] }') is appended to the query terms. 'constructor' is the only lower-case prototype key the tokenizer can produce.",
 "what_a_person_sees": "Their assistant gets up to 5 library entries that match 'function', 'object', 'native' or 'code' (e.g. kidney-function pages) for a query that named none of them; bestSection also picks excerpts by those words. Violates US-41 AC1 (only the 30 listed abbreviations expand). Real-world odds are small: health queries rarely contain the word.",
 "minimal_fix": "Look up with Object.hasOwn(abbreviations, w) (or load the JSON into a Map / Object.create(null)) in queryTerms.",
 "regression_test": "search-knowledge.test.ts: search(buildIndex(entries), 'constructor') returns [] for entries without that word, while 'htn' still expands to hypertension.",
 "verification": "Witness witness/mantis-MAN-1.test.ts in bh-mantis copy: `node node_modules/vitest/vitest.mjs run app/lib/mantis-MAN-1.test.ts --reporter=verbose` -> 'WRONG: \"constructor\" matches an entry sharing no word with the query' PASS; 'WRONG: bestSection picks a section by the injected words' PASS; 'real-library hits for \"constructor\": 11' (docs/blog/index.json contains 'constructor' 0 times); control 'unknown word matches nothing, a real abbreviation still expands' PASS. Tests 4 passed (4).",
 "mantis": {
  "review_status": "VALID",
  "triage": "all 13 rules PASS/NOT_APPLICABLE; rule 13 ingress = MCP tools/call args -> mcp.server.ts:447 callKnowledgeTool -> mcp-knowledge.server.ts:281 search",
  "production_viability": "VIABLE (switch documented on since 2026-10-29, docs/mcp-architecture.md:13)",
  "impact_score": 1,
  "likelihood_score": 5,
  "inferred_exposure": "EXPOSED",
  "multiplier": 0.5,
  "raw_hazard": 3.0,
  "sanity_triage_applied": "non_security_critical (force LOW 2.0)",
  "mantis_risk_score": 2.0,
  "priority": "LOW"
 }
}
```

## FMSM-1 (from parts/fmsm.json)
```json
{
 "id": "FMSM-1",
 "known_id": null,
 "title": "Knowledge search treats the query word \"constructor\" as an abbreviation and expands it into Function source text",
 "severity": "Info",
 "evidence_level": "confirmed-executed",
 "security": false,
 "pr_merit": "no",
 "needs_brad": "no",
 "files": [
  "app/lib/search-knowledge.ts:44",
  "app/lib/search-knowledge.ts:125-128"
 ],
 "trigger": "A search_knowledge (hosted MCP) or CLI query containing the word \"constructor\". queryTerms reads `abbreviations[w]` on a plain object loaded from JSON, so Object.prototype.constructor is found; the other prototype keys are camelCase and the words are lower-cased, so only this one word hits.",
 "what_a_person_sees": "Results ranked partly on the extra terms function/object/native/code. Hardly any real health query uses the word, so the practical effect is close to none.",
 "minimal_fix": "Look up with `Object.hasOwn(abbreviations, w) ? abbreviations[w] : undefined`, or build the table with Object.create(null) / a Map.",
 "regression_test": "search(buildIndex([...]), 'constructor') returns only entries that contain the word itself.",
 "verification": "Witness code-standard/bughunt-settled-20261126/witness/fmsm-FMSM-1.test.ts, run in bh-fmsm: `TZ=UTC node node_modules/vitest/vitest.mjs run fmsmw/fmsm-FMSM-1.test.ts` -> 'Tests 2 passed (2)'. WITNESS: query 'constructor' returns the entry 'native-code-review', which shares no word with the query. CONTROL: query 'magnesium' returns only 'magnesium-sleep'."
}
```

## VS-2 (from parts/vulnscan.json)
```json
{
 "id": "VS-2",
 "known_id": null,
 "title": "Knowledge search treats the word 'constructor' as an abbreviation (inherited Object key)",
 "severity": "Info",
 "evidence_level": "confirmed-executed",
 "security": false,
 "pr_merit": "no",
 "needs_brad": "no",
 "files": [
  "app/lib/search-knowledge.ts:44",
  "app/lib/search-knowledge.ts:125-128"
 ],
 "trigger": "queryTerms looks up `abbreviations[w]` on a plain object loaded from JSON, so the query word 'constructor' finds Object.prototype.constructor. The function's source text ('function Object() { [native code] }') is then added to the query terms. No other inherited key survives the lower-case [a-z0-9'] tokeniser.",
 "what_a_person_sees": "A query containing 'constructor' (on the MCP search_knowledge tool, or in the shell CLI) also ranks entries that mention 'function', 'object', 'native' or 'code'. This only changes ranking; there is no data or security effect.",
 "minimal_fix": "Use `Object.hasOwn(abbreviations, w)` (or a Map, or a null-prototype object) in queryTerms.",
 "regression_test": "search(buildIndex([{handle:'native-code', title:'native object code', summary:'function'}]), 'constructor') returns [].",
 "verification": "Witness code-standard/bughunt-settled-20261126/witness/vulnscan-VS-2.test.ts (same run as VS-1). Control: search(index,'builder') returns []. Witness: search(index,'constructor') returns ['native-code']. Both pass."
}
```
