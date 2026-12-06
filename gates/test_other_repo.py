#!/usr/bin/env python3
"""The gates on a repository they were not written for (2026-12-01). The fixture is a tiny throwaway repository with
NO remote and NO story file: two commits on one branch, a fix folder beside it. The settings are the ones GATES.md
lists under "On another repository": BASE_REF=<the base sha>, NO_FETCH=1, STORY_FILE=none, SCANNER_TESTS=none.
For prepost_check.py, presync_check.py and ../publisher/new_pr.py each general check trips on a seeded fault and stays
quiet on the clean input, and the N/A lines are there and counted in the summary line. A `gh` that fails and records
every call is first on PATH: a test that reads GitHub fails. timeshift.py runs a caller's command (python3 here).
Class NoGhUnderNoFetch (2026-12-02) is the same repository with a story file: under NO_FETCH=1 prepost_check.py,
presync_check.py, pr_facts.py and the publisher start no gh process, with and without the saved reads
scripts/save_reads.py writes for a repository with no remote.
Run: python3 -m unittest test_other_repo -v      (needs git; one presync test needs node)
PREPOST_CHECK, PRESYNC_CHECK and NEW_PR point the tests at another copy of a script, as in the other test files."""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env; see hermetic.py)
import hashlib, json, os, shutil, subprocess as sp, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gates as G  # noqa: E402
import pr_facts as PF  # noqa: E402
import test_prepost_check as TP  # noqa: E402  (sets SCRATCH and AGENT_NAME; _tmp, git, write)
import test_presync_check as TS  # noqa: E402
import test_new_pr as TN  # noqa: E402

EM, LB, VERDICT, HARM = TP.EM, TP.LB, TP.VERDICT, TP.HARM + '2'
NA = 'N/A: no story file on this repository (STORY_FILE=none)'
TITLE = 'Keep Send off while a note is sending'
BODY = f"""## What happens
The button stays off until the note is sent.

{PF.MARKER}

## Not tested
A real browser.

Prepared by Agent Example, the owner's AI agent.
"""
# run_mutants.py names a mutated copy of gates.py in GATES_PY; the publisher then loads the gates from that folder.
GATES_DIR = os.path.dirname(os.environ['GATES_PY']) if os.environ.get('GATES_PY') else HERE
TOKEN = 'gh' + 'p_' + 'Zq7Wm3Kx' * 4 + 'Pt9R'      # token-shaped, assembled here so this file holds no such text
# The real gitleaks binary, named by REAL_GITLEAKS or found on PATH: a test that needs it is skipped without one.
REAL_GITLEAKS = os.path.abspath(os.environ.get('REAL_GITLEAKS') or shutil.which('gitleaks') or '/nonexistent/gitleaks')
FAILING_GH = '#!/bin/sh\necho "$*" >> "{log}"\necho "gh must not be called on this repository" >&2\nexit 9\n'


# The stand-in gitleaks prints its arguments, the two settings that could choose its rules, the config file and the
# ignore list it was handed, and leaves with the given status: exit_status for `gitleaks dir`, git_status for
# `gitleaks git`.
LEAKS = '''#!/bin/sh
status={exit_status}
[ "$1" = git ] && status={git_status}
echo "args: $*"
echo "env: ${{GITLEAKS_CONFIG-unset}} ${{GITLEAKS_CONFIG_TOML-unset}}"
while [ $# -gt 0 ]; do
  case "$1" in
    --config) echo "config<<$(cat "$2")>>";;
    --gitleaks-ignore-path) echo "ignore<<$(cat "$2/.gitleaksignore" 2>/dev/null)>>";;
  esac
  shift
done
exit $status
'''
# The same stand-in in its scanning form (leaks_exit='scan'): one rule, the GitHub token shape. `dir` reads the files
# of the folder and, as gitleaks does, skips a line holding gitleaks:allow; `git` reads the lines that the commits named
# by --log-opts add (the options split on spaces, as gitleaks splits them, so --diff-merges=remerge reaches git log
# and a merge commit's own lines are read), and skips such a line too unless it is given --ignore-gitleaks-allow.
# Values are never printed.
SCAN_LEAKS = '''#!/bin/sh
echo "args: $*"
mode=$1; shift; range=--all; honour=yes
for a in "$@"; do
  case "$a" in
    --log-opts=*) range=${a#--log-opts=};;
    --ignore-gitleaks-allow) honour=no;;
  esac
done
shape='gh[p]_[A-Za-z0-9]{36}'
if [ "$mode" = dir ]; then
  hits=$(grep -rE --exclude-dir=.git "$shape" . | grep -v 'gitleaks:allow')
else
  hits=$(git log -p $range | grep -E "^[+].*$shape")
  [ $honour = yes ] && hits=$(printf '%s' "$hits" | grep -v 'gitleaks:allow')
fi
if [ -n "$hits" ]; then echo "leak found ($mode)"; exit 1; fi
exit 0
'''
DEFAULT_RULES = 'config<<[extend]\nuseDefault = true>>'


class Plain:
    """site (a repository with no remote and no story file, on branch fix/x one commit above its base), items/D-1 (the
    fix folder: title, body, claims, STATE.json, the three checks) and tools/gitleaks (a stand-in binary)."""
    def __init__(self, files=None, msg='Keep Send off while a note is sending', leaks_exit=0, base_files=None,
                 git_leaks_exit=None):
        self.t = TP._tmp('other-')
        self.wt, self.folder = f'{self.t}/site', f'{self.t}/items/D-1'
        os.makedirs(self.wt); os.makedirs(self.folder); os.makedirs(f'{self.t}/bin'); os.makedirs(f'{self.t}/ledger')
        TP.git(self.wt, 'init', '-q', '-b', 'trunk')
        TP.write(f'{self.wt}/index.html', '<p>hello</p>\n'); TP.write(f'{self.wt}/assets/form.js', 'var a = 1;\nvar b = 1;\n')
        for p, c in (base_files or {}).items():
            TP.write(f'{self.wt}/{p}', c)
        TP.git(self.wt, 'add', '.'); TP.git(self.wt, 'commit', '-q', '-m', 'snapshot')
        self.base = TP.git(self.wt, 'rev-parse', 'HEAD')
        TP.git(self.wt, 'checkout', '-q', '-b', 'fix/x')
        self.head = self.commit({'assets/form.js': 'var a = 2;\nvar b = 1;\n', **(files or {})}, msg)
        assert TP.git(self.wt, 'remote') == ''
        self.gh_log = f'{self.t}/gh-calls.log'
        TP.write(f'{self.t}/bin/gh', FAILING_GH.format(log=self.gh_log)); os.chmod(f'{self.t}/bin/gh', 0o755)
        self.leaks(leaks_exit, git_leaks_exit)
        F = self.folder
        TP.write(f'{F}/pr-title.txt', TITLE); TP.write(f'{F}/pr-body.md', BODY); TP.write(f'{F}/claims.md', '## Claims\n- x\n')
        self.state(); self.checks()

    def merge_only_line(self, line, msg='Keep Send off while a note is sending'):
        """a side branch from the base merged into fix/x by a merge commit that alone adds assets/cfg.js with line,
        then a commit that removes it: the tree and the branch's diff hold no such line; only the merge commit adds it."""
        TP.git(self.wt, 'checkout', '-q', '-b', 'side', self.base)
        self.commit({'side.txt': 'side\n'}, 'Side work')
        TP.git(self.wt, 'checkout', '-q', 'fix/x')
        TP.git(self.wt, 'merge', '-q', '--no-ff', '--no-commit', 'side')
        self.commit({'assets/cfg.js': line + '\n'}, 'Merge side')
        assert len(TP.git(self.wt, 'rev-parse', 'HEAD^@').split()) == 2
        os.remove(f'{self.wt}/assets/cfg.js'); self.commit({}, msg)
        self.state(); self.checks()

    def commit(self, files, msg):
        for p, c in files.items():
            TP.write(f'{self.wt}/{p}', c)
        TP.git(self.wt, 'add', '-A'); TP.git(self.wt, 'commit', '-q', '-m', msg)
        self.head = TP.git(self.wt, 'rev-parse', 'HEAD')
        return self.head

    def state(self, head=None):
        TP.write(f'{self.folder}/STATE.json', json.dumps({'worktree': self.wt, 'branch': 'fix/x', 'head': head or self.head}))

    def checks(self, head=None, **first):
        for name, line in (('review.md', 'VERDICT: APPROVE'), ('adversary.md', 'ADVERSARY: CLEAR'), ('brad-adversary.md', 'BRAD-ADVERSARY: CLEAR')):
            TP.write(f'{self.folder}/{name}', f'{first.get(name, line)}\nHEAD: {head or self.head}\n')

    def leaks(self, exit_status, git_status=None):
        """the stand-in gitleaks: it prints its arguments and leaves with exit_status (git_status for `gitleaks git`,
        the same when None); 'scan' installs its scanning form; a path links that real gitleaks binary in its place;
        None removes the binary."""
        d = f'{self.t}/tools/gitleaks'
        if isinstance(exit_status, str) and os.path.isabs(exit_status):
            os.makedirs(d, exist_ok=True); os.symlink(exit_status, f'{d}/gitleaks')
            TP.write(f'{d}/gitleaks.sha256', TP.sha256_of(exit_status) + '\n')
            return
        if exit_status is None:
            if os.path.exists(f'{d}/gitleaks'):
                os.remove(f'{d}/gitleaks')
            return
        text = SCAN_LEAKS if exit_status == 'scan' else LEAKS.format(
            exit_status=exit_status, git_status=exit_status if git_status is None else git_status)
        TP.write(f'{d}/gitleaks', text); os.chmod(f'{d}/gitleaks', 0o755)
        with open(f'{d}/gitleaks', 'rb') as fh:
            TP.write(f'{d}/gitleaks.sha256', hashlib.sha256(fh.read()).hexdigest() + '\n')

    def env(self, **over):
        env = dict(os.environ, ROOT=self.t, PATH=f'{self.t}/bin:' + os.environ['PATH'], GATES_DIR=GATES_DIR,
                   PUBLISH_LEDGER_DIR=f'{self.t}/ledger', AGENT_NAME='Agent Example',
                   BASE_REF=self.base, NO_FETCH='1', STORY_FILE='none', SCANNER_TESTS='none')
        for k in ('GH_FORK_OWNER', 'UPSTREAM_REPO', 'PUBLISH'):
            env.pop(k, None)
        for k, v in over.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
        return env

    def _run(self, args, over):
        p = sp.run([sys.executable, '-I', *args], capture_output=True, text=True, env=self.env(**over), timeout=180)
        return p.returncode, p.stdout + p.stderr

    def prepost(self, *extra, **over):
        return self._run([TP.SCRIPT, '--worktree', self.wt, '--title-file', f'{self.folder}/pr-title.txt',
                          '--body-file', f'{self.folder}/pr-body.md', *extra], over)

    def presync(self, *extra, **over):
        return self._run([TS.SCRIPT, '--worktree', self.wt, *extra], over)

    def publish(self, *extra, **over):
        return self._run([TN.SCRIPT, self.folder, '--gates-20261104', *extra], over)

    def gh_calls(self):
        return open(self.gh_log).read() if os.path.exists(self.gh_log) else ''


