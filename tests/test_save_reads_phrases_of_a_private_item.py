"""save_reads.py --phrases: phrases asked for an item or candidate that is private, or released and not yet read by the
owner, are not sent to a search. save_reads.py:65-68 what is never sent: an item folder that holds SECURITY-ROUTE.md, a
marked candidate; agents/coordinator.md:911 "Nothing of a private candidate or item is ever sent to a search".
Self-run R20261204-3 D-28. Neighbour forms pinned too: a candidate citing a line inside a Boundary range, one held for
the owner, one with a private/<id>.md, one in a folder named private, one in hunt-superseded/, an item in items/private/,
an id that names nothing in the run, a map or a candidates.json that cannot be read, and a --search NAME that is such
an id. Every refusal is a FAILED line that holds none of the words.
Synthetic text only. Run from the repo root: python3 -I -m unittest discover -s tests -p test_save_reads_phrases_of_a_private_item.py
"""
import json
import os
import unittest

import test_save_reads as T


class PhrasesOfAPrivateItem(T.Searches):
    def ask(self, item_id, marker=None, candidate=None):
        if marker:
            self.put(f'items/{item_id}/{marker}', 'synthetic\n')
            self.put(f'items/{item_id}/SOURCE.md', '# synthetic\n')
        if candidate:
            self.candidates('break-it-forms', [candidate])
        f = self.put(f'prompts/q-{item_id}.phrases.txt', 'SECRET phrase words\n')
        rc, out = self.save('--only', 'searches', '--phrases', f'{item_id}={f}')
        return json.dumps(self.searches()), out

    def test_phrases_for_an_item_on_the_private_route_are_not_searched(self):
        sent, out = self.ask('D-R1-7', marker='SECURITY-ROUTE.md')
        self.assertNotIn('SECRET', sent, out)

    def test_phrases_for_a_released_item_the_owner_has_not_read_are_not_searched(self):
        sent, out = self.ask('D-R1-8', marker='RELEASED-AWAITING-OWNER.md')
        self.assertNotIn('SECRET', sent, out)

    def test_phrases_for_a_marked_candidate_are_not_searched(self):
        sent, out = self.ask('P-break-it-forms-1', candidate={'id': 'P-break-it-forms-1', 'title': 'private',
                                                              'security_sensitive': True})
        self.assertNotIn('SECRET', sent, out)

    def refused(self, item_id, **env):
        f = self.put(f'prompts/q-{item_id}.phrases.txt', 'SECRET phrase words\n')
        rc, out = self.save('--only', 'searches', '--phrases', f'{item_id}={f}', **env)
        self.assertNotIn('SECRET', json.dumps(self.searches()), out)
        self.assertNotIn('SECRET', out)
        self.assertIn(f'FAILED: the phrases of {item_id}: exit 1: left out: ', out)
        self.assertEqual(rc, 1, out)
        return out

    BOUNDARY = {'areas': [{'area': 'forms', 'files': [{'path': 'src/forms/session.ts',
                                                        'shapes': [{'shape': 'Boundary', 'lines': 'L20-L40'}]}]}]}

    def test_phrases_for_a_candidate_inside_a_boundary_range_are_not_searched(self):
        self.put('map/areas.json', self.BOUNDARY)
        self.candidates('break-it-forms', [{'id': 'c-in', 'title': 't', 'locations': [{'path': 'src/forms/session.ts', 'line': 30}]}])
        self.assertIn('inside a Boundary range', self.refused('c-in', RELEASE_GUARD='off'))

    def test_phrases_for_a_candidate_held_for_the_owner_are_not_searched(self):
        self.put('map/areas.json', self.BOUNDARY)
        self.candidates('break-it-forms', [{'id': 'c-out', 'title': 't', 'locations': [{'path': 'src/forms/session.ts', 'line': 3}]}])
        self.assertIn('held for the owner', self.refused('c-out'))

    def test_control_a_candidate_outside_the_range_is_searched_once_the_owner_has_read_it(self):
        self.put('map/areas.json', self.BOUNDARY)
        self.candidates('break-it-forms', [{'id': 'c-out', 'title': 't', 'locations': [{'path': 'src/forms/session.ts', 'line': 3}]}])
        f = self.put('prompts/q-c-out.phrases.txt', 'PLAIN phrase words\n')
        rc, out = self.save('--only', 'searches', '--phrases', f'c-out={f}', RELEASE_GUARD='off')
        self.assertEqual(rc, 0, out)
        self.assertIn('PLAIN', json.dumps(self.searches()), out)
        self.say('owner', 'yes, c-out may go out')
        rc, out = self.save('--only', 'searches', '--phrases', f'c-out={f}', '--owner-read', 'c-out')
        self.assertEqual(rc, 0, out)

    def test_phrases_for_a_candidate_with_a_private_file_are_not_searched(self):
        self.candidates('break-it-forms', [{'id': 'c-p', 'title': 't'}])
        self.put('hunt/break-it-forms/private/c-p.md', 'PRIVATE: security\n')
        self.assertIn('marked private', self.refused('c-p'))

    def test_phrases_for_a_candidate_in_a_folder_named_private_are_not_searched(self):
        self.put('hunt/private/candidates.json', {'candidates': [{'id': 'c-q', 'title': 't'}]})
        self.assertIn('marked private', self.refused('c-q'))

    def test_phrases_for_a_marked_candidate_of_a_superseded_run_are_not_searched(self):
        self.put('hunt-superseded/break-it-forms-attempt1/candidates.json',
                 {'candidates': [{'id': 'c-s', 'title': 't', 'security_sensitive': True}]})
        self.assertIn('marked private', self.refused('c-s'))

    def test_phrases_for_an_item_in_a_folder_named_private_are_not_searched(self):
        self.put('items/private/D-R1-5/SOURCE.md', '# synthetic\n')
        self.assertIn('folder named private', self.refused('D-R1-5'))

    def test_phrases_for_an_id_that_names_nothing_in_the_run_are_not_searched(self):
        self.assertIn('names no item folder and no candidate', self.refused('D-R1-404'))

    def test_phrases_for_a_candidate_when_the_map_cannot_be_read_are_not_searched(self):
        os.remove(os.path.join(self.run_dir, 'map', 'areas.json'))
        self.candidates('break-it-forms', [{'id': 'c-m', 'title': 't'}])
        self.assertIn('map/areas.json is missing', self.refused('c-m'))

    def test_phrases_when_a_candidates_file_cannot_be_read_are_not_searched(self):
        self.put('items/D-R1-6/SOURCE.md', '# synthetic\n')
        self.put('hunt/break-it-forms/candidates.json', '{"candidates": [')
        self.assertIn('cannot be read', self.refused('D-R1-6'))

    def test_a_search_named_for_a_private_item_is_not_sent(self):
        self.put('items/D-R1-7/SECURITY-ROUTE.md', 'synthetic\n')
        rc, out = self.save('--only', 'searches', '--search', 'D-R1-7=SECRET words')
        self.assertNotIn('SECRET', json.dumps(self.searches()), out)
        self.assertIn('FAILED: the search D-R1-7: exit 1: left out: ', out)
        self.assertEqual(rc, 1, out)

    def test_control_a_search_with_a_name_that_is_no_id_is_sent(self):
        rc, out = self.save('--only', 'searches', '--search', 'dates=PLAIN words')
        self.assertEqual(rc, 0, out)
        self.assertIn('PLAIN', json.dumps(self.searches()))

    def test_control_phrases_for_a_plain_candidate_are_searched(self):
        self.candidates('break-it-forms', [{'id': 'c-plain', 'title': 't'}])
        f = self.put('prompts/q-c-plain.phrases.txt', 'PLAIN phrase words\n')
        rc, out = self.save('--only', 'searches', '--phrases', f'c-plain={f}')
        self.assertEqual(rc, 0, out)
        self.assertIn('PLAIN', json.dumps(self.searches()))

    def test_control_phrases_for_a_plain_item_are_searched(self):
        self.put('items/D-R1-9/SOURCE.md', '# synthetic\n')
        sent, out = self.ask('D-R1-9')
        self.assertIn('SECRET', sent, out)


for _name in [n for n in dir(T.Searches) if n.startswith('test_')]:
    setattr(PhrasesOfAPrivateItem, _name, None)


if __name__ == '__main__':
    unittest.main()
