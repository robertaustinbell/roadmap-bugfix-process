"""scripts/coach/export.py: the Coach's proposed trials become a bundle an operator can paste into an issue.

It refuses (and writes nothing) on a harm class, a private or security-route item, a test-set answer or
secret-shaped text, naming the file and line but never the matched text. It redacts absolute paths.
"""
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'scripts', 'coach', 'export.py')
RUN_NAME = 'R20990101-1'

# Token-shaped values, assembled here so this file holds no such text.
GH_TOKEN = 'gh' + 'p_' + 'Zq7Wm3Kx' * 4 + 'Pt9R'
AWS_ID = 'AK' + 'IA' + 'QZ7W3KXPT9RM2B4N'
KEY_HEAD = '-----BEGIN ' + 'RSA PRIVATE' + ' KEY-----'

FIELDS = ('Kind', 'Count behind it', 'Run on the defect commit', 'Bar', 'Feeds', 'Removal condition',
          'Removes or merges', 'Test-set rerun needed', 'Row for memory/trials.md')


def block(n, change, kind='gate script', **over):
    vals = {
        'Kind': kind,
        'Count behind it': f'{n} of 9 blocking findings sit on the title (counts/blocks.out.txt)',
        'Run on the defect commit': '625a312, surfaces.py: caught 2 of 3 (counts/umarks.out.txt)',
        'Bar': 'over the next 10 fixes, 1 clause narrowed before round 1 | under 5 added minutes | 10 fixes',
        'Feeds': "the Fixer's READY decision",
        'Removal condition': 'no title changed by it in 10 fixes',
        'Removes or merges': 'nothing: it only widens what an existing check reads',
        'Test-set rerun needed': 'yes',
        'Row for memory/trials.md': f'### Proposed: change {n} | bar: 1 in 10 | result: none yet',
    }
    vals.update(over)
    return f'## {n}. {change}\n' + ''.join(f'{k}: {vals[k]}\n' for k in FIELDS if vals[k] is not None)


CLEAN = ('# Proposed trials, ' + RUN_NAME + ', 2099-01-01T10:00:00-0500\n\n'
         'Nothing here is applied. The owner approves each.\n\n'
         + block(1, 'surfaces.py marks the PR title and each commit subject') + '\n'
         + block(2, 'The Fixer names the sibling it checked', kind='graduate',
                 **{'Run on the defect commit': 'not run: a page sentence'})
         + 'History: of 148 commits, 29 would warn (counts/history.txt).\n\n'
         '## Results to record\n\n- Unwritten-rules sweep: RESULTS-SECTION-MARKER, bar met.\n')


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='coach-export-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, 'home-of-op')
        os.makedirs(self.home)
        self.run_dir = os.path.join(self.tmp, 'state', 'runs', RUN_NAME)
        os.makedirs(os.path.join(self.run_dir, 'coach'))
        self.trials = os.path.join(self.run_dir, 'coach', 'TRIALS-PROPOSED.md')
        self.out = os.path.join(self.run_dir, 'coach', 'EXPORT.md')

    def put(self, text):
        with open(self.trials, 'w', encoding='utf-8') as f:
            f.write(text)

    def run_(self, *args):
        env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': self.home, 'LANG': 'C.UTF-8'}
        r = sp.run([sys.executable, '-I', SCRIPT] + list(args), capture_output=True, text=True, env=env, cwd=self.tmp)
        self.assertNotIn('Traceback', r.stderr)
        return r

    def line_of(self, text, needle):
        return next(i for i, ln in enumerate(text.split('\n'), 1) if needle in ln)

    def written(self):
        return sorted(os.listdir(os.path.join(self.run_dir, 'coach')))