def lines(out, start):
    return [l for l in out.splitlines() if l.startswith(start)]


class Base(unittest.TestCase):
    def summary(self, out, name, word='FAIL'):
        """exactly one summary line; its first count is the number of FAIL (REFUSED) lines and its N/A count the
        number of N/A lines. Returns the line."""
        s = lines(out, name + ': ')
        self.assertEqual(len(s), 1, out)
        self.assertRegex(s[0], rf'^{name}: {len(lines(out, word + ": "))} {word}, \d+ WARN, {len(lines(out, "N/A: "))} N/A; ')
        return s[0]


# ---------------------------------------------------------------- prepost_check.py
PREPOST_NA = 4      # check 1, check 2, check 4 (story ids) and the shared health logic rule


class Prepost(Base):
    def seeded(self, rc_out, needle, n_na=PREPOST_NA):
        rc, out = rc_out
        self.summary(out, 'prepost_check')
        self.assertTrue(lines(out, 'FAIL: '), out)
        self.assertTrue(all(needle in l for l in lines(out, 'FAIL: ')), out)
        self.assertEqual(rc, 1, out)
        self.assertEqual(len(lines(out, 'N/A: ')), n_na, out)     # what does not apply is still said
        return out

    def test_clean_fix_passes_and_says_what_does_not_apply(self):
        f = Plain()
        rc, out = f.prepost()
        self.assertEqual((rc, lines(out, 'FAIL: ')), (0, []), out)
        self.assertEqual(len(lines(out, NA + ': check ')), 3, out)
        self.assertIn('N/A: this repository has no packages/health-core/src on the base', out)
        self.assertRegex(self.summary(out, 'prepost_check'), r'^prepost_check: 0 FAIL, \d+ WARN, 4 N/A; files=1 added=1 ')
        self.assertNotIn('title names no AC id', out)             # a story check: not run, not half run
        self.assertEqual(f.gh_calls(), '', 'no GitHub read on a repository with no story file')

    def test_each_general_text_check_trips_on_its_seeded_fault(self):
        f = Plain()
        cases = (
            ('body', BODY.replace('The button', 'The button ' + EM), 'body contains an em dash'),
            ('title', TITLE + ' (' + LB + ')', 'title says "' + LB + '"'),
            ('body', BODY.replace('Prepared by Agent Example', 'Prepared by me'), 'lacks the "Prepared by Agent Example" attribution'),
            ('body', BODY.replace(PF.MARKER, ''), 'body has no "<!-- generated-facts -->" line'),
            ('body', BODY.replace('The button', 'It is 3 commits behind main. The button'), 'body states a behind-main count by hand'),
            ('body', BODY.replace('## Not tested', 'Not tested:'), 'body has no "Not tested"'),
            ('body', BODY.replace('The button', 'It covers every input form. The button'), 'universal claim(s) in the body/story'),
            ('body', BODY + '\n`assets/form.js` is untouched.\n', 'body says `assets/form.js` is untouched'),
            ('body', BODY.replace('The button', 'Net prod-LOC: +7. The button'), 'body states net prod-LOC +7 by hand'),
            ('body', BODY + f'\n{VERDICT} APPROVE\n', 'body has a line starting "' + VERDICT + '"'),
            ('title', TITLE + ' (' + HARM + ')', 'title names the private harm class'),
        )
        for which, text, needle in cases:
            with self.subTest(needle):
                TP.write(f'{f.folder}/pr-title.txt', text if which == 'title' else TITLE)
                TP.write(f'{f.folder}/pr-body.md', text if which == 'body' else BODY)
                self.seeded(f.prepost(), needle)

    def test_each_general_folder_check_trips_on_its_seeded_fault(self):
        f = Plain()
        TP.write(f'{f.folder}/HOLD.md', 'held\n')
        self.seeded(f.prepost(), 'HOLD.md in ')
        os.remove(f'{f.folder}/HOLD.md')
        TP.write(f'{f.t}/items/POSTING-PAUSED.md', 'pause\n')
        self.seeded(f.prepost(), 'POSTING-PAUSED.md in ')
        os.remove(f'{f.t}/items/POSTING-PAUSED.md')
        os.remove(f'{f.folder}/claims.md')
        self.seeded(f.prepost(), 'no claims.md beside the PR text')
        TP.write(f'{f.folder}/claims.md', '## Claims\n- x\n')
        self.seeded(f.prepost(AGENT_NAME=''), 'AGENT_NAME is not set')

    def test_each_general_diff_check_trips_on_its_seeded_fault(self):
        big = ''.join(f'var v{i} = {i};\n' for i in range(260))
        self.seeded(Plain(files={'assets/big.js': big}, msg='big\n\nNet prod-LOC: +260').prepost(),
                    '261 added lines outside the story (budget 150; over 250 is split)')
        mid = ''.join(f'var v{i} = {i};\n' for i in range(200))
        self.seeded(Plain(files={'assets/mid.js': mid}, msg='mid\n\nNet prod-LOC: +200').prepost(),
                    '201 added lines outside the story (budget 150): add a body line')
        self.seeded(Plain(msg='fix\n\nNet prod-LOC: +5').prepost(), 'newest commit message states net prod-LOC +5')
        self.seeded(Plain(msg=f'fix\n\n{VERDICT} APPROVE').prepost(), 'commit message ')
        self.seeded(Plain(msg=f'fix\n\n{HARM}').prepost(), 'names the private harm class')

    def test_base_that_does_not_resolve_is_one_fail_after_the_text_checks_ran(self):
        f = Plain()
        TP.write(f'{f.folder}/pr-body.md', BODY.replace('The button', 'The button ' + EM))
        rc, out = f.prepost(BASE_REF='no-such-ref')
        self.summary(out, 'prepost_check')
        got = lines(out, 'FAIL: ')
        self.assertEqual(len(got), 2, out)
        self.assertIn('body contains an em dash', got[0])         # the general text check ran first
        self.assertIn('could not run to the end, so this is not a pass: the base no-such-ref and HEAD have no merge base', got[1])
        self.assertEqual(rc, 1)
        self.assertNotIn('Traceback', out)

    def test_story_file_that_should_be_there_and_is_not_is_a_fail_not_a_stop(self):
        f = Plain()
        TP.write(f'{f.folder}/HOLD.md', 'held\n')
        rc, out = f.prepost(STORY_FILE=None)          # the default: docs/user-stories.md, which this repository lacks
        self.summary(out, 'prepost_check')
        got = lines(out, 'FAIL: ')
        self.assertEqual(len(got), 2, out)
        self.assertIn('HOLD.md in ', got[0])
        self.assertIn('the story file docs/user-stories.md is not on ', got[1])
        self.assertIn('did not run and this is not a pass', got[1])
        self.assertEqual(lines(out, NA), [], out)     # nothing is called N/A that was only missing
        self.assertEqual(rc, 1)
        self.assertEqual(f.gh_calls(), '')
        os.remove(f'{f.folder}/HOLD.md')
        rc, out = f.prepost(STORY_FILE='notes/stories.md')
        self.assertIn('FAIL: the story file notes/stories.md is not on ', out)

    def test_settings_that_are_not_plain_names_are_refused(self):
        f = Plain()
        for over, needle in (({'UPSTREAM_REPO': '--repo=x'}, "setting UPSTREAM_REPO='--repo=x' is not a plain repository name"),
                             ({'BASE_REF': '--upload-pack=x'}, "setting BASE_REF='--upload-pack=x' is not a plain name"),
                             ({'STORY_FILE': '../x.md'}, "setting STORY_FILE='../x.md' is not a plain name")):
            with self.subTest(needle):
                rc, out = f.prepost(**over)
                self.summary(out, 'prepost_check')
                self.assertEqual([needle in l for l in lines(out, 'FAIL: ')], [True], out)
                self.assertEqual(rc, 1)

    def test_story_repository_under_no_fetch_says_the_branches_were_not_read(self):
        # the first repository's fixture (a story file, an upstream remote), with NO_FETCH=1 and nothing else set
        f = TP.Fix()
        f.brad_branch('claude/brad-a', TP.STORY0.replace('- AC1: one\n', '- AC1: one\n- AC2: brads\n'))
        self.assertIn("Brad's branch brad/claude/brad-a adds US-01 AC2", f.run()[1])     # control: read when fetching
        os.environ['NO_FETCH'] = '1'
        try:
            rc, out = f.run()
        finally:
            del os.environ['NO_FETCH']
        self.assertEqual((rc, lines(out, 'FAIL: ')), (0, []), out)
        self.assertIn("N/A: fetch not run (NO_FETCH=1): the maintainer's recent claude/* branches were not read", out)
        self.assertIn('N/A: open PRs not read (NO_FETCH=1): gh is never called', out)
        self.assertRegex(self.summary(out, 'prepost_check'), r', 3 N/A; ')      # these two, and the shared health logic rule


