"""scripts/tools.py (v0.9.2): check and update the outside tools at Start. Every upstream here is a local git
repository and `brew` is a stand-in on PATH, so no test touches the network."""
import contextlib
import io
import json
import os
import shutil
import stat
import subprocess as sp
import sys
import tempfile
import textwrap
import unittest

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'scripts', 'tools.py')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import manifest as M  # noqa: E402

GIT = ['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.com', '-c', 'init.defaultBranch=main',
       '-c', 'commit.gpgsign=false']


def git(*args, cwd=None):
    return sp.run(GIT + list(args), cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(text)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix='tools-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin = os.path.join(self.tmp, 'bin')
        self.sd = os.path.join(self.tmp, 'state')
        os.makedirs(self.bin)
        # no skill or tool setting from the caller, no brew but the stand-in, no git config but the test's own
        self.env = {'PATH': self.bin + os.pathsep + '/usr/bin:/bin', 'HOME': self.tmp, 'LOOP_CONFIG': os.devnull,
                    'STATE_DIR': self.sd, 'GIT_CONFIG_NOSYSTEM': '1'}

    def tools(self, *args, **extra):
        r = sp.run([sys.executable, '-I', TOOLS, *args], env=dict(self.env, **extra), capture_output=True, text=True,
                   timeout=120)
        return r.returncode, r.stdout + r.stderr

    def last(self):
        with open(os.path.join(self.sd, 'tools', 'LAST.json')) as f:
            return {t['name']: t for t in json.load(f)['tools']}

    def upstream(self, name, files):
        """A local upstream repository with one commit of these files."""
        up = os.path.join(self.tmp, 'upstream', name)
        os.makedirs(up)
        git('init', '-q', up)
        for rel, text in files.items():
            write(os.path.join(up, rel), text)
        git('add', '-A', cwd=up)
        git('commit', '-q', '-m', 'first', cwd=up)
        return up

    def advance(self, up, files, message='second'):
        for rel, text in files.items():
            write(os.path.join(up, rel), text)
        git('add', '-A', cwd=up)
        git('commit', '-q', '-m', message, cwd=up)
        return git('rev-parse', 'HEAD', cwd=up)


class Clone(Base):
    """TOB_SKILLS_DIR as a git clone: fetch and fast-forward only, never over local changes."""
    def setUp(self):
        super().setUp()
        self.up = self.upstream('tob', {'plugins/a/SKILL.md': 'a1\n', 'README.md': 'r1\n'})
        self.clone = os.path.join(self.tmp, 'skills', 'tob')
        git('clone', '-q', self.up, self.clone)
        self.env['TOB_SKILLS_DIR'] = self.clone
        self.first = git('rev-parse', 'HEAD', cwd=self.clone)

    def test_check_says_behind_and_changes_nothing(self):
        rc, out = self.tools('check')
        self.assertEqual(rc, 0, out)
        self.assertIn(f'trail-of-bits: installed {self.first[:12]}, latest {self.first[:12]}, up to date', out)
        new = self.advance(self.up, {'plugins/a/SKILL.md': 'a2\n'})
        rc, out = self.tools('check')
        self.assertIn(f'latest {new[:12]}, update available', out)
        self.assertEqual(git('rev-parse', 'HEAD', cwd=self.clone), self.first)
        self.assertEqual(self.last()['trail-of-bits']['action'], 'update available')

    def test_update_fast_forwards_and_lists_the_files_that_changed(self):
        new = self.advance(self.up, {'plugins/a/SKILL.md': 'a2\n', 'plugins/b/SKILL.md': 'b1\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertIn(f'trail-of-bits: {self.first[:12]} -> {new[:12]}, updated, 2 file(s) changed', out)
        self.assertEqual(git('rev-parse', 'HEAD', cwd=self.clone), new)
        t = self.last()['trail-of-bits']
        self.assertEqual((t['before'], t['after'], t['changed']), (self.first, new,
                                                                   ['plugins/a/SKILL.md', 'plugins/b/SKILL.md']))
        with open(os.path.join(self.sd, 'config-changes.md')) as f:
            self.assertIn(f'tools.py update: trail-of-bits {self.first[:12]} -> {new[:12]}', f.read())
        rc, out = self.tools('update')
        self.assertIn('already latest', out)

    def test_a_clone_with_local_changes_is_refused_and_left_alone(self):
        self.advance(self.up, {'README.md': 'r2\n'})
        write(os.path.join(self.clone, 'plugins/a/SKILL.md'), 'mine\n')
        rc, out = self.tools('update')
        self.assertEqual(rc, 1)
        self.assertIn('REFUSED: trail-of-bits', out)
        self.assertIn('local changes', out)
        self.assertEqual(git('rev-parse', 'HEAD', cwd=self.clone), self.first)

    def test_a_history_that_is_not_a_fast_forward_is_refused(self):
        write(os.path.join(self.clone, 'local.md'), 'x\n')
        git('add', '-A', cwd=self.clone)
        git('commit', '-q', '-m', 'local commit', cwd=self.clone)
        mine = git('rev-parse', 'HEAD', cwd=self.clone)
        self.advance(self.up, {'README.md': 'r2\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 1)
        self.assertIn('not a fast-forward', out)
        self.assertEqual(git('rev-parse', 'HEAD', cwd=self.clone), mine)

    def test_a_skill_folder_inside_a_clone_lists_only_its_own_files(self):
        self.env['TOB_SKILLS_DIR'] = os.path.join(self.clone, 'plugins', 'a')
        self.advance(self.up, {'plugins/a/SKILL.md': 'a2\n', 'README.md': 'r2\n'})
        self.tools('update')
        self.assertEqual(self.last()['trail-of-bits']['changed'], ['plugins/a/SKILL.md'])

    def test_a_detached_clone_at_a_pinned_commit_moves_to_the_new_head(self):
        git('checkout', '-q', '--detach', self.first, cwd=self.clone)
        new = self.advance(self.up, {'README.md': 'r2\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertEqual(git('rev-parse', 'HEAD', cwd=self.clone), new)


class Copy(Base):
    """FMSM_SKILL_DIR as an unmodified copy of one upstream folder, with a PROVENANCE file beside it."""
    def setUp(self):
        super().setUp()
        self.up = self.upstream('fmsm', {'fuck-my-shit-mountain/SKILL.md': 's1\n',
                                         'fuck-my-shit-mountain/rules/save.md': 'save1\n', 'README.md': 'outside\n'})
        self.first = git('rev-parse', 'HEAD', cwd=self.up)
        self.copy = os.path.join(self.tmp, 'skills', 'fuck-my-shit-mountain')
        write(os.path.join(self.copy, 'SKILL.md'), 's1\n')
        write(os.path.join(self.copy, 'rules', 'save.md'), 'save1\n')
        self.prov = os.path.join(self.tmp, 'skills', 'PROVENANCE-fuck-my-shit-mountain.md')
        write(self.prov, f'# Where this came from\n\nSource: {self.up}\nFolder: fuck-my-shit-mountain/\nCommit: {self.first}\n')
        self.env['FMSM_SKILL_DIR'] = self.copy

    def test_check_reads_the_commit_from_the_provenance_file(self):
        new = self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('check')
        self.assertEqual(rc, 0, out)
        self.assertIn(f'fmsm: installed {self.first[:12]}, latest {new[:12]}, update available', out)
        self.assertEqual(self.last()['fmsm']['kind'], 'copy')

    def test_update_copies_the_folder_at_head_and_rewrites_the_provenance_file(self):
        new = self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n', 'fuck-my-shit-mountain/rules/new.md': 'n\n',
                                     'README.md': 'outside2\n'})
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertIn(f'fmsm: {self.first[:12]} -> {new[:12]}, updated, 2 file(s) changed', out)
        with open(os.path.join(self.copy, 'SKILL.md')) as f:
            self.assertEqual(f.read(), 's2\n')
        self.assertTrue(os.path.isfile(os.path.join(self.copy, 'rules', 'new.md')))
        self.assertFalse(os.path.exists(os.path.join(self.copy, 'README.md')), 'only the folder is copied')
        self.assertEqual(sorted(os.listdir(os.path.dirname(self.copy))),
                         ['PROVENANCE-fuck-my-shit-mountain.md', 'fuck-my-shit-mountain'], 'no staging folder is left')
        with open(self.prov) as f:
            text = f.read()
        self.assertIn(f'Commit: {new}', text)
        self.assertIn(f'Previous commit: {self.first}', text)
        self.assertEqual(self.last()['fmsm']['changed'],
                         ['fuck-my-shit-mountain/SKILL.md', 'fuck-my-shit-mountain/rules/new.md'])

    def test_an_executable_script_in_the_copy_is_executable_by_its_owner_only(self):
        script = os.path.join(self.up, 'fuck-my-shit-mountain', 'scripts', 'run.sh')
        write(script, '#!/bin/sh\necho hi\n')
        os.chmod(script, 0o755)
        git('add', '-A', cwd=self.up)
        git('commit', '-q', '-m', 'add a script', cwd=self.up)
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        mode = os.stat(os.path.join(self.copy, 'scripts', 'run.sh')).st_mode
        self.assertTrue(mode & stat.S_IXUSR, 'git marks it executable, so its owner can run it')
        self.assertFalse(mode & (stat.S_IWGRP | stat.S_IWOTH), 'nobody but the owner can change it')
        plain = os.stat(os.path.join(self.copy, 'SKILL.md')).st_mode
        self.assertFalse(plain & stat.S_IXUSR, 'a file git does not mark executable stays not executable')

    def test_a_copy_that_differs_from_its_commit_is_refused_and_left_alone(self):
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        write(os.path.join(self.copy, 'rules', 'save.md'), 'edited by hand\n')
        rc, out = self.tools('update')
        self.assertEqual(rc, 1)
        self.assertIn('REFUSED: fmsm', out)
        self.assertIn('the copy differs from', out)
        with open(os.path.join(self.copy, 'rules', 'save.md')) as f:
            self.assertEqual(f.read(), 'edited by hand\n')

    def test_a_folder_with_no_clone_and_no_provenance_is_not_touched(self):
        os.remove(self.prov)
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertIn('its version cannot be told', out)

    def test_a_copy_outside_home_root_and_scratch_is_not_written(self):
        self.advance(self.up, {'fuck-my-shit-mountain/SKILL.md': 's2\n'})
        rc, out = self.tools('update', HOME=os.path.join(self.tmp, 'elsewhere'))
        self.assertIn('not under HOME, ROOT or SCRATCH', out)


class Brew(Base):
    """OCR_BIN from Homebrew: a stand-in brew that answers from a file and records each call."""
    def setUp(self):
        super().setUp()
        self.calls = os.path.join(self.tmp, 'brew-calls')
        self.state = os.path.join(self.tmp, 'brew-installed')
        write(self.state, '1.2.0')
        brew = os.path.join(self.bin, 'brew')
        write(brew, textwrap.dedent(f"""\
            #!/bin/sh
            echo "$*" >> {self.calls}
            case "$1" in
              info) printf '{{"formulae":[{{"name":"open-code-review","installed":[{{"version":"%s"}}],"versions":{{"stable":"1.3.0"}}}}]}}' "$(cat {self.state})" ;;
              upgrade) printf 1.3.0 > {self.state} ;;
              *) exit 1 ;;
            esac
        """))
        write(os.path.join(self.bin, 'ocr'), '#!/bin/sh\necho ocr 1.2.0\n')
        for p in (brew, os.path.join(self.bin, 'ocr')):
            os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
        self.env['OCR_BIN'] = 'ocr'

    def test_check_and_update_through_brew(self):
        rc, out = self.tools('check')
        self.assertIn('open-code-review: installed 1.2.0, latest 1.3.0, update available (brew formula open-code-review)',
                      out)
        rc, out = self.tools('update')
        self.assertEqual(rc, 0, out)
        self.assertIn('open-code-review: 1.2.0 -> 1.3.0, updated', out)
        with open(self.calls) as f:
            self.assertIn('upgrade open-code-review', f.read())
        t = self.last()['open-code-review']
        self.assertEqual((t['before'], t['after'], t['source'], t['changed']), ('1.2.0', '1.3.0',
                                                                                'brew formula open-code-review', []))


class Start(Brew):
    def test_ask_checks_and_asks(self):
        rc, out = self.tools('start')
        self.assertEqual(rc, 0, out)
        self.assertIn('ASK: TOOL_UPDATE=ask and 1 tool(s) have a newer version (open-code-review)', out)
        with open(self.calls) as f:
            self.assertNotIn('upgrade', f.read())

    def test_auto_updates(self):
        rc, out = self.tools('start', TOOL_UPDATE='auto')
        self.assertEqual(rc, 0, out)
        self.assertIn('1.2.0 -> 1.3.0, updated', out)
        self.assertIn('tools: 1 changed (open-code-review)', out)

    def test_off_reads_only_what_is_installed(self):
        rc, out = self.tools('start', TOOL_UPDATE='off')
        self.assertEqual(rc, 0, out)
        self.assertIn('NOTE: TOOL_UPDATE=off', out)
        self.assertIn('open-code-review: 1.2.0, not checked', out)
        with open(self.calls) as f:
            self.assertNotIn('upgrade', f.read())

    def test_a_role_never_updates_a_tool(self):
        for args, extra in ((('update',), {}), (('start',), {'TOOL_UPDATE': 'auto'})):
            rc, out = self.tools(*args, LOOP_ROLE='hunter', **extra)
            self.assertEqual(rc, 2, out)
            self.assertIn('REFUSED: tools.py', out)
        self.assertFalse(os.path.exists(self.calls), 'brew was never started')
        self.assertEqual(self.tools('check', LOOP_ROLE='hunter')[0], 0)

    def test_unset_tools_are_skipped_with_a_note_and_no_fetch_does_not_stop_it(self):
        rc, out = self.tools('check', NO_FETCH='1')
        self.assertIn('NOTE: fmsm: skipped (FMSM_SKILL_DIR is not set)', out)
        self.assertIn('NOTE: NO_FETCH=1 keeps the target repository unfetched', out)

    def test_a_wrong_mode_is_an_error(self):
        rc, out = self.tools('start', TOOL_UPDATE='always')
        self.assertEqual(rc, 2)
        self.assertIn('TOOL_UPDATE must be auto, ask or off', out)

    def test_manifest_tools_copies_what_start_found(self):
        self.tools('start', TOOL_UPDATE='auto')
        env = {'STATE_DIR': self.sd}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(M.main(['init', '--pin', 'a' * 40, '--run', 'R1'], environ=env), 0)
            self.assertEqual(M.main(['tools', '--run', 'R1'], environ=env), 0, buf.getvalue())
        self.assertIn('changed: open-code-review', buf.getvalue())
        with open(os.path.join(self.sd, 'runs', 'R1', 'MANIFEST.json')) as f:
            tools = {t['name']: t for t in json.load(f)['tools']}
        self.assertEqual((tools['open-code-review']['before'], tools['open-code-review']['after']), ('1.2.0', '1.3.0'))
        self.assertEqual(tools['fmsm']['action'], 'skipped')


if __name__ == '__main__':
    unittest.main()
