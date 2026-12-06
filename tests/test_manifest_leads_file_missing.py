"""manifest.py leads --count reads map/LEADS.md, which a run's Mapper always writes: "`LEADS.md` exists", one line
per lead "Or the one line `none`" (agents/mapper.md, the Mapper's done checks and outputs). These rows hold that in a
run whose kinds include map, a map/LEADS.md that is not there is not counted as a Mapper that found no lead: the
count ends with a line that names the file and writes nothing (self-run R20261205-4 D-12). A lead file that is there
and cannot be read is never counted as no leads, in any run; nor is one behind a folder that cannot be searched or
a path part that is not a folder, or a link to nothing (only nothing at the path is "not there", D-12 review
repair). A run with no map kind has no lead file, and counts 0.
The harness is tests/test_manifest.py's Base (a run of kinds map and hunt).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_manifest_leads_file_missing.py"""
import os
import stat
import unittest

import test_manifest as T


class LeadsFileMissing(T.Base):
    def test_a_map_run_with_no_leads_file_is_not_counted_as_no_leads(self):
        rc, out = self.do('leads', '--count')
        leads = self.manifest()['leads']
        self.assertFalse(rc == 0 and leads.get('in') == 0 and not leads.get('open'), (rc, out, leads))

    def refused(self, why, run='R1'):
        rc, out = self.do('leads', '--count', run=run)
        self.assertEqual(rc, 2, out)
        self.assertIn(f'manifest: {why}', out)
        self.assertIn('nothing was written', out)
        return out

    def test_a_map_run_with_no_leads_file_is_refused_by_name_and_nothing_is_written(self):
        self.ok('leads', '--in', '3', '--resolved', '1', '--open', 'src/a.ts:1')
        self.refused('map/LEADS.md is not there')
        self.assertEqual(self.manifest()['leads'], {'in': 3, 'resolved': 1, 'open': ['src/a.ts:1']})

    def unreadable(self, rel):
        self.put(rel, 'src/a.ts:1 | forms | odd\n')
        path = os.path.join(self.run_dir, rel)
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, stat.S_IRUSR | stat.S_IWUSR)
        if os.access(path, os.R_OK):
            self.skipTest('this user can read a file with no read permission')

    def test_a_leads_file_that_cannot_be_read_is_refused(self):
        self.unreadable('map/LEADS.md')
        self.refused('map/LEADS.md cannot be read')

    def test_a_private_leads_file_that_cannot_be_read_is_refused(self):
        self.put('map/LEADS.md', 'none\n')
        self.unreadable('map/private/LEADS.md')
        self.refused('map/private/LEADS.md cannot be read')

    # Only a lead file that is not there (nothing at its path) is "not there". A folder on its way that cannot be
    # searched, or a path part that is not a folder, leaves what is there unknown: the count ends, by name
    # (self-run R20261205-4 D-12, review repair).
    def unsearchable(self, rel):
        folder = os.path.join(self.run_dir, rel)
        os.chmod(folder, stat.S_IRUSR | stat.S_IWUSR)
        self.addCleanup(os.chmod, folder, stat.S_IRWXU)
        if os.access(os.path.join(folder, 'LEADS.md'), os.R_OK):
            self.skipTest('this user can search a folder with no search permission')

    def test_a_map_folder_that_cannot_be_searched_is_not_a_missing_leads_file(self):
        self.put('map/LEADS.md', 'src/a.ts:1 | forms | odd\n')
        self.unsearchable('map')
        self.refused('map/LEADS.md cannot be read')

    def test_a_private_folder_that_cannot_be_searched_is_refused(self):
        self.put('map/LEADS.md', 'none\n')
        self.put('map/private/LEADS.md', 'src/b.ts:2 | forms | odd\n')
        self.unsearchable('map/private')
        self.refused('map/private/LEADS.md cannot be read')

    def test_a_private_path_that_is_a_file_not_a_folder_is_refused(self):
        self.put('map/LEADS.md', 'none\n')
        self.put('map/private', 'not a folder\n')
        self.refused('map/private/LEADS.md cannot be read')

    def test_a_private_leads_file_that_is_a_link_to_nothing_is_refused(self):
        self.put('map/LEADS.md', 'none\n')
        os.makedirs(os.path.join(self.run_dir, 'map', 'private'))
        os.symlink('gone.md', os.path.join(self.run_dir, 'map', 'private', 'LEADS.md'))
        self.refused('map/private/LEADS.md cannot be read')

    def test_control_a_map_folder_that_is_a_link_out_of_the_run_is_refused_not_missing(self):
        outside = os.path.join(self.sd, 'elsewhere')
        os.makedirs(outside)
        os.symlink(outside, os.path.join(self.run_dir, 'map'))
        rc, out = self.do('leads', '--count')
        self.assertEqual(rc, 2, out)
        self.assertIn('is outside', out)

    def test_control_a_run_with_no_map_kind_and_no_leads_file_counts_none(self):
        rc, out = self.do('init', '--pin', T.PIN, '--kind', 'hunt', run='R2')
        self.assertEqual(rc, 0, out)
        rc, out = self.do('leads', '--count', run='R2')
        self.assertEqual(rc, 0, out)
        self.assertIn('leads in 0, resolved 0, open 0', out)

    def test_control_a_map_run_with_no_private_leads_file_counts_the_public_ones(self):
        self.put('map/LEADS.md', 'src/a.ts:1 | forms | odd\n')
        self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 1, 'resolved': 0, 'open': ['src/a.ts:1']})

    def test_control_a_leads_file_that_says_none_is_no_leads(self):
        self.put('map/LEADS.md', 'none\n')
        self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 0, 'resolved': 0, 'open': []})


if __name__ == '__main__':
    unittest.main()
