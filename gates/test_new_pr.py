#!/usr/bin/env python3
"""Tests for the publisher's gates (publisher/new_pr.py, v0.9). One seeded folder per refusal and one clean folder that
passes every gate in dry-run mode. Nothing leaves the machine: remote 'upstream' and remote 'origin' are local bare
repositories, every https://github.com/ URL is rewritten to a path that does not exist, a fake `gh` on PATH answers
from files, and $ROOT is a temp folder holding a stand-in gitleaks binary. The fixture is test_prepost_check.Fix (the
worktree, the fix folder, the title and body) plus what only the publisher needs: STATE.json, the three check files,
the secret-rule files on upstream main, a fake vitest, and the fork remote.
Run: python3 -m unittest test_new_pr -v      (needs git and node, as test_presync_check does)
NEW_PR=/path/to/copy.py points the tests at another copy of the script (used by the mutation run)."""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env; see hermetic.py)
import hashlib, importlib.util, json, os, subprocess as sp, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gates as G  # noqa: E402
import test_prepost_check as TP  # noqa: E402  (sets SCRATCH; Fix, write, git, TITLE, BODY)
from test_presync_check import FAKE_VITEST  # noqa: E402

SCRIPT = os.environ.get('NEW_PR', os.path.join(HERE, '..', 'publisher', 'new_pr.py'))
VERDICT = 'VER' + 'DICT:'      # the line the text check refuses, split so this file never holds it whole
HARM = 'Harm' + ': H2'         # likewise the private class line
# Stand-ins for the two rule files secret_check.mjs loads from upstream main (the real ones are the maintainer's).
RULES = "export const PATTERNS = { github_token: 'gh[pousr]_[A-Za-z0-9]{36}' };\n"
SHAPES = """const GENERIC = /x^/g;
const SHAPES = Object.entries(PATTERNS).map(([rule, re]) => [rule, new RegExp(re, 'g')]);
function secretShapes(diff) {
  const hits = [];
  for (const l of diff.split('\\n')) {
    if (l.startsWith('+') && !l.startsWith('+++')) for (const [rule, re] of SHAPES) if (l.match(re)) hits.push('f:0 ' + rule);
  }
  return hits;
}
"""
# fake gh: 'pr list' prints [], 'pr diff' nothing, 'pr create' records its arguments and the body it was given and
# prints a URL, 'pr view' prints the PR as the test's view.json says (body: the one 'pr create' received).
FAKE_GH = """#!{py}
import json, os, sys
d, a = {d!r}, sys.argv[1:]
open(os.path.join(d, 'calls.log'), 'a').write(' '.join(a) + chr(10))
if a[:2] == ['pr', 'list']:
    print('[]')
elif a[:2] == ['pr', 'diff']:
    pass
elif a[:2] == ['pr', 'create']:
    json.dump(a, open(os.path.join(d, 'create.json'), 'w'))
    open(os.path.join(d, 'posted-body'), 'w').write(open(a[a.index('--body-file') + 1]).read())
    print('https://github.com/DrBradStanfield/roadmap/pull/7')
elif a[:2] == ['pr', 'view']:
    v = json.load(open(os.path.join(d, 'view.json')))
    v.setdefault('body', open(os.path.join(d, 'posted-body')).read())
    print(json.dumps(v))
else:
    sys.stderr.write('fake gh: unexpected ' + ' '.join(a)); sys.exit(2)
"""


def read(path):
    with open(path) as fh:
        return fh.read()


