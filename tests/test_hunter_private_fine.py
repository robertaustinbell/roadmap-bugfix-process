"""agents/hunter.md names where a private lead that ends fine records its reason, and the Decider's inputs name it.

Coach trial proposal 4 of run R20261204-2: two Hunters found no named place for it and each made up a file. The
reason may not go in fine.md (it is public), so it goes in $OUT/private/fine.md, first line `PRIVATE: security`.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_hunter_private_fine.py
"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts)) as f:
        return f.read()


def section(text, heading):
    i = text.index(heading)
    j = text.find('\n#', i + len(heading))
    return text[i:j if j > 0 else len(text)]


class PrivateFineLead(unittest.TestCase):
    def test_the_leads_section_names_the_file_and_keeps_it_out_of_fine_md(self):
        leads = section(read('agents', 'hunter.md'), '### Leads from the Mapper')
        bullet = leads[leads.index('- **A private lead**'):]
        bullet = bullet[:re.search(r'\n- ', bullet).start()]
        for words in ('`$OUT/private/fine.md`', 'never in `fine.md`', '`PRIVATE: security`', "lead's number",
                      '`fine`', 'Why:'):
            self.assertIn(words, bullet)

    def test_the_output_table_lists_the_file(self):
        out = section(read('agents', 'hunter.md'), '## The output')
        self.assertRegex(out, r'\n\| `private/fine\.md` \| [^\n]*private lead[^\n]*\|\n')

    def test_the_decider_reads_it(self):
        self.assertIn('`private/fine.md` for each private lead that ended fine', read('agents', 'decider.md'))


if __name__ == '__main__':
    unittest.main()
