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

    def test_the_end_every_lead_bullet_names_the_private_file(self):
        leads = section(read('agents', 'hunter.md'), '### Leads from the Mapper')
        bullet = leads[leads.index('- **End every lead one of two ways.**'):]
        bullet = bullet[:re.search(r'\n- ', bullet).start()]
        self.assertIn('a private lead in `private/fine.md`', ' '.join(bullet.split()))

    def test_the_deciders_mapper_leads_row_names_the_private_file(self):
        row = next(line for line in read('agents', 'decider.md').splitlines() if line.startswith('| Mapper leads |'))
        self.assertIn("a private lead's in `private/fine.md`", row)


if __name__ == '__main__':
    unittest.main()
