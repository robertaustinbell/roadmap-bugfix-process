"""scripts/profile_check.py and the check run-role makes with it: no role of a run starts while the run's
REPO-PROFILE.md lacks a field of the template in docs/repo-profile.md, or holds one empty (an HTML comment, an empty
fence or a dash alone), only TBD or TODO, N/A with no reason, or still the template's placeholder text; a heading in
a fenced block is not a field, and a template of fewer than 14 fields refuses every start. Regression test for self-run R20261205-4, where an edit of the profile cut
fields 6 to 14 and the roles started over the next 2.5 hours read fields 1 to 5 only. Stand-in agent; no network.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_profile_check.py
"""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
import os
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time
import unittest

import run_folder as RF

PC = RF.PC
ROOT = RF.ROOT
LOOP = os.path.join(ROOT, 'scripts', 'loop.py')
TITLES = ['Clone and worktrees', 'Base and remote', 'Where expected behaviour is written',
          'How a new requirement is recorded', 'Tests', 'Harness self-test', 'Review contract', 'Safe list',
          'Bug-class families', 'Gates', 'Hunting methods', 'Security route', 'People and harm', 'Never do']


def fields():
    with open(PC.TEMPLATE_DOC, encoding='utf-8') as f:
        return PC.template_fields(f.read())


def without_field(text, n):
    """text with the heading and the body of field n taken out."""
    out, skip = [], False
    for l in text.splitlines(keepends=True):
        m = re.match(r'## (\d+)\. ', l)
        if m or l.startswith('# '):
            skip = bool(m) and int(m.group(1)) == n
        if not skip:
            out.append(l)
    return ''.join(out)


def with_body(text, n, body):
    """text with the body of field n replaced by body."""
    out, skip = [], False
    for l in text.splitlines(keepends=True):
        m = re.match(r'## (\d+)\. ', l)
        if m or l.startswith('# '):
            if skip:
                skip = False
            if m and int(m.group(1)) == n:
                out.append(l + body + '\n\n')
                skip = True
                continue
        if not skip:
            out.append(l)
    return ''.join(out)


