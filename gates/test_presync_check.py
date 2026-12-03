#!/usr/bin/env python3
"""Tests for every FAIL check in presync_check.py (2026-12-01). One seeded case (that FAIL line, exit 1) and one clean
case (no such FAIL) per check. Local temp git repos only: remote 'upstream' is a local bare repo, a fake `gh` on PATH
prints the live PR head, and a fake node_modules/vitest/vitest.mjs (run by the real node) marks a test file failed when
it contains FAILME. Run: /opt/homebrew/bin/python3 -m unittest test_presync_check -v
PRESYNC_CHECK=/path/to/copy.py points the tests at another copy of the script (used by the mutation run)."""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env; see hermetic.py)
import json, os, subprocess as sp, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# An allowed root for gates.safe_path, whatever TMPDIR is: $SCRATCH if set, else a fresh temp folder that
# is handed to the gate through the SCRATCH variable.
SCRATCH = os.environ.get('SCRATCH') or tempfile.mkdtemp(prefix='gate-tests-')
os.makedirs(SCRATCH, exist_ok=True)
os.environ['SCRATCH'] = SCRATCH
_MADE = []  # temp folders this run created; removed at exit


def _tmp(prefix):
    import atexit, shutil
    if not _MADE:
        atexit.register(lambda: [shutil.rmtree(d, ignore_errors=True) for d in _MADE])
    _MADE.append(os.path.realpath(tempfile.mkdtemp(prefix=prefix, dir=SCRATCH)))
    return _MADE[-1]
SCRIPT = os.environ.get('PRESYNC_CHECK', os.path.join(HERE, 'presync_check.py'))
MAIN = {'app/x.ts': 'export const a = 1;\nexport const b = 1;\n', 'tests/scan.test.ts': "it('ok', () => {});\n",
        'widget-src/src/w.ts': 'export const w = 1;\n'}
FAKE_VITEST = r"""import fs from 'node:fs'; import path from 'node:path';
const args = process.argv.slice(2).filter(a => a !== 'run');
const out = args.find(a => a.startsWith('--outputFile=')).slice('--outputFile='.length);
const files = args.filter(a => !a.startsWith('--'));
const testResults = files.map(f => ({name: path.resolve(process.cwd(), f),
  status: fs.readFileSync(f, 'utf8').includes('FAILME') ? 'failed' : 'passed'}));
fs.writeFileSync(out, JSON.stringify({testResults}));
"""


def git(cwd, *a):
    return sp.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *a], cwd=cwd, check=True,
                  capture_output=True, text=True).stdout.strip()


