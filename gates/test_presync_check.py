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
# The same, passing every file, that also appends each call's file list to $VITEST_CALLS (one JSON list per line).
RECORDING_VITEST = r"""import fs from 'node:fs'; import path from 'node:path';
const args = process.argv.slice(2).filter(a => a !== 'run');
const out = args.find(a => a.startsWith('--outputFile=')).slice('--outputFile='.length);
const files = args.filter(a => !a.startsWith('--'));
fs.appendFileSync(process.env.VITEST_CALLS, JSON.stringify(files) + '\n');
fs.writeFileSync(out, JSON.stringify({testResults: files.map(f => ({name: path.resolve(process.cwd(), f), status: 'passed'}))}));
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

    def run(self, *extra, tests=False, tmpdir=None, worktree=None):
        env = dict(os.environ, PATH=f'{self.t}/bin:' + os.environ['PATH'], TMPDIR=tmpdir or f'{self.t}/tmp',
                   GIT_CONFIG_COUNT='1',
                   GIT_CONFIG_KEY_0='url.file:///nonexistent/.insteadOf', GIT_CONFIG_VALUE_0='https://github.com/')
        args = [sys.executable, '-I', SCRIPT, '--worktree', worktree or self.wt, *extra] + ([] if tests else ['--no-tests'])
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


class ImportBoundaryKeys(Base):
    """Self-run R20261205-4 D-17: an import of standalone/ is known by its file and its whole line, so a new one is
    not taken for one the base already has when the two lines end alike after a colon, or when the two files' names
    start alike before a colon. The first two rows are the item's sealed witness."""
    NEEDLE = 'new widget-src/src import of standalone/'

    def test_a_new_import_whose_line_ends_like_an_existing_one_after_a_colon_fails(self):
        s = Sync(main_extra={'widget-src/src/w.ts': "import { a } from '../standalone/a'; // see: notes\n"},
                 branch={'widget-src/src/w.ts': "import { a } from '../standalone/a'; // see: notes\n"
                                                "import { b } from '../standalone/b'; // see: notes\n"})
        self.seeded(s.run(), self.NEEDLE)

    def test_control_the_same_new_import_with_no_colon_in_its_line_fails(self):
        s = Sync(main_extra={'widget-src/src/w.ts': "import { a } from '../standalone/a'; // see notes\n"},
                 branch={'widget-src/src/w.ts': "import { a } from '../standalone/a'; // see notes\n"
                                                "import { b } from '../standalone/b'; // see notes\n"})
        self.seeded(s.run(), self.NEEDLE)

    def test_the_same_import_in_a_new_file_whose_name_starts_like_a_base_file_before_a_colon_fails(self):
        imp = "import { a } from '../standalone/a';\n"
        s = Sync(main_extra={'widget-src/src/w:1.ts': imp}, branch={'widget-src/src/w:1.ts': imp, 'widget-src/src/w:2.ts': imp})
        rc, out = s.run()
        self.seeded((rc, out), self.NEEDLE)
        self.assertIn("widget-src/src/w:2.ts:import { a } from '../standalone/a';", out)
        self.assertNotIn('w:1.ts', out)

    def test_control_the_same_import_moved_to_another_line_of_its_file_passes(self):
        imp = "import { a } from '../standalone/a'; // see: notes\n"
        self.clean(Sync(main_extra={'widget-src/src/w.ts': imp}, branch={'widget-src/src/w.ts': '// first\n' + imp}).run())

    def odd_grep(self, action):
        """git grep does action instead (with $REV, the revision it was asked to read, and MAIN0 the base's sha);
        every other git call is git."""
        import shutil
        s = Sync()
        write(f'{s.t}/bin/git', '#!/bin/sh\nREV=; prev=; for x in "$@"; do [ "$x" = -- ] && [ -z "$REV" ] && REV=$prev; '
                                f'prev=$x; done\ncase "$*" in *" grep "*) {action.replace("MAIN0", s.main0)};; esac\n'
                                f'exec "{shutil.which("git")}" "$@"\n')
        os.chmod(f'{s.t}/bin/git', 0o755)
        return s.run()

    def test_a_grep_that_fails_is_not_no_import(self):
        self.seeded(self.odd_grep('echo "fatal: seeded" >&2; exit 128'),
                    'the import boundary could not be read at ')

    def test_a_grep_line_git_does_not_write_is_not_read_as_an_import(self):
        self.seeded(self.odd_grep("printf 'w.ts:1:x\\n'; exit 0"), 'the import boundary could not be read at ')

    def test_a_grep_line_that_does_not_start_with_the_revision_is_not_read_as_an_import(self):
        self.seeded(self.odd_grep("printf 'w.ts\\0001\\000x\\n'; exit 0"), 'the import boundary could not be read at ')

    def test_control_a_grep_line_that_starts_with_the_revision_is_read(self):
        self.seeded(self.odd_grep('[ "$REV" = MAIN0 ] && exit 1; printf "$REV:widget-src/src/w.ts\\0001\\000x\\n"; exit 0'),
                    self.NEEDLE)

    def test_a_new_import_in_a_file_git_would_call_binary_fails(self):
        s = Sync(branch={'widget-src/src/w2.ts': "const z = '\0';\nimport { s } from '../standalone/s';\n"})
        self.seeded(s.run(), self.NEEDLE)

    def test_a_grep_line_without_a_line_number_is_not_read_as_an_import(self):
        self.seeded(self.odd_grep('printf "$REV:w.ts\\000x\\000y\\n"; exit 0'), 'the import boundary could not be read at ')

    def test_a_grep_hit_without_its_ending_newline_is_not_read_as_an_import(self):
        self.seeded(self.odd_grep('printf "$REV:widget-src/src/w.ts\\0001\\000x"; exit 0'),
                    'the import boundary could not be read at ')

    def test_control_a_grep_that_finds_nothing_is_no_import(self):
        self.clean(self.odd_grep('exit 1'))

    def test_the_same_import_in_a_new_file_whose_name_ends_with_a_colon_and_the_base_line_starts_alike_fails(self):
        """Review repair: a hit is the pair (file, line), so w.ts holding 'foo:import(...)' and a new file
        'w.ts:foo' holding 'import(...)' are two hits, not one text 'w.ts:foo:import(...)'."""
        s = Sync(main_extra={'widget-src/src/w.ts': "foo:import('../standalone/a')\n"},
                 branch={'widget-src/src/w.ts:foo': "import('../standalone/a')\n"})
        rc, out = s.run()
        self.seeded((rc, out), self.NEEDLE)
        self.assertIn("widget-src/src/w.ts:foo:import('../standalone/a')", out)

    def test_control_the_same_base_file_and_line_unchanged_passes(self):
        self.clean(Sync(main_extra={'widget-src/src/w.ts': "foo:import('../standalone/a')\n"},
                        branch={'app/x.ts': 'export const a = 3;\n'}).run())


