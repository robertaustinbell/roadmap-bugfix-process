"""save_reads.py searches: a map that cannot be read is never read as "no Boundary ranges".
save_reads.py:65-78: what is never sent, "When in doubt it is left out"; :71-73 a Boundary shape whose lines cannot be
read counts as the whole file. docs/code-standard.md TRUTH-1: unknown never becomes a default. Synthetic text only.
Self-run R20261204-3 D-27. Neighbour forms pinned too: a map with no `areas` list, and maps whose parts are not the
shape mapper.md gives (an area, a file or a shape that is not an object, `files` or `shapes` not a list, a file with no
path). Each such run prints a FAILED line and exits 1.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_save_reads_unread_map.py
"""
import json
import os
import unittest

import test_save_reads as T

AREAS = {'areas': [{'area': 'forms', 'files': [{'path': 'src/forms/session.ts',
                                                'shapes': [{'shape': 'Boundary', 'lines': 'L20-L40'}]}]}]}


class UnreadMap(T.Searches):
    def run_with_map(self, text):
        if text is None:
            os.remove(os.path.join(self.run_dir, 'map', 'areas.json'))
        else:
            self.put('map/areas.json', text)
        self.candidates('break-it-forms', [{'id': 'c-in', 'title': 'SECRET inside words',
                                            'locations': [{'path': 'src/forms/session.ts', 'line': 30}]}])
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', RELEASE_GUARD='off')
        return rc, out, json.dumps(self.searches())

    def test_a_map_cut_short_sends_no_words_of_a_candidate_inside_a_boundary_range(self):
        whole = json.dumps(AREAS)
        rc, out, sent = self.run_with_map(whole[:len(whole) // 2])
        self.assertNotIn('SECRET', sent, out)

    def test_a_missing_map_sends_no_words_of_a_candidate_inside_a_boundary_range(self):
        rc, out, sent = self.run_with_map(None)
        self.assertNotIn('SECRET', sent, out)

    def test_a_map_that_cannot_be_read_is_a_failed_step_and_sends_nothing(self):
        bad = {'no areas list': {'pin': 'x'}, 'areas not a list': {'areas': {'forms': {}}},
               'an area that is not an object': {'areas': ['forms']},
               'files not a list': {'areas': [{'area': 'forms', 'files': 5}]},
               'a file that is not an object': {'areas': [{'area': 'forms', 'files': ['src/forms/session.ts']}]},
               'a file with no path': {'areas': [{'area': 'forms', 'files': [{'shapes': [{'shape': 'Boundary'}]}]}]},
               'shapes not a list': {'areas': [{'area': 'forms', 'files': [{'path': 'src/forms/session.ts',
                                                                             'shapes': 5}]}]},
               'a shape that is not an object': {'areas': [{'area': 'forms', 'files': [{'path': 'src/forms/session.ts',
                                                                                         'shapes': ['Boundary']}]}]}}
        for why, data in bad.items():
            with self.subTest(why):
                self.gh.calls.clear()
                rc, out, sent = self.run_with_map(json.dumps(data))
                self.assertNotIn('SECRET', sent, out)
                self.assertEqual(rc, 1, out)
                self.assertIn('FAILED: searches for hunt: exit 1: map/areas.json is missing or cannot be read', out)
                self.assertIn('1 candidate(s) were left out', out)

    def test_a_missing_map_under_the_owners_guard_sends_nothing(self):
        os.remove(os.path.join(self.run_dir, 'map', 'areas.json'))
        self.candidates('break-it-forms', [{'id': 'c-out', 'title': 'SECRET outside words',
                                            'locations': [{'path': 'src/other.ts', 'line': 3}]}])
        rc, out = self.save('--only', 'searches', '--searches-for', 'hunt')
        self.assertNotIn('SECRET', json.dumps(self.searches()), out)
        self.assertEqual(rc, 1, out)

    def test_control_a_map_with_no_boundary_part_is_read_and_searched(self):
        for data in ({'areas': []}, {'areas': [{'area': 'forms'}]},
                     {'areas': [{'area': 'forms', 'files': [{'path': 'src/other.ts'}]}]},
                     {'areas': [{'area': 'forms', 'files': None}]},
                     {'areas': [{'area': 'forms', 'files': [{'path': 'src/other.ts', 'shapes': None}]}]}):
            with self.subTest(data=data):
                self.put('map/areas.json', data)
                self.candidates('break-it-forms', [{'id': 'c-out', 'title': 'PLAIN outside words',
                                                    'locations': [{'path': 'src/other.ts', 'line': 3}]}])
                rc, out = self.save('--only', 'searches', '--searches-for', 'hunt', RELEASE_GUARD='off')
                self.assertEqual(rc, 0, out)
                self.assertIn('PLAIN', json.dumps(self.searches()), out)
                self.gh.calls.clear()
                os.remove(os.path.join(self.out, 'searches', 'INDEX.json'))

    def test_control_a_whole_map_sends_no_words_of_that_candidate(self):
        rc, out, sent = self.run_with_map(json.dumps(AREAS))
        self.assertNotIn('SECRET', sent, out)


for _name in [n for n in dir(T.Searches) if n.startswith('test_')]:
    setattr(UnreadMap, _name, None)


if __name__ == '__main__':
    unittest.main()
