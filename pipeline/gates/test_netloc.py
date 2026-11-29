#!/usr/bin/env python3
"""Tests for netloc.py and prepost_check check 12 (2026-11-29). Local temp repos only. Run: python3 -m unittest test_netloc"""
import os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netloc as NL  # noqa: E402
import test_pr_facts as T  # noqa: E402  (Repo, git, write, prepost, BODY_OK, PF)

OLD = {
    'app/a.ts': 'const x = 1;\n/* a long note\n   that goes on */\nexport const y = x;\n',
    'app/gone.ts': 'export const g = 1;\n// why\nexport const h = 2;\n',
    'widget-src/src/V.tsx': 'export const V = () => (\n  <div>\n    <p/>\n  </div>\n);\n',
    'app/b.css': '/* base rules,\n   so these win. */\n.a { color: red; }\n',
    '.github/workflows/ci.yml': 'on: push\n# a note\njobs: {}\n',
}
NEW = {
    'app/a.ts': ('const x = 2; // new\n// a comment line\n/* a long note, edited,\n   that goes on */\n'
                 'export const y = x * 2;\nexport function* gen() {\n  yield 1;\n}\n'),
    'widget-src/src/V.tsx': ('export const V = () => (\n  <div>\n    {/*\n      why the p is here\n    */}\n'
                             '    <p/>\n  </div>\n);\n'),
    'app/b.css': '/* base rules,\n   edited, so these win. */\n.a { color: blue; }\n',
    '.github/workflows/ci.yml': 'on: push\n# a note\n# another note\njobs: {}\nenv: {A: 1}\n',
    'app/a.test.ts': "it('x', () => {});\n",
    'app/a.test-helpers.ts': 'export const h = 1;\n',
    'ios/AppTests/ATests.swift': 'let t = 1\n',
    'roadmap_text.html': '<p>x</p>\n',
    'app/lib/chat-prompt.md': 'You are a helper.\n\nBe brief.\n',
    'docs/user-stories.md': '- AC2: two\n',
    'scripts/file-size-baseline.json': '{"a": 2}\n',
}


def repo(old, new):
    t = tempfile.mkdtemp(prefix='netloc-', dir=T.SCRATCH)
    T.git(t, 'init', '-q', '-b', 'main')
    for p, c in old.items():
        T.write(f'{t}/{p}', c)
    T.git(t, 'add', '-A'); T.git(t, 'commit', '-q', '-m', 'base')
    for p in old:
        if p not in new:
            os.remove(f'{t}/{p}')
    for p, c in new.items():
        T.write(f'{t}/{p}', c)
    T.git(t, 'add', '-A'); T.git(t, 'commit', '-q', '-m', 'fix')
    return t


