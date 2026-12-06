"""HUNT_SKILLS (v0.9.2): which checklist-audit skills a run's Hunters may use. The names, preflight with the setting
and with the owner's words for one run, `loop.py hunt-skills`, and `run-role` holding a checklist-audit Hunter to
the run's list. Stand-in agent, made-up folders, no network."""
import json
import os
import shutil
import stat
import subprocess as sp
import sys
import tempfile
import unittest
import run_folder as RF  # a whole repo profile before each run-role --run start

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'scripts')
LOOP = os.path.join(SCRIPTS, 'loop.py')
sys.path.insert(0, SCRIPTS)
import tools  # noqa: E402


class Names(unittest.TestCase):
    def test_the_skills_are_the_four_of_the_card_in_its_order(self):
        self.assertEqual(tools.SKILLS, ('fmsm', 'trail-of-bits', 'tech-debt-audit', 'open-code-review'))
        with open(os.path.join(ROOT, 'agents', 'methods', 'checklist-audit.md')) as f:
            card = f.read()
        for name in tools.SKILLS:
            self.assertIn(f'`{name}`', card, 'the card names each skill as HUNT_SKILLS writes it')

    def test_a_list_keeps_its_order_and_names_each_mistake(self):
        self.assertEqual(tools.hunt_skills('FMSM, open-code-review'), (['fmsm', 'open-code-review'], []))
        skills, probs = tools.hunt_skills('fmsm,tob,fmsm')
        self.assertEqual(skills, ['fmsm'])
        self.assertTrue(any("unknown skill 'tob'" in p for p in probs), probs)
        self.assertTrue(any('fmsm is named twice' in p for p in probs), probs)

    def test_a_skill_not_set_up_is_missing_and_unset_is_a_note(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        settings = {'FMSM_SKILL_DIR': tmp, 'TOB_SKILLS_DIR': ''}
        get = settings.get
        self.assertEqual(tools.skill_lines('fmsm', get), [])
        self.assertEqual(tools.skill_lines('fmsm,trail-of-bits', get),
                         ['MISSING: HUNT_SKILLS: trail-of-bits is named but not set up (TOB_SKILLS_DIR is not set)'])
        lines = tools.skill_lines('', get)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith('NOTE: HUNT_SKILLS is not set'))


