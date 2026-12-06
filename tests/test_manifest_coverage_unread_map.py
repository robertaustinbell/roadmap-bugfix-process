"""manifest.py coverage marks a row looked-at only when the runs cover every file map/areas.json gives the area; for
an area the map does not list it takes the runs' own lists (manifest.py docstring; area_files: "None when the map does
not list it (the test suite)"). These rows hold that a map/areas.json that is there and cannot be read is not taken as
"the map does not list this area", as save_reads.py's reader of the same file does since self-run R20261204-3 D-27
("Unknown is never read as 'no Boundary'"): such a map ends the coverage step with a line that names the file, and
nothing is written (self-run R20261205-4 D-11). Nor is a map behind a folder that cannot be searched: only nothing
at the path is "no map" (D-11, review repair). The harness is tests/test_manifest.py's Coverage.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_manifest_coverage_unread_map.py"""
import json
import os
import stat
import unittest

import test_manifest as T


class UnreadMap(T.Coverage):
    def one_file_of_three(self):
        """A full run that lists 1 file of the area's 3."""
        self.hunter('break-it-forms', files=[{'path': 'src/a.ts', 'read': 'full'}])

    def test_a_map_cut_short_mid_json_does_not_make_one_file_of_three_a_look(self):
        self.put('map/areas.json', '{"pin": "' + T.PIN + '", "areas": [{"area": "forms", "files": [{"path": "src/a.ts"}, {"pa')
        self.one_file_of_three()
        self.do('coverage')
        self.assertNotEqual(self.rows()[('forms', 'Break-it personas')]['state'], 'looked-at')

    def refused(self, why):
        with open(os.path.join(self.run_dir, 'map', 'coverage.json')) as f:
            before = f.read()
        self.one_file_of_three()
        rc, out = self.do('coverage')
        self.assertEqual(rc, 2, out)
        self.assertIn(f'manifest: map/areas.json {why}', out)
        self.assertIn('nothing was written', out)
        with open(os.path.join(self.run_dir, 'map', 'coverage.json')) as f:
            self.assertEqual(f.read(), before, 'coverage.json is not written')

    def test_a_map_cut_short_is_refused_by_name_and_nothing_is_written(self):
        self.put('map/areas.json', '{"pin": "' + T.PIN + '", "areas": [{"area": "forms", "fi')
        self.refused('does not parse')

    def test_a_map_that_cannot_be_read_is_refused(self):
        self.area('forms', ['src/a.ts'])
        path = os.path.join(self.run_dir, 'map', 'areas.json')
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, stat.S_IRUSR | stat.S_IWUSR)
        if os.access(path, os.R_OK):
            self.skipTest('this user can read a file with no read permission')
        self.refused('cannot be read')

    def test_a_map_that_is_not_an_object_with_an_areas_list_is_refused(self):
        for text in ('[]', '{"pin": "x"}', '{"areas": {"forms": []}}', '"forms"'):
            with self.subTest(text=text):
                self.put('map/areas.json', text)
                self.refused('has no `areas` list')

    def test_an_area_entry_that_is_not_an_object_is_refused(self):
        self.put('map/areas.json', json.dumps({'areas': ['forms']}))
        self.refused('has an area that is not an object')

    def test_the_area_listed_with_files_that_are_not_a_list_is_refused(self):
        self.put('map/areas.json', json.dumps({'areas': [{'area': 'forms', 'files': 'src/a.ts'}]}))
        self.refused('gives the area forms no `files` list')

    # Only nothing at map/areas.json is "no map". A map folder that cannot be searched, or a map that is a link to
    # nothing, leaves the map unknown, never "not listed" (self-run R20261205-4 D-11, review repair). The coverage
    # command reads map/coverage.json first, so the folder row asks area_files() itself.
    def test_a_map_folder_that_cannot_be_searched_is_not_read_as_no_map(self):
        self.area('forms', ['src/a.ts', 'src/b.ts', 'src/c.ts'])
        folder = os.path.join(self.run_dir, 'map')
        os.chmod(folder, stat.S_IRUSR | stat.S_IWUSR)
        self.addCleanup(os.chmod, folder, stat.S_IRWXU)
        if os.access(os.path.join(folder, 'areas.json'), os.R_OK):
            self.skipTest('this user can search a folder with no search permission')
        run = T.M.Run(self.env, 'R1', lambda: self.clock)
        with self.assertRaisesRegex(T.M.BadInput, '^map/areas.json cannot be read$'):
            T.M.area_files(run, 'forms')

    def test_a_map_that_is_a_link_to_nothing_is_refused(self):
        os.symlink('gone.json', os.path.join(self.run_dir, 'map', 'areas.json'))
        self.refused('cannot be read')

    def test_control_no_map_file_is_no_map(self):
        run = T.M.Run(self.env, 'R1', lambda: self.clock)
        self.assertIsNone(T.M.area_files(run, 'forms'))

    def test_control_a_map_that_does_not_list_the_area_takes_the_runs_own_list(self):
        self.area('lists', ['src/x.ts'])
        self.one_file_of_three()
        self.ok('coverage')
        self.assertEqual(self.rows()[('forms', 'Break-it personas')]['state'], 'looked-at')

    def test_control_a_map_that_lists_three_files_keeps_the_row(self):
        self.area('forms', ['src/a.ts', 'src/b.ts', 'src/c.ts'])
        self.one_file_of_three()
        self.ok('coverage')
        self.assertEqual(self.rows()[('forms', 'Break-it personas')]['state'], 'not-looked-at')

    def test_control_with_no_map_file_the_runs_own_list_is_the_area(self):
        self.one_file_of_three()
        self.ok('coverage')
        self.assertEqual(self.rows()[('forms', 'Break-it personas')]['state'], 'looked-at')


for _name in [n for n in dir(T.Coverage) if n.startswith('test_')]:
    setattr(UnreadMap, _name, None)   # the harness only: Coverage's own rows run in tests/test_manifest.py


if __name__ == '__main__':
    unittest.main()