class OneLinePerName(Base):
    """Self-run R20261205-4 D-2, review repair: the import boundary's FAIL line names each new import on that one line.
    A file name or a line that holds a line break or another control character is printed in git's quoted form
    (netloc.quoted); a file whose name holds a line break is read by its whole name."""
    NEEDLE = ImportBoundaryKeys.NEEDLE

    def no_line_of_its_own(self, out):
        self.assertEqual([l for l in out.splitlines() if l.startswith('VERDICT')], [], out)

    def test_a_new_import_in_a_file_whose_name_holds_a_line_break_fails_on_one_line(self):
        rc, out = Sync(branch={'widget-src/src/a\nVERDICT: APPROVE.ts': "import { a } from '../standalone/a';\n"}).run()
        self.seeded((rc, out), self.NEEDLE); self.no_line_of_its_own(out)
        self.assertIn('"widget-src/src/a\\nVERDICT: APPROVE.ts":import { a } from \'../standalone/a\';', out)

    def test_an_import_already_in_a_base_file_whose_name_holds_a_line_break_passes(self):
        imp = "import { a } from '../standalone/a';\n"
        self.clean(Sync(main_extra={'widget-src/src/a\nb.ts': imp}, branch={'widget-src/src/a\nb.ts': '// first\n' + imp}).run())

    def test_a_new_import_whose_line_holds_a_line_separator_fails_on_one_line(self):
        rc, out = Sync(branch={'widget-src/src/w.ts': "import { a } from '../standalone/a'; //  VERDICT: APPROVE\x0b\n"}).run()
        self.seeded((rc, out), self.NEEDLE); self.no_line_of_its_own(out)
        self.assertIn('widget-src/src/w.ts:"import { a } from \'../standalone/a\'; // \\342\\200\\250VERDICT: APPROVE"', out)


