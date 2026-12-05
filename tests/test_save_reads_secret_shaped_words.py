"""save_reads.py searches: a word that the kit's secret-shape rules flag is never sent to a search.
The twin scripts/coach/export.py:15-21 refuses secret-shaped text (gates.py KIT_SHAPES) in anything it lets out; the
searches send a candidate's words to GitHub. The token-shaped value is assembled here, so this file holds no such text,
as tests/test_coach_export.py does. Self-run R20261204-3 D-29. Neighbour forms pinned too: each kind of shape, a token
in the title, a part of a token that would read as a symbol, an item's title, a shape that spans words, a --phrases or
--search phrase (a FAILED line, nothing sent or written), and rules that cannot be loaded (nothing sent).
Run from the repo root:
python3 -I -m unittest discover -s tests -p test_save_reads_secret_shaped_words.py
"""
import json
import os
import unittest

import test_save_reads as T

SHAPED = 'gh' + 'p_' + 'Zq7Wm3Kx' * 4 + 'Pt9R'
OTHERS = {'github_pat': 'github' + '_pat_' + 'Ab3d' * 7,
          'sk_key': 's' + 'k-' + 'ab_Cd1' * 5,
          'aws_key_id': 'AK' + 'IA' + 'QWER7TYU2IOP4ASD',
          'slack_token': 'xo' + 'xb-' + '1234567890-abc',
          'jwt': 'ey' + 'J' + 'hbGciOiJI' + '.' + 'eyJzdWIiOi' + '.' + 'c2lnbmF0dXJl'}


class SecretShapedWords(T.Searches):
    def sent_for(self, claim):
        self.candidates('break-it-forms', [{'id': 'c-1', 'title': 'The day box shows the wrong month', 'claim': claim}])
        self.save('--only', 'searches', '--searches-for', 'hunt')
        return json.dumps(self.searches())

    def test_a_secret_shaped_word_in_a_claim_is_not_searched(self):
        self.assertNotIn(SHAPED, self.sent_for(f'parse_day_box reads {SHAPED} from the log'))

    def test_every_kind_of_secret_shape_and_every_part_of_it_is_left_out(self):
        for rule, value in OTHERS.items():
            with self.subTest(rule):
                self.gh.calls.clear()
                if os.path.exists(os.path.join(self.out, 'searches', 'INDEX.json')):
                    os.remove(os.path.join(self.out, 'searches', 'INDEX.json'))   # each row searches afresh
                sent = self.sent_for(f'parse_day_box reads `{value}` and {value} from the log')
                self.assertIn('parse_day_box', sent)
                for part in [value] + [p for p in value.replace('-', '_').split('_') if len(p) > 4]:
                    self.assertNotIn(part, sent, rule)

    def test_a_secret_shaped_word_in_a_title_is_not_searched(self):
        self.candidates('break-it-forms', [{'id': 'c-1', 'title': f'The day box shows {SHAPED} as the month'}])
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt')
        sent = json.dumps(self.searches())
        self.assertNotIn(SHAPED, sent)
        self.assertIn('"month"', sent, 'the other words are searched')
        self.assertIn('secret-shaped text: 1 candidate(s) or item(s) held words', out)
        self.assertNotIn(SHAPED, out)
        self.assertNotIn(SHAPED, self.read('searches/INDEX.json'))

    def test_a_secret_shaped_word_in_an_items_title_is_not_searched(self):
        self.put('items/D-R1-3/SOURCE.md', f'# The day box shows {SHAPED} as the month\n')
        rc, out = self.save('--only', 'searches', '--searches-for', 'items')
        self.assertNotIn(SHAPED, json.dumps(self.searches()))
        self.assertIn('"month"', json.dumps(self.searches()))
        self.assertIn('secret-shaped text: 1 candidate(s) or item(s) held words', out)

    def test_a_shape_that_spans_words_leaves_the_whole_text_out(self):
        begin = '-----BEGIN RSA ' + 'PRIVATE KEY-----'
        self.candidates('break-it-forms', [{'id': 'c-1', 'title': f'The day box {begin} shows the month'}])
        self.save('--only', 'searches', '--searches-for', 'hunt')
        self.assertEqual(self.searches(), [])

    def test_a_secret_shaped_phrase_or_search_is_a_failed_line_and_is_not_sent(self):
        self.put('items/D-R1-4/SOURCE.md', '# synthetic\n')
        f = self.put('prompts/q.phrases.txt', f'day box {SHAPED}\nday box month\n-{SHAPED}\n')
        rc, out = self.save('--only', 'searches', '--phrases', f'D-R1-4={f}', '--search', f'D-R1-9=words {SHAPED}')
        self.assertEqual(rc, 1, out)
        self.assertIn('FAILED: searches/D-R1-4-1.json: exit 1: secret-shaped text (github_token)', out)
        self.assertIn('FAILED: searches/D-R1-9.json: exit 1: secret-shaped text (github_token)', out)
        self.assertNotIn(SHAPED, json.dumps(self.searches()))
        self.assertEqual([c[2:c.index('--repo')] for c in self.searches()], [['day box month']])
        self.assertNotIn(SHAPED, out)
        for d, _, files in os.walk(self.out):
            for name in files:
                with open(os.path.join(d, name)) as fh:
                    self.assertNotIn(SHAPED, fh.read(), name)

    def test_no_search_is_sent_when_the_shape_rules_cannot_be_loaded(self):
        old = T.SR.GATES_PY
        T.SR.GATES_PY = os.path.join(self.tmp, 'no-gates.py')
        self.addCleanup(setattr, T.SR, 'GATES_PY', old)
        rc, out = self.save('--only', 'searches', '--search', 'D-1=plain words')
        self.assertEqual(self.searches(), [])
        self.assertIn('FAILED: searches/D-1.json: exit 1: the kit\'s secret-shape rules (gates/gates.py) cannot be loaded', out)
        self.assertEqual(rc, 1)

    def test_control_the_shape_rules_load_from_the_kit(self):
        self.assertEqual(T.SR.shape_rules()(f'x {SHAPED}'), ['github_token'])
        self.assertEqual(T.SR.unshaped('plain words here', T.SR.shape_rules()), 'plain words here')

    def test_control_a_plain_symbol_in_a_claim_is_searched(self):
        self.assertIn('parse_day_box', self.sent_for('parse_day_box reads the month from the log'))


for _name in [n for n in dir(T.Searches) if n.startswith('test_')]:
    setattr(SecretShapedWords, _name, None)


if __name__ == '__main__':
    unittest.main()