class Count(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = NL.count_revs(repo(OLD, NEW), 'HEAD~1', 'HEAD')

    def test_per_file(self):
        f = self.r['files']
        self.assertEqual(f['app/a.ts'], (5, 2))              # x=2, y=x*2, gen, yield, } vs x=1, y=x
        self.assertEqual(f['app/gone.ts'], (0, 2))           # deleted file: its two code lines, not its comment
        self.assertNotIn('widget-src/src/V.tsx', f)          # a multi-line JSX comment, closing '*/}' included
        self.assertEqual(f['app/b.css'], (1, 1))             # a comment opened above the hunk stays a comment
        self.assertEqual(f['.github/workflows/ci.yml'], (1, 0))
        for p in ('app/a.test.ts', 'app/a.test-helpers.ts', 'ios/AppTests/ATests.swift', 'roadmap_text.html'):
            self.assertNotIn(p, f)
        self.assertEqual(f['app/lib/chat-prompt.md'], (2, 0))      # runtime prompt text counts, blank lines do not
        self.assertEqual(self.r['data_files'], ['scripts/file-size-baseline.json'])

    def test_total(self):
        self.assertEqual((self.r['add'], self.r['dele'], self.r['net']), (9, 5, 4))


class Stated(unittest.TestCase):
    def test_numbers(self):
        t = ('Net prod-LOC: +7 (4 comment lines).\nnet production LOC -4\nnet prod-LOC \u22123\n'
             'Net prod-LOC 0, nothing deletable.\nNet production code: +5/-10 lines\nnet prod LOCs: +3\n'
             'Net prod-LOC: +3 / -1 = net +2\nNet prod-LOC is +6\nNet prod-LOC for the PR: -4')
        self.assertEqual(NL.stated_numbers(t), [7, -4, -3, 0, -5, 3, 2, 6, -4])

    def test_not_numbers(self):
        for t in ('every change states its net prod-LOC and what it deleted (#2257)',
                  'Net prod-LOC across PR #2244: +1', 'net prod-LOC for US-12 AC3: +4', 'Net prod-LOC: n/a, 3 tests',
                  'net prod-LOC for this commit: 0; for the branch: +3'):
            got = NL.stated_numbers(t)
            for bad in (2257, 2244, -12, 12, 3 if 'n/a' in t else None, 0 if 'this commit' in t else None):
                if bad is not None:
                    self.assertNotIn(bad, got, t)
        self.assertEqual(NL.stated_numbers('Net prod-LOC: 0 in this commit (+10 for the change)'), [])

    def test_branch_number_of_one_message(self):
        self.assertEqual(NL.branch_number('net prod-LOC for this commit: 0; for the branch: +3'), 3)
        self.assertEqual(NL.branch_number('Net prod-LOC: 0 in this commit (+10 for the change)'), 10)
        self.assertEqual(NL.branch_number('Net prod-LOC: +1 (first head said net prod-LOC +5)'), 1)
        self.assertEqual(NL.branch_number('Net prod-LOC for the PR: -4'), -4)
        self.assertIsNone(NL.branch_number('Docs only, no code.'))
        self.assertEqual(NL.override('Net prod-LOC: +3 (netloc.py +2: the prompt line counts)'), 2)


class Check12(unittest.TestCase):
    def _repo(self, msg):
        r = T.Repo()
        T.git(r.wt, 'commit', '-q', '--amend', '-m', msg)
        return r

    def test_wrong_number_in_commit_fails(self):
        out = T.prepost(self._repo('fix\n\nNet prod-LOC: +5'), T.BODY_OK, claims='x\n')
        self.assertIn('FAIL: newest commit message states net prod-LOC +5; netloc.py counts +1 / -1 = net +0 ', out)
        self.assertIn('INFO: netloc.py net prod-LOC +1 / -1 = net +0', out)

    def test_right_number_passes_and_missing_warns(self):
        out = T.prepost(self._repo('fix\n\nNet prod-LOC: 0, nothing deletable'), T.BODY_OK, claims='x\n')
        self.assertNotIn('net prod-LOC', '\n'.join(l for l in out.splitlines() if l.startswith(('FAIL', 'WARN'))), out)
        out = T.prepost(self._repo('fix'), T.BODY_OK, claims='x\n')
        self.assertIn('WARN: the newest commit message states no net prod-LOC', out)

    def test_only_the_newest_message_counts(self):
        r = self._repo('fix\n\nNet prod-LOC: +5')
        T.write(f'{r.wt}/docs/user-stories.md', '# Stories\n### US-01 \u00b7 One\n- AC1: one\n- AC2: two, narrowed\n')
        T.git(r.wt, 'commit', '-q', '-am', 'repair\n\nNet prod-LOC for this commit: 0; for the branch: 0')
        out = T.prepost(r, T.BODY_OK, claims='x\n')
        self.assertNotIn('states net prod-LOC +5', out)
        self.assertNotIn('FAIL: newest commit', out)

    def test_override_turns_fail_into_warn(self):
        out = T.prepost(self._repo('fix\n\nNet prod-LOC: +1 (netloc.py +0: the renamed constant counts)'), T.BODY_OK, claims='x\n')
        self.assertIn('WARN: newest commit message states net prod-LOC +1 and explains', out)
        self.assertNotIn('FAIL: newest commit', out)

    def test_hand_number_in_body_fails(self):
        body = T.BODY_OK.replace('Prepared by', 'Net prod-LOC: +3.\n\nPrepared by')
        out = T.prepost(self._repo('fix\n\nNet prod-LOC: 0'), body, claims='x\n')
        self.assertIn('FAIL: body states net prod-LOC +3 by hand', out)

    def test_generated_block_prints_count(self):
        r = T.Repo()
        block = T.PF.build(r.wt, r.head, r.folder, prs=[], now='T')
        self.assertIn('Net prod-LOC, counted by netloc.py', block)
        self.assertIn('+1 / -1 = net +0', block)


if __name__ == '__main__':
    unittest.main()