# ---------------------------------------------------------------- presync_check.py
class Presync(Base):
    def seeded(self, rc_out, *needles):
        rc, out = rc_out
        self.summary(out, 'presync_check')
        got = lines(out, 'FAIL: ')
        self.assertEqual(len(got), len(needles), out)
        for l, needle in zip(got, needles):
            self.assertIn(needle, l)
        self.assertEqual(rc, 1, out)
        return out

    def test_clean_branch_passes_and_says_what_does_not_apply(self):
        f = Plain()
        rc, out = f.presync('--state', f'{f.folder}/STATE.json')
        self.assertEqual((rc, lines(out, 'FAIL: ')), (0, []), out)
        self.assertIn(f'N/A: fetch not run (NO_FETCH=1): the base {f.base} is used as it stands locally', out)
        self.assertIn('N/A: this repository has no widget-src/src at HEAD', out)
        self.assertIn('N/A: no repo-wide scanner tests on this repository (SCANNER_TESTS=none)', out)
        self.assertEqual(self.summary(out, 'presync_check'),
                         f'presync_check: 0 FAIL, 0 WARN, 3 N/A; HEAD {f.head[:12]}; {f.base} {f.base[:12]}')
        self.assertIn('N/A: scanner tests not run (--no-tests)', f.presync('--no-tests')[1])

    def test_each_general_check_trips_on_its_seeded_fault(self):
        f = Plain()
        self.seeded(f.presync('--head', f.base), f'--head {f.base[:12]} != worktree HEAD {f.head[:12]}')
        TP.write(f'{f.t}/STATE.json', json.dumps({'head': f.base}))
        self.seeded(f.presync('--state', f'{f.t}/STATE.json'), f'STATE head {f.base[:12]} != worktree HEAD')
        TP.git(f.wt, 'checkout', '-q', '-b', 'moved', f.base)      # a base that changed the same line
        moved = f.commit({'assets/form.js': 'var a = 3;\nvar b = 1;\n'}, 'moved')
        TP.git(f.wt, 'checkout', '-q', 'fix/x')
        out = self.seeded(f.presync(BASE_REF=moved), f'HEAD conflicts with {moved} {moved[:12]} in: assets/form.js')
        self.assertEqual(len(lines(out, 'N/A: ')), 3, out)
        TP.write(f'{f.wt}/index.html', 'dirty\n')
        self.seeded(f.presync(), 'worktree has uncommitted changes to tracked files')

    def test_fetch_that_should_run_and_cannot_is_a_fail_after_the_general_checks(self):
        f = Plain(); TP.write(f'{f.wt}/index.html', 'dirty\n')
        # the first repository's defaults on a repository with no remote: nothing is N/A, each missing piece is a FAIL
        out = self.seeded(f.presync(BASE_REF=None, NO_FETCH=None), 'worktree has uncommitted changes',
                          'the base was not fetched (git fetch -q upstream', 'the base upstream/main does not name a commit')
        self.assertIn('upstream/main unresolved', self.summary(out, 'presync_check'))
        self.assertEqual(lines(out, 'N/A: '), [], out)
        # a base that names no remote, and no word that fetching is off: refused, and the merge check still runs
        out = self.seeded(Plain().presync(NO_FETCH=None), 'the base was not fetched: the base ', )
        self.assertIn('is not <remote>/<branch>', out)
        self.assertEqual(len(lines(out, 'N/A: ')), 2, out)
        # NO_FETCH=1 and a base that is not there
        self.seeded(Plain().presync(BASE_REF='no-such-ref'), 'the base no-such-ref does not name a commit')

    def test_scanner_tests_named_by_the_setting(self):
        f = Plain(files={'checks/scan.test.ts': "it('ok', () => {});\n", 'node_modules/vitest/vitest.mjs': TS.FAKE_VITEST})
        self.seeded(f.presync(SCANNER_TESTS='checks/none.test.ts,other/*.test.ts'), 'SCANNER_TESTS names no file in this worktree')
        rc, out = f.presync(SCANNER_TESTS='checks/*.test.ts')
        self.assertEqual((rc, lines(out, 'FAIL: ')), (0, []), out)
        self.assertIn('INFO: 1 scanner test files pass at HEAD', out)
        f.commit({'checks/scan.test.ts': "it('FAILME', () => {});\n"}, 'break the scanner')
        # the file is not on the base, so the base run could not run, and the FAIL says so (review repair of D-1)
        out = self.seeded(f.presync(SCANNER_TESTS='checks/*.test.ts'),
                          'checks/scan.test.ts fails at HEAD, and the same file could not run on ')
        self.assertNotIn('passes on', out)
        rc, out = f.presync(SCANNER_TESTS='/etc/passwd')
        self.assertIn("FAIL: presync_check could not run to the end, so this is not a pass: setting SCANNER_TESTS holds '/etc/passwd'", out)

    def test_the_node_of_node_bin_dir_runs_the_scanner_tests(self):
        # 2026-12-02, dry run R20261202-1: the gates looked only at $ROOT/tools/node22, and loop.env's NODE_BIN_DIR
        # was not read. A stand-in node in NODE_BIN_DIR records each call and hands it to the real one.
        import shutil
        real = shutil.which('node')
        if not real:
            self.skipTest('needs node')
        f = Plain(files={'checks/scan.test.ts': "it('ok', () => {});\n", 'node_modules/vitest/vitest.mjs': TS.FAKE_VITEST})
        d, log = f'{f.t}/node-bin', f'{f.t}/node-calls.log'
        TP.write(f'{d}/node', f'#!/bin/sh\necho called >> "{log}"\nexec "{real}" "$@"\n'); os.chmod(f'{d}/node', 0o755)
        rc, out = f.presync(SCANNER_TESTS='checks/*.test.ts', NODE_BIN_DIR=d)
        self.assertEqual((rc, lines(out, 'FAIL: ')), (0, []), out)
        self.assertTrue(os.path.exists(log), 'the node in NODE_BIN_DIR ran')
        os.remove(log)
        rc, out = f.presync(SCANNER_TESTS='checks/*.test.ts', NODE_BIN_DIR=None)     # the control: unset, not that one
        self.assertEqual(rc, 0, out)
        self.assertFalse(os.path.exists(log))

    def test_the_scanner_tests_run_with_extra_path_after_the_node_folder(self):
        """2026-12-06 (self-run R20261205-4 D-7): EXTRA_PATH is "extra PATH entries for the suite" (loopenv.py), the
        folder preflight checks OpenSSL in; the scanner tests run with it right after the Node folder
        (gates.suite_path). A stand-in node in NODE_BIN_DIR records the PATH it was started with."""
        import shutil
        real = shutil.which('node')
        if not real:
            self.skipTest('needs node')
        f = Plain(files={'checks/scan.test.ts': "it('ok', () => {});\n", 'node_modules/vitest/vitest.mjs': TS.FAKE_VITEST})
        d, log, extra = f'{f.t}/node-bin', f'{f.t}/node-path.log', f'{f.t}/openssl3/bin'
        TP.write(f'{d}/node', f'#!/bin/sh\necho "$PATH" >> "{log}"\nexec "{real}" "$@"\n'); os.chmod(f'{d}/node', 0o755)
        rc, out = f.presync(SCANNER_TESTS='checks/*.test.ts', NODE_BIN_DIR=d, EXTRA_PATH=extra)
        self.assertEqual((rc, lines(out, 'FAIL: ')), (0, []), out)
        self.assertEqual(TN.read(log).splitlines()[0].split(':')[:2], [d, extra])
        os.remove(log)
        rc, out = f.presync(SCANNER_TESTS='checks/*.test.ts', NODE_BIN_DIR=d, EXTRA_PATH=None)   # control: unset
        self.assertEqual(rc, 0, out)
        self.assertNotIn(extra, TN.read(log))
        self.assertNotIn('::', TN.read(log).splitlines()[0])

    def test_a_stop_or_an_unhandled_error_still_ends_with_the_summary_line(self):
        f = Plain()
        rc, out = f._run([TS.SCRIPT, '--worktree', '/etc'], {})
        self.seeded((rc, out), 'presync_check could not run to the end, so this is not a pass: path')
        TP.write(f'{f.t}/STATE.json', '{"head": ')
        rc, out = f.presync('--state', f'{f.t}/STATE.json')
        self.seeded((rc, out), 'presync_check stopped on an error it does not handle (JSONDecodeError')
        self.assertIn('Traceback', out)
        rc, out = f.presync('--no-such-flag')
        self.assertEqual(rc, 2); self.assertIn('FAIL: presync_check could not run to the end, so this is not a pass: bad arguments', out)


