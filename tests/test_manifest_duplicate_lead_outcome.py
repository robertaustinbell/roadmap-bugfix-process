"""manifest.py leads --count: "More outcomes than leads is refused: the files disagree", and a row that names a public
lead's file:line without being its one outcome row is never counted for a private lead (a private lead's row is its
number only, agents/hunter.md). With a private lead that has no outcome, a second row for a public lead, a row for a
blocked lead or a reworded row is refused as it is with no private lead (tests/test_manifest.py,
test_a_lead_with_no_outcome_is_never_counted_resolved). The harness is tests/test_manifest.py's Base.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_manifest_duplicate_lead_outcome.py
"""
import unittest

from test_manifest import Base

PUBLIC = 'src/a.ts:12 | forms | looks off'


class DuplicatePublicOutcome(Base):
    def setUp(self):
        super().setUp()
        self.put('map/LEADS.md', f'{PUBLIC}\nsrc/c.ts:9 | blocked | being changed\n')
        self.put('map/private/LEADS.md', 'x.ts:1 | forms | (made up)\n')

    def refused(self, *rows):
        self.hunter('break-it-on-forms', leads=[{'lead': PUBLIC, 'outcome': 'fine'}])
        self.hunter('unwritten-rules-on-forms', leads=[{'lead': r, 'outcome': 'fine'} for r in rows])
        before = self.manifest().get('leads')
        rc, out = self.do('leads', '--count')
        self.assertEqual(rc, 2, out)
        self.assertIn('the files disagree', out)
        self.assertEqual(self.manifest().get('leads'), before, 'nothing is counted')

    def test_a_second_outcome_for_a_public_lead_does_not_resolve_an_unanswered_private_lead(self):
        self.refused(PUBLIC)

    def test_a_second_outcome_with_a_list_mark_or_other_words_is_refused_too(self):
        self.refused('- src/a.ts:12 | forms | checked again')

    def test_a_reworded_row_naming_a_public_lead_is_not_a_private_outcome(self):
        self.refused('src/a.ts:12 looked fine')

    def test_a_row_for_a_blocked_lead_is_not_a_private_outcome(self):
        self.refused('src/c.ts:9 | blocked | being changed')

    def test_control_a_public_and_a_private_outcome_resolve_both_leads(self):
        self.hunter('break-it-on-forms', leads=[{'lead': PUBLIC, 'outcome': 'fine'}])
        self.hunter('unwritten-rules-on-forms', leads=[{'lead': 'private lead 1', 'outcome': 'fine'}])
        self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 3, 'resolved': 3, 'open': []})

    def test_control_a_private_row_whose_number_matches_a_public_line_number_is_still_private(self):
        self.put('map/private/LEADS.md', '\n' * 11 + 'x.ts:1 | forms | (made up)\n')
        self.hunter('break-it-on-forms', leads=[{'lead': PUBLIC, 'outcome': 'fine'},
                                                 {'lead': '12', 'outcome': 'fine'}])
        self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 3, 'resolved': 3, 'open': []})

    def test_control_an_unanswered_private_lead_stays_open(self):
        self.hunter('break-it-on-forms', leads=[{'lead': PUBLIC, 'outcome': 'fine'}])
        self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 3, 'resolved': 2, 'open': ['private: 1 without an outcome']})


if __name__ == '__main__':
    unittest.main()
