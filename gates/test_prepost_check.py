#!/usr/bin/env python3
"""Tests for every FAIL check in prepost_check.py (2026-12-01). One seeded case (that FAIL line, exit 1) and one clean
case (no such FAIL) per check. Local temp git repos only: a bare repo stands in for upstream, a second bare repo for
Brad's GitHub repo (reached through a git url.insteadOf rewrite), and a fake `gh` on PATH prints canned JSON.
Run: /opt/homebrew/bin/python3 -m unittest test_prepost_check -v
PREPOST_CHECK=/path/to/copy.py points the tests at another copy of the script (used by the mutation run)."""
import json, os, shutil, subprocess as sp, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# An allowed root for gates.safe_path, whatever TMPDIR is: $SCRATCH if set, else a fresh temp folder that
# is handed to the gate through the SCRATCH variable.
os.environ.setdefault('AGENT_NAME', 'Agent Example')
SCRATCH = os.environ.get('SCRATCH') or tempfile.mkdtemp(prefix='gate-tests-')
os.makedirs(SCRATCH, exist_ok=True)
os.environ['SCRATCH'] = SCRATCH
EM = '\u2014'            # the em dash the prose check refuses, written as an escape
LB = 'load' + '-bearing'  # the phrase the prose check refuses, split so this file passes that check itself
VERDICT = 'VER' + 'DICT:'   # the line start check 13 refuses, split so this file never holds it whole
HARM = 'Harm' + ': H'       # 'Harm: H0'..'Harm: H3', the private class line check 13 refuses
HARM_WORDS = 'harm' + ' class'
_MADE = []  # temp folders this run created; removed at exit


def _tmp(prefix):
    import atexit, shutil
    if not _MADE:
        atexit.register(lambda: [shutil.rmtree(d, ignore_errors=True) for d in _MADE])
    _MADE.append(os.path.realpath(tempfile.mkdtemp(prefix=prefix, dir=SCRATCH)))
    return _MADE[-1]
sys.path.insert(0, HERE)
import pr_facts as PF  # noqa: E402

SCRIPT = os.environ.get('PREPOST_CHECK', os.path.join(HERE, 'prepost_check.py'))
BRAD_URL = 'https://github.com/DrBradStanfield/roadmap.git'
STORY0 = '# Stories\n### US-01 · One\n- AC1: one\n### US-02 · Two\n- AC1: other\n'
STORY1 = '# Stories\n### US-01 · One\n- AC1: one\n- AC2: two\n### US-02 · Two\n- AC1: other\n'
TITLE = 'US-01 AC2: two'
BODY = f"""## What happens
x

{PF.MARKER}

## Not tested
Real browser.

Prepared by Agent Example, the owner's AI agent.
"""
MSG = 'fix\n\nNet prod-LOC: 0'


def git(cwd, *a, env=None):
    return sp.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *a], cwd=cwd, check=True,
                  capture_output=True, text=True, env=env).stdout.strip()