# ---------------------------------------------------------------- ../publisher/new_pr.py
class Publisher(Base):
    def refused(self, rc_out, *needles):
        rc, out = rc_out
        self.summary(out, 'new_pr', 'REFUSED')
        self.assertEqual(rc, 1, out)
        for needle in needles:
            self.assertIn('REFUSED: ' + needle, out)
        return out

    def test_clean_folder_runs_every_gate_in_a_dry_run(self):
        f = Plain()
        rc, out = f.publish()
        self.assertEqual((rc, lines(out, 'REFUSED: ')), (0, []), out)
        self.assertIn(f'N/A: fetch not run (NO_FETCH=1): the base {f.base} is used as it stands locally', out)
        self.assertIn(NA + ': the story checks', out)
        self.assertIn('N/A: the push and the pull request are not available on this repository (NO_FETCH=1', out)
        self.assertIn("WARN: the repository's own secret rules were not found (tools/secret-rules.mjs is not on", out)
        self.assertIn("WARN: the repository's own gitleaks rules were not found (no .gitleaks.toml on the base " + f.base + ")", out)
        self.assertIn('presync_check: 0 FAIL, 0 WARN, 3 N/A; ', out)
        self.assertIn('prepost_check: 0 FAIL, ', out)
        self.assertIn(f'fix/x @{f.head[:8]} (0 commits behind {f.base}; merge clean): {TITLE}; '
                      'secret check ok (kit shape rules): no secret-shaped text on 1 added lines', out)
        self.assertEqual(self.summary(out, 'new_pr', 'REFUSED'), 'new_pr: 0 REFUSED, 2 WARN, 3 N/A; dry run (nothing pushed)')
        for log in ('presync-check.log', 'prepost-check.log'):
            self.assertIn('_check: 0 FAIL, ', TN.read(f'{f.folder}/{log}'))
        final = TN.read(f'{f.folder}/pr-body.final.md')
        self.assertIn('Open PRs on the same code files: not checked (NO_FETCH=1: no remote was read).', final)
        self.assertNotIn('user-stories', final)
        self.assertEqual(f.gh_calls(), '')
        self.assertFalse(os.path.exists(f'{f.folder}/PUSHED')); self.assertFalse(os.path.exists(f'{f.t}/ledger/published.jsonl'))

    def test_each_folder_gate_trips_on_its_seeded_fault(self):
        f = Plain()
        for name in ('HOLD.md', 'STALLED.md', 'SECURITY-ROUTE.md'):
            TP.write(f'{f.folder}/{name}', 'x\n')
            self.refused(f.publish(), f'{name} present')
            os.remove(f'{f.folder}/{name}')
        TP.write(f'{f.folder}/TEXT-DEFERRED.md', 'x\n')
        self.refused(f.publish(), 'TEXT-DEFERRED.md present: v0.9 does not honour it')
        os.remove(f'{f.folder}/TEXT-DEFERRED.md')
        TP.write(f'{f.t}/ledger/published.jsonl', json.dumps({'branch': 'fix/x', 'number': 1}) + '\n')
        self.refused(f.publish(), 'already published')
        os.remove(f'{f.t}/ledger/published.jsonl')
        for name, first, needle in (('review.md', 'CHANGES REQUESTED', 'review check: latest review is not APPROVE'),
                                    ('adversary.md', 'ADVERSARY: BLOCKING', 'adversary check: adversary: BLOCKING'),
                                    ('brad-adversary.md', 'BRAD-ADVERSARY: BLOCKING', 'maintainer pass: brad-adversary.md is not')):
            f.checks(**{name: first})
            self.refused(f.publish(), needle)
        f.checks(head=f.base)                                     # all three clear, on another commit
        self.refused(f.publish(), 'review check: latest review HEAD line does not match', 'adversary check: adversary HEAD line',
                     'maintainer pass: ')
        f.checks()
        f.state(head=f.base); f.checks(head=f.base)
        self.refused(f.publish(), 'worktree HEAD != STATE head')
        f.state(); f.checks()
        TP.write(f'{f.wt}/index.html', 'dirty\n')
        self.refused(f.publish(), 'worktree dirty')

    def test_words_check_trips_before_any_fetch(self):
        f = Plain(); TP.write(f'{f.folder}/pr-body.md', BODY + f'\n{VERDICT} APPROVE\n')
        self.refused(f.publish(), 'words check: body has a line starting "' + VERDICT + '"', 'prepost_check failed')
        f = Plain(msg=f'fix\n\n{HARM}')
        self.refused(f.publish(), 'words check: commit message ')
        # with a base that is not there the title and the body are still read, and the run says the commits were not
        f = Plain(); TP.write(f'{f.folder}/pr-title.txt', TITLE + ' (' + HARM + ')')
        out = self.refused(f.publish(BASE_REF='no-such-ref'), 'words check: title names the private harm class',
                           'the base no-such-ref does not name a commit in the worktree')
        self.assertIn('WARN: words check: the base no-such-ref does not resolve, so only the title and the body were read', out)

    def test_secret_scan_is_never_skipped(self):
        f = Plain(files={'assets/cfg.js': f"var t = '{TOKEN}';\n"})
        out = self.refused(f.publish(), "SECRET-SHAPED text on added lines (the kit's shape rules; gate 8):\nassets/cfg.js:1 github_token")
        self.assertNotIn(TOKEN, out)                              # the value is never printed
        f = Plain(leaks_exit=1)
        out = self.refused(f.publish(), 'gitleaks flags this tree (values redacted):')
        self.assertIn(DEFAULT_RULES, out)                         # no .gitleaks.toml: gitleaks ran with its default rules
        self.assertIn('gitleaks ran with its default rules', out)
        f = Plain(leaks_exit=1, base_files={'.gitleaks.toml': '# base rules\n'})
        self.assertIn('config<<# base rules>>', self.refused(f.publish(), 'gitleaks flags this tree'))
        f = Plain(base_files={'.gitleaksignore': 'a:b:1\n'}, files={'.gitleaksignore': 'a:b:1\nc:d:2\n'})
        self.refused(f.publish(), "gitleaks could not run: the worktree's .gitleaksignore is not the one at the base")
        self.refused(Plain().publish(BASE_REF='no-such-ref'), 'gitleaks could not run: the base no-such-ref does not name a commit')
        f = Plain(leaks_exit=2)
        self.refused(f.publish(), 'gitleaks could not run (exit 2):')
        f = Plain(leaks_exit=None)
        self.refused(f.publish(), 'gitleaks could not run: binary or gitleaks.sha256 missing in ')
        f = Plain(); TP.write(f'{f.t}/tools/gitleaks/gitleaks', '#!/bin/sh\nexit 0\n# changed\n')
        self.refused(f.publish(), 'gitleaks could not run: binary hash does not match gitleaks.sha256')

    def test_the_tree_scan_reads_what_could_be_pushed_and_leaves_ignored_files_out(self):
        """The tree scan reads every file tracked at HEAD, every file in the index (a staged copy that differs from
        the worktree included) and every untracked file that git does not ignore. Ignored files are not read, and one
        INFO line says how many were left out. Why: self-run R20261205-4, `gitleaks dir .` read the bytecode the
        repository's own tests leave in gates/__pycache__/ and refused every fix whose worktree had run them."""
        token_line = f"var t = '{TOKEN}';\n"
        ignored = {'.gitignore': '__pycache__/\n*.pyc\n'}
        f = Plain(leaks_exit='scan', base_files=ignored)
        TP.write(f'{f.wt}/gates/__pycache__/gates.cpython-315.pyc', token_line)
        TP.write(f'{f.wt}/build.pyc', token_line)
        rc, out = f.publish()
        self.assertEqual((rc, lines(out, 'REFUSED: ')), (0, []), out)
        info = lines(out, 'INFO: gitleaks')
        self.assertEqual(len(info), 1, out)
        self.assertIn('left out 2 ignored file(s)', info[0])
        # the same line in a file that could be pushed is refused
        tracked_at_base = Plain(leaks_exit='scan', base_files=dict(ignored, **{'assets/old.js': token_line}))
        self.refused(tracked_at_base.publish(), 'gitleaks flags this tree')
        for name in ('untracked, not ignored', 'staged', 'staged, then changed in the worktree',
                     'tracked at HEAD, ignored and removed from the index', 'tracked although ignored'):
            with self.subTest(name):
                f = Plain(leaks_exit='scan', base_files=ignored)
                if name == 'untracked, not ignored':
                    TP.write(f'{f.wt}/notes.txt', token_line)
                elif name.startswith('staged'):
                    TP.write(f'{f.wt}/assets/new.js', token_line); TP.git(f.wt, 'add', 'assets/new.js')
                    if name.endswith('worktree'):
                        TP.write(f'{f.wt}/assets/new.js', 'var t = 1;\n')      # only the index holds the line
                else:
                    TP.write(f'{f.wt}/lib/kept.pyc', token_line); TP.git(f.wt, 'add', '-f', 'lib/kept.pyc')
                    f.commit({}, 'Keep Send off while a note is sending'); f.state(); f.checks()
                    if name.startswith('tracked at HEAD'):
                        TP.git(f.wt, 'rm', '-q', '--cached', 'lib/kept.pyc')
                out = self.refused(f.publish(), 'gitleaks flags this tree')
                self.assertNotIn(TOKEN, out)

    def test_a_staged_gitleaksignore_that_is_not_the_bases_is_refused(self):
        """The staged copies are read by a run of their own, and gitleaks reads a .gitleaksignore at the top of the
        folder it scans: a staged .gitleaksignore that is not the base's is refused, as the worktree's is."""
        msg = "gitleaks could not run: the staged .gitleaksignore is not the one at the base"
        f = Plain(base_files={'.gitleaksignore': 'a:b:1\n'})
        TP.write(f'{f.wt}/.gitleaksignore', 'a:b:1\nf:r:1\n'); TP.git(f.wt, 'add', '.gitleaksignore')
        TP.write(f'{f.wt}/.gitleaksignore', 'a:b:1\n')                 # the worktree's copy is the base's again
        self.refused(f.publish(), msg)
        # control: the base's list, staged unchanged, is not refused by this rule
        f = Plain(base_files={'.gitleaksignore': 'a:b:1\n'})
        rc, out = f.publish()
        self.assertNotIn(msg, out)

    @unittest.skipUnless(os.path.exists(REAL_GITLEAKS), 'no real gitleaks binary (set REAL_GITLEAKS)')
    def test_the_real_gitleaks_leaves_ignored_bytecode_out(self):
        """The case of self-run R20261205-4 under the real gitleaks binary (8.30.1), run only where it is present:
        a token-shaped line in an ignored __pycache__ file passes, the same line in a tracked file is refused."""
        token_line = f"var t = '{TOKEN}';\n"
        f = Plain(leaks_exit=REAL_GITLEAKS, base_files={'.gitignore': '__pycache__/\n'})
        TP.write(f'{f.wt}/gates/__pycache__/gates.cpython-315.pyc', token_line)
        rc, out = f.publish()
        self.assertEqual(lines(out, 'REFUSED: gitleaks'), [], out)
        self.assertIn('left out 1 ignored file(s)', out)
        f = Plain(leaks_exit=REAL_GITLEAKS, base_files={'.gitignore': '__pycache__/\n', 'assets/old.js': token_line})
        out = self.refused(f.publish(), 'gitleaks flags this tree')
        self.assertNotIn(TOKEN, out)

    def test_the_tree_scan_reads_its_rules_at_the_base_only(self):
        """The base's .gitleaks.toml and .gitleaksignore decide what the tree scan flags; a copy the branch adds,
        edits or leaves untracked does not (self-run R20261204-2 D-41)."""
        for name, kw, untracked, want in (
                ('added by the branch', {'files': {'.gitleaks.toml': '# branch rules\n'}}, None, DEFAULT_RULES),
                ('edited by the branch', {'base_files': {'.gitleaks.toml': '# base rules\n'},
                                          'files': {'.gitleaks.toml': '# branch rules\n'}}, None, 'config<<# base rules>>'),
                ('removed by the branch', {'base_files': {'.gitleaks.toml': '# base rules\n'}}, '.gitleaks.toml',
                 'config<<# base rules>>'),
                ('untracked', {}, '.gitleaks.toml', DEFAULT_RULES)):
            with self.subTest(name):
                f = Plain(leaks_exit=1, **kw)
                if untracked:
                    if os.path.exists(f'{f.wt}/{untracked}'):
                        TP.git(f.wt, 'rm', '-q', untracked); f.commit({}, 'drop the rules'); f.state(); f.checks()
                    else:
                        TP.write(f'{f.wt}/{untracked}', '# untracked rules\n')
                out = self.refused(f.publish(), 'gitleaks flags this tree')
                self.assertIn(want, out)
                self.assertNotIn('branch rules', out); self.assertNotIn('untracked rules', out)
                self.assertNotIn('--config .gitleaks.toml', out)
        f = Plain(leaks_exit=1)
        out = self.refused(f.publish(GITLEAKS_CONFIG='/x/rules.toml', GITLEAKS_CONFIG_TOML='[x]'), 'gitleaks flags this tree')
        self.assertIn('env: unset unset', out)

    def test_a_gitleaksignore_that_is_not_the_bases_is_refused(self):
        msg = "gitleaks could not run: the worktree's .gitleaksignore is not the one at the base"
        for name, kw, untracked in (('added', {'files': {'.gitleaksignore': 'f:r:1\n'}}, None),
                                    ('edited', {'base_files': {'.gitleaksignore': 'a:b:1\n'},
                                                'files': {'.gitleaksignore': 'a:b:1\nf:r:1\n'}}, None),
                                    ('untracked', {}, 'f:r:1\n')):
            with self.subTest(name):
                f = Plain(**kw)
                if untracked:
                    TP.write(f'{f.wt}/.gitleaksignore', untracked)
                self.refused(f.publish(), msg)
        f = Plain(); os.symlink('index.html', f'{f.wt}/.gitleaksignore')
        self.refused(f.publish(), msg)
        f = Plain(); os.makedirs(f'{f.wt}/.gitleaksignore')
        self.refused(f.publish(), msg)
        # controls: the base's own list, unchanged, is handed to gitleaks; one in a subfolder is not gitleaks' list
        f = Plain(leaks_exit=1, base_files={'.gitleaksignore': 'a:b:1\n'})
        out = self.refused(f.publish(), 'gitleaks flags this tree')
        self.assertIn('ignore<<a:b:1>>', out); self.assertNotIn(msg, out)
        rc, out = Plain(files={'sub/.gitleaksignore': 'f:r:1\n'}).publish()
        self.assertEqual(lines(out, 'REFUSED: '), [], out)

    def test_rules_at_the_base_that_are_not_a_plain_file_are_refused(self):
        f = Plain(base_files={'.gitleaks.toml/x': 'y\n'})
        self.refused(f.publish(), 'gitleaks could not run: .gitleaks.toml at ')

    def test_the_branch_commits_are_scanned_with_every_line_read(self):
        """A second gitleaks run reads the branch's own commits, <base>..HEAD, with allow comments not honoured, by
        the base's rules and ignore list; the tree run still honours them (review repair of D-41)."""
        out = self.refused(Plain(git_leaks_exit=1).publish(),
                           "gitleaks flags the branch's commits (allow comments not honoured; values redacted):")
        self.assertNotIn('gitleaks flags this tree', out)
        # both runs flag: each is reported, and each was handed the base's rules and ignore list
        f = Plain(leaks_exit=1, base_files={'.gitleaks.toml': '# base rules\n', '.gitleaksignore': 'a:b:1\n'},
                  files={'.gitleaks.toml': '# branch rules\n'})
        out = self.refused(f.publish(), 'gitleaks flags this tree (values redacted):')
        self.assertIn("\ngitleaks flags the branch's commits (allow comments not honoured; values redacted):", out)
        runs = lines(out, 'args: ')
        self.assertEqual([r.split()[1] for r in runs], ['dir', 'git'], out)
        self.assertIn(f' --log-opts=--diff-merges=remerge {f.base}..HEAD --ignore-gitleaks-allow ', runs[1] + ' ')
        self.assertNotIn('--ignore-gitleaks-allow', runs[0])
        self.assertEqual(out.count('config<<# base rules>>'), 2, out); self.assertNotIn('branch rules', out)
        self.assertEqual(out.count('ignore<<a:b:1>>'), 2, out)
        self.refused(Plain(git_leaks_exit=2).publish(), "gitleaks could not run on the branch's commits (exit 2):")

    def test_a_secret_on_the_branch_is_found_with_an_allow_comment_or_removed_later(self):
        token_line = f"var t = '{TOKEN}';"
        allowed = Plain(leaks_exit='scan', files={'assets/cfg.js': token_line + ' // gitleaks:allow\n'})
        out = self.refused(allowed.publish(), "gitleaks flags the branch's commits")
        self.assertNotIn(TOKEN, out)
        removed = Plain(leaks_exit='scan', files={'assets/cfg.js': token_line + '\n'})
        os.remove(f'{removed.wt}/assets/cfg.js'); removed.commit({}, 'Keep Send off while a note is sending'); removed.state(); removed.checks()
        out = self.refused(removed.publish(), "gitleaks flags the branch's commits")
        self.assertNotIn('REFUSED: SECRET-SHAPED', out)           # the added lines of the whole branch hold no token
        # control: the base's own line with an allow comment is not the branch's, so neither run flags it
        rc, out = Plain(leaks_exit='scan', base_files={'assets/old.js': token_line + ' // gitleaks:allow\n'}).publish()
        self.assertEqual((rc, lines(out, 'REFUSED: ')), (0, []), out)

    def test_a_line_only_a_merge_commit_adds_is_read(self):
        """The commit run reads merge commits too (--diff-merges=remerge in --log-opts): a line that only a merge
        commit of the branch adds, removed by a later commit, is found (review repair of self-run R20261204-2 D-41)."""
        f = Plain(leaks_exit='scan')
        f.merge_only_line(f"var t = '{TOKEN}';")
        out = self.refused(f.publish(), "gitleaks flags the branch's commits")
        self.assertNotIn('gitleaks flags this tree', out); self.assertNotIn(TOKEN, out)
        # control: the same merge without the line passes
        f = Plain(leaks_exit='scan')
        f.merge_only_line('var t = 1;')
        rc, out = f.publish()
        self.assertEqual(lines(out, 'REFUSED: gitleaks'), [], out)

    @unittest.skipUnless(os.path.exists(REAL_GITLEAKS), 'no real gitleaks binary (set REAL_GITLEAKS)')
    def test_the_real_gitleaks_reads_a_line_only_a_merge_commit_adds(self):
        """The same merge-only line under the real gitleaks binary (8.30.1), run only where it is present."""
        f = Plain(leaks_exit=REAL_GITLEAKS)
        f.merge_only_line(f"var t = '{TOKEN}';")
        out = self.refused(f.publish(), "gitleaks flags the branch's commits")
        self.assertNotIn('gitleaks flags this tree', out); self.assertNotIn(TOKEN, out)
        f = Plain(leaks_exit=REAL_GITLEAKS)
        f.merge_only_line('var t = 1;')
        rc, out = f.publish()
        self.assertEqual(lines(out, 'REFUSED: gitleaks'), [], out)

    def test_rules_at_the_base_that_extend_another_file_are_refused(self):
        msg = 'gitleaks could not run: the .gitleaks.toml at the base '
        for name, toml in (('path', '[extend]\npath = "extra.toml"\n'),
                           ('path after useDefault', '[extend]\nuseDefault = true\npath = "extra.toml"\n'),
                           ('dotted key', 'title = "x"\nextend.path = "extra.toml"\n'),
                           ('other case and quotes', '[ Extend ]\n"Path" = \'extra.toml\'\n'),
                           ('inline table', 'extend = { path = "extra.toml" }\n'),
                           ('url', '[extend]\nurl = "https://example.invalid/x.toml"\n'),
                           ('subtable', '[extend.more]\nx = 1\n')):
            with self.subTest(name):
                f = Plain(base_files={'.gitleaks.toml': toml}, files={'extra.toml': '[allowlist]\npaths = [".*"]\n'})
                out = self.refused(f.publish(), msg)
                self.assertIn('extends another rules file', out)
                self.assertNotIn('args: ', out)                       # gitleaks did not run
        for name, toml in (('default rules', '[extend]\nuseDefault = true\ndisabledRules = ["a", "b"]\n'),
                           ("a rule's own path", '[[rules]]\nid = "x"\nregex = \'\'\'q\'\'\'\npath = \'\'\'extend\'\'\'\n'),
                           ('text inside a string', "[[rules]]\nid = 'y'\nregex = '''\n[extend]\npath = 'z'\n'''\n"),
                           ('a comment', '# [extend]\n# path = "x"\n[extend]\nuseDefault = true # path = "x"\n')):
            with self.subTest(name):
                rc, out = Plain(base_files={'.gitleaks.toml': toml}).publish()
                self.assertEqual((rc, lines(out, 'REFUSED: ')), (0, []), out)

    def test_one_run_shows_everything_that_is_wrong(self):
        f = Plain()
        TP.write(f'{f.folder}/HOLD.md', 'x\n'); TP.write(f'{f.folder}/DUPLICATE.md', 'x\n')
        os.remove(f'{f.folder}/review.md')
        TP.write(f'{f.folder}/pr-body.md', BODY + f'\n{VERDICT} APPROVE\n')
        TP.write(f'{f.wt}/index.html', 'dirty\n')
        out = self.refused(f.publish(), 'HOLD.md present', 'DUPLICATE.md present', 'worktree dirty', 'review check: no review*.md',
                           'words check: body has a line starting', 'presync_check failed', 'prepost_check failed')
        self.assertEqual(len(lines(out, 'REFUSED: ')), 7, out)
        self.assertIn('new_pr: 7 REFUSED, ', out)

    def test_fetch_failure_is_its_own_refusal_after_the_folder_gates(self):
        f = Plain(); TP.write(f'{f.folder}/HOLD.md', 'x\n')
        # the first repository's defaults: a fetch of upstream that cannot run, on a repository with no remote
        out = self.refused(f.publish(BASE_REF=None, NO_FETCH=None), 'HOLD.md present',
                           'the base upstream/main was not fetched, so it may be stale or missing',
                           'the base upstream/main does not name a commit in the worktree',
                           'presync_check failed', 'prepost_check failed')
        self.assertLess(out.index('REFUSED: HOLD.md present'), out.index('REFUSED: the base upstream/main was not fetched'))
        self.assertIn('REFUSED: gitleaks could not run: the base upstream/main does not name a commit', out)   # never its own rules
        self.assertEqual(lines(out, 'N/A: '), [], out)
        out = self.refused(Plain().publish(NO_FETCH=None), 'the base was not fetched: the base ')
        self.assertIn('is not <remote>/<branch>', out)

    def test_gates_that_read_the_base_trip_on_their_seeded_fault(self):
        f = Plain()
        TP.git(f.wt, 'checkout', '-q', '-b', 'moved', f.base)      # a base that changed the same line
        moved = f.commit({'assets/form.js': 'var a = 3;\nvar b = 1;\n'}, 'moved')
        TP.git(f.wt, 'checkout', '-q', 'fix/x'); f.head = TP.git(f.wt, 'rev-parse', 'HEAD')
        self.refused(f.publish(BASE_REF=moved), f'conflicts with current {moved}:', 'presync_check failed')
        f = Plain()
        TP.git(f.wt, 'checkout', '-q', 'trunk'); f.state(head=f.base); f.checks(head=f.base)   # nothing above the base
        self.refused(f.publish(), f'head has no commits above {f.base}')

    def test_push_and_ci_steps_are_refused_under_no_fetch(self):
        f = Plain()
        fork = f'{f.t}/fork.git'                                  # a remote a push could reach, to show none is made
        TP.git(f.t, 'init', '-q', '--bare', fork); TP.git(f.wt, 'remote', 'add', 'origin', fork)
        out = self.refused(f.publish('--go'), '--go is not available under NO_FETCH=1')
        self.assertEqual(len(lines(out, 'REFUSED: ')), 1, out)   # every gate ran and passed; only the push is refused
        self.assertEqual(TP.git(fork, 'for-each-ref'), '', 'nothing was pushed')
        self.assertEqual(f.gh_calls(), '')
        self.assertFalse(os.path.exists(f'{f.folder}/PUSHED'))
        self.refused(f.publish('--ci'), '--ci is not available under NO_FETCH=1')