class Fields(unittest.TestCase):
    def test_the_template_names_fourteen_fields_in_order(self):
        self.assertEqual([(n, t) for n, t, _ in fields()], list(enumerate(TITLES, 1)))

    def test_the_worked_example_is_whole(self):
        self.assertEqual(PC.problems(RF.worked_example(), fields()), [])

    def test_a_missing_field_is_named(self):
        whole = RF.worked_example()
        found = PC.problems(without_field(whole, 7), fields())
        self.assertEqual(found, ['field 7 (Review contract): missing (no heading `## 7. Review contract`)'])
        # the cut of self-run R20261205-4: fields 6 to 14 gone, each named
        cut = whole
        for n in range(6, 15):
            cut = without_field(cut, n)
        self.assertEqual([p.split(' (')[0] for p in PC.problems(cut, fields())], [f'field {n}' for n in range(6, 15)])

    def test_an_empty_field_a_bare_na_and_the_template_text_are_named(self):
        whole = RF.worked_example()
        _, _, placeholder = fields()[8]
        for body, want in (('', 'field 9 (Bug-class families): empty'),
                           ('   \n\n', 'field 9 (Bug-class families): empty'),
                           ('N/A', 'field 9 (Bug-class families): N/A with no reason'),
                           ('n/a:  .', 'field 9 (Bug-class families): N/A with no reason'),
                           ('N/A -- ...', 'field 9 (Bug-class families): N/A with no reason'),
                           (placeholder, "field 9 (Bug-class families): still the template's placeholder text")):
            with self.subTest(body=body):
                self.assertEqual(PC.problems(with_body(whole, 9, body), fields()), [want])
        for body in ('N/A: this repository has no tests of its own', 'N/A (no remote: NO_FETCH=1)',
                     'N/Applicable is not N/A: the whole list applies', 'The kit\'s defaults'):
            with self.subTest(body=body):
                self.assertEqual(PC.problems(with_body(whole, 9, body), fields()), [])

    def test_a_heading_written_otherwise_or_inside_a_fence_is_not_the_field(self):
        whole = RF.worked_example()
        for old, new in (('## 7. Review contract', '## 7. Review'), ('## 7. Review contract', '### 7. Review contract'),
                         ('## 7. Review contract', '## Review contract')):
            with self.subTest(new=new):
                self.assertIn('field 7 (Review contract): missing', ' '.join(PC.problems(whole.replace(old, new), fields())))
        fenced = whole.replace('## 7. Review contract', '```\n## 7. Review contract\n```')
        self.assertTrue(any(p.startswith('field 7 ') for p in PC.problems(fenced, fields())))
        # a subheading inside a field does not end it, and case and spacing of the title do not matter
        sub = with_body(whole, 14, '### Commit attribution\nAuthor: the owner, by fixer.md')
        self.assertEqual(PC.problems(sub, fields()), [])
        self.assertEqual(PC.problems(whole.replace('## 7. Review contract', '##  7.  review   Contract '), fields()), [])

    def test_a_body_of_only_a_comment_an_empty_fence_a_dash_or_tbd_is_named(self):
        whole = RF.worked_example()
        empty, filler, bare = ('field 9 (Bug-class families): empty',
                               'field 9 (Bug-class families): only a placeholder such as TBD or TODO',
                               'field 9 (Bug-class families): N/A with no reason')
        for body, want in (('<!-- fill in -->', empty), ('<!---->', empty), ('<!-->', empty), ('<!--> kit defaults', empty),
                           ('<!-- the families\n  of this repository -->', empty), ('<!-- never closed\nkit defaults', empty),
                           ('```\n```', empty), ('~~~\n~~~', empty), ('```text\n\n```', empty), ('````\n````', empty),
                           ('-', empty), ('- ', empty), ('* * *', empty), ('...', empty), ('\u2014', empty),
                           ('<!-- x -->\n```\n```\n-', empty),
                           ('TBD', filler), ('tbd.', filler), ('TODO', filler), ('- TODO', filler), ('TBD\nTODO', filler),
                           ('<!-- later -->\nTBD', filler), ('```\nTODO\n```', filler), ('FIXME', filler),
                           ('TBA', filler), ('tbc', filler), ('XXX', filler),
                           ('N/A: TBD', bare), ('n/a (todo)', bare)):
            with self.subTest(body=body):
                self.assertEqual(PC.problems(with_body(whole, 9, body), fields()), [want])
        for body in ('TBD: none; this repository has no families of its own', 'TODO list: kept in issue 4, read it',
                     '<!-- note -->\nThe kit\'s defaults', '```\nmake test\n```', '- the kit\'s defaults',
                     'N/A: TODO comments are not a bug class here'):
            with self.subTest(body=body):
                self.assertEqual(PC.problems(with_body(whole, 9, body), fields()), [])

    def test_a_fence_closes_only_with_its_own_kind_and_length(self):
        """A heading inside a fenced block is not a field: a block opened with ``` is not closed by ~~~, nor one
        opened with ```` by ```; a closing line holds nothing after the fence."""
        whole = without_field(RF.worked_example(), 7)
        for fake in ('```\n~~~\n## 7. Review contract\nThe owner\'s rule pages.\n~~~\n```',
                     '~~~\n```\n## 7. Review contract\nThe owner\'s rule pages.\n```\n~~~',
                     '````\n```\n## 7. Review contract\nThe owner\'s rule pages.\n```\n````',
                     '```\n``` x\n## 7. Review contract\nThe owner\'s rule pages.\n```'):
            with self.subTest(fake=fake):
                text = with_body(whole, 6, 'The recipe: cut a worktree, install, run one test.\n' + fake)
                self.assertEqual(PC.problems(text, fields()), ['field 7 (Review contract): missing (no heading `## 7. '
                                                               'Review contract`)'])
        # control: a fence closed by its own kind, or a longer run of it, ends the block
        for fenced in ('```\nx\n```', '~~~\nx\n~~~', '```\nx\n`````', '```text\nx\n```  '):
            with self.subTest(fenced=fenced):
                self.assertEqual(PC.problems(with_body(RF.worked_example(), 6, 'The recipe.\n' + fenced), fields()), [])

    def test_the_template_block_also_closes_only_with_its_own_fence(self):
        doc = '## The template\n\n```\n## 1. A\nx\n~~~\n``` y\n## 2. B\nz\n````\n## 3. C\n'
        self.assertEqual(PC.template_fields(doc), [(1, 'A', 'x\n~~~\n``` y'), (2, 'B', 'z')])

    def test_a_template_of_fewer_than_fourteen_fields_is_a_problem(self):
        self.assertEqual(PC.MIN_FIELDS, 14)
        self.assertEqual(PC.problems(RF.worked_example(), fields()[:13]),
                         [f'the template in {PC.TEMPLATE_DOC} names 13 field(s); it holds at least 14'])
        tmp = tempfile.mkdtemp(prefix='profile-doc-')
        self.addCleanup(shutil.rmtree, tmp, True)
        with open(PC.TEMPLATE_DOC, encoding='utf-8') as f:
            doc = f.read()
        start = doc.index('## 14. ', doc.index('## The template'))       # field 14 of the template's block, cut
        cut = doc[:start] + doc[doc.index('```', start):]
        with open(os.path.join(tmp, 'template-page.md'), 'w', encoding='utf-8') as f:
            f.write(cut)
        profile = os.path.join(tmp, 'REPO-PROFILE.md')
        with open(profile, 'w', encoding='utf-8') as f:
            f.write(RF.worked_example())
        found = PC.check(profile, os.path.join(tmp, 'template-page.md'))
        self.assertEqual(len(found), 1, found)
        self.assertIn('names 13 field(s); it holds at least 14', found[0])

    def test_no_template_and_no_profile_are_problems(self):
        self.assertEqual(PC.problems(RF.worked_example(), []),
                         [f'the field list could not be read from the template in {PC.TEMPLATE_DOC}'])
        self.assertEqual(PC.template_fields('# a page with no template\n'), [])
        found = PC.check('/nonexistent/REPO-PROFILE.md')
        self.assertEqual(len(found), 1)
        self.assertIn('could not be read', found[0])

    def test_hostile_lines_are_read_in_linear_time(self):
        """The heading and N/A patterns on long lines built to make a backtracking pattern slow: each read stays
        far under a second."""
        n = 200_000
        hostile = ('## ' + '1' * n + '.\n', '##' + ' \t' * n + '7.' + ' ' * n + 'x\n', '## 7.' + ' \t' * n + '\n',
                   '# x\n## 9. Bug-class families\nN/A' + ' :;,.-' * n + '\n', '```' * n + '\n', '#' * n + ' x\n')
        # the comment, fence and placeholder reads of a body (50,000 fence lines: a pass over them for each would
        # take far longer than the limit)
        body9 = '# x\n## 9. Bug-class families\n'
        hostile += (body9 + '<!--' * n + '\n', body9 + '<!-- -->' * n + '\n', body9 + '<!---' * n + 'x\n',
                    body9 + '```\n' + '~~~\n' * (n // 4), body9 + ('`' * n + '\n') * 3, body9 + '- ' * n + '\n',
                    body9 + 'TBD ' * n + '\n', body9 + '~' * n + '`' * n + '\n')
        for text in hostile:
            t = time.perf_counter()
            PC.problems(text, fields())
            self.assertLess(time.perf_counter() - t, 1.0, repr(text[:40]))


class CommandLine(unittest.TestCase):
    """python3 scripts/profile_check.py --run <run id> checks $STATE_DIR/runs/<run id>/REPO-PROFILE.md and takes no
    path."""
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='profile-cli-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.script = os.path.join(os.path.dirname(PC.TEMPLATE_DOC), '..', 'scripts', 'profile_check.py')
        self.rd = os.path.join(self.tmp, 'runs', 'R1')
        os.makedirs(self.rd)

    def run_(self, *args, state=True):
        e = {k: v for k, v in os.environ.items() if k != 'STATE_DIR'}
        if state:
            e['STATE_DIR'] = self.tmp
        return sp.run([sys.executable, '-I', self.script, *args], capture_output=True, text=True, timeout=60, env=e)

    def write(self, text):
        with open(os.path.join(self.rd, 'REPO-PROFILE.md'), 'w', encoding='utf-8') as f:
            f.write(text)

    def test_a_whole_profile_of_the_run_is_ok(self):
        self.write(RF.worked_example())
        r = self.run_('--run', 'R1')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('profile ok:', r.stdout)

    def test_a_cut_profile_of_the_run_names_the_field(self):
        self.write(without_field(RF.worked_example(), 7))
        r = self.run_('--run', 'R1')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('MISSING: field 7 ', r.stdout)

    def test_a_path_or_a_bad_run_id_is_refused(self):
        self.write(RF.worked_example())
        for args in ((os.path.join(self.rd, 'REPO-PROFILE.md'),), ('--run', '../runs/R1'), ('--run', 'R1/x'),
                     ('--run', ''), ('--run', '.R1'), ('--run',), ('--run', 'R1', 'x')):
            with self.subTest(args=args):
                r = self.run_(*args)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn('usage:', r.stderr)
                self.assertNotIn('profile ok', r.stdout)

    def test_a_profile_that_leads_out_of_the_runs_folder_is_refused(self):
        outside = os.path.join(self.tmp, 'elsewhere')
        os.makedirs(outside)
        with open(os.path.join(outside, 'REPO-PROFILE.md'), 'w', encoding='utf-8') as f:
            f.write(RF.worked_example())
        os.symlink(outside, os.path.join(self.tmp, 'runs', 'R2'))
        r = self.run_('--run', 'R2')
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('is not inside', r.stderr)
        self.assertNotIn('profile ok', r.stdout)

    def test_no_state_dir_is_refused(self):
        self.write(RF.worked_example())
        r = self.run_('--run', 'R1', state=False)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('STATE_DIR is not set', r.stderr)

    def test_a_heading_with_no_space_after_the_dot_is_not_a_field(self):
        whole = RF.worked_example()
        cut = whole.replace('## 7. Review contract', '## 7.Review contract')
        self.assertTrue(any(p.startswith('field 7 ') for p in PC.problems(cut, fields())))


class RunRoleChecksTheProfile(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='profile-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin, self.sd = os.path.join(self.tmp, 'bin'), os.path.join(self.tmp, 'state')
        os.makedirs(self.bin); os.makedirs(self.sd)
        with open(os.path.join(self.bin, 'agent'), 'w') as f:
            f.write('#!/bin/sh\necho started > "$STATE_DIR/started"\n')
        os.chmod(os.path.join(self.bin, 'agent'), 0o755)
        self.prompt = os.path.join(self.sd, 'task.md')
        with open(self.prompt, 'w') as f:
            f.write('task\n')
        self.rd = os.path.join(self.sd, 'runs', 'R1')
        self.env = {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'HOME': self.tmp, 'LOOP_CONFIG': os.devnull,
                    'STATE_DIR': self.sd, 'ROLE_CMD': 'agent', **RF.READS}

    def start(self, *extra):
        return sp.run([sys.executable, '-I', LOOP, 'run-role', 'fixer', '--run', 'R1', '--id', 'fix-D-1',
                       '--prompt-file', self.prompt, *extra], env=self.env, capture_output=True, text=True, timeout=60)

    def started(self):
        return os.path.exists(os.path.join(self.sd, 'started'))

    def test_a_profile_missing_field_7_refuses_and_names_it(self):
        RF.write_profile(self.rd, without_field(RF.worked_example(), 7))
        r = self.start()
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('fixer fix-D-1 is not started', r.stderr)
        self.assertIn('field 7 (Review contract): missing', r.stderr)
        self.assertFalse(self.started())
        r = self.start('--pid-file', os.path.join(self.sd, 'pid.json'), '--detach')       # a detached start too
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('field 7 (Review contract): missing', r.stderr)

    def test_no_profile_refuses(self):
        r = self.start()
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('REPO-PROFILE.md could not be read', r.stderr)
        self.assertFalse(self.started())

    def test_a_whole_profile_starts(self):
        RF.write_profile(self.rd)
        r = self.start()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.started())


if __name__ == '__main__':
    unittest.main()