class CleanExport(Base):
    def test_a_clean_file_exports_every_field_of_every_block(self):
        self.put(CLEAN)
        r = self.run_('--run', self.run_dir)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.out, encoding='utf-8') as f:
            out = f.read()
        head = sp.run(['git', '-C', ROOT, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
        self.assertIn('Kit commit: ' + (head or 'unknown'), out)
        self.assertIn('Run folder: ' + RUN_NAME, out)
        self.assertIn('2099-01-01T10:00:00-0500', out)
        self.assertIn('## 1. surfaces.py marks the PR title and each commit subject', out)
        self.assertIn('## 2. The Fixer names the sibling it checked', out)
        self.assertIn('Kind: graduate', out, 'a graduate proposal is exported too')
        for k in FIELDS:
            self.assertEqual(out.count(k + ': '), 2, k)
        self.assertIn('History: of 148 commits, 29 would warn', out, 'lines inside a block are kept')
        self.assertNotIn('RESULTS-SECTION-MARKER', out, 'only the proposal blocks are exported')
        self.assertNotIn(self.tmp, out)
        self.assertIn(self.out, r.stdout)

    def test_out_writes_where_asked_and_nothing_else(self):
        self.put(CLEAN)
        dest = os.path.join(self.tmp, 'bundle.md')
        r = self.run_('--run', self.run_dir, '--out', dest)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(dest))
        self.assertEqual(self.written(), ['TRIALS-PROPOSED.md'])

    def test_check_validates_and_writes_nothing(self):
        self.put(CLEAN)
        r = self.run_('--run', self.run_dir, '--check')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('2 proposal', r.stdout)
        self.assertEqual(self.written(), ['TRIALS-PROPOSED.md'])


class Redaction(Base):
    def test_absolute_paths_and_the_home_folder_are_redacted(self):
        other = '/' + 'Users' + '/alice/Projects/secret-client/notes.md'
        linux = '/' + 'home' + '/bob/work/x.log'
        in_run = os.path.join(self.run_dir, 'coach', 'counts', 'blocks.out.txt')
        in_home = os.path.join(self.home, 'scratch', 'probe.txt')
        sibling = self.run_dir + '7/coach/x.txt'          # another run folder whose name starts with this one's
        text = CLEAN.replace('(counts/blocks.out.txt)',
                             f'({in_run}; {other}; {linux}; {in_home}; ~/notes/a.md; {sibling})', 1)
        self.put(text)
        r = self.run_('--run', self.run_dir)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.out, encoding='utf-8') as f:
            out = f.read()
        for leaked in (other, linux, self.home, self.tmp, '/' + 'Users' + '/', 'alice', 'bob/work', '~/notes'):
            self.assertNotIn(leaked, out)
        self.assertIn('coach/counts/blocks.out.txt', out, 'a path inside the run folder becomes relative')
        self.assertNotIn('7/coach/x.txt', out, 'a sibling run folder is not inside this one')
        self.assertIn('<path>', out)
        self.assertNotIn(other, r.stdout + r.stderr)