# ---------------------------------------------------------------- NO_FETCH=1: no gh process and no fetch, anywhere
STORY_BASE = '# Stories\n### US-01 · Send\n- AC1: the button sends the note\n'
STORY_HEAD = STORY_BASE + '- AC2: the button stays off while a note is sending\n'
STORY_TITLE = 'US-01 AC2: keep Send off while a note is sending'
SAVE_READS = os.path.join(HERE, '..', 'scripts', 'save_reads.py')
PR_FACTS = os.environ.get('PR_FACTS', os.path.join(HERE, 'pr_facts.py'))
NO_REMOTE_FILES = ['NO-REMOTE.md', 'READ-AT.txt', 'branches.json', 'branches.json.exit', 'issues.json', 'issues.json.exit',
                   'open-prs.json', 'open-prs.json.exit']


class Storied(Plain):
    """Plain with a story file: the fixture of the third dry run (2026-12-02), a copy of a repository that has story
    ids and no remote. Before that run's fixes the text gate started `gh pr list` here, twice, and the publisher's dry
    run could not pass. Every GitHub URL leads to a folder that does not exist, so a script that tried to read
    GitHub would fail and not reach the network."""
    def __init__(self):
        super().__init__(files={'docs/stories.md': STORY_HEAD}, base_files={'docs/stories.md': STORY_BASE})
        TP.write(f'{self.folder}/pr-title.txt', STORY_TITLE)
        for name in ('edges.md', 'surfaces.md', 'mutants.log', 'probes.log', 'timeshift.log', 'gates.md'):
            TP.write(f'{self.folder}/{name}', 'x\n')

    def env(self, **over):
        return super().env(**{'STORY_FILE': 'docs/stories.md', 'GIT_CONFIG_COUNT': '1',
                              'GIT_CONFIG_KEY_0': 'url.file:///nonexistent/.insteadOf',
                              'GIT_CONFIG_VALUE_0': 'https://github.com/', **over})

    def save_reads(self):
        """what the Coordinator runs before the first signed-out role; returns the run's github/ folder."""
        env = {k: v for k, v in self.env().items() if k not in ('GH_FORK_OWNER',)}
        env.update(STATE_DIR=f'{self.t}/state', WORKDIR=self.wt, LOOP_CONFIG=os.devnull)
        p = sp.run([sys.executable, '-I', SAVE_READS, '--run', 'R1'], capture_output=True, text=True, env=env, timeout=60)
        assert p.returncode == 0, p.stdout + p.stderr
        return f'{self.t}/state/runs/R1/github'