def exe(path, body):
    with open(path, 'w') as f:
        f.write(body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='hunt-skills-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin = os.path.join(self.tmp, 'bin')
        self.sd = os.path.join(self.tmp, 'state')
        self.fmsm = os.path.join(self.tmp, 'skills', 'fuck-my-shit-mountain')
        for d in (self.bin, self.sd, self.fmsm):
            os.makedirs(d)
        self.started = os.path.join(self.tmp, 'started')
        exe(os.path.join(self.bin, 'agent'), f'#!/bin/sh\ntouch {self.started}\n')
        self.env = {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'HOME': self.tmp, 'LOOP_CONFIG': os.devnull,
                    'STATE_DIR': self.sd, 'ROLE_CMD': 'agent', 'FMSM_SKILL_DIR': self.fmsm, **RF.READS}

    def loop(self, *args, **extra):
        RF.prepare(self.sd, args)
        return sp.run([sys.executable, '-I', LOOP, *args], env=dict(self.env, **extra), capture_output=True, text=True,
                      timeout=60)

    def hunter(self, rid, text, **extra):
        prompt = os.path.join(self.sd, f'{rid}.md')
        with open(prompt, 'w') as f:
            f.write(text)
        return self.loop('run-role', 'hunter', '--run', 'R1', '--id', rid, '--prompt-file', prompt, **extra)


class Preflight(Base):
    def lines(self, *args, **extra):
        return self.loop('preflight', '--offline', *args, **extra).stdout.splitlines()

    def test_the_setting_names_a_skill_that_is_not_set_up(self):
        lines = self.lines(HUNT_SKILLS='fmsm,trail-of-bits')
        self.assertIn('MISSING: HUNT_SKILLS: trail-of-bits is named but not set up (TOB_SKILLS_DIR is not set)', lines)
        self.assertFalse(any('fmsm is named' in ln for ln in lines))

    def test_the_owners_words_for_the_run_win_over_the_setting(self):
        lines = self.lines('--skills', 'fmsm', HUNT_SKILLS='trail-of-bits')
        self.assertFalse(any('trail-of-bits' in ln for ln in lines), lines)
        lines = self.lines('--skills', 'open-code-review', HUNT_SKILLS='fmsm')
        self.assertIn('MISSING: --skills: open-code-review is named but not set up (OCR_BIN is not set)', lines)

    def test_a_name_that_is_not_a_skill_is_an_error_line_first(self):
        lines = self.lines(HUNT_SKILLS='fmsm,semgrep')
        self.assertTrue(lines[0].startswith("ERROR: HUNT_SKILLS: unknown skill 'semgrep'"), lines)

    def test_unset_is_a_note_as_before(self):
        self.assertTrue(any(ln.startswith('NOTE: HUNT_SKILLS is not set') for ln in self.lines()))


class RunList(Base):
    def record(self):
        with open(os.path.join(self.sd, 'runs', 'R1', 'hunt-skills.json')) as f:
            return json.load(f)

    def test_the_owners_words_are_recorded_with_whose_they_are(self):
        r = self.loop('hunt-skills', '--run', 'R1', '--skills', 'fmsm', HUNT_SKILLS='trail-of-bits')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.record()['skills'], self.record()['source']), (['fmsm'], "the owner's words for this run"))

    def test_the_setting_then_the_default(self):
        self.loop('hunt-skills', '--run', 'R1', HUNT_SKILLS='fmsm')
        self.assertEqual((self.record()['skills'], self.record()['source']), (['fmsm'], 'HUNT_SKILLS'))
        r = self.loop('hunt-skills', '--run', 'R1')
        self.assertEqual(self.record()['skills'], list(tools.SKILLS))
        self.assertEqual(r.returncode, 1, 'three of the four are not set up here')
        self.assertIn('MISSING: trail-of-bits (TOB_SKILLS_DIR is not set)', r.stdout)

    def test_a_name_that_is_not_a_skill_writes_nothing(self):
        r = self.loop('hunt-skills', '--run', 'R1', '--skills', 'fmsm,semgrep')
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.sd, 'runs', 'R1', 'hunt-skills.json')))


class RunRoleHoldsTheHunter(Base):
    def test_a_hunter_on_the_runs_skill_starts_and_the_skill_is_recorded(self):
        self.loop('hunt-skills', '--run', 'R1', '--skills', 'fmsm')
        r = self.hunter('checklist-audit-sleep', 'Read the card.\nSkill: fmsm\n')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.sd, 'runs', 'R1', 'dispatch.json')) as f:
            self.assertEqual(json.load(f)['agents'][-1]['skill'], 'fmsm')

    def test_a_skill_the_run_dropped_is_refused(self):
        self.loop('hunt-skills', '--run', 'R1', '--skills', 'fmsm')
        r = self.hunter('checklist-audit-sleep', 'Skill: trail-of-bits\n')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('not one this run may use: fmsm', r.stderr)
        self.assertFalse(os.path.exists(self.started))

    def test_with_the_setting_a_task_file_must_name_its_skill(self):
        r = self.hunter('checklist-audit-sleep', 'Read the card.\n', HUNT_SKILLS='fmsm')
        self.assertIn('names no skill', r.stderr)
        r = self.hunter('checklist-audit-sleep', 'Skill: fmsm\nSkill: fmsm\n', HUNT_SKILLS='fmsm')
        self.assertIn('names 2 skills', r.stderr)
        self.assertFalse(os.path.exists(self.started))

    def test_a_skill_not_set_up_here_is_refused(self):
        r = self.hunter('checklist-audit-sleep', 'Skill: fmsm\n', HUNT_SKILLS='fmsm', FMSM_SKILL_DIR='')
        self.assertIn('not set up here (FMSM_SKILL_DIR is not set)', r.stderr)

    def test_unset_everything_starts_as_before_and_other_methods_are_untouched(self):
        self.assertEqual(self.hunter('checklist-audit-sleep', 'Read the card.\n').returncode, 0)
        r = self.hunter('break-it-sleep', 'Skill: semgrep\n', HUNT_SKILLS='fmsm')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