class Refusals(Base):
    CASES = (
        ('harm class', 'Feeds', 'the item rated Harm: H2 (raters H2/H1)'),
        ('harm class', 'Bar', 'catch 1 in 5 fixes with a harm class of H3 | none | 5 fixes'),
        ('harm class', 'Count behind it', '2 blocks on an H3 item (counts/blocks.out.txt)'),
        ('security route', 'Count behind it', '1 block, see items/D-1/SECURITY-ROUTE.md'),
        ('security route', 'Feeds', 'the private route items the Decider sent to security-private'),
        ('test-set answer', 'Run on the defect commit', 'scored against evidence/sendback-set/KEY.md'),
        ('test-set answer', 'Bar', 'catch the expected answer of the held-out case | none | 3 fixes'),
        ('test-set answer', 'Count behind it', 'it would have caught K4 and K7'),
        ('secret', 'Feeds', 'the token ' + GH_TOKEN + ' in the log'),
        ('secret', 'Removal condition', 'never: key id ' + AWS_ID),
        ('secret', 'Removes or merges', KEY_HEAD),
    )

    def test_each_class_refuses_with_its_line_and_writes_nothing(self):
        for rule, field, value in self.CASES:
            with self.subTest(rule=rule, value=value[:30]):
                blk = block(2, 'A second change', **{field: value})
                text = CLEAN.split('## 2. ')[0] + blk + '\n## Results to record\n'
                self.put(text)
                want = self.line_of(text, value[:12])
                for args in ((), ('--check',)):
                    r = self.run_('--run', self.run_dir, *args)
                    self.assertEqual(r.returncode, 1, (rule, r.stdout, r.stderr))
                    self.assertIn(f'TRIALS-PROPOSED.md:{want}:', r.stderr)
                    self.assertIn(rule, r.stderr)
                    self.assertEqual(self.written(), ['TRIALS-PROPOSED.md'], 'nothing is written on a refusal')
                    if rule == 'secret':
                        for v in (GH_TOKEN, AWS_ID, 'RSA PRIVATE', 'Zq7Wm3Kx', 'QZ7W3KXPT9'):
                            self.assertNotIn(v, r.stdout + r.stderr, 'a matched value is never printed')

    def test_every_problem_is_listed_not_only_the_first(self):
        text = CLEAN.replace("the Fixer's READY decision", 'Harm: H1', 1).replace(
            'no title changed by it in 10 fixes', 'key ' + GH_TOKEN, 1)
        self.put(text)
        r = self.run_('--run', self.run_dir, '--out', os.path.join(self.tmp, 'b.md'))
        self.assertEqual(r.returncode, 1)
        self.assertIn('harm class', r.stderr)
        self.assertIn('secret', r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'b.md')))
        self.assertNotIn(GH_TOKEN, r.stdout + r.stderr)

    def test_a_block_missing_a_field_is_refused(self):
        text = CLEAN.split('## 2. ')[0] + block(2, 'No bar', **{'Bar': None}) + '\n'
        self.put(text)
        r = self.run_('--run', self.run_dir)
        self.assertEqual(r.returncode, 1)
        self.assertIn(f'TRIALS-PROPOSED.md:{self.line_of(text, "## 2. ")}:', r.stderr)
        self.assertIn('Bar', r.stderr)
        self.assertEqual(self.written(), ['TRIALS-PROPOSED.md'])

    def test_a_secret_outside_the_blocks_is_still_refused(self):
        self.put(CLEAN.replace('The owner approves each.', 'The owner approves each. ' + GH_TOKEN, 1))
        r = self.run_('--run', self.run_dir)
        self.assertEqual(r.returncode, 1)
        self.assertIn('TRIALS-PROPOSED.md:3:', r.stderr)
        self.assertNotIn(GH_TOKEN, r.stdout + r.stderr)


class HeaderLine(Base):
    """The header line's time is copied into the bundle, so the refusal rules read the header line too
    (self-run R20261204-2 D-45)."""
    TIME = '2099-01-01T10:00:00-0500'
    CASES = (
        ('harm class', ' with the harm' + ' class H' + '3'),
        ('harm class', ' Harm: H' + '2'),
        ('security route', ' see SECURITY-' + 'ROUTE.md'),
        ('security route', ' for the private' + ' item'),
        ('test-set answer', ' scored against KEY' + '.md'),
        ('test-set answer', ' after K' + '4'),
        ('personal data', ' by someone' + '@mail.invalid-host.org'),
    )

    def test_each_class_after_the_time_is_refused_at_the_header_line(self):
        for lead in ('', '\n', 'Coach notes\n\n'):
            for rule, extra in self.CASES:
                with self.subTest(lead=lead, rule=rule, extra=extra[:12]):
                    text = lead + CLEAN.replace(self.TIME, self.TIME + extra, 1)
                    self.put(text)
                    want = self.line_of(text, '# Proposed trials,')
                    for args in ((), ('--check',)):
                        r = self.run_('--run', self.run_dir, *args)
                        self.assertEqual(r.returncode, 1, (rule, r.stdout, r.stderr))
                        self.assertIn(f'TRIALS-PROPOSED.md:{want}: {rule}', r.stderr)
                        self.assertEqual(self.written(), ['TRIALS-PROPOSED.md'])

    def test_control_a_clean_header_keeps_its_time(self):
        self.put(CLEAN.replace(self.TIME, self.TIME + ' (UTC-5)', 1))
        r = self.run_('--run', self.run_dir)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.out, encoding='utf-8') as f:
            self.assertIn('Proposals written: ' + self.TIME + ' (UTC-5)', f.read())

    def test_a_header_line_below_line_three_is_not_read_as_the_header(self):
        text = '\n\n\n' + CLEAN.replace(self.TIME, self.TIME + ' Harm: H' + '2', 1)
        self.put(text)
        r = self.run_('--run', self.run_dir)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.out, encoding='utf-8') as f:
            out = f.read()
        self.assertIn('Proposals written: not recorded', out)
        self.assertNotIn('H' + '2', out.split('## 1.')[0])