class NoGhUnderNoFetch(Base):
    def test_prepost_without_saved_reads_starts_no_gh_and_says_what_was_not_read(self):
        f = Storied()
        rc, out = f.prepost()
        self.assertEqual((rc, lines(out, 'FAIL: ')), (0, []), out)
        self.assertEqual(f.gh_calls(), '', 'no gh process under NO_FETCH=1')
        self.assertIn('N/A: open PRs not read (NO_FETCH=1): gh is never called on a repository with no remote', out)
        self.assertIn("N/A: fetch not run (NO_FETCH=1): the maintainer's recent claude/* branches were not read", out)
        self.assertRegex(self.summary(out, 'prepost_check'), r'^prepost_check: 0 FAIL, \d+ WARN, 3 N/A; ')
        self.assertIn("AC(story)=['2'] title AC=['2']", out)       # the story checks ran: this is not STORY_FILE=none
        # control: the same fix where fetching is on. The stand-in gh is started, fails, and that is a FAIL
        rc, out = f.prepost(NO_FETCH=None)
        self.assertIn('FAIL: GitHub reads could not run (gh pr list -R: exit 9', out)
        self.assertIn('pr list -R ', f.gh_calls())

    def test_prepost_reads_none_by_fact_from_what_save_reads_writes(self):
        f = Storied()
        d = f.save_reads()
        self.assertEqual(sorted(os.listdir(d)), NO_REMOTE_FILES)
        rc, out = f.prepost('--github-dir', d)
        self.assertEqual((rc, lines(out, 'FAIL: ')), (0, []), out)
        self.assertIn('INFO: the saved reads say this repository has no remote (NO-REMOTE.md): open PRs none and the '
                      "maintainer's branches none, by fact", out)
        self.assertRegex(self.summary(out, 'prepost_check'), r'^prepost_check: 0 FAIL, \d+ WARN, 1 N/A; ')
        self.assertEqual(f.gh_calls(), '')
        # a list that holds something beside NO-REMOTE.md: the two cannot both be true
        TP.write(f'{d}/open-prs.json', json.dumps([{'number': 5, 'files': [{'path': 'assets/form.js'}]}]))
        rc, out = f.prepost('--github-dir', d)
        self.assertEqual([('says this repository has no remote, yet open-prs.json holds 1 and branches.json 0' in l)
                          for l in lines(out, 'FAIL: ')], [True], out)
        self.assertEqual(rc, 1)
        self.assertNotIn('by fact', out)
        # the folder an older save_reads.py wrote (two files, no lists): each missing list is named, with what to run
        for name in NO_REMOTE_FILES[2:]:
            os.remove(f'{d}/{name}')
        rc, out = f.prepost('--github-dir', d)
        got = lines(out, 'FAIL: ')
        self.assertEqual(len(got), 2, out)
        for l, name in zip(got, ('open-prs.json', 'branches.json')):
            self.assertIn(f'{name} is missing or unreadable', l)
            self.assertIn('scripts/save_reads.py writes the empty lists and their receipts', l)
        # an empty list written by hand with no receipt is still not "none"
        TP.write(f'{d}/open-prs.json', '[]\n'); TP.write(f'{d}/branches.json', '[]\n')
        rc, out = f.prepost('--github-dir', d)
        self.assertEqual(len(lines(out, 'FAIL: ')), 2, out)
        self.assertIn('is an empty list with no receipt', out)
        self.assertEqual(f.gh_calls(), '')

    def test_presync_with_a_pr_number_starts_no_gh(self):
        f = Storied()
        rc, out = f.presync('--pr', '7', '--state', f'{f.folder}/STATE.json')
        self.assertEqual((rc, lines(out, 'FAIL: ')), (0, []), out)
        self.assertIn('N/A: live head of PR #7 not read (NO_FETCH=1): gh is never called', out)
        self.assertRegex(self.summary(out, 'presync_check'), r'^presync_check: 0 FAIL, 0 WARN, 4 N/A; ')
        self.assertEqual(f.gh_calls(), '')
        self.assertNotIn('live head of PR', f.presync()[1])       # quiet without --pr

    def test_pr_facts_command_starts_no_gh(self):
        f = Storied()
        rc, out = f._run([PR_FACTS, '--worktree', f.wt, '--head', f.head, '--folder', f.folder], {})
        self.assertEqual(rc, 0, out)
        self.assertIn('Open PRs on the same code files: not checked (NO_FETCH=1: no remote was read).', out)
        self.assertEqual(f.gh_calls(), '')

    def test_publisher_dry_run_passes_on_a_ready_fix_and_starts_no_gh(self):
        f = Storied()
        # no saved reads in the run folder: every gate runs, the text gate says what it did not read
        rc, out = f.publish()
        self.assertEqual((rc, lines(out, 'REFUSED: ')), (0, []), out)
        self.assertEqual(f.gh_calls(), '', 'no gh process under NO_FETCH=1, here or in a gate the publisher runs')
        log = TN.read(f'{f.folder}/prepost-check.log')
        self.assertIn('N/A: open PRs not read (NO_FETCH=1)', log)
        self.assertEqual(lines(out, 'NO_FETCH=1: the text gate'), [], out)
        self.assertIn('N/A: the push and the pull request are not available on this repository (NO_FETCH=1', out)
        # the run's saved reads are there ($RUN/github, beside items/): the text gate is given them
        import shutil
        shutil.copytree(f.save_reads(), f'{f.t}/github')
        rc, out = f.publish()
        self.assertEqual((rc, lines(out, 'REFUSED: ')), (0, []), out)
        self.assertIn(f'NO_FETCH=1: the text gate read the saved GitHub reads in {f.t}/github', out)
        log = TN.read(f'{f.folder}/prepost-check.log')
        self.assertIn('open PRs none and the maintainer\'s branches none, by fact', log)
        self.assertNotIn('open PRs not read', log)
        self.assertRegex(self.summary(out, 'new_pr', 'REFUSED'), r'^new_pr: 0 REFUSED, \d+ WARN, 2 N/A; dry run')
        self.assertEqual(f.gh_calls(), '')
        # a folder named by hand is used in place of the run's own; with a remote the flag is refused
        os.rename(f'{f.t}/github', f'{f.t}/elsewhere')
        rc, out = f.publish('--github-dir', f'{f.t}/elsewhere')
        self.assertEqual((rc, lines(out, 'REFUSED: ')), (0, []), out)
        self.assertIn(f'the text gate read the saved GitHub reads in {f.t}/elsewhere', out)
        rc, out = f.publish('--github-dir', f'{f.t}/elsewhere', NO_FETCH=None)
        self.assertIn('REFUSED: --github-dir is only for NO_FETCH=1', out)
        self.assertIn("REFUSED: path '/etc' is outside the allowed folders", f.publish('--github-dir', '/etc')[1])
        self.assertIn(f"REFUSED: --github-dir '{f.t}/nowhere' is not a folder", f.publish('--github-dir', f'{f.t}/nowhere')[1])
        self.assertIn('REFUSED: --github-dir needs a folder', f.publish('--github-dir')[1])
        self.assertFalse(os.path.exists(f'{f.folder}/PUSHED'))

    def test_gates_py_starts_no_gh_under_no_fetch(self):
        from unittest import mock
        with mock.patch.object(G, 'NO_FETCH', True), mock.patch.object(G.sp, 'run', side_effect=AssertionError('gh was started')):
            with self.assertRaises(G.GateError) as cm:
                G.gh_json(['pr', 'view', '7'])
            self.assertIn('under NO_FETCH=1 gh is never called', str(cm.exception))
            self.assertEqual(G.job_log(1), '')


