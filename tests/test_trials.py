"""trials.py: memory/trials.md is built from the trial marks in the prompts, and a missing row is a warning."""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import trials as T  # noqa: E402

FIXER = """# Fixer

## Edges

- **Record the sweep.** Trial (keep if no send-back for a missed copy of the rule over the next 5 PRs;
  [trial list](../evidence/lessons/TRIALS.md), row 5). Paste the commands.
- A rule that is not on trial. The format is `Trial (keep if ...)`.

## Claims and wording

The rules marked Trial here run on the next 10 fixes: keep if blocking wording findings fall from 1.5 to under
0.5 per PR and checker runs from 5.4 to under 4.

- **List every surface.** Trial. Before `claims.md`, run the script.
- **Wrong fix.** Trial (keep if a survivor leads to a new test; `evidence/lessons/TRIALS.md` in `$KIT`, trial 13).

### High-harm additions

Trial on the next 5 fixes classed H2 or H3: kept if these steps give at least 1 finding the three checks did not
raise, at no more than 20 added minutes per fix.

    Trial (keep if this indented example is never read).
"""
COACH = "8. **Check the trials.** For each rule a prompt marks `Trial`, count.\n### Trials\n- **Trials are listed.**\n"
CARD = "# Method: twin against twin\n\nRead with [hunter.md](../hunter.md). Standing: **trial. Never yet run.**\n"
MEMBER = "# Method: break it\n\nRead with [hunter.md](../hunter.md). Standing: **member**.\n"
LIST = ("| # | Trial | Bar |\n|---|---|---|\n| 5 | Record the sweep | no send-back for a missed copy |\n"
        "- TRIAL 13 wrong-fix mutants. Stage-2 bar: at least one survivor leads to a test.\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='trials-')
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.kit, self.sd = os.path.join(self.tmp, 'kit'), os.path.join(self.tmp, 'state')
        for rel, text in (('agents/fixer.md', FIXER), ('agents/coach.md', COACH), ('agents/README.md', FIXER),
                          ('agents/methods/twin-against-twin.md', CARD), ('agents/methods/break-it.md', MEMBER),
                          ('agents/methods/README.md', '| Twin | Trial |\n'), ('agents/v0.3.1/old.md', FIXER),
                          ('evidence/lessons/TRIALS.md', LIST)):
            self.put(rel, text)
        self.env = {'STATE_DIR': self.sd}
        self.file = os.path.join(os.path.realpath(self.sd), 'memory', 'trials.md')

    def put(self, rel, text):
        p = os.path.join(self.kit, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w') as f:
            f.write(text)

    def run_(self, cmd, env=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = T.main([cmd], environ=self.env if env is None else env, kit=self.kit, now=lambda: 1796188199)
        return rc, out.getvalue()

    def read(self):
        with open(self.file) as f:
            return f.read()


class Marks(Base):
    def test_every_mark_is_found_and_nothing_else(self):
        got = [(m['file'], m['line'], m['label']) for m in T.marks(self.kit)]
        self.assertEqual(got, [('agents/fixer.md', 5, 'Record the sweep'), ('agents/fixer.md', 14, 'List every surface'),
                               ('agents/fixer.md', 15, 'Wrong fix'), ('agents/fixer.md', 19, 'High-harm additions'),
                               ('agents/methods/twin-against-twin.md', 3, 'method standing')])

    def test_the_bar_is_copied_word_for_word_with_wrapped_lines_joined(self):
        by = {m['label']: m for m in T.marks(self.kit)}
        self.assertEqual(by['Record the sweep']['text'], 'Trial (keep if no send-back for a missed copy of the rule over '
                         'the next 5 PRs; [trial list](../evidence/lessons/TRIALS.md), row 5).')
        self.assertEqual(by['Record the sweep']['row'], '| 5 | Record the sweep | no send-back for a missed copy |')
        self.assertTrue(by['Wrong fix']['row'].startswith('- TRIAL 13 wrong-fix mutants'))
        self.assertEqual(by['High-harm additions']['text'], 'Trial on the next 5 fixes classed H2 or H3: kept if these steps '
                         'give at least 1 finding the three checks did not raise, at no more than 20 added minutes per fix.')

    def test_a_mark_with_no_bar_of_its_own_takes_the_sections_shared_sentence(self):
        m = [x for x in T.marks(self.kit) if x['label'] == 'List every surface'][0]
        self.assertEqual(m['text'], 'Trial.')
        self.assertEqual(m['shared'], 'The rules marked Trial here run on the next 10 fixes: keep if blocking wording findings '
                         'fall from 1.5 to under 0.5 per PR and checker runs from 5.4 to under 4.')

    def test_the_real_kit_has_a_mark_for_every_trial_card_and_a_bar_for_every_prompt_mark(self):
        found = T.marks()
        cards = [m for m in found if m['label'] == 'method standing']
        self.assertEqual(sorted(os.path.basename(m['file']) for m in cards),
                         ['spec-against-code.md', 'step-order-model.md', 'twin-against-twin.md'])
        self.assertGreaterEqual(len(found) - len(cards), 20, 'the Coach counted 20 marks in the prompts')
        for m in found:
            self.assertTrue(m['bar'] or m['shared'] or T.BAR_RE.search(m['text']), m)


class BuildAndCheck(Base):
    def test_build_writes_a_row_per_mark_on_a_fresh_state_folder_and_check_is_then_quiet(self):
        rc, out = self.run_('check')
        self.assertEqual(rc, 0, 'a missing file is a warning, never a stop')
        self.assertIn('WARN: memory/trials.md does not exist', out)
        self.assertIn('5 with no row', out)
        rc, out = self.run_('build')
        self.assertEqual((rc, out.strip()), (0, 'trials: 5 mark(s); 5 row(s) added; 0 row(s) match no mark and were left as they are'))
        text = self.read()
        self.assertIn('- where: agents/fixer.md:5\n- text: Trial (keep if no send-back', text)
        self.assertIn('- bar: none on the card.', text)
        self.assertEqual(text.count('- result: none yet'), 5)
        rc, out = self.run_('check')
        self.assertEqual(rc, 0)
        self.assertNotIn('WARN', out)
        self.assertIn('5 mark(s), 5 with a row, 0 with no row, 0 row(s) with no mark, 0 row(s) by hand', out)

    def test_build_never_changes_a_row_that_is_there(self):
        self.run_('build')
        kept = self.read().replace('- result: none yet', '- result: kept 2026-12-20, 0 send-backs in 5 PRs', 1)
        kept += '\n### The owner approved: run-log times from the clock\n- bar: 0 lines off by more than 2 minutes over 2 runs\n'
        with open(self.file, 'w') as f:
            f.write(kept)
        self.put('agents/repair.md', '- **New rule.** Trial (keep if it catches one thing in 5 fixes).\n')
        rc, out = self.run_('build')
        self.assertIn('6 mark(s); 1 row(s) added', out)
        text = self.read()
        self.assertTrue(text.startswith(kept), 'what was there is kept to the letter; rows are only appended')
        self.assertIn('## Added 2026-12-02 by trials.py build', text)
        self.assertIn('### agents/repair.md: New rule', text)
        rc, out = self.run_('build')
        self.assertIn('0 row(s) added', out)
        self.assertEqual(self.read(), text, 'a second build with nothing new writes nothing')
        self.assertIn('1 row(s) by hand', self.run_('check')[1])

    def test_check_warns_on_a_mark_with_no_row_and_a_row_with_no_mark_and_still_exits_0(self):
        self.run_('build')
        self.put('agents/fixer.md', FIXER.replace('over the next 5 PRs;', 'over the next 10 PRs;'))
        rc, out = self.run_('check')
        self.assertEqual(rc, 0, 'warn only: it never blocks a run')
        self.assertIn('WARN: no row for the mark at agents/fixer.md:5 (Record the sweep)', out)
        self.assertIn('WARN: a row matches no mark: agents/fixer.md: Trial (keep if no send-back', out)
        self.assertIn('1 with no row, 1 row(s) with no mark', out)

    def test_a_mark_with_no_bar_anywhere_is_warned(self):
        self.put('agents/sweep.md', '- **Odd rule.** Trial. Do the thing.\n')
        self.run_('build')
        self.assertIn('WARN: the mark at agents/sweep.md:1 states no bar', self.run_('check')[1])

    def test_a_hand_made_file_in_the_old_form_gets_its_rows_added_below(self):
        os.makedirs(os.path.dirname(self.file))
        old = '# Trials\n\n```\nagents/fixer.md:628:Trial, on the bar in ...\n```\n'
        with open(self.file, 'w') as f:
            f.write(old)
        self.run_('build')
        self.assertTrue(self.read().startswith(old))
        self.assertNotIn('WARN', self.run_('check')[1])

    def test_no_state_dir_and_a_memory_folder_that_links_out_write_nothing(self):
        self.assertEqual(self.run_('build', env={})[0], 2)
        outside = os.path.join(self.tmp, 'outside')
        os.makedirs(outside)
        os.makedirs(self.sd)
        os.symlink(outside, os.path.join(self.sd, 'memory'))
        self.assertEqual(self.run_('build')[0], 2)
        self.assertEqual(os.listdir(outside), [])

    def test_marks_prints_and_touches_nothing(self):
        rc, out = self.run_('marks', env={})
        self.assertEqual(rc, 0)
        self.assertEqual(out.count('### '), 5)
        self.assertFalse(os.path.exists(self.sd))


if __name__ == '__main__':
    unittest.main()