class WrappedPhrase(Base):
    """A refused phrase is refused whether or not a line break falls inside it: the rules read each block as one
    text, and report the line the phrase begins on (self-run R20261204-2 D-46)."""
    FEEDS = "Feeds: the Fixer's READY decision"
    CASES = (
        ('harm class', 'this changes the harm\n  class of the item'),
        ('harm class', 'this changes the harm-\nclass of the item'),
        ('harm class', 'the line Harm:\n  H' + '2'),
        ('security route', 'it went the security\n  route'),
        ('security route', 'a private\n    item of the run'),
        ('security route', 'one private\nsecurity\nfinding'),
        ('security route', 'it was released\n from\n private'),
        ('test-set answer', 'scored on the answer\n  key'),
        ('test-set answer', 'the expected\n  answer of the case'),
        ('test-set answer', 'the held-\nout case and\n  its answer'),
    )

    def test_a_phrase_wrapped_over_lines_is_refused_at_its_first_line(self):
        for rule, value in self.CASES:
            with self.subTest(rule=rule, value=value):
                text = CLEAN.replace(self.FEEDS, 'Feeds: ' + value, 1)
                self.put(text)
                want = self.line_of(text, 'Feeds: ' + value.split('\n')[0])
                for args in ((), ('--check',)):
                    r = self.run_('--run', self.run_dir, *args)
                    self.assertEqual(r.returncode, 1, (rule, r.stdout, r.stderr))
                    self.assertIn(f'TRIALS-PROPOSED.md:{want}: {rule}', r.stderr)
                    self.assertEqual(self.written(), ['TRIALS-PROPOSED.md'])

    def test_control_words_that_only_touch_across_a_line_are_exported(self):
        for value in ('the harm\n  classic case', 'a security\n  routine', 'the answer\n  keyboard'):
            with self.subTest(value=value):
                self.put(CLEAN.replace(self.FEEDS, 'Feeds: ' + value, 1))
                r = self.run_('--run', self.run_dir, '--check')
                self.assertEqual(r.returncode, 0, r.stderr)