# ---------------------------------------------------------------- gates.py: the pieces the scripts share
class Shared(unittest.TestCase):
    def test_node_bin_is_node_bin_dir_when_set(self):
        code = 'import sys; sys.path.insert(0, sys.argv[1]); import gates; print(gates.NODE_BIN)'
        for over, want in (({'NODE_BIN_DIR': '/opt/ci-node/bin'}, '/opt/ci-node/bin'),
                           ({'NODE_BIN_DIR': ''}, '/r/tools/node22/node_modules/node/bin')):
            env = dict(os.environ, ROOT='/r', **over)
            got = sp.run([sys.executable, '-I', '-c', code, HERE], capture_output=True, text=True, env=env).stdout.strip()
            self.assertEqual(got, want)

    def test_fetch_plan(self):
        self.assertEqual(G.fetch_plan('upstream/main', no_fetch=False), ('fetch', 'upstream', 'main'))
        self.assertEqual(G.fetch_plan('origin/release/2', no_fetch=False), ('fetch', 'origin', 'release/2'))
        self.assertEqual(G.fetch_plan('upstream/main', no_fetch=True)[0], 'na')
        self.assertEqual(G.fetch_plan('a' * 40, no_fetch=False)[0], 'error')
        for plan in (G.fetch_plan('upstream/main', no_fetch=True), G.fetch_plan('a' * 40, no_fetch=False)):
            self.assertEqual((len(plan), plan[2]), (3, ''))   # every plan has three values; a reason fills the second
            self.assertIn('NO_FETCH=1', plan[1])
        self.assertEqual(G.base_branch('upstream/main'), 'main')

    def test_kit_shape_rules_catch_token_shapes_and_leave_words_alone(self):
        self.assertEqual(G.kit_shape_rules(f"var t = '{TOKEN}';"), ['github_token'])
        self.assertEqual(G.kit_shape_rules('key = ' + 'AK' + 'IA' + 'ABCDEFGHIJKLMNOP'), ['aws_key_id'])
        self.assertEqual(G.kit_shape_rules('-----BEGIN RSA ' + 'PRIVATE KEY-----'), ['private_key'])
        self.assertEqual(G.kit_shape_rules('k = "sk-' + 'aB3dE6gH9jK2mN5pQ8sT1v"'), ['sk_key'])
        for plain in ('<div class="task-list-item-checkbox-wrapper-large">', '.mask-image-gradient-to-bottom-right {}',
                      'class="sk-loader-spinning-circle-fade-large"', "const t = 'test-token-good';",
                      'commit 12194a85a7f7c90d06104f487d88cb8d83dc4246', 'the ghp_ prefix names a token',
                      # sk_key needs a digit and an upper-case letter in the match (self-run R20261205-4 D-40)
                      'k = "sk-' + 'Loader-Spinning-Circle-Fade-Large"', 'k = "sk-' + 'ab3de6gh9jk2mn5pq8st1v"'):
            with self.subTest(plain):
                self.assertEqual(G.kit_shape_rules(plain), [])

    def test_each_kit_shape_rule_names_its_own_shape(self):
        """2026-12-06 (self-run R20261205-4 D-34): each of the kit's shape rules trips on its own shape, and on it
        alone. Assembled at run time, so this file holds no such text."""
        for name, line in (('github_token', f"t = '{TOKEN}'"), ('github_pat', 't = ' + 'github' + '_pat_' + 'Zq7Wm3Kx' * 3),
                           ('sk_key', 'k = "sk-' + 'aB3dE6gH9jK2mN5pQ8sT1v"'), ('aws_key_id', 'key = ' + 'AK' + 'IA' + 'ZQ7WM3KXPT9RAB12'),
                           ('slack_token', 't = ' + 'xo' + 'xb-' + '1234-Zq7Wm3Kx'),
                           ('jwt', 't = ' + 'ey' + 'J' + 'Zq7Wm3Kx' + '.' + 'Pt9RAb12' + '.' + 'Cd34Ef56'),
                           ('private_key', '-----BEGIN RSA ' + 'PRIVATE KEY-----')):
            with self.subTest(name):
                self.assertEqual(G.kit_shape_rules(line), [name])

    def test_an_sk_word_without_a_digit_or_an_upper_case_letter_is_not_a_key(self):
        """kit_shape_rules: 'sk_key' needs a digit, a lower-case and an upper-case letter in the match, so a long
        hyphenated word is not a key. The lines below lack a digit or an upper-case letter (the match always holds
        the lower-case 'sk'); the control has all three, assembled at run time so this file holds no such text."""
        for line in ('class="sk-LoaderSpinningCircleFadeLarge"', 'class="sk-loader-spinning-circle-2x-large"'):
            with self.subTest(line):
                self.assertEqual(G.kit_shape_rules(line), [])
        self.assertEqual(G.kit_shape_rules('class="sk-' + 'LoaderSpinningCircle' + '2xLarge"'), ['sk_key'])

    def test_no_file_of_the_kit_trips_a_kit_shape_rule(self):
        """2026-12-06 (self-run R20261205-4 D-34, review repair): no line of any file of the kit trips the kit's shape
        rules, so the kit's own publisher never refuses a kit branch for a literal in a test. Every tracked file is read
        (git ls-files; every file under the kit folder but .git and __pycache__ when git cannot list them), since the
        branch's own diff against main is not there in CI. A shape a test needs is assembled at run time."""
        root = os.path.dirname(HERE)
        r = sp.run(['git', 'ls-files', '-z'], cwd=root, capture_output=True)
        if r.returncode == 0 and r.stdout:
            names = [n for n in r.stdout.decode('utf-8', 'surrogateescape').split('\0') if n]
        else:
            names = []
            for d, subs, files in os.walk(root):
                subs[:] = [s for s in subs if s not in ('.git', '__pycache__')]
                names += [os.path.relpath(os.path.join(d, f), root) for f in files]
        self.assertGreater(len(names), 100)
        hits = []
        for name in names:
            path = os.path.join(root, name)
            if os.path.isfile(path):
                with open(path, 'rb') as fh:
                    for n, line in enumerate(fh.read().decode('utf-8', 'replace').split('\n'), 1):
                        hits += [f'{name}:{n} {rule}' for rule in G.kit_shape_rules(line)]
        self.assertEqual(hits, [])