def write(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f:
        f.write(t)


def commit(repo, files, msg):
    for p, c in files.items():
        write(f'{repo}/{p}', c)
    git(repo, 'add', '-A'); git(repo, 'commit', '-q', '-m', msg)
    return git(repo, 'rev-parse', 'HEAD')


class Sync:
    """up.git (upstream) with MAIN + main_extra; wt cloned from it on branch fix/x with one commit of branch files."""
    def __init__(self, branch=None, main_extra=None, vitest=True):
        self.t = _tmp('presync-')
        self.up, self.seed, self.wt = f'{self.t}/up.git', f'{self.t}/seed', f'{self.t}/wt'
        git(self.t, 'init', '-q', '--bare', '-b', 'main', self.up)
        git(self.t, 'clone', '-q', self.up, self.seed)
        self.main0 = commit(self.seed, {**MAIN, **(main_extra or {})}, 'm0')
        git(self.seed, 'push', '-q', 'origin', 'HEAD:main')
        git(self.t, 'clone', '-q', '-o', 'upstream', self.up, self.wt)
        git(self.wt, 'checkout', '-q', '-b', 'fix/x')
        self.head = commit(self.wt, branch or {'app/x.ts': 'export const a = 2;\nexport const b = 1;\n'}, 'fix')
        if vitest:
            write(f'{self.wt}/node_modules/vitest/vitest.mjs', FAKE_VITEST)
        os.makedirs(f'{self.t}/bin'); os.makedirs(f'{self.t}/tmp')
        self.live(self.head)

    def main_moves(self, files):
        """a later commit on upstream main, seen by the script's own 'git fetch upstream'."""
        commit(self.seed, files, 'm1'); git(self.seed, 'push', '-q', 'origin', 'HEAD:main')

    def live(self, text):
        write(f'{self.t}/gh-live', text + '\n')
        write(f'{self.t}/bin/gh', f'#!/bin/sh\n[ "$1 $2" = "pr view" ] || {{ echo "fake gh: $*" >&2; exit 2; }}\n'
                                  f'cat "{self.t}/gh-live"\n')
        os.chmod(f'{self.t}/bin/gh', 0o755)

    def run(self, *extra, tests=False):
        env = dict(os.environ, PATH=f'{self.t}/bin:' + os.environ['PATH'], TMPDIR=f'{self.t}/tmp', GIT_CONFIG_COUNT='1',
                   GIT_CONFIG_KEY_0='url.file:///nonexistent/.insteadOf', GIT_CONFIG_VALUE_0='https://github.com/')
        args = [sys.executable, '-I', SCRIPT, '--worktree', self.wt, *extra] + ([] if tests else ['--no-tests'])
        p = sp.run(args, capture_output=True, text=True, env=env, timeout=60)
        return p.returncode, p.stdout + p.stderr


def fails(out):
    return [l for l in out.splitlines() if l.startswith('FAIL: ')]


class Base(unittest.TestCase):
    def seeded(self, rc_out, needle):
        rc, out = rc_out
        f = fails(out)
        self.assertTrue(f, out)
        self.assertTrue(all(needle in l for l in f), out)
        self.assertEqual(rc, 1, out)

    def clean(self, rc_out):
        rc, out = rc_out
        self.assertEqual(fails(out), [], out)
        self.assertEqual(rc, 0, out)
        return out


class Baseline(Base):
    def test_clean_branch_passes_with_scanner_tests(self):
        out = self.clean(Sync().run(tests=True))
        self.assertIn('INFO: 1 scanner test files pass at HEAD', out)


class Worktree(Base):
    def test_uncommitted_tracked_change_fails(self):
        s = Sync(); write(f'{s.wt}/app/x.ts', 'dirty\n')
        self.seeded(s.run(), 'worktree has uncommitted changes to tracked files')

    def test_untracked_file_passes(self):
        s = Sync(); write(f'{s.wt}/app/new.ts', 'x\n')
        self.clean(s.run())


class ExpectedHead(Base):
    def test_head_mismatch_fails(self):
        s = Sync()
        self.seeded(s.run('--head', s.main0), f'--head {s.main0[:12]} != worktree HEAD {s.head[:12]}')

    def test_head_full_or_short_passes(self):
        s = Sync()
        self.clean(s.run('--head', s.head))
        self.clean(s.run('--head', s.head[:8].upper()))

    def test_state_mismatch_fails(self):
        s = Sync(); write(f'{s.t}/STATE.json', json.dumps({'head': s.main0}))
        self.seeded(s.run('--state', f'{s.t}/STATE.json'), f'STATE head {s.main0[:12]} != worktree HEAD')

    def test_state_missing_head_fails(self):
        s = Sync(); write(f'{s.t}/STATE.json', json.dumps({'slug': 'x'}))
        self.seeded(s.run('--state', f'{s.t}/STATE.json'), 'STATE head None != worktree HEAD')

    def test_state_match_or_head_given_passes(self):
        s = Sync(); write(f'{s.t}/STATE.json', json.dumps({'head': s.head}))
        self.clean(s.run('--state', f'{s.t}/STATE.json'))
        write(f'{s.t}/STATE.json', json.dumps({'head': s.main0}))   # --head wins over a stale STATE head
        self.assertIn('STATE.json head not compared', self.clean(s.run('--state', f'{s.t}/STATE.json', '--head', s.head)))


class LivePr(Base):
    def test_gh_gives_non_sha_fails(self):
        s = Sync(); s.live('could not resolve to a PullRequest')
        self.seeded(s.run('--pr', '7'), "gh gave 'could not resolve to a PullRequest' as the live head of PR #7, not a sha")

    def test_live_head_not_in_repo_fails(self):
        s = Sync(); s.live('1' * 40)
        self.seeded(s.run('--pr', '7'), 'live PR head 111111111111 is not in this repo')

    def test_live_head_not_ancestor_fails(self):
        s = Sync()
        git(s.wt, 'checkout', '-q', '-b', 'other', s.main0)
        other = commit(s.wt, {'app/o.ts': 'x\n'}, 'other'); git(s.wt, 'checkout', '-q', 'fix/x')
        s.live(other)
        self.seeded(s.run('--pr', '7'), f'live PR head {other[:12]} is not an ancestor of HEAD')

    def test_live_head_equal_or_ancestor_passes(self):
        s = Sync()
        self.assertIn('nothing to push', self.clean(s.run('--pr', '7')))
        s.live(s.main0)
        self.clean(s.run('--pr', '7'))


class MergeWithMain(Base):
    def test_conflict_with_moved_main_fails(self):
        s = Sync(); s.main_moves({'app/x.ts': 'export const a = 3;\nexport const b = 1;\n'})
        self.seeded(s.run(), 'HEAD conflicts with upstream/main')
        self.assertIn('in: app/x.ts', s.run()[1])

    def test_moved_main_without_conflict_passes(self):
        s = Sync(); s.main_moves({'app/y.ts': 'y\n'})
        self.clean(s.run())


class ImportBoundary(Base):
    def test_new_src_import_of_standalone_fails(self):
        s = Sync(branch={'widget-src/src/w.ts': "import { s } from '../../standalone/s';\nexport const w = s;\n"})
        self.seeded(s.run(), 'new widget-src/src import of standalone/')

    def test_existing_or_test_only_import_passes(self):
        imp = "import { s } from '../standalone/s';\n"
        s = Sync(main_extra={'widget-src/src/old.ts': imp},
                 branch={'widget-src/src/old.ts': '// note\n' + imp, 'widget-src/src/w.test.ts': imp,
                         'widget-src/other/o.ts': imp})
        self.clean(s.run())


class ScannerTests(Base):
    def test_tests_did_not_run_fails(self):
        self.seeded(Sync(vitest=False).run(tests=True), 'scanner tests did not run')

    def test_new_scanner_failure_fails(self):
        s = Sync(branch={'tests/scan.test.ts': "it('FAILME', () => {});\n"})
        self.seeded(s.run(tests=True), 'tests/scan.test.ts fails at HEAD and passes on upstream/main')

    def test_failure_also_on_main_is_known(self):
        s = Sync(main_extra={'tests/scan.test.ts': "it('FAILME', () => {});\n"})
        out = self.clean(s.run(tests=True))
        self.assertIn('KNOWN: tests/scan.test.ts fails at HEAD and on upstream/main', out)


if __name__ == '__main__':
    unittest.main()
