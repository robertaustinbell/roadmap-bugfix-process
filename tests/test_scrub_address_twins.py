"""The address rule is kept in two copies: scripts/check_kit.py (SCRUB 'e-mail address', the kit's public scrub) and
scripts/coach/export.py (RULES 'personal data', the Coach bundle). check_kit.py's comment says export.py has the
same rule. These rows hold that the two copies are the same pattern text and give the same answer for every
lower-case address, so one cannot change without the other (self-run R20261205-4 D-39).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_scrub_address_twins.py"""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'coach'))
import check_kit  # noqa: E402
import export as EX  # noqa: E402

AT = '@'
ADDRESSES = ('a' + AT + 'example.com', 'a' + AT + 'example.org', 'a' + AT + 'example.net', 'a' + AT + 'example.invalid',
             '1+a' + AT + 'users.noreply.github.com', 'a' + AT + 'example.com.', '<a' + AT + 'example.net>',
             'a' + AT + 'example.com.au', 'a' + AT + 'example.net-x.io', 'a' + AT + 'mail.test',
             'a' + AT + 'users.noreply.github.com.example.io', 'first.last+tag' + AT + 'sub.mail.test')


def export_pattern():
    pats = dict(EX.RULES)['personal data']
    assert len(pats) == 1, pats
    return pats[0]


class AddressTwins(unittest.TestCase):
    def test_the_two_copies_are_the_same_pattern_text(self):
        self.assertEqual(export_pattern().pattern, check_kit.SCRUB['e-mail address'])

    def test_the_two_copies_give_the_same_answer_for_lower_case_addresses(self):
        for addr in ADDRESSES:
            with self.subTest(addr=addr):
                kit = bool(re.search(check_kit.SCRUB['e-mail address'], 'by ' + addr, re.I))
                bundle = any(rule == 'personal data' for _, rule in EX.rule_hits(1, ['by ' + addr]))
                self.assertEqual(kit, bundle)

    def test_control_both_copies_refuse_a_real_looking_address_and_pass_a_placeholder(self):
        self.assertTrue(re.search(check_kit.SCRUB['e-mail address'], 'a' + AT + 'mail.test', re.I))
        self.assertIsNone(export_pattern().search('a' + AT + 'example.com'))


if __name__ == '__main__':
    unittest.main()