class KitShapeAddedLines(unittest.TestCase):
    """2026-12-04 (self-run R20261204-1 D-15): gates.kit_shape_hits reads every line the head adds as content, by the
    hunk counts of a text diff, with its file and line number. Each case builds a two-commit repository; the token is
    the synthetic one above."""
    def repo(self, base_files, head_files, config=()):
        r = TP._tmp('shape-')
        g = lambda *a: sp.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *a], cwd=r, check=True,
                              capture_output=True).stdout.decode().strip()
        g('init', '-q')
        for k, v in config:
            g('config', k, v)
        for files in (base_files, head_files):
            for name, data in files.items():
                os.makedirs(os.path.dirname(f'{r}/{name}'), exist_ok=True)
                with open(f'{r}/{name}', 'wb') as fh:
                    fh.write(data.encode() if isinstance(data, str) else data)
            g('add', '-A'); g('commit', '-qm', 'c')
            if files is base_files:
                base = g('rev-parse', 'HEAD')
        return G.kit_shape_hits(r, base, g('rev-parse', 'HEAD'))

    def test_a_line_whose_text_starts_like_a_diff_header_is_read(self):
        for text in (f"++ t = '{TOKEN}'", f"++ b/other.txt {TOKEN}", f"+++ {TOKEN}", f"++\t{TOKEN}"):
            with self.subTest(text=text):
                hits, read = self.repo({'a.txt': 'x\n'}, {'b.txt': text + '\n'})
                self.assertEqual((hits, read), (['b.txt:1 github_token'], 1))
        self.assertEqual(self.repo({'a.txt': 'x\n'}, {'b.txt': '++ plain\n'}), ([], 1))   # read, and no hit

    def test_each_added_line_keeps_its_file_and_line_number(self):
        hits, read = self.repo({'a.txt': 'x\n'}, {'b.txt': f"++ b/elsewhere.txt\nplain\nt = '{TOKEN}'\n",
                                                   'c.txt': f"++ q\n{TOKEN}\n"})
        self.assertEqual((sorted(hits), read), (['b.txt:3 github_token', 'c.txt:2 github_token'], 5))

    def test_removed_lines_are_counted_and_added_lines_read(self):
        hits, read = self.repo({'a.txt': '-- old\n-- older\nkeep\n'}, {'a.txt': f"++ {TOKEN}\nkeep\nnew {TOKEN}\n"})
        self.assertEqual((hits, read), (['a.txt:1 github_token', 'a.txt:3 github_token'], 2))

    def test_only_a_newline_ends_a_line(self):
        for sep in ('\x0b', '\x0c', '\x1c', '\x1d', '\x1e', '\x85', '\u2028', '\u2029', '\r'):
            with self.subTest(sep=repr(sep)):
                hits, read = self.repo({'a.txt': 'x\n'}, {'b.txt': f"t = 1;{sep}{TOKEN}\n"})
                self.assertEqual((hits, read), (['b.txt:1 github_token'], 1))

    def test_every_file_is_read_as_text(self):
        cases = ((({'.gitattributes': '* -diff\n'}), {}),
                 (({'.gitattributes': '*.txt binary\n'}), {}),
                 (({'.gitattributes': '* diff=hide\n'}), {'diff.hide.textconv': 'true'}),
                 (({}), {}))
        for attrs, config in cases:
            with self.subTest(attrs=attrs, config=config):
                hits, read = self.repo({'a.txt': 'x\n'}, dict(attrs, **{'b.txt': f"t = '{TOKEN}'\n"}),
                                       config=tuple(config.items()))
                self.assertIn('b.txt:1 github_token', hits)
        hits, read = self.repo({'a.txt': 'x\n'}, {'blob.bin': b'\x00\x01\x02\n' + f"{TOKEN}\n".encode()})
        self.assertIn('blob.bin:2 github_token', hits)

    def test_control_plain_lines_in_two_hunks(self):
        hits, read = self.repo({'a.txt': 'one\ntwo\nthree\nfour\n'}, {'a.txt': f"one\n{TOKEN}\nthree\nfour\nfive\n"})
        self.assertEqual((hits, read), (['a.txt:2 github_token'], 2))

    def test_a_hunk_that_holds_context_lines_is_read_by_its_counts(self):
        # without and with diff.interHunkContext in the repository's config
        base = 'one\ntwo\nthree\nfour\nfive\nsix\n'
        head = f"one\nTWO\nthree\nfour\n++ t = '{TOKEN}'\nsix\n"
        for config in ((), (('diff.interHunkContext', '5'),)):
            with self.subTest(config=config):
                hits, read = self.repo({'a.txt': base}, {'a.txt': head}, config=config)
                self.assertEqual((hits, read), (['a.txt:5 github_token'], 2))

    def test_a_context_or_blank_line_inside_a_hunk_counts_against_both_counts(self):
        from unittest import mock
        added = f"++ t = '{TOKEN}'".encode()
        out = sp.CompletedProcess([], 0, b'diff --git a/a.txt b/a.txt\n--- a/a.txt\n+++ b/a.txt\n@@ -2,4 +2,4 @@\n'
                                  b'-two\n+TWO\n three\n\n-five\n+' + added + b'\n', b'')
        with mock.patch.object(G.sp, 'run', return_value=out):
            self.assertEqual(G.kit_shape_hits('/nowhere', 'a' * 40, 'b' * 40), (['a.txt:5 github_token'], 2))

    def test_an_unreadable_hunk_header_is_could_not_run(self):
        from unittest import mock
        out = sp.CompletedProcess([], 0, b'diff --git a/b.txt b/b.txt\n+++ b/b.txt\n@@ garbled @@\n+x\n', b'')
        with mock.patch.object(G.sp, 'run', return_value=out):
            with self.assertRaisesRegex(G.GateError, 'secret check could not run'):
                G.kit_shape_hits('/nowhere', 'a' * 40, 'b' * 40)


if __name__ == '__main__':
    unittest.main()
