"""The public scrub of scripts/check_kit.py (SCRUB, ALLOW and check()), each clause held by a row that fails when the
clause is removed or weakened (self-run R20261205-4 D-35). check() refuses an empty tracked file, a file of a type it
does not know, a file that is not UTF-8 text and a checkout of fewer than 20 files; an ALLOW row lets one file hold
one category only; and every alternative of every SCRUB pattern matches its own kind of line.
Every sample line is built by concatenation, so this file does not itself match the patterns it tests.
Synthetic files only. Run from the repo root: python3 -I -m unittest discover -s tests -p test_check_kit_scrub_clauses.py
"""
import os
import re
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import check_kit  # noqa: E402

AT = '@'
# (category, one sample line per alternative of its pattern)
SAMPLES = [
    ('local path', ['see /Use' + 'rs/alice/x', 'see /ho' + 'me/alice/x', 'see C:' + '\\Use' + 'rs\\alice']),
    ('private runtime folder', ['in ~/.her' + 'mes/x']),
    ('private agent name', ['ask Bob' + 'ert', 'ask Her' + 'bert']),
    ('private messaging channel', ['on Tele' + 'gram', 'on Dis' + 'cord']),
    ('vendor product name in docs', ['ask Chat' + 'GPT']),
    ('banned phrase', ['a load' + '-bearing wall']),
    ('em dash', ['a' + chr(0x2014) + 'b']),
    ('phone number', ['call (212) ' + '555-0100', 'call +1-212-' + '555-0100']),
    ('e-mail address', ['mail a' + AT + 'mail.test']),
    ('transport artifact', ['x [trunc' + 'ated]', 'x [output trunc' + 'ated]', 'x <trunc' + 'ated>',
                            'x 1,024 bytes ' + 'omitted', 'x 12 tokens ' + 'omitted']),
]


class ScrubPatterns(unittest.TestCase):
    def test_every_alternative_matches_its_own_kind_of_line(self):
        self.assertEqual(sorted(c for c, _ in SAMPLES), sorted(check_kit.SCRUB), 'one sample list per category')
        for cat, lines in SAMPLES:
            for line in lines:
                with self.subTest(cat=cat, line=line):
                    self.assertTrue(re.search(check_kit.SCRUB[cat], line, re.I))

    def test_control_a_neutral_line_matches_no_pattern(self):
        line = 'A plain sentence about home, users and example text, with 12 lines and a dash - here.'
        for cat, pat in check_kit.SCRUB.items():
            with self.subTest(cat=cat):
                self.assertIsNone(re.search(pat, line, re.I))


class Checkout(unittest.TestCase):
    """check() on a synthetic git checkout of 24 clean pages plus the files a row adds."""
    def checkout(self, extra, pages=24):
        d = tempfile.mkdtemp(prefix='ck-scrub-')
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, 'docs'))
        for i in range(pages):
            with open(os.path.join(d, 'docs', f'p{i}.md'), 'w') as f:
                f.write(f'# Page {i}\n\nText.\n')
        for rel, data in extra.items():
            os.makedirs(os.path.dirname(os.path.join(d, rel)) or d, exist_ok=True)
            with open(os.path.join(d, rel), 'wb') as f:
                f.write(data)
        sp.run(['git', 'init', '-q'], cwd=d, check=True)
        sp.run(['git', 'add', '-A'], cwd=d, check=True)
        return check_kit.check(d)

    def about(self, out, name):
        return [p for p in out if p.startswith(name + ':')]

    def test_an_empty_tracked_file_is_refused(self):
        out = self.checkout({'docs/empty.md': b''})
        self.assertIn('docs/empty.md: empty file', out)

    def test_a_file_of_an_unknown_type_is_refused(self):
        out = self.checkout({'docs/x.unknownext': b'text\n'})
        self.assertIn('docs/x.unknownext: unknown file type; add it to TEXT_EXT or BINARY_OK after review', out)

    def test_a_file_that_is_not_utf8_text_is_refused(self):
        out = self.checkout({'docs/latin.md': b'caf\xe9 \xff\n'})
        self.assertIn('docs/latin.md: not UTF-8 text', out)

    def test_a_checkout_of_fewer_than_20_files_is_refused(self):
        out = self.checkout({}, pages=19)
        self.assertIn('only 19 files found; wrong folder or not a git checkout?', out)

    def test_control_a_checkout_of_20_files_is_not_refused_for_its_size(self):
        out = self.checkout({}, pages=20)
        self.assertFalse([p for p in out if 'files found' in p], out)

    def test_an_allow_row_lets_its_file_hold_its_own_category_only(self):
        out = self.checkout({'LICENSE': ('Contact a' + AT + 'mail.test\nSee /Use' + 'rs/alice/x\n').encode()})
        self.assertEqual(self.about(out, 'LICENSE'), ['LICENSE:2: local path'], out)

    def test_a_scrubbed_line_in_a_tracked_file_is_refused_with_its_line(self):
        out = self.checkout({'docs/a.md': ('# A\n\nask Her' + 'bert\n').encode()})
        self.assertIn('docs/a.md:3: private agent name', out)

    def test_control_clean_files_of_known_types_are_not_refused(self):
        out = self.checkout({'docs/a.md': b'# A\n\nText.\n', 'docs/b.json': b'{}\n', 'docs/c.png': b'\x89PNG\r\n'})
        for name in ('docs/a.md', 'docs/b.json', 'docs/c.png'):
            self.assertEqual(self.about(out, name), [], out)


if __name__ == '__main__':
    unittest.main()