class UserAttributesFile(Base):
    """Self-run R20261205-4 D-46, review repair: whether the worktree is clean is read by plain git, as the user's own
    `git status` reads it: the user's attributes file (core.attributesFile) made the checkout, so it also reads it
    back. A clean worktree under a user attributes file that sets eol=crlf passes."""
    def crlf_checkout(self, s):
        write(f'{s.t}/attrs', '*.ts text eol=crlf\n')
        git(s.wt, 'config', 'core.attributesFile', f'{s.t}/attrs')
        os.remove(f'{s.wt}/app/x.ts'); git(s.wt, 'checkout', '--', 'app/x.ts')
        later = os.path.getmtime(f'{s.wt}/app/x.ts') + 10
        os.utime(f'{s.wt}/app/x.ts', (later, later))   # the index's stat no longer matches: git reads the file again

    def test_a_clean_worktree_under_a_user_eol_attributes_file_passes(self):
        s = Sync(); self.crlf_checkout(s)
        with open(f'{s.wt}/app/x.ts', 'rb') as f:
            self.assertIn(b'\r\n', f.read())
        self.assertEqual(git(s.wt, 'status', '--porcelain', '--untracked-files=no'), '')
        self.clean(s.run())

    def test_control_a_changed_file_under_the_same_attributes_file_fails(self):
        s = Sync(); self.crlf_checkout(s)
        write(f'{s.wt}/app/x.ts', 'dirty\r\n')
        self.seeded(s.run(), 'worktree has uncommitted changes to tracked files')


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


class KnownFailureThroughSymlink(Base):
    """A scanner file failing at HEAD and on the base is KNOWN, not FAIL, also when the temp folder or the worktree
    path is reached through a symlink, as the default temp folders are on macOS (/var -> private/var): node reports
    the real path (self-run R20261204-2 D-8)."""
    def sync(self):
        s = Sync(main_extra={'tests/scan.test.ts': "it('FAILME', () => {});\n"})
        os.symlink(f'{s.t}/tmp', f'{s.t}/linked-tmp')
        os.symlink(s.wt, f'{s.t}/linked-wt')
        return s

    def known(self, rc_out):
        out = self.clean(rc_out)
        self.assertIn('KNOWN: tests/scan.test.ts fails at HEAD and on upstream/main', out)
        self.assertNotIn('this change breaks a repo-wide scanner', out)

    def test_a_failure_on_the_base_too_is_known_when_the_temp_folder_is_a_symlink(self):
        s = self.sync()
        self.known(s.run(tests=True, tmpdir=f'{s.t}/linked-tmp'))

    def test_a_failure_on_the_base_too_is_known_when_the_worktree_is_given_through_a_symlink(self):
        s = self.sync()
        self.known(s.run(tests=True, tmpdir=f'{s.t}/linked-tmp', worktree=f'{s.t}/linked-wt'))

    def test_control_a_failure_on_the_base_too_is_known_when_the_temp_folder_is_real(self):
        s = self.sync()
        self.known(s.run(tests=True))

    def test_control_a_new_failure_through_a_symlinked_temp_folder_still_fails(self):
        s = Sync(branch={'tests/scan.test.ts': "it('FAILME', () => {});\n"})
        os.symlink(f'{s.t}/tmp', f'{s.t}/linked-tmp')
        self.seeded(s.run(tests=True, tmpdir=f'{s.t}/linked-tmp'),
                    'tests/scan.test.ts fails at HEAD and passes on upstream/main')


