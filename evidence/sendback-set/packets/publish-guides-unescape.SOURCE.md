# SOURCE: publish-guides-unescape (BUG-LIST L12)
Pin of the hunt: adb93837e. Batch PIN: see FIX-BRIEF.md. Files: scripts/publish-guides.mjs. Shares files with: -.
Saved witness (rerun by the operator agent 2026-11-26, reproduces): `code-standard/bughunt-settled-20261126/witness/tools-TL-2.test.ts`
BUG-LIST row: `code-standard/bughunt-settled-20261126/BUG-LIST.md` row L12

## TL-2 (from parts/r2-tools.json)
```json
{
 "id": "TL-2",
 "known_id": null,
 "title": "publish-guides keeps the backslashes of an escaped quote in a front-matter title, the exact case its comment says it handles",
 "severity": "Low",
 "evidence_level": "confirmed-executed",
 "security": false,
 "pr_merit": "yes",
 "needs_brad": "no",
 "files": [
  "scripts/publish-guides.mjs:88-96",
  "scripts/publish-guides.mjs:122,147 (title compared and PUT)"
 ],
 "trigger": "A guide whose front matter has title: \"The \\\"local-first\\\" guide\" (YAML for: The \"local-first\" guide). No current guide has an inner quote (all 9 checked), so it is latent.",
 "what_a_person_sees": "The dry run reports the title with literal backslashes (The \\\"local-first\\\" guide), and --publish would PUT that string as the live Shopify article title. Every later run compares the same wrong string, so it never self-corrects. The comment at lines 88-90 names this title as the case the code fixes: it fixed truncation, not the escape.",
 "minimal_fix": "In front(), when the value is double-quoted, unescape \\\" and \\\\ (or parse the front matter with a YAML parser); same rule in build-guide-html.mjs's meta parse so the page's JSON-LD headline agrees.",
 "regression_test": "Unit test on the front-matter reader: a title with an escaped inner quote yields The \"local-first\" guide.",
 "verification": "Witness $ROOT/code-standard/bughunt-settled-20261126/witness/tools-TL-2.test.ts (synthetic guide written to the copy's docs/guides/ and removed after; fetch stub for a fake shop host; dry run only): 4 passed. Control title \"Plain title\" -> 'title rendered: \"Plain title\"'. Witness -> the rendered title keeps both backslashes. Two more controls show guard() does refuse an em dash in the body and in the title (it reaches the body through the JSON-LD block), so that half came back clean."
}
```
