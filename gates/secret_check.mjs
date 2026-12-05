#!/usr/bin/env node
// Secret-shaped added lines, by the roadmap repo's OWN rules at <base> (quality gate 8, 2026-11-04).
// Usage: node secret_check.mjs <worktree> <base-ref> <head-sha>
// Rules come from <base> itself, so they never drift from Brad's pre-flight:
//   PATTERNS          <- git show <base>:tools/secret-rules.mjs (side-effect free module; imported from a temp copy)
//   GENERIC..secretShapes <- the same block of git show <base>:tools/merge-batch.mjs (that file runs main() on import,
//                        so the block is cut out into a temp module that imports PATTERNS; a layout change fails
//                        closed, exit 3).
// Diff: git diff -U0 --text <base>...<head> (every line the branch adds since its merge base, binary or not).
// Exit 0 clean; 5 hit (prints file:line rule, never the value, like merge-batch); 2 usage; 3 rules not loadable or
// canary failed; 4 git failed.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const [wt, base, head] = process.argv.slice(2);
// base and head reach git as revisions: plain names only, never an option or a range.
const plainRef = (r) => /^[A-Za-z0-9][A-Za-z0-9._/-]*$/.test(r) && !r.includes('..');
if (!wt || !plainRef(base || '') || !plainRef(head || '')) {
  console.error('usage: node secret_check.mjs <worktree> <base-ref> <head-sha>');
  process.exit(2);
}
// git from a fixed system folder, not looked up on PATH (callers put a node folder first on PATH).
const GIT = ['/opt/homebrew/bin/git', '/usr/local/bin/git', '/usr/bin/git'].find((p) => existsSync(p));
if (!GIT) {
  console.error('git not found in /opt/homebrew/bin, /usr/local/bin or /usr/bin');
  process.exit(4);
}
const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^GIT_/.test(k)));
const git = (...a) => {
  try {
    return execFileSync(GIT, ['-C', wt, ...a], { encoding: 'utf8', env, maxBuffer: 1 << 30, stdio: ['ignore', 'pipe', 'pipe'] });
  } catch (e) {
    console.error(`git ${a.slice(0, 3).join(' ')} failed: ${String(e.stderr || e.message).trim()}`);
    process.exit(4);
  }
};

export function cutShapesBlock(src) {
  const start = src.indexOf('const GENERIC =');
  const fn = src.indexOf('function secretShapes(diff)', start);
  const end = fn < 0 ? -1 : src.indexOf('\n}\n', fn);
  if (start < 0 || fn < 0 || end < 0) return null;
  const block = src.slice(start, end + 2);
  if (!block.includes('const SHAPES') || !block.includes('PATTERNS')) return null;
  return block;
}

const baseSha = git('rev-parse', '--verify', `${base}^{commit}`).trim();
const dir = mkdtempSync(join(tmpdir(), 'secret-rules-'));
let secretShapes;
try {
  writeFileSync(join(dir, 'secret-rules.mjs'), git('show', `${baseSha}:tools/secret-rules.mjs`));
  const { PATTERNS } = await import(pathToFileURL(join(dir, 'secret-rules.mjs')).href);
  const block = cutShapesBlock(git('show', `${baseSha}:tools/merge-batch.mjs`));
  if (!PATTERNS || !block) {
    console.error('secret rules not loadable: tools/merge-batch.mjs no longer has the GENERIC..secretShapes block; update secret_check.mjs');
    process.exit(3);
  }
  // The loaded text is Brad's own merge-batch.mjs at <base> (callers pass upstream/main, never a PR head), the same
  // repository code the test suites already execute; nothing from the PR under check is loaded. It is loaded the way
  // secret-rules.mjs is, as an ES module beside it (strict mode, as in merge-batch.mjs itself), not through eval.
  writeFileSync(join(dir, 'secret-shapes.mjs'), `import { PATTERNS } from './secret-rules.mjs';\n${block}\nexport { secretShapes };\n`);
  ({ secretShapes } = await import(pathToFileURL(join(dir, 'secret-shapes.mjs')).href));
} finally {
  rmSync(dir, { recursive: true, force: true });
}

// Canaries, assembled at run time so this file is not itself secret-shaped.
const fake = (line) => `diff --git a/c.ts b/c.ts\n+++ b/c.ts\n@@ -0,0 +1 @@\n+${line}\n`;
const tok = 'gh' + 'p_' + 'A1b2C3d4'.repeat(4) + 'E5f6';
if (!secretShapes(fake(`const t = '${tok}';`)).some((h) => h.endsWith('github_token'))) {
  console.error('canary: a github_token shape was not caught; rules broken');
  process.exit(3);
}
if (secretShapes(fake("const t = 'test-token-good';")).length) {
  console.error('canary: a plain test string was flagged; rules broken');
  process.exit(3);
}

// Every added line is shown as text, whatever the file's content, attributes or the repository's diff settings say
// (as gates.kit_shape_hits): --text and --no-textconv; no context lines between hunks; the b/ prefix on the path read.
const hits = secretShapes(git('diff', '-U0', '--inter-hunk-context=0', '--no-color', '--no-ext-diff', '--text', '--no-textconv',
  '--dst-prefix=b/', `${baseSha}...${head}`));
console.log(`rules from ${baseSha.slice(0, 12)} (tools/secret-rules.mjs + tools/merge-batch.mjs secretShapes)`);
if (hits.length) {
  console.log(`secret-shaped text on added lines (fix the fixture; use plain strings like 'test-token-good'):\n${hits.join('\n')}`);
  process.exit(5);
}
console.log('secret check ok: no secret-shaped text on added lines');
