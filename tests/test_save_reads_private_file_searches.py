"""save_reads.py --searches-for and --phrases apply one rule for a private candidate (self-run R20261205-4 D-44): a
candidate is marked private when it sets security_sensitive or when its hunt folder holds private/<id>.md, and
nothing of a marked candidate is sent to a search by either command. Synthetic text only.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_save_reads_private_file_searches.py"""
import json
import os
import unittest

import test_save_reads as T


class PrivateFileSearches(T.Searches):
    def sent(self):
        return json.dumps(self.searches()) + json.dumps(self.index()) + ' '.join(self.listing())

    def test_a_candidate_with_a_private_file_and_no_mark_is_not_searched(self):
        self.candidates('break-it-forms', [{'id': 'c-p', 'title': 'SECRET unmarked words'},
                                           {'id': 'c-ok', 'title': 'A plain public title'}])
        self.put('hunt/break-it-forms/private/c-p.md', 'synthetic\n')
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt')
        self.assertEqual(rc, 0, out)
        self.assertNotIn('SECRET', self.sent())
        self.assertEqual([r['id'] for r in self.index()], ['c-ok'])
        self.assertIn('2 candidate(s) or item(s) read, 1 search(es) made, 1 left out as private', out)

    def test_a_superseded_candidate_with_a_private_file_is_not_searched(self):
        self.put('hunt-superseded/break-it-forms-attempt1/candidates.json',
                 {'candidates': [{'id': 'c-s', 'title': 'SECRET superseded words'}]})
        self.put('hunt-superseded/break-it-forms-attempt1/private/c-s.md', 'synthetic\n')
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt-superseded')
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.searches(), [])
        self.assertIn('1 candidate(s) or item(s) read, 0 search(es) made, 1 left out as private', out)

    def test_both_commands_give_one_answer_for_a_candidate_with_a_private_file(self):
        self.candidates('break-it-forms', [{'id': 'c-p', 'title': 'SECRET unmarked words'}])
        self.put('hunt/break-it-forms/private/c-p.md', 'synthetic\n')
        f = self.put('prompts/q-c-p.phrases.txt', 'SECRET phrase words\n')
        rc, out = self.save('--only', 'searches', '--phrases', f'c-p={f}')
        self.assertIn('marked private', out)
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt')
        self.assertEqual(rc, 0, out)
        self.assertNotIn('SECRET', json.dumps(self.searches()))

    def test_control_a_private_file_of_another_id_holds_back_only_that_id(self):
        self.candidates('break-it-forms', [{'id': 'c-ok', 'title': 'A plain public title'}])
        self.put('hunt/break-it-forms/private/c-other.md', 'synthetic\n')
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt')
        self.assertEqual(rc, 0, out)
        self.assertEqual([r['id'] for r in self.index()], ['c-ok'])


for _name in [n for n in dir(T.Searches) if n.startswith('test_')]:
    setattr(PrivateFileSearches, _name, None)   # the harness only: its own rows run in tests/test_save_reads.py


if __name__ == '__main__':
    unittest.main()