def publisher():
    """The publisher (or the copy NEW_PR names) loaded as a module, for the gates that are plain functions."""
    spec = importlib.util.spec_from_file_location('new_pr_under_test', SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def check_folder(files):
    """A bare folder holding the given files, for the gates that read only the fix folder."""
    F = tempfile.mkdtemp(prefix='np-', dir=TP.SCRATCH)
    for name, text in files.items():
        TP.write(f'{F}/{name}', text)
    return F


class Folder(TP.Fix):
    """A fix folder the publisher accepts: clean worktree on fix/x, all three checks clear on its head."""
    def __init__(self, **kw):
        super().__init__(**kw)
        t = self.t
        seed = f'{t}/seed2'                                    # upstream main gains the secret-rule files
        TP.git(t, 'clone', '-q', self.up, seed)
        TP.write(f'{seed}/tools/secret-rules.mjs', RULES); TP.write(f'{seed}/tools/merge-batch.mjs', SHAPES)
        TP.git(seed, 'add', '.'); TP.git(seed, 'commit', '-q', '-m', 'rules'); TP.git(seed, 'push', '-q', 'origin', 'HEAD:main')
        self.fork = f'{t}/fork.git'                            # the fork: remote 'origin'
        TP.git(t, 'init', '-q', '--bare', self.fork); TP.git(self.wt, 'remote', 'add', 'origin', self.fork)
        TP.write(f'{self.wt}/node_modules/vitest/vitest.mjs', FAKE_VITEST)
        TP.write(f'{t}/tools/gitleaks/gitleaks', '#!/bin/sh\nexit 0\n'); os.chmod(f'{t}/tools/gitleaks/gitleaks', 0o755)
        with open(f'{t}/tools/gitleaks/gitleaks', 'rb') as fh:
            TP.write(f'{t}/tools/gitleaks/gitleaks.sha256', hashlib.sha256(fh.read()).hexdigest() + '\n')
        os.makedirs(f'{t}/ledger'); os.makedirs(f'{t}/ghd')
        TP.write(f'{t}/bin/gh', FAKE_GH.format(py=sys.executable, d=f'{t}/ghd')); os.chmod(f'{t}/bin/gh', 0o755)
        self.head = TP.git(self.wt, 'rev-parse', 'HEAD')
        self.other = TP.git(self.wt, 'rev-parse', 'upstream/main')   # a real sha that is not the head
        F = self.folder
        TP.write(f'{F}/STATE.json', json.dumps({'worktree': self.wt, 'branch': 'fix/x', 'head': self.head}))
        TP.write(f'{F}/pr-title.txt', TP.TITLE); TP.write(f'{F}/pr-body.md', TP.BODY); TP.write(f'{F}/claims.md', 'x\n')
        self.checks()

    def checks(self, review='VERDICT: APPROVE', adversary='ADVERSARY: CLEAR', maintainer='BRAD-ADVERSARY: CLEAR', head=None):
        """(re)write the three check files; None leaves that file out."""
        for name, first in (('review.md', review), ('adversary.md', adversary), ('brad-adversary.md', maintainer)):
            p = f'{self.folder}/{name}'
            if first is None:
                if os.path.exists(p):
                    os.remove(p)
            else:
                TP.write(p, f'{first}\nHEAD: {head or self.head}\n')

    def publish(self, *args, **env_extra):
        env = dict(os.environ, ROOT=self.t, PATH=f'{self.t}/bin:' + os.environ['PATH'], GATES_DIR=HERE,
                   PUBLISH_LEDGER_DIR=f'{self.t}/ledger', AGENT_NAME='Agent Example', GIT_CONFIG_COUNT='2',
                   GIT_CONFIG_KEY_0=f'url.file://{self.brad}.insteadOf', GIT_CONFIG_VALUE_0=TP.BRAD_URL,
                   GIT_CONFIG_KEY_1='url.file:///nonexistent/.insteadOf', GIT_CONFIG_VALUE_1='https://github.com/')
        for k in ('GH_FORK_OWNER', 'ROADMAP_LOCAL_SUITE', 'PUBLISH'):
            env.pop(k, None)
        # The fixture's one test file is its scanner test: presync_check runs it by name with the fake vitest. The
        # default list names no file here, and a list that names no file is a FAIL (2026-12-04).
        env['SCANNER_TESTS'] = 'app/*.test.ts'
        env.update(env_extra)
        p = sp.run([sys.executable, '-I', SCRIPT, self.folder, '--gates-20261104', *args], capture_output=True, text=True,
                   env=env, timeout=180)
        return p.returncode, p.stdout + p.stderr

    def pushed(self):
        return TP.git(self.fork, 'for-each-ref', '--format=%(refname) %(objectname)')

    def gh_calls(self):
        p = f'{self.t}/ghd/calls.log'
        return read(p) if os.path.exists(p) else ''


class Base(unittest.TestCase):
    def refused(self, rc_out, needle):
        rc, out = rc_out
        self.assertEqual(rc, 1, out)
        self.assertIn('REFUSED: ' + needle, out)

    def passed(self, rc_out):
        rc, out = rc_out
        self.assertEqual(rc, 0, out)
        self.assertEqual([l for l in out.splitlines() if l.startswith('REFUSED: ')], [], out)
        self.assertIn('new_pr: 0 REFUSED, ', out)   # 2026-12-01: every run ends with the summary line, which holds the word
        return out


class CleanFolder(Base):
    def test_clean_folder_passes_every_gate_in_dry_run_and_posts_nothing(self):
        f = Folder()
        # files that only look like a stop file or a switch file do not stop it
        for name in ('NOTES.md', 'HOLD-history.md', 'STALLED.txt', 'TEXT-DEFERRED-old.md'):
            TP.write(f'{f.folder}/{name}', 'x\n')
        out = self.passed(f.publish())
        self.assertIn('fix/x @' + f.head[:8], out)
        self.assertIn('1 commits behind upstream/main; merge clean', out)
        self.assertEqual(f.pushed(), '', 'a dry run pushes nothing')
        self.assertNotIn('pr create', f.gh_calls())
        self.assertFalse(os.path.exists(f'{f.folder}/PUSHED'))
        self.assertFalse(os.path.exists(f'{f.t}/ledger/published.jsonl'))
        self.assertIn('prepost_check: 0 FAIL', read(f'{f.folder}/prepost-check.log'))

    def test_called_without_the_gates_flag_is_refused(self):
        f = Folder()
        p = sp.run([sys.executable, '-I', SCRIPT, f.folder], capture_output=True, text=True, env=dict(os.environ, ROOT=f.t, GATES_DIR=HERE))
        self.assertEqual(p.returncode, 1); self.assertIn('REFUSED: called without --gates-20261104', p.stdout)


class StopFiles(Base):
    NAMES = ('HOLD.md', 'PUSH-REFUSED.md', 'NOT-REPRODUCED.md', 'DECISION-NEEDED.md', 'PREREQ.md', 'SECURITY-ROUTE.md',
             'STALLED.md', 'NO-TRIGGER.md', 'DUPLICATE.md', 'ALREADY-RULED.md', 'RELEASED-AWAITING-OWNER.md')

    def test_each_stop_file_refuses_an_otherwise_clean_folder(self):
        f = Folder()
        for name in self.NAMES:
            with self.subTest(name):
                TP.write(f'{f.folder}/{name}', 'stopped\n')
                self.refused(f.publish(), f'{name} present')
                os.remove(f'{f.folder}/{name}')

    def test_a_released_item_is_not_published_before_the_owner_has_read_it(self):
        # 2026-12-02: three clear checks and a clean folder, and the item was released from the private route by the
        # line rule. The hold file alone refuses it, in a dry run and with --go, and nothing reaches GitHub.
        f = Folder()
        TP.write(f'{f.folder}/RELEASED-AWAITING-OWNER.md', 'released by rule 3; waits for the owner\n')
        for argv in ((), ('--go',)):
            with self.subTest(argv=argv):
                rc, out = f.publish(*argv, PUBLISH='on')
                self.refused((rc, out), 'RELEASED-AWAITING-OWNER.md present')
                self.assertEqual(len([l for l in out.splitlines() if l.startswith('REFUSED: ')]), 1, out)
                self.assertEqual(f.pushed(), '')
                self.assertNotIn('pr create', f.gh_calls())
                self.assertFalse(os.path.exists(f'{f.folder}/PUSHED'))
                self.assertFalse(os.path.exists(f'{f.t}/ledger/published.jsonl'))
        # the quiet control: the owner's word came and the Coordinator deleted the file; the same folder passes
        os.remove(f'{f.folder}/RELEASED-AWAITING-OWNER.md')
        self.passed(f.publish())

    def test_already_published_branch_is_refused(self):
        f = Folder()
        TP.write(f'{f.t}/ledger/published.jsonl', json.dumps({'branch': 'fix/x', 'number': 1}) + '\n')
        self.refused(f.publish(), 'already published')


class RefusedSwitches(Base):
    def test_text_deferred_no_longer_lets_a_failing_check_through(self):
        # the old bypass, complete: the file names this head and the body carries its section; the review blocks
        f = Folder()
        TP.write(f'{f.folder}/TEXT-DEFERRED.md', f'TEXT-DEFERRED: {f.head}\n')
        TP.write(f'{f.folder}/pr-body.md', TP.BODY + '\n## Wording follow-ups\n- one\n')
        f.checks(review='CHANGES REQUESTED', adversary='ADVERSARY: BLOCKING', maintainer='BRAD-ADVERSARY: BLOCKING')
        self.refused(f.publish(), 'TEXT-DEFERRED.md present: v0.9 does not honour it')
        os.remove(f'{f.folder}/TEXT-DEFERRED.md')
        self.refused(f.publish(), 'review check: ')

    def test_each_switch_file_refuses_an_otherwise_clean_folder(self):
        f = Folder()
        for name in ('TEXT-DEFERRED.md', 'LEGACY-NO-FIRST-TRY', 'LEGACY-NO-FIRST-TRY.md'):
            with self.subTest(name):
                TP.write(f'{f.folder}/{name}', 'reason\n')
                self.refused(f.publish(), f'{name} present: v0.9 does not honour it')
                os.remove(f'{f.folder}/{name}')

    def test_legacy_switch_no_longer_skips_the_maintainer_pass(self):
        f = Folder(); f.checks(maintainer=None)
        TP.write(f'{f.folder}/LEGACY-NO-FIRST-TRY', 'prepared before the gates\n')
        self.refused(f.publish(), 'LEGACY-NO-FIRST-TRY present: v0.9 does not honour it')
        os.remove(f'{f.folder}/LEGACY-NO-FIRST-TRY')
        self.refused(f.publish(), 'maintainer pass: no brad-adversary*.md')


class Worktree(Base):
    def test_dirty_worktree_is_refused(self):
        f = Folder(); TP.write(f'{f.wt}/app/x.ts', 'export const a = 3;\n')
        self.refused(f.publish(), 'worktree dirty')

    def crlf_checkout(self, wt, t):
        """Self-run R20261205-4 D-46, review repair: the user's attributes file sets eol=crlf, and app/x.ts is checked
        out again under it and touched, so git reads it again."""
        TP.write(f'{t}/attrs', '*.ts text eol=crlf\n')
        TP.git(wt, 'config', 'core.attributesFile', f'{t}/attrs')
        os.remove(f'{wt}/app/x.ts'); TP.git(wt, 'checkout', '--', 'app/x.ts')
        later = os.path.getmtime(f'{wt}/app/x.ts') + 10
        os.utime(f'{wt}/app/x.ts', (later, later))

    def test_a_clean_worktree_under_a_user_eol_attributes_file_is_clean(self):
        """Whether the worktree is clean is read by plain git, as the user's own `git status` reads it."""
        f = TP.Fix(); self.crlf_checkout(f.wt, f.t)
        with open(f'{f.wt}/app/x.ts', 'rb') as fh:
            self.assertIn(b'\r\n', fh.read())
        publisher().clean(f.wt)

    def test_control_a_changed_file_under_the_same_attributes_file_is_refused(self):
        f = TP.Fix(); self.crlf_checkout(f.wt, f.t)
        TP.write(f'{f.wt}/app/x.ts', 'export const a = 3;\r\n')
        with self.assertRaisesRegex(G.GateError, 'worktree dirty'):
            publisher().clean(f.wt)

    def test_head_mismatch_is_refused(self):
        f = Folder()
        TP.write(f'{f.folder}/STATE.json', json.dumps({'worktree': f.wt, 'branch': 'fix/x', 'head': f.other}))
        f.checks(head=f.other)     # the checks agree with STATE.json; only the worktree differs
        self.refused(f.publish(), 'worktree HEAD != STATE head')

    def test_state_values_that_are_not_a_ref_a_sha_or_an_allowed_path_are_refused(self):
        f = Folder()
        for state, needle in (({'worktree': f.wt, 'branch': '--force', 'head': f.head}, 'not a valid branch'),
                              ({'worktree': f.wt, 'branch': 'fix/x', 'head': 'HEAD'}, 'not a valid sha'),
                              ({'worktree': '/', 'branch': 'fix/x', 'head': f.head}, "path '/' is outside the allowed folders")):
            with self.subTest(needle):
                TP.write(f'{f.folder}/STATE.json', json.dumps(state))
                self.refused(f.publish(), needle)


class ThreeChecks(Base):
    """Each check: file missing, file not clear, file clear on another head. Each folder is otherwise clean."""
    CASES = (
        ('review', 'review check: no review*.md', 'CHANGES REQUESTED', 'review check: latest review is not APPROVE',
         'review check: latest review HEAD line does not match'),
        ('adversary', 'adversary check: no adversary*.md', 'ADVERSARY: BLOCKING', 'adversary check: adversary: BLOCKING',
         'adversary check: adversary HEAD line does not match'),
        ('maintainer', 'maintainer pass: no brad-adversary*.md', 'BRAD-ADVERSARY: BLOCKING',
         'maintainer pass: brad-adversary.md is not "BRAD-ADVERSARY: CLEAR" on HEAD',
         'maintainer pass: brad-adversary.md is not "BRAD-ADVERSARY: CLEAR" on HEAD'),
    )
    CLEAR = {'review': 'VERDICT: APPROVE', 'adversary': 'ADVERSARY: CLEAR', 'maintainer': 'BRAD-ADVERSARY: CLEAR'}

    def test_missing_check_file_is_refused(self):
        for which, missing, _, _, _ in self.CASES:
            with self.subTest(which):
                f = Folder(); f.checks(**{which: None})
                self.refused(f.publish(), missing)

    def test_check_that_is_not_clear_is_refused(self):
        for which, _, first, not_clear, _ in self.CASES:
            with self.subTest(which):
                f = Folder(); f.checks(**{which: first})
                self.refused(f.publish(), not_clear)

    def test_check_clear_on_another_head_is_refused(self):
        for which, _, _, _, stale in self.CASES:
            with self.subTest(which):
                f = Folder()
                name = {'review': 'review.md', 'adversary': 'adversary.md', 'maintainer': 'brad-adversary.md'}[which]
                TP.write(f'{f.folder}/{name}', f'{self.CLEAR[which]}\nHEAD: {f.other}\n')
                self.refused(f.publish(), stale)

    def test_a_review_whose_first_line_is_not_exactly_the_approving_form_is_refused(self):
        # 2026-12-04 (self-run R20261204-2 D-38): only `VERDICT: APPROVE` approves
        f = Folder()
        for first in ('VERDICT: NOT APPROVED', 'VERDICT: DISAPPROVE', 'APPROVE'):
            with self.subTest(first=first):
                TP.write(f'{f.folder}/review.md', f'{first}\nHEAD: {f.head}\n')
                self.refused(f.publish(), 'review check: latest review is not APPROVE')
        TP.write(f'{f.folder}/review.md', f'VERDICT: APPROVE\nHEAD: {f.head}\n')
        self.passed(f.publish())                                     # the quiet control: the same folder

    def test_a_review_or_adversary_report_named_outside_its_series_is_refused(self):
        # 2026-12-04 (self-run R20261204-2 D-2): two files that could each be the newest are refused, not picked
        for stem, name, said, blocks in (('review', 'review20261204.md', 'VERDICT: APPROVE', 'VERDICT: CHANGES'),
                                         ('adversary', 'adversary02.md', 'ADVERSARY: CLEAR', 'ADVERSARY: BLOCKING')):
            with self.subTest(name):
                want = f'{stem} check: {name} not in the series'
                f = Folder()
                TP.write(f'{f.folder}/{stem}2.md', f'{blocks}\nHEAD: {f.head}\n')
                TP.write(f'{f.folder}/{name}', f'{said}\nHEAD: {f.head}\n')
                self.refused(f.publish(), want)
                os.remove(f'{f.folder}/{name}')
                os.remove(f'{f.folder}/{stem}2.md')
                self.passed(f.publish())                             # the quiet control: the same folder, series only

    def test_newest_file_of_a_check_decides(self):
        f = Folder()
        TP.write(f'{f.folder}/review2.md', f'CHANGES REQUESTED\nHEAD: {f.head}\n')    # a later round blocked
        self.refused(f.publish(), 'review check: latest review is not APPROVE')
        TP.write(f'{f.folder}/review3.md', f'VERDICT: APPROVE\nHEAD: {f.head}\n')
        TP.write(f'{f.folder}/adversary2.md', f'ADVERSARY: CLEAR\nHEAD: {f.head}\n- [B1] BLOCKING open: x\n')
        self.refused(f.publish(), 'adversary check: adversary says CLEAR but lists an open blocking finding')


class MaintainerSeries(Base):
    """2026-12-04 (self-run R20261204-1 D-13): the maintainer-pass reports are the series brad-adversary.md,
    brad-adversary2.md, brad-adversary3.md, ... and the highest number is the newest. A report under any other
    brad-adversary*.md name is refused, so it can never be read as the newest."""
    HEAD = 'b' * 40
    CLEAR = f'BRAD-ADVERSARY: CLEAR\nHEAD: {HEAD}\n'
    BLOCKING = f'BRAD-ADVERSARY: BLOCKING\nHEAD: {HEAD}\n'
    OFF = ('brad-adversary-2026-12-04.md', 'brad-adversary20261204.md.md', 'brad-adversary9-old.md', 'brad-adversary-retry.md',
           'brad-adversary2 copy.md', 'brad-adversary1.md', 'brad-adversary02.md', 'brad-adversary-.md', 'brad-adversaryX.md',
           'brad-adversary20261204.md')   # 2026-12-04 (R20261204-2 D-2): a date in digits only, too

    @classmethod
    def setUpClass(cls):
        cls.NP = publisher()

    def upto(self, n, text):
        """brad-adversary.md .. brad-adversary<n>.md, every one saying text."""
        return {'brad-adversary.md': text, **{f'brad-adversary{k}.md': text for k in range(2, n + 1)}}

    def test_a_name_outside_the_series_is_refused_whatever_it_says(self):
        for name in self.OFF:
            for text in (self.CLEAR, self.BLOCKING):
                with self.subTest(name=name, text=text[:20]):
                    F = check_folder({'brad-adversary.md': self.CLEAR, name: text, 'brad-adversary2.md': self.BLOCKING})
                    ok, why = self.NP.maintainer_pass_ok(F, self.HEAD)
                    self.assertFalse(ok)
                    self.assertIn(f'{name} not in the series brad-adversary.md, brad-adversary2.md', why)
            with self.subTest(name=name, alone=True):   # also when it is the only report
                ok, why = self.NP.maintainer_pass_ok(check_folder({name: self.CLEAR}), self.HEAD)
                self.assertFalse(ok)
                self.assertIn('not in the series', why)

    def test_the_highest_number_in_the_series_decides(self):
        cases = (({'brad-adversary.md': self.BLOCKING, 'brad-adversary2.md': self.CLEAR}, True),
                 ({'brad-adversary.md': self.CLEAR, 'brad-adversary2.md': self.BLOCKING}, False),
                 ({**self.upto(9, self.CLEAR), 'brad-adversary10.md': self.BLOCKING}, False),   # by number, not text
                 ({**self.upto(9, self.BLOCKING), 'brad-adversary10.md': self.CLEAR}, True),
                 ({'brad-adversary.md': self.CLEAR}, True),
                 ({'brad-adversary.md': self.CLEAR, 'brad-adversary.txt': self.BLOCKING, 'NOTES.md': 'x\n'}, True))
        for files, want in cases:
            with self.subTest(files=sorted(files)):
                self.assertEqual(self.NP.maintainer_pass_ok(check_folder(files), self.HEAD)[0], want)

    def test_a_gap_in_the_series_is_refused(self):
        # 2026-12-04 (self-run R20261204-2 D-2): a gap means a report could be a date or a copy, not a round
        for files, named in (({'brad-adversary.md': self.BLOCKING, 'brad-adversary3.md': self.CLEAR}, 'brad-adversary3.md'),
                             ({'brad-adversary2.md': self.CLEAR}, 'brad-adversary2.md'),
                             ({**self.upto(2, self.BLOCKING), 'brad-adversary20261204.md': self.CLEAR}, 'brad-adversary20261204.md')):
            with self.subTest(files=sorted(files)):
                ok, why = self.NP.maintainer_pass_ok(check_folder(files), self.HEAD)
                self.assertFalse(ok)
                self.assertIn(f'{named} not in the series brad-adversary.md, brad-adversary2.md', why)

    def test_publisher_refuses_a_dated_clear_report_beside_a_blocking_one(self):
        f = Folder()
        TP.write(f'{f.folder}/brad-adversary2.md', f'BRAD-ADVERSARY: BLOCKING\nHEAD: {f.head}\n')
        TP.write(f'{f.folder}/brad-adversary-2026-12-04.md', f'BRAD-ADVERSARY: CLEAR\nHEAD: {f.head}\n')
        self.refused(f.publish(), 'maintainer pass: brad-adversary-2026-12-04.md not in the series')
        os.remove(f'{f.folder}/brad-adversary-2026-12-04.md')
        self.refused(f.publish(), 'maintainer pass: brad-adversary2.md is not "BRAD-ADVERSARY: CLEAR"')
        TP.write(f'{f.folder}/brad-adversary3.md', f'BRAD-ADVERSARY: CLEAR\nHEAD: {f.head}\n')
        self.passed(f.publish())                                     # the quiet control: the series ends CLEAR


class PostedText(Base):
    """The text check of prepost_check.py runs on every publish, on the title, the body and the commit messages."""
    def test_verdict_line_in_the_body_is_refused(self):
        f = Folder(); TP.write(f'{f.folder}/pr-body.md', TP.BODY + f'\n{VERDICT} APPROVE {f.head}\n')
        rc, out = f.publish()
        self.refused((rc, out), 'prepost_check failed')
        self.assertIn('body has a line starting "' + VERDICT + '"', out)

    def test_harm_class_in_a_commit_message_is_refused(self):
        f = Folder(msg=TP.MSG + '\n\n' + HARM + '\n')
        rc, out = f.publish()
        self.refused((rc, out), 'prepost_check failed')
        self.assertIn('names the private harm class', out)

    def test_agent_name_unset_is_refused(self):
        self.refused(Folder().publish(AGENT_NAME=''), 'pr-body.md needs the "Prepared by $AGENT_NAME" line')

    def test_title_of_two_lines_is_refused(self):
        # 2026-12-04 (self-run R20261204-1 D-18): the title is posted and read back as one line
        f = Folder()
        TP.write(f'{f.folder}/pr-title.txt', TP.TITLE.strip() + '\nand a second line\n')
        self.refused(f.publish(), 'pr-title.txt must be one line of text: it holds a line break or control character (U+000A)')
        TP.write(f'{f.folder}/pr-title.txt', TP.TITLE)
        self.passed(f.publish())


class TitleOneLine(unittest.TestCase):
    """2026-12-04 (self-run R20261204-1 D-18): text_ok refuses a title holding any line break or control character."""
    BODY = 'Why.\n\nPrepared by Agent Example, the owner\'s AI agent.\n'
    TITLE = 'Keep Send off while a note is sending'

    @classmethod
    def setUpClass(cls):
        cls.NP = publisher()

    def setUp(self):
        from unittest import mock
        p = mock.patch.object(G, 'AGENT_NAME', 'Agent Example')
        p.start(); self.addCleanup(p.stop)

    def test_a_line_break_or_control_character_is_refused(self):
        for c in ('\n', '\r', '\r\n', '\x0b', '\x0c', '\x1c', '\x1d', '\x1e', '\x85', '\u2028', '\u2029', '\t', '\x00',
                  '\x1b', '\x7f'):
            with self.subTest(c=repr(c)):
                with self.assertRaisesRegex(G.GateError, 'pr-title.txt must be one line of text'):
                    self.NP.text_ok(self.TITLE.replace(' off ', f' off{c}'), self.BODY)

    def test_control_one_line_titles_pass(self):
        for t in (self.TITLE, 'Fix \u00e9t\u00e9 dates \u2014 \U0001F468\u200d\U0001F469 in the US-12 note (AC3)', 'x' * 199):
            with self.subTest(t=t[:30]):
                self.NP.text_ok(t, self.BODY)

    # 2026-12-05 (self-run R20261204-3 D-23): each clause of text_ok's first rule, "a title of 1 to 199 characters"
    # and the sign-off line in the body (new_pr.py text_ok), on its own.
    def test_a_title_of_200_characters_or_more_is_refused(self):
        for n in (200, 201, 1000):
            with self.subTest(n=n):
                with self.assertRaisesRegex(G.GateError, r'title 1\.\.199 chars'):
                    self.NP.text_ok('x' * n, self.BODY)

    def test_an_empty_title_is_refused(self):
        with self.assertRaisesRegex(G.GateError, r'title 1\.\.199 chars'):
            self.NP.text_ok('', self.BODY)

    def test_a_body_without_the_sign_off_line_is_refused(self):
        for body in ('Why.\n', 'Why.\n\nPrepared by Agent Exampl, the owner\'s AI agent.\n'):
            with self.subTest(body=body):
                with self.assertRaisesRegex(G.GateError, 'pr-body.md needs the "Prepared by \\$AGENT_NAME" line'):
                    self.NP.text_ok(self.TITLE, body)
        from unittest import mock
        with mock.patch.object(G, 'AGENT_NAME', ''):     # unset: every body "holds" the empty name
            with self.assertRaisesRegex(G.GateError, 'AGENT_NAME must be set'):
                self.NP.text_ok(self.TITLE, self.BODY)


class SixMore(Base):
    """Six refusals that had no seeded test until 2026-12-01. Each test seeds one fault in a folder that is otherwise
    clean, and ends or starts with the same folder passing once the fault is gone (the quiet control)."""
    def only(self, rc_out, needle):
        """refused for the seeded reason and for nothing else."""
        self.refused(rc_out, needle)
        self.assertIn('new_pr: 1 REFUSED, ', rc_out[1])

    def test_local_suite_that_fails_or_is_stale_is_refused(self):
        f = Folder(); F = f.folder
        ok = {'name': f'{f.wt}/app/x.test.ts', 'status': 'passed'}
        red = {'name': f'{f.wt}/app/y.test.ts', 'status': 'failed'}
        # without the opt-in file a stale, red suite is not read at all
        TP.write(f'{F}/suite-head.txt', f.other + '\n'); TP.write(f'{F}/suite.json', json.dumps({'testResults': [ok, red]}))
        self.passed(f.publish())
        TP.write(f'{F}/LOCAL-SUITE', 'opted in\n')
        self.only(f.publish(), 'LOCAL-SUITE: suite not at head')                  # run on another commit
        TP.write(f'{F}/suite-head.txt', f.head + '\n')
        self.only(f.publish(), "LOCAL-SUITE failures: ['app/y.test.ts']")         # run on this head, one file red
        TP.write(f'{F}/suite.json', json.dumps({'testResults': [ok]}))
        self.passed(f.publish())                                                 # run on this head, green

    def test_local_suite_with_no_test_result_is_refused(self):
        # 2026-12-04 (self-run R20261204-1 D-12): an empty report is could_not_run, never a pass
        f = Folder(); F = f.folder
        TP.write(f'{F}/LOCAL-SUITE', 'opted in\n'); TP.write(f'{F}/suite-head.txt', f.head + '\n')
        TP.write(f'{F}/suite.json', json.dumps({'testResults': []}))
        self.only(f.publish(), 'LOCAL-SUITE: suite.json holds no test result')
        TP.write(f'{F}/suite.json', json.dumps({'testResults': [{'name': f'{f.wt}/app/x.test.ts', 'status': 'passed'}]}))
        self.passed(f.publish())

    def test_wait_for_push_holds_until_every_named_pr_was_pushed(self):
        f = Folder()
        TP.write(f'{f.folder}/WAIT-FOR-PUSH', '11 12\n')
        self.only(f.publish(), "waiting for round pushes of ['11', '12']")
        TP.write(f'{f.t}/code-standard/round-20261031/pushed.jsonl', json.dumps({'pr': 11}) + '\n')
        self.only(f.publish(), "waiting for round pushes of ['12'] (body wording depends on them)")
        TP.write(f'{f.t}/code-standard/round-20261104/pushed.jsonl', '\n' + json.dumps({'pr': 12}) + '\n')
        self.passed(f.publish())

    def test_story_checks_run_from_the_publisher(self):
        # the generated page of the story file is committed by the fix: gates.story_checks refuses it (gate 9)
        f = Folder(files={'docs/user-stories.html': '<html></html>\n'})
        self.only(f.publish(), 'docs/user-stories.html is in the diff')
        self.passed(Folder(files={'docs/another-page.html': '<html></html>\n'}).publish())

    def test_generated_facts_that_cannot_be_built_are_refused(self):
        f = Folder()
        self.passed(f.publish())
        self.assertIn(TP.PF.START, read(f'{f.folder}/pr-body.final.md'))
        os.remove(f'{f.folder}/pr-body.final.md')
        # the read of the open PRs that pr_facts makes fails; the one prepost_check makes (other fields) still works
        gh = read(f'{f.t}/bin/gh').replace("if a[:2] == ['pr', 'list']:", "if 'number,title,headRefOid,files' in a:\n"
                                           "    sys.stderr.write('HTTP 502'); sys.exit(1)\nelif a[:2] == ['pr', 'list']:")
        self.assertIn('HTTP 502', gh); TP.write(f'{f.t}/bin/gh', gh)
        self.only(f.publish(), 'generated facts: gh pr list failed: HTTP 502')
        self.assertFalse(os.path.exists(f'{f.folder}/pr-body.final.md'))

    def test_body_that_mentions_the_full_suite_is_refused(self):
        f = Folder()
        for text in ('The full suite passes locally.', 'Full-suite run: green.', 'Ran `npm run test:all`.'):
            with self.subTest(text):
                TP.write(f'{f.folder}/pr-body.md', TP.BODY.replace('x\n', text + '\n'))
                self.only(f.publish(), 'pr-body.md still mentions the local full suite')
        TP.write(f'{f.folder}/pr-body.md', TP.BODY.replace('x\n', 'The suite of new tests is full of dated cases.\n'))
        self.passed(f.publish())

    def test_branch_already_on_origin_at_another_commit_is_refused(self):
        f = Folder()
        TP.git(f.wt, 'push', '-q', 'origin', f'{f.other}:refs/heads/fix/x')        # origin: a local bare repository
        self.only(f.publish(), f'origin already has fix/x at {f.other[:12]}')
        self.assertEqual(f.pushed(), f'refs/heads/fix/x {f.other}', 'a dry run pushes nothing')
        TP.git(f.wt, 'push', '-q', '-f', 'origin', f'{f.head}:refs/heads/fix/x')   # the same branch at this head
        self.passed(f.publish())
        TP.git(f.wt, 'push', '-q', 'origin', f'{f.other}:refs/heads/fix/y')        # another branch at another commit
        self.passed(f.publish())


class CiStepOutput(unittest.TestCase):
    """ci_step prints the CI detail it recorded: every text in it is masked before the line is cut at 400 characters
    (self-run R20261204-3 D-32). Nothing is fetched: the PR lookup and the CI poll are stand-ins. Synthetic values."""
    HEAD = 'a' * 40
    TOK = 'gh' + 'p_' + 'Zq7Wm3Kx' * 4 + 'Pt9R'     # assembled at run time
    PW = 'Hunter2' + 'Plain'

    @classmethod
    def setUpClass(cls):
        cls.NP = publisher()

    def ci_step(self, detail, verdict='red'):
        import contextlib, io
        from unittest import mock
        F = tempfile.mkdtemp(prefix='np-ci-', dir=TP.SCRATCH)
        TP.write(f'{F}/STATE.json', json.dumps({'branch': 'fix/x', 'head': self.HEAD}))
        TP.write(f'{F}/PUSHED', self.HEAD + '\n')
        out = io.StringIO()
        with mock.patch.object(self.NP, 'ledger_rec', lambda b: {'number': 7}), \
                mock.patch.object(self.NP, 'CI_LEDGER', f'{F}/ci.jsonl'), \
                mock.patch.object(self.NP.G, 'gh_json', lambda *a, **k: {'headRefOid': self.HEAD, 'state': 'OPEN'}), \
                mock.patch.object(self.NP.G, 'wait_ci', lambda h, timeout_s=None: (verdict, detail)), \
                contextlib.redirect_stdout(out):
            self.NP.ci_step(F, ['--ci', '--wait', '1'])
        return out.getvalue()

    def red(self, **kw):
        return {'ci_attempt': 1, 'failed': [dict({'name': 'ext check', 'conclusion': 'failure', 'id': None, 'url': '',
                                                  'output': 'deploy failed'}, **kw)]}

    def test_a_red_check_text_is_masked_in_what_ci_step_prints(self):
        for field in ('output', 'url', 'name'):
            with self.subTest(field=field):
                printed = self.ci_step(self.red(**{field: f'x {self.TOK}'}))
                self.assertNotIn(self.TOK[:8], printed); self.assertIn('***', printed)
        with self.subTest('a key and its value on a line of the output'):
            printed = self.ci_step(self.red(output=f'deploy failed\npassword: {self.PW}'))
            self.assertNotIn(self.PW, printed); self.assertIn('***', printed)
        with self.subTest('a token at the 400-character cut'):
            d = self.red(output=self.TOK)
            i = json.dumps(d).index(self.TOK)
            d = self.red(output=('x ' * 200)[:391 - i] + ' ' + self.TOK)   # the cut falls 8 characters into the token
            printed = self.ci_step(d)
            self.assertNotIn(self.TOK[:8], printed)

    def test_control_plain_detail_is_printed_as_it_was(self):
        d = self.red(output='deploy failed: lint error', url='https://github.com/x/runs/300')
        self.assertIn(json.dumps(d)[:400], self.ci_step(d))


class LocalSuiteReport(unittest.TestCase):
    """2026-12-04 (self-run R20261204-1 D-12): suite_ok on every shape of a report that holds no test result, or no test
    that passed (a name filter that matched no test: vitest's JSON reporter still lists the file as passed and counts its
    skipped tests in numTotalTests). Each is refused as could_not_run; a report with one passed file is the control."""
    HEAD = 'a' * 40
    OK = {'name': '/wt/app/a.test.ts', 'status': 'passed'}
    SKIPPED = [{'title': 'one', 'status': 'skipped'}, {'title': 'two', 'status': 'skipped'}]

    @classmethod
    def setUpClass(cls):
        cls.NP = publisher()

    def folder(self, report):
        return check_folder({'suite-head.txt': self.HEAD + '\n', 'suite.json': json.dumps(report)})

    def test_a_report_with_no_test_result_is_refused(self):
        for report in ({'testResults': []}, {}, {'testResults': None}, {'testResults': {}}, {'testResults': 'passed'},
                       {'testResults': [None]}, {'testResults': ['passed']}, [], None, 'passed',
                       {'testResults': [self.OK], 'numTotalTests': 0},
                       # a name filter that matched no test: the file is "passed", its tests skipped, none passed
                       {'testResults': [dict(self.OK, assertionResults=self.SKIPPED)], 'numTotalTests': 2,
                        'numPassedTests': 0, 'numPendingTests': 2},
                       {'testResults': [dict(self.OK, assertionResults=self.SKIPPED)], 'numTotalTests': 2},
                       {'testResults': [dict(self.OK, assertionResults=[])], 'numTotalTests': 2},
                       {'testResults': [self.OK], 'numTotalTests': 2, 'numPassedTests': 0}):
            with self.subTest(report=report):
                with self.assertRaisesRegex(G.GateError, 'LOCAL-SUITE: suite.json holds no test result'):
                    self.NP.suite_ok(self.folder(report), '/wt', self.HEAD)

    def test_control_one_passed_file_passes_and_one_failed_file_is_refused(self):
        self.NP.suite_ok(self.folder({'testResults': [self.OK]}), '/wt', self.HEAD)
        self.NP.suite_ok(self.folder({'testResults': [self.OK], 'numTotalTests': 3}), '/wt', self.HEAD)
        passed_one = [{'title': 'one', 'status': 'passed'}] + self.SKIPPED[1:]     # the same shape, one test passed
        self.NP.suite_ok(self.folder({'testResults': [dict(self.OK, assertionResults=passed_one)], 'numTotalTests': 2,
                                      'numPassedTests': 1, 'numPendingTests': 1}), '/wt', self.HEAD)
        self.NP.suite_ok(self.folder({'testResults': [dict(self.OK, assertionResults=passed_one)]}), '/wt', self.HEAD)
        with self.assertRaisesRegex(G.GateError, 'LOCAL-SUITE failures'):
            self.NP.suite_ok(self.folder({'testResults': [dict(self.OK, status='failed')]}), '/wt', self.HEAD)


class SuiteRerun(unittest.TestCase):
    """2026-12-05 (self-run R20261204-3 D-23): suite_ok's "a known one rerun green". A failed file passes only when it
    is in KNOWN, its rerun log's first line is the head, and the log says every test passed (`Tests N passed (N)`);
    each clause is held by one row here."""
    HEAD, OTHER = 'a' * 40, 'b' * 40
    OK = {'name': '/wt/app/a.test.ts', 'status': 'passed', 'assertionResults': [{'status': 'passed'}]}
    KNOWN_FILE = 'app/lib/matched-content.test.ts'

    @classmethod
    def setUpClass(cls):
        cls.NP = publisher()
        assert cls.KNOWN_FILE in cls.NP.KNOWN

    def folder(self, failed_rel, log):
        report = {'testResults': [self.OK, {'name': f'/wt/{failed_rel}', 'status': 'failed',
                                            'assertionResults': [{'status': 'failed'}]}]}
        files = {'suite-head.txt': self.HEAD + '\n', 'suite.json': json.dumps(report)}
        if log is not None:
            files[f'rerun-{os.path.basename(failed_rel)}.log'] = log
        return check_folder(files)

    def refused(self, failed_rel, log):
        with self.assertRaisesRegex(G.GateError, 'LOCAL-SUITE failures'):
            self.NP.suite_ok(self.folder(failed_rel, log), '/wt', self.HEAD)

    def test_a_failed_file_that_is_not_known_flaky_is_refused_even_with_a_green_rerun(self):
        for rel in ('app/lib/other.test.ts', 'other/app/lib/matched-content.test.ts'):
            with self.subTest(rel=rel):
                self.refused(rel, f'{self.HEAD}\n Tests  4 passed (4)\n')

    def test_a_known_file_with_no_rerun_log_is_refused(self):
        self.refused(self.KNOWN_FILE, None)

    def test_a_rerun_log_from_another_commit_does_not_count(self):
        for first in (self.OTHER, self.HEAD[:12], '', f'{self.HEAD} and more', f' Tests  4 passed (4)'):
            with self.subTest(first=first):
                self.refused(self.KNOWN_FILE, f'{first}\n Tests  4 passed (4)\n')

    def test_a_rerun_log_where_not_every_test_passed_does_not_count(self):
        for line in (' Tests  3 passed (4)', ' Tests  4 passed (44)', ' Tests  44 passed (4)',
                     ' Tests  3 passed | 1 failed (4)', ' Tests  4 passed', ' Tests  4 failed (4)', ''):
            with self.subTest(line=line):
                self.refused(self.KNOWN_FILE, f'{self.HEAD}\n{line}\n')

    def test_control_a_known_flaky_file_rerun_green_at_the_head_passes(self):
        for line in (' Tests  4 passed (4)', 'Tests 12 passed (12)'):
            with self.subTest(line=line):
                self.NP.suite_ok(self.folder(self.KNOWN_FILE, f'{self.HEAD}\n{line}\n'), '/wt', self.HEAD)

    def test_the_rerun_pattern_reads_a_long_line_in_linear_time(self):
        import time
        log = f'{self.HEAD}\n' + 'Tests' + ' ' * 200000 + '1' * 200000 + ' passed\n'
        t0 = time.monotonic()
        self.refused(self.KNOWN_FILE, log)
        self.assertLess(time.monotonic() - t0, 2.0)


class MaintainerPassFirstLine(unittest.TestCase):
    """2026-12-05 (self-run R20261204-3 D-23): maintainer_pass_ok reads 'BRAD-ADVERSARY: CLEAR' exactly on line 1 and
    'HEAD: <the full head>' exactly on line 2 of the newest brad-adversary*.md (new_pr.py maintainer_pass_ok), as
    ThreeChecks.test_a_review_whose_first_line_is_not_exactly_the_approving_form_is_refused does for the review."""
    HEAD = 'a' * 40

    @classmethod
    def setUpClass(cls):
        cls.NP = publisher()

    def ok(self, text):
        return self.NP.maintainer_pass_ok(check_folder({'brad-adversary.md': text}), self.HEAD)[0]

    def test_a_first_line_that_is_not_exactly_the_clear_form_is_not_clear(self):
        for first in ('BRAD-ADVERSARY: CLEARED WITH BLOCKERS', 'BRAD-ADVERSARY: CLEAR WITH BLOCKERS',
                      'BRAD-ADVERSARY: CLEAR, 1 blocking', 'BRAD-ADVERSARY: NOT CLEAR', 'BRAD-ADVERSARY: clear',
                      'NOT BRAD-ADVERSARY: CLEAR', 'BRAD-ADVERSARY:CLEAR', ''):
            with self.subTest(first=first):
                self.assertFalse(self.ok(f'{first}\nHEAD: {self.HEAD}\n'))

    def test_a_second_line_that_is_not_exactly_the_full_head_is_not_clear(self):
        for second in (f'HEAD: {self.HEAD[:12]}', f'HEAD: {self.HEAD}b', f'HEAD: {self.HEAD} and another', 'HEAD: ',
                       ''):
            with self.subTest(second=second):
                self.assertFalse(self.ok(f'BRAD-ADVERSARY: CLEAR\n{second}\n'))
        self.assertFalse(self.ok('BRAD-ADVERSARY: CLEAR\n'))

    def test_control_the_exact_clear_form_is_clear(self):
        self.assertTrue(self.ok(f'BRAD-ADVERSARY: CLEAR\nHEAD: {self.HEAD}\n'))
        self.assertTrue(self.ok(f'BRAD-ADVERSARY: CLEAR\nHEAD: {self.HEAD}\nnotes\n'))


class CiStep(unittest.TestCase):
    """2026-12-05 (self-run R20261204-3 D-23): ci_step (--ci), called directly with GitHub and CI replaced by
    stand-ins, so nothing is read from GitHub. new_pr.py's usage: green -> CI-GREEN and 'PR #N ready' in outbox.txt;
    red, blocked or incomplete -> exit 1 and no ready line; still pending -> exit 75; refused when not published at
    this head (no ledger line, or no PUSHED at the head), or when the pull request's head is not the published one."""
    HEAD, OTHER = 'a' * 40, 'b' * 40

    @classmethod
    def setUpClass(cls):
        cls.NP = publisher()

    def step(self, verdict='green', pushed='head', pr_head='head', recorded=None, rec=True, written=None):
        """(exit status, ready lines written). pushed/pr_head 'head' stand for the head; written: the verdict
        write_ci_result returns (default: the one CI gave)."""
        from unittest import mock
        H = self.HEAD
        pushed, pr_head = (H if pushed == 'head' else pushed), (H if pr_head == 'head' else pr_head)
        F = check_folder({} if pushed is None else {'PUSHED': f'{pushed}\n'})
        outbox, views = [], []

        def view(args, **kw):
            views.append(args); return {'headRefOid': pr_head, 'state': 'OPEN'}
        patches = [
            mock.patch.object(self.NP, 'load_state', lambda F: ({}, 'fix/x', H)),
            mock.patch.object(self.NP, 'ledger_rec', lambda branch: {'number': 7} if rec else None),
            mock.patch.object(G, 'ci_state', lambda F, h: recorded if h == H else None),
            mock.patch.object(G, 'gh_json', view),
            mock.patch.object(G, 'wait_ci', lambda h, timeout_s=None, **kw: (verdict, {'synthetic': True})),
            mock.patch.object(G, 'write_ci_result', lambda F, h, v, d, L, pushed_at=None, **kw: written or v),
            mock.patch.object(G, 'append_outbox', lambda path, pr, sha: outbox.append((pr, sha)) or 'PR ready'),
        ]
        for p in patches:
            p.start(); self.addCleanup(p.stop)
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            return self.NP.ci_step(F, ['--ci']), outbox

    def test_a_head_that_is_not_green_exits_1_and_writes_no_ready_line(self):
        for verdict in ('red', 'blocked', 'incomplete'):
            with self.subTest(verdict=verdict):
                self.assertEqual(self.step(verdict), (1, []))

    def test_a_pending_head_turned_incomplete_by_the_record_exits_1(self):
        self.assertEqual(self.step('pending', written='incomplete'), (1, []))

    def test_a_still_pending_head_exits_75(self):
        self.assertEqual(self.step('pending'), (75, []))

    def test_a_folder_not_pushed_at_this_head_is_refused(self):
        for pushed in (self.OTHER, self.HEAD[:12], None):
            with self.subTest(pushed=pushed):
                with self.assertRaisesRegex(G.GateError, 'no PUSHED'):
                    self.step(pushed=pushed)

    def test_a_branch_with_no_ledger_line_is_refused(self):
        with self.assertRaisesRegex(G.GateError, 'no PUSHED'):
            self.step(rec=False)

    def test_a_pull_request_whose_head_moved_is_refused(self):
        with self.assertRaisesRegex(G.GateError, 'PR head'):
            self.step(pr_head=self.OTHER)

    def test_a_ci_result_already_recorded_exits_0_only_when_green(self):
        for state in ('red', 'flaky', 'incomplete', 'blocked'):
            with self.subTest(state=state):
                self.assertEqual(self.step(recorded=state), (1, []))
        self.assertEqual(self.step(recorded='green'), (0, []))

    def test_control_a_green_head_exits_0_with_one_ready_line(self):
        self.assertEqual(self.step('green'), (0, [(7, self.HEAD)]))

    def recorded_step(self, argv, pushed_ago):
        """2026-12-06 (self-run R20261205-4 D-42): ci_step with GitHub and CI's wait replaced by stand-ins that report
        a pending head, and the real write_ci_result. PUSHED's time is pushed_ago seconds back. Returns (exit status,
        the timeouts wait_ci was given, the files in the folder)."""
        from unittest import mock
        import contextlib, io, time
        H = self.HEAD
        F = check_folder({'PUSHED': f'{H}\n'})
        t = time.time() - pushed_ago
        os.utime(f'{F}/PUSHED', (t, t))
        waits = []

        def wait(h, timeout_s=None, **kw):
            waits.append(timeout_s); return 'pending', {'missing_jobs': ['unit (2)']}
        patches = [
            mock.patch.object(self.NP, 'load_state', lambda F: ({}, 'fix/x', H)),
            mock.patch.object(self.NP, 'ledger_rec', lambda branch: {'number': 7}),
            mock.patch.object(self.NP, 'CI_LEDGER', os.path.join(F, 'ci.jsonl')),
            mock.patch.object(G, 'gh_json', lambda args, **kw: {'headRefOid': H, 'state': 'OPEN'}),
            mock.patch.object(G, 'wait_ci', wait),
            mock.patch.object(G, 'append_outbox', lambda *a: self.fail('a ready line for a head that is not green')),
        ]
        for p in patches:
            p.start(); self.addCleanup(p.stop)
        with contextlib.redirect_stdout(io.StringIO()):
            rc = self.NP.ci_step(F, argv)
        return rc, waits, sorted(os.listdir(F))

    def test_the_ci_wait_is_the_value_after_wait(self):
        """new_pr.py --ci waits 30 minutes "unless --wait <seconds>" (agents/coordinator-publish.md, step 7)."""
        self.assertEqual(self.recorded_step(['--ci', '--wait', '5'], 0)[:2], (75, [5]))

    def test_control_with_no_wait_value_the_ci_wait_is_the_ci_timeout(self):
        self.assertEqual(self.recorded_step(['--ci'], 0)[:2], (75, [G.CI_TIMEOUT_S]))

    def test_a_head_pending_past_the_ci_timeout_since_the_push_is_incomplete(self):
        """write_ci_result turns a pending head into CI-INCOMPLETE.md once CI_TIMEOUT_S have passed since the push;
        ci_step gives it PUSHED's time, so a head whose CI jobs never appear ends, exit 1."""
        rc, _, files = self.recorded_step(['--ci'], G.CI_TIMEOUT_S + 60)
        self.assertEqual(rc, 1)
        self.assertIn('CI-INCOMPLETE.md', files)

    def test_control_a_head_pushed_just_now_and_pending_stays_pending(self):
        rc, _, files = self.recorded_step(['--ci'], 0)
        self.assertEqual(rc, 75)
        self.assertIn('CI-PENDING', files)
        self.assertNotIn('CI-INCOMPLETE.md', files)


class Go(Base):
    """--go against the local fork and the fake gh: the read-back uses the fork owner from GH_FORK_OWNER."""
    def view(self, f, login, **over):
        TP.write(f'{f.t}/ghd/view.json', json.dumps(dict({
            'number': 7, 'url': 'https://github.com/DrBradStanfield/roadmap/pull/7', 'author': {'login': login},
            'baseRefName': 'main', 'headRefOid': f.head, 'isDraft': False, 'title': TP.TITLE, 'state': 'OPEN'}, **over)))

    def test_fork_owner_comes_from_the_setting(self):
        f = Folder(); self.view(f, 'fork-owner-x')
        self.passed(f.publish('--go', GH_FORK_OWNER='fork-owner-x'))
        args = json.loads(read(f'{f.t}/ghd/create.json'))
        self.assertEqual(args[args.index('--head') + 1], 'fork-owner-x:fix/x')
        self.assertEqual(f.pushed(), f'refs/heads/fix/x {f.head}')
        self.assertEqual(read(f'{f.folder}/PUSHED').strip(), f.head)
        rec = json.loads(read(f'{f.t}/ledger/published.jsonl'))   # one line, verified
        self.assertTrue(rec['verified'])
        self.assertEqual((rec['number'], rec['url']), (7, 'https://github.com/DrBradStanfield/roadmap/pull/7'))
        self.refused(f.publish(), 'already published')

    def test_unset_setting_keeps_the_default_owner(self):
        f = Folder(); self.view(f, G.DEFAULT_FORK_OWNER)
        self.passed(f.publish('--go'))
        args = json.loads(read(f'{f.t}/ghd/create.json'))
        self.assertEqual(args[args.index('--head') + 1], G.DEFAULT_FORK_OWNER + ':fix/x')

    def test_a_read_back_that_fails_still_records_the_pull_request(self):
        # 2026-12-04 (self-run R20261204-1 D-19): the pull request exists once gh pr create returns; its ledger line
        # is written whatever the read-back does, so a rerun is refused and the URL is on record
        f = Folder(); self.view(f, G.DEFAULT_FORK_OWNER)
        gh = read(f'{f.t}/bin/gh').replace("elif a[:2] == ['pr', 'view']:", "elif a[:2] == ['pr', 'view'] and os.path.exists("
                                           "os.path.join(d, 'view-broken')):\n    print('not json')\nelif a[:2] == ['pr', 'view']:")
        self.assertIn('view-broken', gh); TP.write(f'{f.t}/bin/gh', gh)
        TP.write(f'{f.t}/ghd/view-broken', 'x\n')
        rc, out = f.publish('--go')
        self.assertEqual(rc, 1, out)
        self.assertIn('pr create', f.gh_calls())
        recs = [json.loads(l) for l in read(f'{f.t}/ledger/published.jsonl').splitlines() if l.strip()]
        self.assertEqual(len(recs), 1, recs)
        self.assertEqual((recs[0]['branch'], recs[0]['url'], recs[0]['number'], recs[0]['head'], recs[0]['verified']),
                         ('fix/x', 'https://github.com/DrBradStanfield/roadmap/pull/7', 7, f.head, False))
        self.assertFalse(os.path.exists(f'{f.folder}/PUSHED'))
        self.refused(f.publish('--go'), 'already published')     # a rerun does not open a second pull request
        self.assertEqual(f.gh_calls().count('pr create'), 1)

    def test_read_back_by_another_author_is_a_mismatch(self):
        f = Folder(); self.view(f, 'someone-else')
        self.refused(f.publish('--go', GH_FORK_OWNER='fork-owner-x'), 'READBACK MISMATCH')
        self.assertFalse(os.path.exists(f'{f.folder}/PUSHED'))
        self.assertFalse(json.loads(read(f'{f.t}/ledger/published.jsonl'))['verified'])

    def test_read_back_of_a_changed_title_is_a_mismatch(self):
        f = Folder(); self.view(f, 'fork-owner-x', title='another title')
        self.refused(f.publish('--go', GH_FORK_OWNER='fork-owner-x'), 'READBACK MISMATCH')

    def test_read_back_that_differs_in_any_other_field_is_a_mismatch(self):
        # 2026-12-05 (self-run R20261204-3 D-36): the pull request is recorded as published and verified only when
        # every field read back is what was sent: not a draft, the base branch, the head, the body, and open.
        f = Folder()
        for field, value in (('isDraft', True), ('baseRefName', 'develop'), ('headRefOid', f.other),
                             ('body', 'another body\n'), ('state', 'CLOSED'), ('state', 'MERGED')):
            with self.subTest(field=field, value=value):
                self.view(f, 'fork-owner-x', **{field: value})
                try:
                    self.refused(f.publish('--go', GH_FORK_OWNER='fork-owner-x'), 'READBACK MISMATCH')
                    self.assertFalse(os.path.exists(f'{f.folder}/PUSHED'))
                    recs = [json.loads(l) for l in read(f'{f.t}/ledger/published.jsonl').splitlines() if l.strip()]
                    self.assertEqual([r['verified'] for r in recs], [False])
                finally:                                         # the next field starts from an unpublished folder
                    for p in (f'{f.t}/ledger/published.jsonl', f'{f.folder}/PUSHED'):
                        if os.path.exists(p):
                            os.remove(p)
        self.view(f, 'fork-owner-x')                             # control: the same folder, the view unchanged
        self.passed(f.publish('--go', GH_FORK_OWNER='fork-owner-x'))
        self.assertTrue(json.loads(read(f'{f.t}/ledger/published.jsonl'))['verified'])
        self.assertEqual(read(f'{f.folder}/PUSHED').strip(), f.head)

    def test_publish_off_refuses_go_after_every_gate_and_pushes_nothing(self):
        f = Folder(); self.view(f, G.DEFAULT_FORK_OWNER)
        self.passed(f.publish(PUBLISH='off'))                        # the dry run is unchanged
        for value in ('off', 'OFF', 'maybe'):
            rc, out = f.publish('--go', PUBLISH=value)
            self.refused((rc, out), f'--go is not available under PUBLISH={value.lower()}')
            self.assertEqual(len([l for l in out.splitlines() if l.startswith('REFUSED: ')]), 1, out)
            self.assertEqual(f.pushed(), '')
            self.assertNotIn('pr create', f.gh_calls())
            self.assertFalse(os.path.exists(f'{f.folder}/PUSHED'))
        self.passed(f.publish('--go', PUBLISH='on'))                 # the quiet control: the same folder publishes
        self.assertEqual(f.pushed(), f'refs/heads/fix/x {f.head}')

    def test_fork_owner_that_is_not_a_login_is_refused_before_any_push(self):
        f = Folder(); self.view(f, 'x')
        self.refused(f.publish('--go', GH_FORK_OWNER='--repo evil/x'), 'not a valid GH_FORK_OWNER')
        self.assertEqual(f.pushed(), '')
        self.assertNotIn('pr create', f.gh_calls())



class BaseMovedByFetch(Base):
    """2026-12-05 (self-run R20261204-3 D-37): when the fetch moves the base, the words check and both secret scans run
    again against the fetched base, and the secret refusals made against the base as it stood before the fetch are
    replaced by the ones the fetched base's rules make. In Folder the fetch always moves the base: upstream main gains
    the repository's secret rules after the worktree was cloned, so before the fetch the base holds none."""
    WARN_NO_RULES = "the repository's own secret rules were not found"
    KIT_RULES = "SECRET-SHAPED text on added lines (the kit's shape rules"
    REPO_RULES = 'SECRET-SHAPED test values on added lines (gate 8)'

    def test_the_secret_scan_reads_the_fetched_base_rules(self):
        f = Folder()
        self.assertIsNone(TP.git(f.wt, 'ls-tree', 'upstream/main', '--', 'tools/secret-rules.mjs') or None)
        out = self.passed(f.publish())
        self.assertNotIn(self.WARN_NO_RULES, out)

    def test_a_secret_scan_refusal_is_made_once_by_the_fetched_base_rules(self):
        token = 'gh' + 'p_' + 'A1b2C3d4' * 4 + 'E5f6'      # assembled so this file is not itself token-shaped
        f = Folder(files={'app/key.ts': f"export const k = '{token}';\n"})
        rc, out = f.publish()
        self.assertEqual(rc, 1, out)
        refusals = [l for l in out.splitlines() if l.startswith('REFUSED: SECRET-SHAPED')]
        self.assertEqual(len(refusals), 1, out)
        self.assertTrue(refusals[0].startswith('REFUSED: ' + self.REPO_RULES), out)
        self.assertNotIn(self.KIT_RULES, out)
        self.assertNotIn(self.WARN_NO_RULES, out)

    def test_the_words_check_reads_the_commits_once_the_fetch_makes_the_base_known(self):
        f = Folder(msg=TP.MSG + '\n\n' + VERDICT + ' APPROVE\n')
        TP.git(f.wt, 'update-ref', '-d', 'refs/remotes/upstream/main')   # the base is not known before the fetch
        rc, out = f.publish()
        self.assertEqual(rc, 1, out)
        self.assertIn('REFUSED: words check: commit message', out)
        self.assertIn('words check: the base upstream/main does not resolve', out)      # the WARN of the first run
        self.assertEqual([l for l in out.splitlines() if l.startswith('REFUSED: secret check could not run')], [], out)

    def test_control_the_words_check_refuses_a_commit_message_with_the_base_known(self):
        f = Folder(msg=TP.MSG + '\n\n' + VERDICT + ' APPROVE\n')
        rc, out = f.publish()
        self.assertEqual(rc, 1, out)
        self.assertIn('REFUSED: words check: commit message', out)

if __name__ == '__main__':
    unittest.main()