class PathAndAddress(Base):
    """An absolute path is redacted also right after a colon or `file://`, and the example and GitHub noreply
    exceptions to the address rule hold only when the domain ends there (self-run R20261204-2 D-47)."""
    FEEDS = "Feeds: the Fixer's READY decision"
    OTHER = '/' + 'Users' + '/someone-else/notes/x.md'     # assembled, so this file holds no such path
    LINUX = '/' + 'home' + '/someone-else/x.log'

    def exported(self, value):
        self.put(CLEAN.replace(self.FEEDS, 'Feeds: ' + value, 1))
        r = self.run_('--run', self.run_dir)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.out, encoding='utf-8') as f:
            return f.read()

    def feeds(self, value):
        """The exported Feeds line of the first block."""
        return next(ln for ln in self.exported(value).split('\n') if ln.startswith('Feeds: '))

    def test_an_absolute_path_after_a_colon_or_file_scheme_is_redacted(self):
        for value, leaked in (('see:' + self.OTHER, 'someone-else'), ('path:' + self.LINUX, 'someone-else'),
                              ('file://' + self.OTHER, 'someone-else'), ('(see:' + self.OTHER + ')', 'someone-else'),
                              ('a:b:' + self.LINUX, 'someone-else'), ('see:~/notes/a.md', '~/notes'),
                              ('see:C:\\' + 'Users\\someone-else\\x.md', 'someone-else'),
                              ('see ' + '/' + 'media' + '/someone-else/disk/x', 'someone-else'),
                              ('see ' + '/' + 'run' + '/user/1000/someone-else', 'someone-else')):
            with self.subTest(value=value):
                line = self.feeds(value)
                self.assertNotIn(leaked, line)
                self.assertIn('<path>', line)

    def test_control_a_url_keeps_its_path(self):
        value = 'see https://github.com/o/r/tree/main/tmp/x and http://host.test/' + 'Users' + '/x'
        self.assertEqual(self.feeds(value), 'Feeds: ' + value)

    def test_an_address_at_a_longer_domain_than_an_excepted_one_is_refused(self):
        at = '@'
        for addr in ('someone' + at + 'example.com.au', 'someone' + at + 'example.org.uk', 'someone' + at + 'example.net-x.io',
                     'someone' + at + 'users.noreply.github.com.example.io', 'someone' + at + 'example.invalid.co'):
            with self.subTest(addr=addr):
                text = CLEAN.replace(self.FEEDS, 'Feeds: write to ' + addr, 1)
                self.put(text)
                r = self.run_('--run', self.run_dir)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(f'TRIALS-PROPOSED.md:{self.line_of(text, "Feeds: write to")}: personal data', r.stderr)
                self.assertNotIn(addr, r.stdout + r.stderr)

    def test_control_excepted_addresses_are_exported(self):
        at = '@'
        for value in ('write to a' + at + 'example.com.', 'write to a' + at + 'example.org, then',
                      '1+someone' + at + 'users.noreply.github.com (the noreply)', '<b' + at + 'example.net>'):
            with self.subTest(value=value):
                self.assertIn(value, self.exported(value))


class Errors(Base):
    def test_a_missing_file_is_a_clear_error(self):
        r = self.run_('--run', self.run_dir)
        self.assertEqual(r.returncode, 2)
        self.assertIn('TRIALS-PROPOSED.md', r.stderr)
        self.assertEqual(self.written(), [])

    def test_a_missing_run_folder_is_a_clear_error(self):
        r = self.run_('--run', os.path.join(self.tmp, 'nope'))
        self.assertEqual(r.returncode, 2)
        self.assertIn('TRIALS-PROPOSED.md', r.stderr)

    def test_a_file_with_no_proposal_is_refused(self):
        self.put('# Proposed trials, ' + RUN_NAME + ', 2099-01-01T10:00:00-0500\n\nNone this run.\n')
        r = self.run_('--run', self.run_dir)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('no proposal', r.stderr)
        self.assertEqual(self.written(), ['TRIALS-PROPOSED.md'])


class OutPlace(Base):
    """--out may only name a file inside the run folder, the current folder or the temp folder."""

    def test_out_outside_the_allowed_folders_is_refused(self):
        self.put(CLEAN)
        bad = '/var/empty/coach-export-test.md'   # outside the run folder, cwd and the (redirected) temp folder
        r = sp.run([sys.executable, '-I', SCRIPT, '--run', self.run_dir, '--out', bad],
                   capture_output=True, text=True, cwd=self.run_dir,
                   env={'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': self.home, 'LANG': 'C.UTF-8',
                        'TMPDIR': os.path.join(self.run_dir, 'coach')})
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn('outside the run folder', r.stderr)
        self.assertFalse(os.path.exists(bad))

    def test_out_in_the_run_folder_is_written(self):
        self.put(CLEAN)
        r = self.run_('--run', self.run_dir, '--out', os.path.join(self.run_dir, 'mine.md'))
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