def write(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f:
        f.write(t)


_TEMPLATES = {}


def _template(main_story):
    """up.git with one main commit, brad.git (a bare copy) and wt (a clone with remote 'upstream'); built once per
    main story and copied per test, which halves the git calls on a loaded machine."""
    if main_story not in _TEMPLATES:
        t = _tmp('prepost-tpl-')
        up, seed = f'{t}/up.git', f'{t}/seed'
        git(t, 'init', '-q', '--bare', '-b', 'main', up)
        git(t, 'clone', '-q', up, seed)
        write(f'{seed}/docs/user-stories.md', main_story)
        write(f'{seed}/app/x.ts', 'export const a = 1;\n')
        git(seed, 'add', '.'); git(seed, 'commit', '-q', '-m', 'm0'); git(seed, 'push', '-q', 'origin', 'HEAD:main')
        git(t, 'clone', '-q', '--bare', up, f'{t}/brad.git')
        git(t, 'clone', '-q', '-o', 'upstream', up, f'{t}/wt')
        shutil.rmtree(seed)
        _TEMPLATES[main_story] = t
    return _TEMPLATES[main_story]


class Fix:
    """up.git (upstream), brad.git (Brad's repo), wt (clone on branch fix/x), fixes/slug (title, body, claims)."""
    def __init__(self, main_story=STORY0, story=STORY1, files=None, msg=MSG):
        self.t = _tmp('prepost-')
        self.up, self.brad, self.wt = f'{self.t}/up.git', f'{self.t}/brad.git', f'{self.t}/wt'
        shutil.copytree(_template(main_story), self.t, dirs_exist_ok=True, symlinks=True)
        git(self.wt, 'remote', 'set-url', 'upstream', self.up)
        git(self.wt, 'checkout', '-q', '-b', 'fix/x')
        files = {'app/x.ts': 'export const a = 2;\n', 'app/x.test.ts': "it('US-01 AC2 two', () => {});\n",
                 **(files or {})}
        if story is not None:
            files['docs/user-stories.md'] = story
        for p, c in files.items():
            write(f'{self.wt}/{p}', c)
        git(self.wt, 'add', '-A'); git(self.wt, 'commit', '-q', '-m', msg)
        self.batch = f'{self.t}/fixes'
        self.folder = f'{self.batch}/slug'
        os.makedirs(f'{self.t}/bin'); os.makedirs(self.folder)
        self.gh(prs=[])

    def gh(self, prs, diffs=None):
        """fake gh: 'pr list' prints prs as JSON, 'pr diff N' prints diffs[N]."""
        write(f'{self.t}/gh/list.json', json.dumps(prs))
        for n, d in (diffs or {}).items():
            write(f'{self.t}/gh/diff-{n}', d)
        write(f'{self.t}/bin/gh', '#!/bin/sh\n'
              f'case "$2" in list) cat "{self.t}/gh/list.json";; diff) cat "{self.t}/gh/diff-$3" 2>/dev/null;; '
              '*) echo "fake gh: unexpected $*" >&2; exit 2;; esac\n')
        os.chmod(f'{self.t}/bin/gh', 0o755)

    def brad_branch(self, name, story, days_old=0):
        """a claude/* branch in brad.git, off upstream main, that edits the story."""
        b = f'{self.t}/bradwork'
        if not os.path.exists(b):
            git(self.t, 'clone', '-q', self.brad, b)
        git(b, 'checkout', '-q', '-B', name, 'origin/main')
        write(f'{b}/docs/user-stories.md', story)
        when = f'@{int(time.time()) - days_old * 86400} +0000'
        env = dict(os.environ, GIT_COMMITTER_DATE=when, GIT_AUTHOR_DATE=when)
        git(b, 'commit', '-q', '-am', 'brad', env=env); git(b, 'push', '-q', 'origin', f'{name}:{name}')

    def run(self, title=TITLE, body=BODY, claims='x\n', extra=()):
        write(f'{self.folder}/pr-title.txt', title); write(f'{self.folder}/pr-body.md', body)
        cp = f'{self.folder}/claims.md'
        if claims is None:
            if os.path.exists(cp):
                os.remove(cp)
        else:
            write(cp, claims)
        env = dict(os.environ, PATH=f'{self.t}/bin:' + os.environ['PATH'], GIT_CONFIG_COUNT='2',
                   GIT_CONFIG_KEY_0=f'url.file://{self.brad}.insteadOf', GIT_CONFIG_VALUE_0=BRAD_URL,
                   GIT_CONFIG_KEY_1='url.file:///nonexistent/.insteadOf', GIT_CONFIG_VALUE_1='https://github.com/')
        p = sp.run([sys.executable, '-I', SCRIPT, '--worktree', self.wt, '--title-file', f'{self.folder}/pr-title.txt',
                    '--body-file', f'{self.folder}/pr-body.md', *extra], capture_output=True, text=True, env=env,
                   timeout=60)
        return p.returncode, p.stdout + p.stderr


def fails(out):
    return [l for l in out.splitlines() if l.startswith('FAIL: ')]


class Base(unittest.TestCase):
    def seeded(self, rc_out, needle):
        """exactly the seeded check fails (every FAIL line contains needle) and the run exits 1."""
        rc, out = rc_out
        f = fails(out)
        self.assertTrue(f, out)
        self.assertTrue(all(needle in l for l in f), out)
        self.assertEqual(rc, 1, out)

    def clean(self, rc_out, needle=None):
        """no FAIL at all and exit 0 (so in particular not the check under test)."""
        rc, out = rc_out
        self.assertEqual(fails(out), [], out)
        self.assertEqual(rc, 0, out)


class Baseline(Base):
    def test_clean_fix_passes(self):
        self.clean(Fix().run())


class Coordination(Base):
    def test_hold_md_fails(self):
        f = Fix(); write(f'{f.folder}/HOLD.md', 'held\n')
        self.seeded(f.run(), 'HOLD.md in ')

    def test_hold_md_elsewhere_passes(self):
        f = Fix(); write(f'{f.t}/HOLD.md', 'held\n')
        self.clean(f.run())

    def test_posting_paused_fails(self):
        f = Fix(); write(f'{f.batch}/POSTING-PAUSED.md', 'pause\n')
        self.seeded(f.run(), 'POSTING-PAUSED.md in ')

    def test_posting_paused_with_ack_passes(self):
        f = Fix(); write(f'{f.batch}/POSTING-PAUSED.md', 'pause\n'); write(f'{f.batch}/DIRECTIVES-ACK.md', 'ok\n')
        self.clean(f.run())


class AcIds(Base):
    def test_title_ac_not_in_story_fails(self):
        f = Fix(files={'app/x.test.ts': "it('US-01 AC2 AC3', () => {});\n"})
        self.seeded(f.run(title='US-01 AC3: two'), 'title says AC3 but the story diff adds')

    def test_title_ac_without_story_change_passes(self):
        f = Fix(story=None, files={'app/x.test.ts': "it('US-01 AC3', () => {});\n"})
        self.clean(f.run(title='US-01 AC3: two'))

    def test_no_test_names_title_ac_fails(self):
        f = Fix(files={'app/x.test.ts': "it('two', () => {});\n"})
        self.seeded(f.run(), 'no changed test file names AC2')

    def test_one_of_two_tests_names_ac_passes(self):
        f = Fix(files={'app/y.test.ts': "it('two', () => {});\n"})
        self.clean(f.run())

    def test_ac_on_main_fails(self):
        # main moved: the story now has AC2 and this branch, cut before that, adds its own AC2
        f = Fix(main_story=STORY1, story=STORY1.replace('- AC2: two\n', '- AC2: two\n- AC2: again\n'))
        self.seeded(f.run(), 'US-01 AC2 already exists on upstream/main')

    def test_amending_an_existing_ac_passes(self):
        # the same id on a removed line and an added line is an edit of that criterion, not a new id
        f = Fix(main_story=STORY1, story=STORY1.replace('- AC2: two\n', '- AC2: two, and one more clause\n'))
        self.clean(f.run())

    def test_same_number_in_another_story_passes(self):
        main = '# Stories\n### US-02 \u00b7 Two\n- AC1: x\n- AC2: y\n### US-01 \u00b7 One\n- AC1: one\n'
        f = Fix(main_story=main, story=main + '- AC2: two\n')
        self.clean(f.run())

    def test_free_ac_passes(self):
        main = '# Stories\n### US-02 \u00b7 Two\n- AC1: x\n'
        self.clean(Fix(main_story=main, story=main + '### US-01 \u00b7 One\n- AC2: two\n').run())

    def test_new_story_ac1_passes(self):
        # a new story US-03 adding AC1, while AC1 exists under other stories on main
        f = Fix(story=STORY0 + '### US-03 \u00b7 Three\n- AC1: new\n',
                files={'app/x.test.ts': "it('US-03 AC1', () => {});\n"})
        self.clean(f.run(title='US-03 AC1: new'))

    def test_longer_id_is_not_the_shorter_one(self):
        # AC1 on main does not take AC1a, and AC12 does not take AC1
        main = '# Stories\n### US-01 \u00b7 One\n- AC1: one\n- AC12: twelve\n'
        f = Fix(main_story=main, story=main + '- AC1a: suffix\n', files={'app/x.test.ts': "it('US-01 AC1a', () => {});\n"})
        self.clean(f.run(title='US-01 AC1a: suffix'))

    def test_open_pr_claims_ac_fails(self):
        f = Fix()
        f.gh([{'number': 5, 'files': [{'path': 'docs/user-stories.md'}]}],
             {5: '@@ -3 +3,2 @@ ### US-01 · One\n+- AC2: theirs\n+  see US-01\n'})
        self.seeded(f.run(), 'open PR #5 also adds a line with AC2 in a US-01 story diff')

    def test_open_pr_reference_or_self_passes(self):
        f = Fix()
        f.gh([{'number': 5, 'files': [{'path': 'docs/user-stories.md'}]},
              {'number': 6, 'files': [{'path': 'docs/user-stories.md'}]},
              {'number': 7, 'files': [{'path': 'app/x.ts'}]}],
             {5: '+- AC3: like US-01 AC2 but later\n',          # a reference inside another AC, not a claim
              6: '+- AC2: mine\n US-01\n',                       # this PR itself (--pr 6)
              7: '+- AC2: x\n US-01\n'})                         # does not touch the story file
        self.clean(f.run(extra=('--pr', '6')))

    def test_brad_branch_claims_ac_fails(self):
        f = Fix(); f.brad_branch('claude/brad-a', STORY0.replace('- AC1: one\n', '- AC1: one\n- AC2: brads\n'))
        self.seeded(f.run(), "Brad's branch brad/claude/brad-a adds US-01 AC2")

    def test_brad_branch_other_story_or_old_passes(self):
        f = Fix()
        f.brad_branch('claude/brad-b', STORY0 + '- AC2: under US-02\n')                       # other story
        f.brad_branch('claude/brad-c', STORY0.replace('- AC1: one\n', '- AC1: one\n- AC2: x\n'), days_old=10)  # old
        f.brad_branch('feature/not-claude', STORY0.replace('- AC1: one\n', '- AC1: one\n- AC2: y\n'))  # not claude/*
        self.clean(f.run())


class Untouched(Base):
    def test_path_then_untouched_fails(self):
        self.seeded(Fix().run(body=BODY + '\n`app/x.ts` is untouched.\n'), 'body says `app/x.ts` is untouched')

    def test_second_path_then_unchanged_fails(self):
        self.seeded(Fix().run(body=BODY + '\n`app/y.ts` and `app/x.ts` are unchanged.\n'),
                    'body says `app/x.ts` is unchanged')

    def test_untouched_then_path_fails(self):
        self.seeded(Fix().run(body=BODY + '\nUntouched: `app/x.ts`\n'), 'body says `app/x.ts` is Untouched')

    def test_unchanged_files_not_in_diff_pass(self):
        body = BODY + '\n`app/y.ts` is untouched.\n`app/y.ts` and `app/z.ts` are unchanged.\nUntouched: `app/y.ts`\n'
        self.clean(Fix().run(body=body))


class Size(Base):
    def _fix(self, total):   # total added lines outside the story: app/x.ts and app/x.test.ts (1 each) + a test file
        return Fix(files={'app/big.test.ts': ''.join(f'const v{i} = {i};\n' for i in range(total - 2))})

    def test_over_250_fails(self):
        self.seeded(self._fix(261).run(body=BODY + '\nSize: 261 added lines, because x.\n'),
                    '261 added lines outside the story (budget 150; over 250 is split)')

    def test_151_to_250_without_reason_fails(self):
        self.seeded(self._fix(201).run(), '201 added lines outside the story (budget 150): add a body line')

    def test_151_to_250_with_reason_passes(self):
        rc, out = self._fix(250).run(body=BODY + '\nSize: 250 added lines, because the rows are one table.\n')
        self.clean((rc, out)); self.assertIn('WARN: 250 added lines', out)

    def test_251_fails_even_with_reason(self):
        self.seeded(self._fix(251).run(body=BODY + '\nSize: 251 added lines, because x.\n'), '251 added lines outside the story (budget 150; over')

    def test_at_150_passes(self):
        self.clean(self._fix(150).run())


class Prose(Base):
    def test_em_dash_fails(self):
        f = Fix()
        self.seeded(f.run(body=BODY.replace('x\n', 'x ' + EM + ' y\n')), 'body contains an em dash')
        self.seeded(f.run(title=TITLE + ' ' + EM + ' z'), 'title contains an em dash')
        self.seeded(Fix(story=STORY1.replace('two', 'two ' + EM + ' 2')).run(), 'story contains an em dash')

    def test_hyphens_pass(self):
        self.clean(Fix(story=STORY1.replace('two', 'two - 2')).run(title=TITLE + ' - z', body=BODY.replace('x\n', 'x - y, x – y\n')))

    def test_load_bearing_fails(self):
        f = Fix()
        self.seeded(f.run(body=BODY.replace('x\n', 'The ' + LB.title() + ' part.\n')), 'body says "' + LB + '"')
        self.seeded(f.run(title=TITLE + ' ' + LB), 'title says "' + LB + '"')
        self.seeded(Fix(story=STORY1.replace('two', 'two ' + LB)).run(), 'story says "' + LB + '"')

    def test_load_without_bearing_passes(self):
        self.clean(Fix().run(body=BODY.replace('x\n', 'The load path bears it.\n')))

    def test_no_attribution_line_fails(self):
        self.seeded(Fix().run(body=BODY.replace('Prepared by Agent Example', 'Prepared by me')),
                    'lacks the "Prepared by Agent Example" attribution')


class Facts(Base):
    def test_no_marker_fails(self):
        self.seeded(Fix().run(body=BODY.replace(PF.MARKER, '')), 'body has no "<!-- generated-facts -->" line')

    def test_generated_block_instead_of_marker_passes(self):
        self.clean(Fix().run(body=BODY.replace(PF.MARKER, f'{PF.START}\nfacts\n{PF.END}')))

    def test_hand_facts_fail(self):
        f = Fix()
        for text, what in (('There are 2 open PRs here.', 'an open-PR count or overlap claim'),
                           ('Open PRs also touch this.', 'an overlap claim'),
                           ('It is 3 commits behind main.', 'a behind-main count')):
            with self.subTest(text=text):
                self.seeded(f.run(body=BODY.replace('x\n', text + '\n')), f'body states {what} by hand')

    def test_hand_facts_inside_generated_block_pass(self):
        block = f'{PF.START}\n2 open PRs. One open PR also edits it. 3 commits behind.\n{PF.END}'
        self.clean(Fix().run(body=BODY.replace(PF.MARKER, block)))


class Claims(Base):
    def test_no_claims_md_fails(self):
        self.seeded(Fix().run(claims=None), 'no claims.md beside the PR text')

    def test_no_not_tested_section_fails(self):
        self.seeded(Fix().run(body=BODY.replace('## Not tested', 'Not tested:')), 'body has no "Not tested"')

    def test_further_testing_heading_passes(self):
        self.clean(Fix().run(body=BODY.replace('## Not tested', '### Further testing needed')))

    def test_health_core_without_readers_fails(self):
        f = Fix(files={'packages/health-core/src/rule.ts': 'export const r = 1;\n'},
                msg='fix\n\nNet prod-LOC: +1')
        self.seeded(f.run(claims='## Claims\nreaders are fine\n'), 'claims.md needs a "## Readers" section')

    def test_health_core_with_readers_or_test_only_passes(self):
        f = Fix(files={'packages/health-core/src/rule.ts': 'export const r = 1;\n'},
                msg='fix\n\nNet prod-LOC: +1')
        self.clean(f.run(claims='## Readers\n- plan: test a\n'))
        self.clean(Fix(files={'packages/health-core/src/rule.test.ts': "it('US-01 AC2', () => {});\n"}).run())

    def test_universal_claim_without_section_fails(self):
        self.seeded(Fix().run(body=BODY.replace('x\n', 'It handles every input form.\n')),
                    'universal claim(s) in the body/story and claims.md has no "## Universal claims"')
        self.seeded(Fix(story=STORY1.replace('two', 'two, always')).run(), 'universal claim(s)')

    def test_universal_claim_with_section_or_narrowed_passes(self):
        f = Fix()
        rc, out = f.run(body=BODY.replace('x\n', 'It handles every input form.\n'),
                        claims='## Universal claims\n- every input form: test t\n')
        self.clean((rc, out)); self.assertIn('WARN: universal claim', out)
        self.clean(f.run(body=BODY.replace('x\n', 'It handles the two input forms in `every form` code.\n')))


class NetLoc(Base):
    def test_wrong_commit_number_fails(self):
        self.seeded(Fix(msg='fix\n\nNet prod-LOC: +5').run(), 'newest commit message states net prod-LOC +5')

    def test_explained_commit_number_passes(self):
        rc, out = Fix(msg='fix\n\nNet prod-LOC: +1 (netloc.py +0: the renamed constant counts)').run()
        self.clean((rc, out)); self.assertIn('WARN: newest commit message states net prod-LOC +1 and explains', out)

    def test_wrong_body_number_fails(self):
        self.seeded(Fix().run(body=BODY.replace('x\n', 'Net prod-LOC: +3.\n')), 'body states net prod-LOC +3 by hand')

    def test_right_body_number_passes(self):
        self.clean(Fix().run(body=BODY.replace('x\n', 'Net prod-LOC: 0.\n')))



class PostedText(Base):
    """Check 13: no 'VERDICT:' line and no private harm class in the title, the body or a commit message."""
    def test_verdict_line_fails_on_each_surface(self):
        f = Fix()
        for body in (BODY + f'\n{VERDICT} APPROVE abc1234\n', BODY + f'\n  > > {VERDICT}\n', BODY + f'\n```\n{VERDICT} x\n```\n'):
            with self.subTest(body=body[-30:]):
                self.seeded(f.run(body=body), 'body has a line starting "' + VERDICT + '"')
        self.seeded(f.run(title=VERDICT + ' US-01 AC2: two'), 'title has a line starting "' + VERDICT + '"')
        self.seeded(Fix(msg=f'fix\n\n{VERDICT} APPROVE\n\nNet prod-LOC: 0').run(), 'commit message ')
        older = Fix(msg=f'first\n\n> {VERDICT} quoted')       # not the newest commit: every message is read
        git(older.wt, 'commit', '-q', '--allow-empty', '-m', MSG)
        self.seeded(older.run(), 'has a line starting "' + VERDICT + '"')

    def test_verdict_inside_a_line_or_in_another_case_passes(self):
        mid = BODY.replace('x\n', f'The reviewer file holds its {VERDICT} line locally. Its verdict: approve.\n')
        self.clean(Fix(msg='fix: the word verdict: in a subject\n\nNet prod-LOC: 0').run(body=mid))

    def test_harm_class_fails_on_each_surface(self):
        f = Fix()
        for n in '0123':
            with self.subTest(n=n):
                self.seeded(f.run(body=BODY.replace('x\n', f'{HARM}{n}\n')), 'body names the private harm class')
        self.seeded(f.run(body=BODY.replace('x\n', HARM.lower() + '2 for this one.\n')), 'body names the private harm class')
        self.seeded(f.run(body=BODY.replace('x\n', 'Its ' + HARM_WORDS.title() + ' is high.\n')), 'body names the private harm class')
        self.seeded(f.run(body=BODY.replace('x\n', 'Its harm\nclass is high.\n')), 'body names the private harm class')
        self.seeded(f.run(title=TITLE + ' (' + HARM + '3)'), 'title names the private harm class')
        self.seeded(Fix(msg=MSG + '\n\n' + HARM + '1').run(), 'names the private harm class')

    def test_ordinary_h_words_and_harm_pass(self):
        body = BODY.replace('x\n', 'An H2 heading and HTTP/2 over h2. Harm: none seen. No harm to a person; first-class '
                                    'support. Harm: H4 and Harm: H22 are not classes. The charm class stays.\n')
        self.clean(Fix(msg='fix H2 heading; harmless\n\nNet prod-LOC: 0').run(title=TITLE + ' under the H2 heading', body=body))


if __name__ == '__main__':
    unittest.main()