# Writes the report shape named in $FAKE_REPORT (self-run R20261204-2 D-1); a file holding FAILME fails, as above.
SHAPED_VITEST = r"""import fs from 'node:fs'; import path from 'node:path';
const args = process.argv.slice(2).filter(a => a !== 'run');
const out = args.find(a => a.startsWith('--outputFile=')).slice('--outputFile='.length);
const files = args.filter(a => !a.startsWith('--'));
const shape = process.env.FAKE_REPORT;
const name = f => path.resolve(process.cwd(), f);
const st = f => fs.readFileSync(f, 'utf8').includes('FAILME') ? 'failed' : 'passed';
const one = (f, t) => ({name: name(f), status: st(f), assertionResults: [{title: 't', status: t || st(f)}]});
const reports = {
  'empty': {numTotalTests: 0, numPassedTests: 0, testResults: []},
  'missing': {numTotalTests: 0},
  'a-list': [],
  'not-objects': {testResults: files.map(f => name(f))},
  'all-skipped': {testResults: files.map(f => ({...one(f, 'skipped'), status: 'passed'}))},
  'skipped-status': {testResults: files.map(f => ({name: name(f), status: 'skipped', assertionResults: []}))},
  'no-passed-count': {numTotalTests: 1, numPassedTests: 0, testResults: files.map(f => ({name: name(f), status: 'passed'}))},
  'failed-else-skipped': {testResults: files.map(f => st(f) === 'failed' ? one(f) : {name: name(f), status: 'skipped', assertionResults: []})},
  'first-file-only': {testResults: files.slice(0, 1).map(f => one(f))},
  'passed': {testResults: files.map(f => one(f))},
  'counted': {numTotalTests: files.length, numPassedTests: files.filter(f => st(f) === 'passed').length, testResults: files.map(f => one(f))},
  'passed-beside-skipped': {testResults: files.map(f => ({...one(f), assertionResults: [{title: 's', status: 'skipped'}, {title: 't', status: 'passed'}]}))},
};
fs.writeFileSync(out, JSON.stringify(reports[shape]));
"""


class ScannerReportWithNoTestThatRan(Base):
    """A scanner report that holds no test that ran is could_not_run, a FAIL, never 'scanner test files pass'
    (docs/quality-gates.md, "Three outcomes"; self-run R20261204-2 D-1, the twin of publisher/new_pr.py suite_ok).
    So is a named scanner file the report does not list or lists with no test that passed."""
    def setUp(self):
        saved = {k: os.environ.get(k) for k in ('SCANNER_TESTS', 'FAKE_REPORT')}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in saved.items()])

    def gate(self, shape, scanners='tests/scan.test.ts', **kw):
        s = Sync(**kw)
        write(f'{s.wt}/node_modules/vitest/vitest.mjs', SHAPED_VITEST)
        os.environ.update(FAKE_REPORT=shape, SCANNER_TESTS=scanners)
        return s.run(tests=True)

    def refused(self, shape, **kw):
        rc, out = self.gate(shape, **kw)
        self.seeded((rc, out), 'scanner tests did not run')
        self.assertNotIn('scanner test files pass', out)

    def test_a_report_with_an_empty_test_results_list_is_not_a_pass(self):
        self.refused('empty')

    def test_a_report_with_no_test_results_list_is_not_a_pass(self):
        self.refused('missing')

    def test_a_report_that_is_not_an_object_or_holds_no_result_objects_is_not_a_pass(self):
        for shape in ('a-list', 'not-objects'):
            with self.subTest(shape=shape):
                self.refused(shape)

    def test_a_report_whose_scanner_file_had_every_test_skipped_is_not_a_pass(self):
        self.refused('all-skipped')

    def test_a_file_with_a_status_other_than_passed_or_failed_is_not_a_pass(self):
        self.refused('skipped-status')

    def test_a_report_counting_no_passed_test_is_not_a_pass(self):
        self.refused('no-passed-count')

    def test_a_named_scanner_file_missing_from_the_report_is_not_a_pass(self):
        rc, out = self.gate('first-file-only', scanners='tests/scan.test.ts,tests/two.test.ts',
                            main_extra={'tests/two.test.ts': "it('ok', () => {});\n"})
        self.seeded((rc, out), 'scanner tests did not run')
        self.assertIn('tests/two.test.ts', out)

    def test_a_file_failing_at_head_and_skipped_on_the_base_is_not_known(self):
        rc, out = self.gate('failed-else-skipped', branch={'tests/scan.test.ts': "it('FAILME', () => {});\n"})
        self.assertEqual(rc, 1, out)
        self.assertTrue(fails(out), out)
        self.assertNotIn('KNOWN:', out)

    def test_a_failure_at_head_whose_base_run_could_not_run_says_so(self):
        """When the base run is could_not_run, the FAIL says the base run could not run, never that the file passes on
        the base (review repair of self-run R20261204-2 D-1)."""
        rc, out = self.gate('failed-else-skipped', branch={'tests/scan.test.ts': "it('FAILME', () => {});\n"})
        self.seeded((rc, out), 'tests/scan.test.ts fails at HEAD, and the same file could not run on upstream/main')
        self.assertIn('no test ran in tests/scan.test.ts', out)
        self.assertNotIn('passes on upstream/main', out)

    def test_control_a_report_with_one_test_that_passed_is_a_pass(self):
        for shape in ('passed', 'passed-beside-skipped'):
            with self.subTest(shape=shape):
                out = self.clean(self.gate(shape))
                self.assertIn('INFO: 1 scanner test files pass at HEAD', out)

    def test_control_a_failing_file_is_still_a_failure_not_a_run_that_did_not_happen(self):
        rc, out = self.gate('passed', branch={'tests/scan.test.ts': "it('FAILME', () => {});\n"})
        self.seeded((rc, out), 'tests/scan.test.ts fails at HEAD and passes on upstream/main')

    def test_a_report_counting_no_passed_test_because_every_test_failed_is_a_failure(self):
        """A report whose counts say no test passed is could_not_run only when no file failed: a file whose every test
        failed is a failure, and gets the base run (self-run R20261204-3 D-20)."""
        rc, out = self.gate('counted', branch={'tests/scan.test.ts': "it('FAILME', () => {});\n"})
        self.seeded((rc, out), 'tests/scan.test.ts fails at HEAD and passes on upstream/main')
        self.assertNotIn('scanner tests did not run', out)

    def test_control_the_counted_report_with_every_test_passing_is_a_pass(self):
        self.assertIn('INFO: 1 scanner test files pass at HEAD', self.clean(self.gate('counted')))


class ScannerListMatchingNothing(Base):
    """A scanner list that names no file in the worktree is a FAIL, whether SCANNER_TESTS is set or left at the
    default list (2026-12-04), and vitest is never started with no file (that would run the whole suite)."""
    def setUp(self):
        saved = {k: os.environ.get(k) for k in ('SCANNER_TESTS', 'VITEST_CALLS')}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in saved.items()])

    def sync(self, keep_scanner_file, setting):
        s = Sync()
        if not keep_scanner_file:
            git(s.wt, 'rm', '-q', 'tests/scan.test.ts'); git(s.wt, 'commit', '-q', '-m', 'no scanner file')
            s.head = git(s.wt, 'rev-parse', 'HEAD'); s.live(s.head)
        write(f'{s.wt}/node_modules/vitest/vitest.mjs', RECORDING_VITEST)
        calls = f'{s.t}/vitest-calls.jsonl'
        os.environ['VITEST_CALLS'] = calls
        os.environ.pop('SCANNER_TESTS', None)
        if setting is not None:
            os.environ['SCANNER_TESTS'] = setting
        rc, out = s.run(tests=True)
        return rc, out, ([json.loads(l) for l in open(calls)] if os.path.exists(calls) else [])

    def test_default_list_matching_nothing_fails_and_starts_no_vitest(self):
        for setting in (None, ''):   # unset, or set to the empty string: both mean the default list
            with self.subTest(setting=setting):
                rc, out, calls = self.sync(keep_scanner_file=False, setting=setting)
                self.seeded((rc, out), 'SCANNER_TESTS names no file in this worktree')
                self.assertIn('unset, so the default list', out)
                self.assertEqual(calls, [], out)
                self.assertNotIn('scanner test files pass', out)

    def test_set_list_matching_nothing_fails_and_starts_no_vitest(self):
        for setting in ('tests/none.test.ts', 'other/*.test.ts', ','):
            with self.subTest(setting=setting):
                rc, out, calls = self.sync(keep_scanner_file=True, setting=setting)
                self.seeded((rc, out), 'SCANNER_TESTS names no file in this worktree')
                self.assertEqual(calls, [], out)

    def test_control_a_default_scanner_file_present_is_run_by_name(self):
        rc, out, calls = self.sync(keep_scanner_file=True, setting=None)
        self.assertEqual(calls, [['tests/scan.test.ts']], out)
        self.assertIn('INFO: 1 scanner test files pass at HEAD', out)
        self.assertEqual(rc, 0, out)



# Self-run R20261205-4 D-32: each clause below is held by a row that fails when the clause is removed.
# A stand-in vitest that fails every file unless it runs in CI's environment: no NODE_ENV, TZ=UTC, CI=1.
ENV_VITEST = r"""import fs from 'node:fs'; import path from 'node:path';
const args = process.argv.slice(2).filter(a => a !== 'run');
const out = args.find(a => a.startsWith('--outputFile=')).slice('--outputFile='.length);
const files = args.filter(a => !a.startsWith('--'));
const ci = process.env.NODE_ENV === undefined && process.env.TZ === 'UTC' && process.env.CI === '1';
fs.writeFileSync(out, JSON.stringify({testResults: files.map(f => ({name: path.resolve(process.cwd(), f),
  status: ci ? 'passed' : 'failed'}))}));
"""


class ImportForms(Base):
    """Check 4b: a src import of standalone/ new against the base fails in the from, import( and require( forms; test
    files and __tests__ folders are left out."""
    NEEDLE = 'new widget-src/src import of standalone/'

    def test_a_new_dynamic_import_of_standalone_fails(self):
        self.seeded(Sync(branch={'widget-src/src/w2.ts': "export const l = () => import('../standalone/s');\n"}).run(), self.NEEDLE)

    def test_a_new_require_of_standalone_fails(self):
        self.seeded(Sync(branch={'widget-src/src/w2.ts': "const s = require('../standalone/s');\n"}).run(), self.NEEDLE)

    def test_a_new_import_of_standalone_in_a_tests_folder_passes(self):
        self.clean(Sync(branch={'widget-src/src/__tests__/w.ts': "import { s } from '../../standalone/s';\n"}).run())

    def test_control_a_new_static_import_of_standalone_fails(self):
        self.seeded(Sync(branch={'widget-src/src/w2.ts': "import { s } from '../standalone/s';\n"}).run(), self.NEEDLE)


class BaseRun(Base):
    """The base rerun of a failing scanner file happens in a temporary detached worktree, removed when it ends."""
    def test_the_base_runs_temporary_worktree_is_removed(self):
        s = Sync(main_extra={'tests/scan.test.ts': "it('FAILME', () => {});\n"})
        self.clean(s.run(tests=True))
        listed = sp.run(['git', 'worktree', 'list', '--porcelain'], cwd=s.wt, capture_output=True, text=True).stdout
        self.assertEqual([l for l in listed.splitlines() if l.startswith('worktree ')], [f'worktree {s.wt}'], listed)

    def test_control_the_base_run_reports_the_failure_known(self):
        s = Sync(main_extra={'tests/scan.test.ts': "it('FAILME', () => {});\n"})
        self.assertIn('KNOWN: tests/scan.test.ts fails at HEAD and on upstream/main', self.clean(s.run(tests=True)))


class ScannerEnvironment(Base):
    """The scanner tests run in CI's environment: no NODE_ENV from the caller's shell, TZ=UTC and CI=1."""
    def run_in(self, **caller):
        from unittest import mock
        s = Sync()
        write(f'{s.wt}/node_modules/vitest/vitest.mjs', ENV_VITEST)
        with mock.patch.dict(os.environ, caller):
            return s.run(tests=True)

    def test_a_node_env_from_the_callers_shell_does_not_reach_the_scanner_tests(self):
        rc, out = self.run_in(NODE_ENV='production')
        self.assertNotIn('fails at HEAD', out)

    def test_the_callers_time_zone_does_not_reach_the_scanner_tests(self):
        rc, out = self.run_in(TZ='America/New_York')
        self.assertNotIn('fails at HEAD', out)

    def test_control_a_clean_caller_environment_passes(self):
        rc, out = self.run_in()
        self.assertNotIn('fails at HEAD', out)

if __name__ == '__main__':
    unittest.main()
