#!/usr/bin/env python3
"""Offline checks of the 2026-11-04 publish gates. Run: python3 -I test_gates.py (no network, no GitHub writes).
Sample JSON mirrors real API shapes (check-runs of #831's head on 2026-11-04: test, unit (1..6), checks, review)."""
import hermetic  # noqa: F401  (first: the commands these tests start read no loop.env; see hermetic.py)
import json, os, re, shutil, subprocess as sp, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gates as G  # noqa: E402

SHA = '0fbad24b64297d72e980dbfe3560f92058573371'
OTHER = '5ac9727a96aa1c581b292895c1fafd1697a97037'


def cr(name, status='completed', conclusion='success', i=1, started='2026-11-04T05:00:00Z'):
    return {'id': i, 'name': name, 'status': status, 'conclusion': conclusion if status == 'completed' else None,
            'started_at': started, 'html_url': f'https://github.com/x/runs/{i}', 'output': {'title': '', 'summary': ''}}


def wr(name, status='completed', conclusion='success', i=1, event='pull_request', attempt=1):
    return {'id': i, 'name': name, 'event': event, 'status': status, 'conclusion': conclusion if status == 'completed' else None,
            'run_attempt': attempt, 'html_url': f'https://github.com/x/actions/runs/{i}'}


GREEN_CRS = [cr('test', i=1), cr('checks', i=2), cr('review', i=3)] + [cr(f'unit ({k})', i=10 + k) for k in range(1, 7)]
GREEN_WRS = [wr('CI', i=100), wr('Claude Review', i=101)]


class CI(unittest.TestCase):
    def test_green(self):
        v, d = G.classify_ci(GREEN_CRS, GREEN_WRS, [])
        self.assertEqual(v, 'green'); self.assertEqual(len(d['check_runs']), 9)

    def test_skipped_and_neutral_are_green(self):
        # (2026-11-04b: was GREEN_CRS[:-1], which also dropped shard 'unit (6)'; a missing shard is now pending)
        crs = [c for c in GREEN_CRS if c['name'] != 'review'] + [cr('review', conclusion='skipped', i=3), cr('lint', conclusion='neutral', i=4)]
        self.assertEqual(G.classify_ci(crs, [wr('CI', i=100), wr('Claude Review', conclusion='skipped', i=101)])[0], 'green')

    def test_pending_shard(self):
        crs = GREEN_CRS[:3] + [cr('unit (1)', status='in_progress', i=11)]
        v, d = G.classify_ci(crs, [wr('CI', status='in_progress', i=100)])
        self.assertEqual(v, 'pending'); self.assertIn('unit (1)', d['pending'])

    def test_red_beats_pending(self):
        crs = [cr('unit (2)', conclusion='failure', i=12), cr('unit (3)', status='queued', i=13)]
        v, d = G.classify_ci(crs, [wr('CI', status='in_progress', i=100)])
        self.assertEqual(v, 'red'); self.assertEqual([f['name'] for f in d['failed']], ['unit (2)'])

    def test_timed_out_cancelled_are_red(self):
        for c in ('timed_out', 'cancelled', 'startup_failure', 'stale'):
            self.assertEqual(G.classify_ci([cr('test', conclusion=c)], GREEN_WRS)[0], 'red', c)

    def test_rerun_newest_attempt_counts(self):
        crs = [c for c in GREEN_CRS if c['name'] != 'test'] + [  # 2026-11-04b: the full job set, shards included
               cr('test', conclusion='failure', i=1, started='2026-11-04T05:00:00Z'),
               cr('test', conclusion='success', i=2, started='2026-11-04T05:10:00Z')]
        wrs = [wr('CI', conclusion='failure', i=100, attempt=1), wr('CI', conclusion='success', i=100, attempt=2)]
        self.assertEqual(G.classify_ci(crs, wrs)[0], 'green')

    def test_no_ci_workflow_yet_is_pending(self):
        # a fast workflow finished before CI's run exists: never green early
        v, d = G.classify_ci([cr('review', i=3)], [wr('Claude Review', i=101)])
        self.assertEqual(v, 'pending'); self.assertEqual(d['missing_workflows'], ['CI'])

    def test_empty_is_pending(self):
        self.assertEqual(G.classify_ci([], [])[0], 'pending')

    def test_action_required_is_blocked(self):
        self.assertEqual(G.classify_ci([], [wr('CI', conclusion='action_required', i=100)])[0], 'blocked')

    def test_commit_status_failure_and_pending(self):
        self.assertEqual(G.classify_ci(GREEN_CRS, GREEN_WRS, [{'context': 'vercel', 'state': 'failure', 'id': 1}])[0], 'red')
        self.assertEqual(G.classify_ci(GREEN_CRS, GREEN_WRS, [{'context': 'vercel', 'state': 'pending', 'id': 1}])[0], 'pending')

    def test_wait_ci_polls_until_verdict_and_times_out(self):
        seq = [([], [], []), ([cr('test', status='in_progress')], [wr('CI', status='in_progress')], []), (GREEN_CRS, GREEN_WRS, [])]
        calls, slept = iter(seq), []
        # GREEN_CRS uses the 2026-11-04 job names, so pin the jobs to that shape; this test used to read live
        # main's ci.yml and pass only because the reader fell back to these names.
        jobs = list(G.FALLBACK_CI_JOBS)
        self.assertEqual(G.wait_ci(SHA, timeout_s=999, poll_s=1, fetch=lambda s: next(calls), sleep=slept.append, now=lambda: 0, required_jobs=jobs)[0], 'green')
        self.assertEqual(len(slept), 2)
        t = iter(range(0, 10000, 600))
        self.assertEqual(G.wait_ci(SHA, timeout_s=1800, poll_s=1, fetch=lambda s: ([], [], []), sleep=lambda x: None, now=lambda: next(t), required_jobs=jobs)[0], 'pending')

    def test_write_ci_result_files(self):
        with tempfile.TemporaryDirectory() as d:
            led = os.path.join(d, 'ci.jsonl')
            v, det = G.classify_ci([cr('unit (4)', conclusion='failure', i=14)], GREEN_WRS)
            G.write_ci_result(d, SHA, v, det, led, excerpt=lambda i: 'FAIL widget-src/x.test.ts > a case\nAssertionError: expected 1 to be 2')
            red = open(os.path.join(d, 'CI-RED.md')).read()
            self.assertIn('unit (4): failure', red); self.assertIn('AssertionError', red); self.assertEqual(red.splitlines()[1], f'HEAD: {SHA}')
            self.assertEqual(G.ci_state(d, SHA), 'red'); self.assertIsNone(G.ci_state(d, OTHER))
            G.write_ci_result(d, OTHER, *G.classify_ci(GREEN_CRS, GREEN_WRS), led)
            self.assertEqual(G.ci_state(d, OTHER), 'green')
            self.assertEqual(len(open(led).read().splitlines()), 2)
            ob = os.path.join(d, 'outbox.txt')
            G.append_outbox(ob, 373, OTHER); G.append_outbox(ob, 373, OTHER)
            self.assertEqual(open(ob).read(), f'PR #373 ready, head {OTHER}\n')


class Inputs(unittest.TestCase):
    """Values from argv and state files (2026-11-29): paths stay inside the allowed folders; shas and refs are plain."""
    def test_safe_path(self):
        with tempfile.TemporaryDirectory() as d:
            real = os.path.realpath(d)
            self.assertEqual(G.safe_path(d), real)
            self.assertEqual(G.safe_path(f'{d}/a/../b', roots=[d]), f'{real}/b')
            os.symlink('/etc', f'{d}/link')
            for bad in ('/etc/passwd', f'{d}/../x', f'{d}x/y', f'{d}/link/hosts'):
                with self.assertRaises(G.GateError, msg=bad):
                    G.safe_path(bad, roots=[d])

    def test_checked(self):
        for v, rx in ((SHA, G.SHA_RE), (SHA[:7], G.SHA_RE), ('upstream/main', G.REF_RE), ('fix/x-1.2_a', G.REF_RE),
                      ('DrBradStanfield/roadmap', G.REPO_RE)):
            self.assertEqual(G.checked(v, rx, 'x'), v)
        for v, rx in (('--upload-pack=x', G.REF_RE), ('a..b', G.REF_RE), ('HEAD~1', G.REF_RE), (SHA.upper(), G.SHA_RE),
                      ('abc', G.SHA_RE), (None, G.SHA_RE), ('a/b/c', G.REPO_RE), ('-R/x', G.REPO_RE)):
            with self.assertRaises(G.GateError, msg=v):
                G.checked(v, rx, 'x')

    def test_append_line_says_whether_it_added(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(G.append_line(f'{d}/o.txt', 'a'))
            self.assertFalse(G.append_line(f'{d}/o.txt', 'a'))

    def test_papercut_line(self):
        import papercuts as PC
        self.assertEqual(PC.parse(' - tried: npm  test | expected: pass |happened: x | y |  fix:  use vitest \n'),
                         dict(tried='npm  test', exp='pass', hap='x | y', fix='use vitest '))
        self.assertIsNone(PC.parse('- tried: a | expected: b'))


class Guard(unittest.TestCase):
    PRS = [{'number': 831, 'headRefName': 'claude/group-logout', 'body': f"Austin Bell's #320 at its pinned head {OTHER}, merged as is."},
           {'number': 840, 'headRefName': 'claude/batch-7', 'body': f'373 {SHA[:8]}\n'},
           {'number': 900, 'headRefName': 'claude/other', 'body': SHA},
           {'number': 901, 'headRefName': 'fix/x', 'body': SHA}]

    def test_hits_only_batch_and_group(self):
        self.assertEqual(G.in_review_hits(SHA, self.PRS), [840])
        self.assertEqual(G.in_review_hits(OTHER, self.PRS), [831])
        self.assertEqual(G.in_review_hits('1' * 40, self.PRS), [])

    def test_short_prefix_under_7_ignored_and_longer_hex_not_prefix(self):
        prs = [{'number': 1, 'headRefName': 'claude/batch-a', 'body': f'{SHA[:6]} and x{SHA}0'}]
        self.assertEqual(G.in_review_hits(SHA, prs), [])

    def test_guard_raises_and_lists_batch_prs(self):
        with self.assertRaises(G.GateError):
            G.in_review_guard(SHA, self.PRS)
        self.assertEqual(G.in_review_guard('1' * 40, self.PRS), [831, 840])


class Files(unittest.TestCase):
    def test_adversary_contract(self):
        ok = lambda t, h=SHA: G.adversary_verdict(t, h)[0]
        self.assertTrue(ok(f'ADVERSARY: CLEAR\nHEAD: {SHA}\n- [R1] RESIDUAL: cross-tab write window; in AC text\n'))
        self.assertTrue(ok(f'ADVERSARY: CLEAR\nHEAD: {SHA[:12]}\n- [B1] BLOCKING fixed: x\n- [B2] BLOCKING (resolved) y\n'))
        self.assertFalse(ok(f'ADVERSARY: BLOCKING\nHEAD: {SHA}\n- [B1] BLOCKING open: x\n'))
        self.assertFalse(ok(f'ADVERSARY: CLEAR\nHEAD: {SHA}\n- [B1] BLOCKING open: stalled body\n'))
        self.assertFalse(ok(f'ADVERSARY: CLEAR\nHEAD: {SHA}\n- B2 BLOCKING: no status given\n'))
        self.assertFalse(ok(f'ADVERSARY: CLEAR\nHEAD: {OTHER}\n'))
        self.assertFalse(ok('VERDICT: APPROVE\nHEAD: ' + SHA))
        self.assertFalse(ok('ADVERSARY: CLEAR'))

    def test_an_open_blocking_finding_under_clear_is_refused_in_every_line_form(self):
        """agents/adversary.md: any line that starts with a B number and the word BLOCKING, not followed by fixed,
        resolved or closed, is open (self-run R20261204-2 D-3: a numbered list item was not read)."""
        clear = lambda line: f'ADVERSARY: CLEAR\nHEAD: {SHA}\n\n## Findings\n{line}\n'
        for line in ('1. [B1] BLOCKING open: the refusal does not fire', '2) [B2] BLOCKING open: the count is wrong',
                     '  10. B3 BLOCKING: no status given', '+ [B1] BLOCKING open: x', '> - [B1] BLOCKING open: x',
                     '- [ ] [B1] BLOCKING open: x', '[B1] BLOCKING open: x', '### [B1] BLOCKING open: x',
                     '| B1 | BLOCKING | open |', '- **[B1] BLOCKING open**: x', '- [B1] **BLOCKING** open: x',
                     '1. [b1] blocking open: x', '- __[B1]__ BLOCKING open: x', '*_[B1]_* BLOCKING open: x',
                     '####### [B1] BLOCKING open: x', '- ***[B1] BLOCKING open***: x'):
            with self.subTest(line=line):
                ok, why = G.adversary_verdict(clear(line), SHA)
                self.assertFalse(ok, why)
                self.assertIn('open blocking finding', why)

    def test_control_a_closed_blocking_finding_under_clear_passes_in_every_line_form(self):
        clear = lambda line: f'ADVERSARY: CLEAR\nHEAD: {SHA}\n\n## Findings\n{line}\n'
        for line in ('1. [B1] BLOCKING fixed: the refusal fires', '2) [B2] BLOCKING (resolved) y',
                     '+ [B1] BLOCKING - closed: x', '> - [B1] BLOCKING fixed: x', '| B1 | BLOCKING | fixed |',
                     '- **[B1] BLOCKING fixed**: x', '- [B1] **BLOCKING** fixed: x', '- [B1] BLOCKING: **resolved**',
                     '1. [R1] RESIDUAL: cross-tab write window', 'The note says B1 BLOCKING open was answered.'):
            with self.subTest(line=line):
                self.assertEqual(G.adversary_verdict(clear(line), SHA), (True, 'adversary CLEAR on head'))

    def test_the_markdown_that_leads_a_finding_line_is_read_on_that_line_only(self):
        """A list, quote or table mark leads a finding on its own line only, and a run of # or * is read one way only,
        so a report of lines holding only such marks is read in linear time (review repair of self-run R20261204-2 D-3:
        8 KB of such lines took over a second, and one line of 24 # took four)."""
        for body in ('*\n' * 4096, '-\n' * 4096, '> \n' * 2730, '* - \n' * 2048, '#' * 40, '*' * 8192, '_' * 8192,
                     '# ' * 4096, '1. ' * 2730):
            with self.subTest(body=body[:4]):
                start = time.monotonic()
                ok, why = G.adversary_verdict(f'ADVERSARY: CLEAR\nHEAD: {SHA}\n{body}', SHA)
                self.assertLess(time.monotonic() - start, 0.5)
                self.assertTrue(ok, why)
        ok, why = G.adversary_verdict(f'ADVERSARY: CLEAR\nHEAD: {SHA}\n' + '-\n' * 4096 + '- [B1] BLOCKING open: x\n', SHA)
        self.assertFalse(ok, why)

    def test_a_run_of_emphasis_marks_after_the_b_number_or_blocking_is_read_in_linear_time(self):
        """Each run of * _ and space between the B number, BLOCKING and its status is one character class read one
        way only, so a 16 KB line of such marks is read well under a second (review repair of self-run R20261204-2
        D-3: `- [B1] BLOCKING` then 16 KB of * took 10 s; `- [B1]` then 16 KB of * then x took 3 s)."""
        n = 16384
        for line in ('- [B1] BLOCKING' + '*' * n, '- [B1] BLOCKING' + '_' * n, '- [B1] BLOCKING ' + '*' * n + 'x',
                     '- [B1] BLOCKING: ' + '* ' * (n // 2) + 'x', '- [B1]' + '*' * n, '- [B1]' + '_' * n,
                     '- [B1]' + '*' * n + 'x', '- [B1]' + '_' * n + 'x', '- [B1]' + '* ' * (n // 2) + ':' + '*' * n,
                     '[B1]' + '*_' * (n // 2) + 'BLOCKING' + '*_' * (n // 2)):
            with self.subTest(line=line[:20], length=len(line)):
                start = time.monotonic()
                G.adversary_verdict(f'ADVERSARY: CLEAR\nHEAD: {SHA}\n{line}\n', SHA)
                self.assertLess(time.monotonic() - start, 0.5)

    def test_latest_files_by_number(self):
        with tempfile.TemporaryDirectory() as d:
            open(f'{d}/adversary.md', 'w').write(f'ADVERSARY: CLEAR\nHEAD: {OTHER}\n')
            open(f'{d}/adversary2.md', 'w').write(f'ADVERSARY: BLOCKING\nHEAD: {SHA}\n')
            self.assertEqual(G.latest_adversary_ok(d, SHA), (False, 'adversary: BLOCKING'))
            open(f'{d}/adversary-notes.md', 'w').write('not a report')   # 2026-12-04: a name outside the series is refused
            self.assertIn('adversary-notes.md not in the series', G.latest_adversary_ok(d, SHA)[1])
            os.remove(f'{d}/adversary-notes.md')
            open(f'{d}/adversary3.md', 'w').write(f'ADVERSARY: CLEAR\nHEAD: {SHA}\n')
            self.assertTrue(G.latest_adversary_ok(d, SHA)[0])
            self.assertFalse(G.latest_review_ok(d, SHA)[0])
            open(f'{d}/review.md', 'w').write(f'VERDICT: APPROVE\nHEAD: {SHA}\n')
            open(f'{d}/review2.md', 'w').write(f'VERDICT: CHANGES\nHEAD: {SHA}\n')
            self.assertFalse(G.latest_review_ok(d, SHA)[0])
            open(f'{d}/review3.md', 'w').write(f'VERDICT: APPROVE\nHEAD: {SHA}\n')
            self.assertTrue(G.latest_review_ok(d, SHA)[0])

    def test_no_suite_claim(self):
        G.no_suite_claim('Targeted tests: 12 files. CI will run on the push.', 'c')
        for t in ('The full suite runs before publication.', 'npm run test:all passed', 'full-suite: green'):
            with self.assertRaises(G.GateError):
                G.no_suite_claim(t, 'c')

    def test_the_full_suite_refusal_quotes_the_first_120_characters_of_the_line(self):
        """2026-12-06 (self-run R20261205-4 D-3, review repair): no_suite_claim quotes the first line that mentions the
        full suite, stripped and cut to 120 characters."""
        line = 'Ran the full suite. ' + 'x' * 99 + 'Y' + 'Z' * 30
        with self.assertRaises(G.GateError) as e:
            G.no_suite_claim(f'  {line}  \nnpm run test:all', 'c')
        self.assertTrue(str(e.exception).endswith(repr(line[:120])), str(e.exception))
        self.assertNotIn('Z', str(e.exception))


class ReviewFirstLine(unittest.TestCase):
    """2026-12-04 (self-run R20261204-2 D-38, owner's decision): a review passes only when line 1 is exactly
    `VERDICT: APPROVE` (agents/reviewer.md, "The exact output"). Any other first line is refused, so a refusal worded
    with APPROVE inside it is never read as an approval."""
    def verdict(self, first, head=SHA):
        return G.review_verdict(f'{first}\nHEAD: {head}\n', SHA)

    def test_a_first_line_that_holds_approve_but_is_not_the_approving_form_is_refused(self):
        for first in ('VERDICT: NOT APPROVED', 'VERDICT: DISAPPROVE', 'VERDICT: DISAPPROVED', 'VERDICT: UNAPPROVED',
                      'VERDICT: APPROVED', 'VERDICT: APPROVE?', 'VERDICT: APPROVE, with changes',
                      'VERDICT: APPROVE (not yet)', 'VERDICT: REJECT, do not APPROVE', 'VERDICT: approve',
                      'verdict: APPROVE', 'VERDICT:APPROVE', 'VERDICT:  APPROVE', 'VERDICT: APPROVE APPROVE',
                      'APPROVE', 'NOT APPROVE', '# VERDICT: APPROVE', '**VERDICT: APPROVE**', '> VERDICT: APPROVE',
                      '\ufeffVERDICT: APPROVE', '  VERDICT: APPROVE', 'VERDICT: \u0410PPROVE', 'VERDICT: CHANGES', 'VERDICT: HOLD', ''):
            with self.subTest(first=first):
                ok, why = self.verdict(first)
                self.assertFalse(ok, why)
                self.assertIn('latest review is not APPROVE', why)

    def test_control_the_approving_form_on_the_head_passes(self):
        self.assertEqual(self.verdict('VERDICT: APPROVE'), (True, 'review APPROVE on head'))
        self.assertEqual(self.verdict('VERDICT: APPROVE  '), (True, 'review APPROVE on head'))   # trailing spaces only
        self.assertEqual(self.verdict('VERDICT: APPROVE', SHA[:12]), (True, 'review APPROVE on head'))
        self.assertFalse(self.verdict('VERDICT: APPROVE', OTHER)[0])                              # another head


class AdversaryFirstLine(unittest.TestCase):
    """2026-12-05 (self-run R20261204-3 D-23, the adversary twin of the maintainer-pass rows in test_new_pr): an
    adversary report is clear only when line 1 is exactly `ADVERSARY: CLEAR` (agents/adversary.md); a longer line that
    starts with it is not."""
    def test_a_first_line_that_only_starts_with_the_clear_form_is_not_clear(self):
        for first in ('ADVERSARY: CLEARED WITH BLOCKERS', 'ADVERSARY: CLEAR WITH BLOCKERS', 'ADVERSARY: CLEAR?',
                      'ADVERSARY: CLEAR, 1 blocking open', 'ADVERSARY: NOT CLEAR', 'NOT ADVERSARY: CLEAR',
                      'ADVERSARY: clear', 'ADVERSARY:CLEAR', 'BRAD-ADVERSARY: CLEAR', ''):
            with self.subTest(first=first):
                ok, why = G.adversary_verdict(f'{first}\nHEAD: {SHA}\n', SHA)
                self.assertFalse(ok, why)

    def test_control_the_exact_clear_form_is_clear(self):
        self.assertEqual(G.adversary_verdict(f'ADVERSARY: CLEAR\nHEAD: {SHA}\n', SHA), (True, 'adversary CLEAR on head'))


class ReportSeries(unittest.TestCase):
    """2026-12-04 (self-run R20261204-2 D-2, owner's decision): the review and adversary reports are the series
    review.md, review2.md, review3.md, ... (and adversary.md, adversary2.md, ...) with no gap, and the highest number is
    the newest. When two files could each be the newest (a dated, suffixed, copied or zero-padded name beside the
    numbered ones, or a gap) the check refuses and names them; it never picks one."""
    ADV_CLEAR = f'ADVERSARY: CLEAR\nHEAD: {SHA}\n'
    ADV_BLOCK = f'ADVERSARY: BLOCKING\nHEAD: {SHA}\n- [B1] BLOCKING open: the refusal does not fire\n'
    REV_OK = f'VERDICT: APPROVE\nHEAD: {SHA}\n'
    REV_NO = f'VERDICT: CHANGES\nHEAD: {SHA}\n'
    OFF = ('{s}20261204.md', '{s}-2026-12-04.md', '{s}02.md', '{s}1.md', '{s}01.md', '{s}-2.md', '{s}2-old.md',
           '{s}2 copy.md', '{s}-retry.md', '{s}X.md', '{s}.md.md')

    def folder(self, files):
        d = tempfile.mkdtemp(prefix='series-')
        self.addCleanup(shutil.rmtree, d, True)
        for name, text in files.items():
            with open(os.path.join(d, name), 'w') as f:
                f.write(text)
        return d

    def both(self):
        return (('review', G.latest_review_ok, self.REV_OK, self.REV_NO),
                ('adversary', G.latest_adversary_ok, self.ADV_CLEAR, self.ADV_BLOCK))

    def test_a_dated_clear_adversary_report_does_not_outrank_the_newest_numbered_blocking_one(self):
        d = self.folder({'adversary.md': self.ADV_BLOCK, 'adversary2.md': self.ADV_BLOCK, 'adversary20261204.md': self.ADV_CLEAR})
        ok, why = G.latest_adversary_ok(d, SHA)
        self.assertFalse(ok, why)
        self.assertIn('adversary20261204.md not in the series adversary.md, adversary2.md', why)

    def test_a_dated_approve_review_does_not_outrank_the_newest_numbered_changes_one(self):
        d = self.folder({'review.md': self.REV_NO, 'review2.md': self.REV_NO, 'review20261204.md': self.REV_OK})
        ok, why = G.latest_review_ok(d, SHA)
        self.assertFalse(ok, why)
        self.assertIn('review20261204.md not in the series review.md, review2.md', why)

    def test_a_report_named_outside_the_series_is_refused_beside_the_series_and_alone(self):
        for stem, read, good, bad in self.both():
            for pattern in self.OFF:
                name = pattern.format(s=stem)
                for files in ({f'{stem}.md': bad, f'{stem}2.md': bad, name: good},   # beside a series that blocks
                              {f'{stem}.md': good, f'{stem}2.md': good, name: good},  # beside a series that is clear
                              {name: good}):                                          # alone
                    with self.subTest(name=name, files=sorted(files)):
                        ok, why = read(self.folder(files), SHA)
                        self.assertFalse(ok, why)
                        self.assertIn(f'{name} not in the series {stem}.md, {stem}2.md', why)

    def test_a_gap_in_the_series_is_refused(self):
        for stem, read, good, bad in self.both():
            for files, named in (({f'{stem}.md': bad, f'{stem}3.md': good}, f'{stem}3.md'),
                                 ({f'{stem}2.md': good}, f'{stem}2.md'),
                                 ({f'{stem}.md': bad, f'{stem}2.md': bad, f'{stem}4.md': good}, f'{stem}4.md')):
                with self.subTest(files=sorted(files)):
                    ok, why = read(self.folder(files), SHA)
                    self.assertFalse(ok, why)
                    self.assertIn(f'{named} not in the series', why)

    def test_control_the_highest_number_of_a_full_series_decides(self):
        for stem, read, good, bad in self.both():
            with self.subTest(stem=stem):
                series = lambda n, t: {f'{stem}.md': t, **{f'{stem}{k}.md': t for k in range(2, n + 1)}}
                self.assertTrue(read(self.folder({**series(1, bad), f'{stem}2.md': good}), SHA)[0])
                self.assertFalse(read(self.folder({**series(1, good), f'{stem}2.md': bad}), SHA)[0])
                self.assertTrue(read(self.folder({**series(9, bad), f'{stem}10.md': good}), SHA)[0])   # by number
                self.assertFalse(read(self.folder({**series(9, good), f'{stem}10.md': bad}), SHA)[0])
                self.assertTrue(read(self.folder({f'{stem}.md': good, f'{stem}.txt': bad, 'NOTES.md': 'x'}), SHA)[0])

    def test_no_report_at_all_is_still_its_own_refusal(self):
        self.assertEqual(G.latest_review_ok(self.folder({}), SHA), (False, 'no review*.md'))
        self.assertFalse(G.latest_adversary_ok(self.folder({}), SHA)[0])
        self.assertEqual(G.report_series(self.folder({}), 'review'), ([], ''))


MD_BASE = """# User Stories
## Epic A
### US-01 · First
- AC1: one
- AC2: two
### US-02 · Second
- AC1: alpha
"""


class Stories(unittest.TestCase):
    def test_dropped_story(self):
        self.assertEqual(G.dropped_stories(MD_BASE, MD_BASE.replace('### US-02 · Second\n- AC1: alpha\n', '')), ['US-02'])
        self.assertEqual(G.dropped_stories(MD_BASE, MD_BASE), [])

    def test_ac_collisions(self):
        main = MD_BASE.replace('- AC2: two\n', '- AC2: two\n- AC3: main took three\n')
        head_same_number = MD_BASE.replace('- AC2: two\n', '- AC2: two\n- AC3: our new criterion\n')
        c = G.ac_collisions(MD_BASE, main, head_same_number)
        self.assertEqual([(s, l) for s, l, _ in c], [('US-01', 'AC3')])
        head_next_free = MD_BASE.replace('- AC2: two\n', '- AC2: two\n- AC4: our new criterion\n')
        self.assertEqual(G.ac_collisions(MD_BASE, main, head_next_free), [])
        merged_dup = main.replace('- AC3: main took three\n', '- AC3: main took three\n- AC3: our new criterion\n')
        self.assertEqual([(s, l) for s, l, _ in G.ac_collisions(MD_BASE, main, merged_dup)], [('US-01', 'AC3')])
        amended = MD_BASE.replace('- AC2: two', '- AC2: two, amended')       # an existing AC edited: not a new number
        self.assertEqual(G.ac_collisions(MD_BASE, main, amended), [])
        self.assertEqual(G.ac_collisions(MD_BASE, MD_BASE, MD_BASE.replace('- AC1: alpha', '- AC1a: alpha a\n- AC1: alpha')), [])
        reuse_base_label = MD_BASE.replace('- AC2: two\n', '- AC2: two\n- AC2: our new criterion\n')
        self.assertEqual([(s, l) for s, l, _ in G.ac_collisions(MD_BASE, MD_BASE, reuse_base_label)], [('US-01', 'AC2')])
        base_dup = MD_BASE.replace('- AC2: two\n', '- AC2: two\n- AC2: old duplicate on main\n')
        self.assertEqual(G.ac_collisions(base_dup, base_dup, base_dup.replace('old duplicate', 'old duplicate, amended')), [])


def git(cwd, *a):
    return sp.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@unittest.skipUnless(os.path.isdir(G.REPO), 'needs a roadmap clone at $ROOT/repo')
class SecretHelper(unittest.TestCase):
    """End to end through node + the roadmap repo's own rules at upstream/main."""
    REPO = G.REPO

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); w = self.w = self.tmp.name
        git(w, 'init', '-q', '-b', 'main')
        os.makedirs(f'{w}/tools')
        for f in ('tools/secret-rules.mjs', 'tools/merge-batch.mjs'):
            open(f'{w}/{f}', 'w').write(sp.run(['git', 'show', f'upstream/main:{f}'], cwd=self.REPO, capture_output=True, text=True, check=True).stdout)
        git(w, 'add', '.'); git(w, 'commit', '-q', '-m', 'base'); self.base = git(w, 'rev-parse', 'HEAD')
        git(w, 'checkout', '-q', '-b', 'fix')

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self, text):
        open(f'{self.w}/fixture.test.ts', 'a').write(text + '\n')
        git(self.w, 'add', '.'); git(self.w, 'commit', '-q', '-m', 'c')
        return git(self.w, 'rev-parse', 'HEAD')

    def test_clean_plain_fixture(self):
        h = self.commit("const token = 'test-token-good';")
        self.assertIn('secret check ok', G.secret_check(self.w, h, base=self.base))

    def test_github_token_shape_blocks(self):
        h = self.commit("const token = '" + 'gh' + 'p_' + 'Zq7Wm3Kx' * 4 + 'Pt9R' + "';")
        with self.assertRaises(G.GateError) as e:
            G.secret_check(self.w, h, base=self.base)
        self.assertIn('fixture.test.ts:1 github_token', str(e.exception))

    def test_generic_key_shape_blocks(self):
        h = self.commit("const cfg = { apiKey: 'Q8z" + "1vR4xT9mK2pL7' };")
        with self.assertRaises(G.GateError) as e:
            G.secret_check(self.w, h, base=self.base)
        self.assertIn('generic-api-key', str(e.exception))

    def test_unknown_head_fails_closed(self):
        with self.assertRaises(G.GateError) as e:
            G.secret_check(self.w, 'f' * 40, base=self.base)
        self.assertIn('could not run', str(e.exception))

    TOKEN = 'gh' + 'p_' + 'Zq7Wm3Kx' * 4 + 'Pt9R'     # assembled at run time

    def blocked(self, h):
        with self.assertRaises(G.GateError) as e:
            G.secret_check(self.w, h, base=self.base)
        return str(e.exception)

    def set_config(self, config):
        """Set these repository settings, and only these: the ones a previous subtest set are removed first."""
        for section in ('diff', 'diff.hide'):
            sp.run(['git', 'config', '--remove-section', section], cwd=self.w, capture_output=True)
        sp.run(['git', 'config', '--unset', 'core.bigFileThreshold'], cwd=self.w, capture_output=True)
        if os.path.exists(f'{self.w}/.git/info/attributes'):
            os.remove(f'{self.w}/.git/info/attributes')
        for k, v in config:
            git(self.w, 'config', k, v)

    def test_every_added_line_is_read_as_text(self):
        """A file git would show as binary (by its attributes in the branch or in the repository, a textconv driver,
        its size or a NUL byte) is read line by line all the same, and an external diff program the repository names
        is not used (self-run R20261204-3 D-30)."""
        cases = (({'.gitattributes': '*.ts binary\n'}, (), 1), ({'.gitattributes': '* -diff\n'}, (), 1),
                 ({'.git/info/attributes': '*.ts binary\n'}, (), 1), ({}, (('core.bigFileThreshold', '1'),), 1),
                 ({'.gitattributes': '* diff=hide\n'}, (('diff.hide.textconv', 'true'),), 1),
                 ({}, (('diff.external', 'true'),), 1), ({'.gitattributes': '* diff=hide\n'}, (('diff.hide.command', 'true'),), 1),
                 ({}, (), 1), ({'fixture.test.ts': b'\x00\x01\n'}, (), 2))
        for files, config, line in cases:
            with self.subTest(files=files, config=config):
                git(self.w, 'checkout', '-q', '-B', 'fix', self.base)
                self.set_config(config)
                for f, body in files.items():
                    open(f'{self.w}/{f}', 'wb').write(body if isinstance(body, bytes) else body.encode())
                h = self.commit(f"const t = '{self.TOKEN}';")
                self.assertIn(f'fixture.test.ts:{line} github_token', self.blocked(h))

    def test_line_and_path_are_told_whatever_the_diff_settings(self):
        """Context lines between hunks and the repository's path prefixes do not move the line or the path a hit
        names."""
        open(f'{self.w}/fixture.test.ts', 'w').write('one\ntwo\nthree\nfour\nfive\n')
        git(self.w, 'add', '.'); git(self.w, 'commit', '-q', '-m', 'base2'); b = git(self.w, 'rev-parse', 'HEAD')
        open(f'{self.w}/fixture.test.ts', 'w').write(f"one\nTWO\nthree\nfour\nconst t = '{self.TOKEN}';\n")
        git(self.w, 'add', '.'); git(self.w, 'commit', '-q', '-m', 'c'); h = git(self.w, 'rev-parse', 'HEAD')
        for config in ((('diff.interHunkContext', '5'),), (('diff.srcPrefix', 'p/'), ('diff.dstPrefix', 'q/')),
                       (('diff.noprefix', 'true'),), ()):
            with self.subTest(config=config):
                self.set_config(config)
                with self.assertRaises(G.GateError) as e:
                    G.secret_check(self.w, h, base=b)
                self.assertRegex(str(e.exception), r'(?m)^fixture\.test\.ts:5 github_token$')


# Stand-in rules for secret_check.mjs: a PATTERNS list and a GENERIC..secretShapes block in the layout the helper cuts
# out of tools/merge-batch.mjs. The token pattern is assembled at run time, so these files hold no token-shaped text.
STAND_IN_RULES = "export const PATTERNS = [['github_token', new RegExp('g' + 'h[pousr]_[A-Za-z0-9]{36,}')]];\n"
FLAG_ALL_RULES = "export const PATTERNS = [['github_token', /./]];\n"
STAND_IN_SHAPES = """// stand-in
const GENERIC = null;
const SHAPES = PATTERNS;
function secretShapes(diff) {
  const hits = [];
  let file = '';
  let n = 0;
  for (const line of diff.split('\\n')) {
    if (line.startsWith('+++ b/')) { file = line.slice(6); continue; }
    const m = /^@@ -\\S+ \\+(\\d+)/.exec(line);
    if (m) { n = Number(m[1]); continue; }
    if (line.startsWith('+')) {
      for (const [name, rx] of SHAPES) if (rx.test(line.slice(1))) hits.push(`${file}:${n} ${name}`);
      n += 1;
    }
  }
  return hits;
}
main();
"""


class SecretHelperStandIn(unittest.TestCase):
    """2026-12-06 (self-run R20261205-4 D-33): secret_check.mjs with stand-in rules at the base, so no roadmap clone is
    needed. Its canaries stop the scan with exit 3 when the rules do not tell a token shape from a plain string, and
    base and head reach git only as plain names, never an option or a range (exit 2 and the usage line)."""
    SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'secret_check.mjs')

    def setUp(self):
        self.env = dict(os.environ, PATH=G.NODE_BIN + ':' + os.environ.get('PATH', ''))
        if not shutil.which('node', path=self.env['PATH']):
            self.skipTest('needs node')
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.w = self.tmp.name
        git(self.w, 'init', '-q', '-b', 'main')

    def write(self, name, text):
        os.makedirs(os.path.dirname(f'{self.w}/{name}'), exist_ok=True)
        with open(f'{self.w}/{name}', 'w') as f:
            f.write(text)

    def base_with(self, rules, shapes=STAND_IN_SHAPES):
        self.write('tools/secret-rules.mjs', rules)
        self.write('tools/merge-batch.mjs', shapes)
        git(self.w, 'add', '.'); git(self.w, 'commit', '-q', '-m', 'base')
        base = git(self.w, 'rev-parse', 'HEAD')
        self.write('fixture.test.ts', "const token = 'test-token-good';\n")
        git(self.w, 'add', '.'); git(self.w, 'commit', '-q', '-m', 'c')
        return base, git(self.w, 'rev-parse', 'HEAD')

    def node(self, *args):
        r = sp.run(['node', self.SCRIPT, self.w, *args], capture_output=True, text=True, env=self.env)
        return r.returncode, r.stdout + r.stderr

    def test_rules_that_flag_a_plain_string_stop_the_scan_as_broken(self):
        base, head = self.base_with(FLAG_ALL_RULES)
        self.assertEqual(self.node(base, head), (3, 'canary: a plain test string was flagged; rules broken\n'))
        with self.assertRaises(G.GateError) as e:
            G.secret_check(self.w, head, base=base)
        self.assertIn('secret check could not run (rc=3)', str(e.exception))

    def test_rules_that_miss_a_token_shape_stop_the_scan_as_broken(self):
        base, head = self.base_with("export const PATTERNS = [['github_token', /(?!)/]];\n")
        self.assertEqual(self.node(base, head), (3, 'canary: a github_token shape was not caught; rules broken\n'))

    def test_rules_without_the_shapes_block_stop_the_scan_as_not_loadable(self):
        base, head = self.base_with(STAND_IN_RULES, shapes='function main() {}\nmain();\n')
        rc, out = self.node(base, head)
        self.assertEqual(rc, 3, out)
        self.assertIn('secret rules not loadable', out)

    def test_control_rules_that_flag_only_a_token_shape_pass_a_plain_line(self):
        base, head = self.base_with(STAND_IN_RULES)
        rc, out = self.node(base, head)
        self.assertEqual(rc, 0, out)
        self.assertIn('secret check ok', out)
        self.assertIn('secret check ok', G.secret_check(self.w, head, base=base))

    def test_a_revision_range_or_an_option_is_refused_as_base_or_head(self):
        base, head = self.base_with(STAND_IN_RULES)
        usage = 'usage: node secret_check.mjs <worktree> <base-ref> <head-sha>\n'
        for b, h in ((f'{base}..{head}', head), (base, f'{base}..{head}'), (f'{base}...{head}', head),
                     ('main..main', head), (base, '--output=x'), ('-x', head), ('a=b', head), (base, 'a=b')):
            with self.subTest(base=b, head=h):
                self.assertEqual(self.node(b, h), (2, usage))


# ---------- 2026-11-04b: shard completeness, CI-INCOMPLETE, log parsing, triage, masking ----------
FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures')
CI_YML_SAMPLE = """name: CI
on:
  pull_request:
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - run: npm ci
  unit:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        shard: [1, 2, 3, 4, 5, 6]
    steps:
      - run: npm run test:all -- --shard=${{ matrix.shard }}/6
  test:
    if: always()
    needs: [checks, unit]
    runs-on: ubuntu-latest
    steps:
      - name: Every check and every test shard passed
        run: true
"""
SUITE = 112500617477


def crs_suite(names, suite=SUITE, **kw):
    out = []
    for k, n in enumerate(names):
        c = cr(n, i=200 + k, **kw); c['check_suite'] = {'id': suite}; out.append(c)
    return out


def ci_wr(**kw):
    w = wr('CI', i=100, **kw); w['check_suite_id'] = SUITE; w['created_at'] = '2026-11-04T05:00:00Z'; return w


class Shards(unittest.TestCase):
    JOBS = list(G.FALLBACK_CI_JOBS)

    def test_parse_ci_yml(self):
        self.assertEqual(G.parse_ci_jobs(CI_YML_SAMPLE), (self.JOBS, 'test'))
        block_needs = CI_YML_SAMPLE.replace('    needs: [checks, unit]\n', '    needs:\n      - checks\n      - unit\n')
        self.assertEqual(G.parse_ci_jobs(block_needs), (self.JOBS, 'test'))
        named = CI_YML_SAMPLE.replace('  unit:\n    runs-on', '  unit:\n    name: shard\n    runs-on')
        self.assertIn('shard (6)', G.parse_ci_jobs(named)[0])
        two_dims = CI_YML_SAMPLE.replace('        shard: [1, 2, 3, 4, 5, 6]\n', '        shard: [1, 2]\n        os: [a, b]\n')
        self.assertIsNone(G.parse_ci_jobs(two_dims))
        self.assertIsNone(G.parse_ci_jobs('name: x\n'))

    # 2026-11-12: main's ci.yml added a second matrix dimension whose values come from an expression
    # (tz: ${{ fromJSON(...) }}; PRs run UTC only, pushes add Los Angeles). GitHub names those jobs
    # `unit (1, UTC)`. The reader used to give up on two dimensions and fall back to `unit (1)`, which
    # never appears, so every green head read as CI-INCOMPLETE and its body/title was never applied.
    EXPR_DIM = CI_YML_SAMPLE.replace(
        '        shard: [1, 2, 3, 4, 5, 6]\n',
        '        shard: [1, 2, 3, 4, 5, 6]\n'
        '        # PRs run in UTC only\n'
        "        tz: ${{ fromJSON(github.event_name == 'pull_request' && '[\"UTC\"]' || '[\"UTC\", \"LA\"]') }}\n")
    EXPR_JOBS = ['checks'] + [f'unit ({k}, *)' for k in range(1, 7)] + ['test']

    def test_parse_ci_yml_expression_dimension_is_a_wildcard(self):
        self.assertEqual(G.parse_ci_jobs(self.EXPR_DIM), (self.EXPR_JOBS, 'test'))
        expr_first = self.EXPR_DIM.replace('        shard: [1, 2, 3, 4, 5, 6]\n', '').replace(
            '        tz:', '        shard: [1, 2]\n        tz:')  # literal dim still first
        self.assertEqual(G.parse_ci_jobs(expr_first)[0][1:3], ['unit (1, *)', 'unit (2, *)'])
        only_expr = self.EXPR_DIM.replace('        shard: [1, 2, 3, 4, 5, 6]\n', '')
        self.assertIsNone(G.parse_ci_jobs(only_expr))  # no literal dimension: nothing to count shards by

    # 2026-12-01: main's ci.yml gained `flake-watch`, a job that needs `test` and is skipped on pull requests.
    # The reader used to want the aggregate to need every other job, found none, and the caller fell back to
    # the 2026-11-04 job list (`unit (1)`), which never appears: every green head read as still pending.
    LATE = EXPR_DIM + ('  flake-watch:\n    needs: [test]\n    continue-on-error: true\n'
                       "    if: github.ref == 'refs/heads/main'\n    runs-on: ubuntu-latest\n")

    def test_a_job_after_the_aggregate_is_not_required_and_does_not_hide_it(self):
        self.assertEqual(G.parse_ci_jobs(self.LATE), (self.EXPR_JOBS, 'test'))
        two_late = self.LATE + '  notify:\n    needs: flake-watch\n    runs-on: ubuntu-latest\n'
        self.assertEqual(G.parse_ci_jobs(two_late), (self.EXPR_JOBS, 'test'))

    def test_a_late_job_skipped_on_a_pull_request_leaves_the_head_green(self):
        names = self.EXPR_JOBS and G.parse_ci_jobs(self.LATE)[0]
        utc = ['checks'] + [f'unit ({k}, UTC)' for k in range(1, 7)] + ['test']
        crs = crs_suite(utc + ['flake-watch']); crs[-1]['conclusion'] = 'skipped'
        self.assertEqual(G.classify_ci(crs, [ci_wr()], [], required_jobs=names)[0], 'green')
        crs[-1]['conclusion'] = 'failure'   # a late job that fails still turns the head red
        self.assertEqual(G.classify_ci(crs, [ci_wr()], [], required_jobs=names)[0], 'red')

    def test_no_aggregate_when_no_job_gathers_the_others(self):
        side = self.EXPR_DIM.replace('    needs: [checks, unit]\n', '    needs: [checks]\n')
        self.assertIsNone(G.parse_ci_jobs(side)[1])            # `test` no longer needs `unit`
        first_only = 'jobs:\n  a:\n    runs-on: x\n  b:\n    needs: a\n    runs-on: x\n'
        self.assertEqual(G.parse_ci_jobs(first_only), (['a', 'b'], 'b'))   # a job with no needs is never it

    def test_wildcard_jobs_green_on_utc_only_and_on_two_zones(self):
        utc = ['checks'] + [f'unit ({k}, UTC)' for k in range(1, 7)] + ['test']
        self.assertEqual(G.classify_ci(crs_suite(utc), [ci_wr()], [], required_jobs=self.EXPR_JOBS)[0], 'green')
        two = utc + [f'unit ({k}, America/Los_Angeles)' for k in range(1, 7)]
        self.assertEqual(G.classify_ci(crs_suite(two), [ci_wr()], [], required_jobs=self.EXPR_JOBS)[0], 'green')

    def test_wildcard_shard_missing_is_pending_and_skipped_is_incomplete(self):
        utc = ['checks'] + [f'unit ({k}, UTC)' for k in range(1, 7)] + ['test']
        v, d = G.classify_ci(crs_suite([n for n in utc if n != 'unit (4, UTC)']), [ci_wr()], [], required_jobs=self.EXPR_JOBS)
        self.assertEqual(v, 'pending'); self.assertEqual(d['missing_jobs'], ['unit (4, *)'])
        crs = crs_suite(utc + ['unit (4, LA)']); crs[-1]['conclusion'] = 'skipped'
        v, d = G.classify_ci(crs, [ci_wr()], [], required_jobs=self.EXPR_JOBS)
        self.assertEqual(v, 'incomplete'); self.assertEqual(d['not_success'], ['unit (4, LA)=skipped'])
        # a wildcard never matches across a comma or bracket: `unit (14, UTC)` is not shard 1
        near = [n for n in utc if n != 'unit (1, UTC)'] + ['unit (14, UTC)']
        self.assertEqual(G.classify_ci(crs_suite(near), [ci_wr()], [], required_jobs=self.EXPR_JOBS)[1]['missing_jobs'], ['unit (1, *)'])

    def test_required_jobs_from_upstream_main_and_fallback(self):
        names, agg, src = G.ci_required_jobs()
        self.assertTrue(src.startswith('upstream/main:'), src)
        self.assertEqual(agg, 'test')
        self.assertTrue({f'unit ({k}, *)' for k in range(1, 7)} <= set(names), names)
        self.assertEqual(G.ci_required_jobs(repo=tempfile.gettempdir()), (self.JOBS, 'test', 'fallback'))

    def test_all_present_is_green(self):
        v, d = G.classify_ci(crs_suite(self.JOBS + ['review']), [ci_wr()], [], required_jobs=self.JOBS)
        self.assertEqual(v, 'green'); self.assertEqual(d['required_jobs'], self.JOBS)

    def test_one_shard_missing_is_pending(self):
        v, d = G.classify_ci(crs_suite([n for n in self.JOBS if n != 'unit (4)']), [ci_wr()], [], required_jobs=self.JOBS)
        self.assertEqual(v, 'pending'); self.assertEqual(d['missing_jobs'], ['unit (4)'])

    def test_aggregate_missing_is_pending(self):
        v, d = G.classify_ci(crs_suite(self.JOBS[:-1]), [ci_wr()], [], required_jobs=self.JOBS)
        self.assertEqual(v, 'pending'); self.assertEqual(d['missing_jobs'], ['test'])

    def test_shard_from_another_workflow_does_not_count(self):
        crs = crs_suite(self.JOBS[:-1]) + crs_suite(['test'], suite=999)
        self.assertEqual(G.classify_ci(crs, [ci_wr()], [], required_jobs=self.JOBS)[1]['missing_jobs'], ['test'])

    def test_skipped_required_job_is_incomplete_not_green(self):
        crs = crs_suite(self.JOBS[:-1]) + crs_suite(['test'], conclusion='skipped')
        crs[-1]['id'] = 999
        v, d = G.classify_ci(crs, [ci_wr()], [], required_jobs=self.JOBS)
        self.assertEqual(v, 'incomplete'); self.assertEqual(d['not_success'], ['test=skipped'])

    def test_failed_shard_is_red_with_attempt(self):
        crs = crs_suite(self.JOBS); crs[3]['conclusion'] = 'failure'
        v, d = G.classify_ci(crs, [ci_wr(attempt=2)], [], required_jobs=self.JOBS)
        self.assertEqual(v, 'red'); self.assertEqual(d['ci_attempt'], 2); self.assertEqual(d['failed'][0]['name'], 'unit (3)')

    def test_missing_jobs_past_timeout_write_incomplete(self):
        with tempfile.TemporaryDirectory() as d:
            led = os.path.join(d, 'ci.jsonl')
            v, det = G.classify_ci(crs_suite(self.JOBS[:-2]), [ci_wr()], [], required_jobs=self.JOBS)
            t_ci = 1793768400  # 2026-11-04T05:00:00Z
            self.assertEqual(G.write_ci_result(d, SHA, v, det, led, pushed_at=t_ci - 60, now=lambda: t_ci + 600), 'pending')
            self.assertTrue(os.path.exists(os.path.join(d, 'CI-PENDING')))
            self.assertEqual(G.write_ci_result(d, SHA, v, det, led, pushed_at=t_ci - 60, now=lambda: t_ci + G.CI_TIMEOUT_S + 1), 'incomplete')
            txt = open(os.path.join(d, 'CI-INCOMPLETE.md')).read()
            self.assertIn("missing_jobs: ['unit (6)', 'test']", txt); self.assertEqual(G.ci_state(d, SHA), 'incomplete')
            self.assertFalse(os.path.exists(os.path.join(d, 'CI-PENDING')))
            # a re-run that started later restarts the clock
            det2 = dict(det, ci_created_at='2026-11-04T06:00:00Z')
            self.assertEqual(G.write_ci_result(d, OTHER, 'pending', det2, led, pushed_at=t_ci, now=lambda: t_ci + G.CI_TIMEOUT_S + 1), 'pending')


def ts(lines, t='2026-11-04T05:01:02.1234567Z '):
    return '\n'.join(t + l for l in lines.splitlines())


VITEST_ANNOT = ts("""\x1b[31m ❯ widget-src/x/a.test.ts  (2 tests | 1 failed) 191ms\x1b[39m
   ❯ widget-src/x/a.test.ts > switch retry > keeps the device copy
     → expected 1 to be 2 // Object.is equality
⎯⎯⎯⎯⎯⎯ Failed Suites 1 ⎯⎯⎯⎯⎯⎯⎯
 FAIL  widget-src/x/b.test.ts [ widget-src/x/b.test.ts ]
Error: Failed to load url ./missing-module
::error file=/home/runner/work/roadmap/roadmap/widget-src/x/a.test.ts,title=widget-src/x/a.test.ts > switch retry > keeps the device copy,line=2,column=49::AssertionError: expected 1 to be 2%0A
⎯⎯⎯⎯⎯⎯⎯ Failed Tests 1 ⎯⎯⎯⎯⎯⎯⎯
 FAIL  widget-src/x/a.test.ts > switch retry > keeps the device copy
AssertionError: expected 1 to be 2 // Object.is equality
 Test Files  2 failed (2)
      Tests  1 failed | 1 passed (2)
##[error]Process completed with exit code 1.""")


class LogParse(unittest.TestCase):
    def test_real_ci_unit_log(self):
        log = open(os.path.join(FIX, 'ci-log-unit-failure.txt')).read()
        self.assertEqual(G.parse_vitest_failures(log), [('app/lib/chat-question-scrub.server.test.ts',
                         'scrubQuestion \u2014 US-15 AC44 the model pass > US-15 AC44a: skips a placeholder that stands for a lab value as an age')])
        ex = G.test_excerpt(log)
        self.assertTrue(ex.startswith('⎯') and 'AssertionError' in ex and 'Tests  1 failed' in ex, ex)
        self.assertNotRegex(ex, r'\d{4}-\d\d-\d\dT')

    def test_annotations_suites_and_ansi(self):
        got = G.parse_vitest_failures(VITEST_ANNOT)
        self.assertEqual(got, [('widget-src/x/b.test.ts', '(suite failed to load)'), ('widget-src/x/a.test.ts', 'switch retry > keeps the device copy')])

    def test_passing_log_has_no_failures(self):
        self.assertEqual(G.parse_vitest_failures(ts(' ✓ app/lib/x.test.ts (3 tests) 5ms\n Test Files  1 passed (1)\n')), [])

    def test_gitleaks_step_excerpt(self):
        log = open(os.path.join(FIX, 'ci-log-gitleaks-failure.txt')).read()
        self.assertEqual(G.parse_vitest_failures(log), [])
        ex = G.failing_step_excerpt(log)
        self.assertTrue(ex.startswith('##[group]Run set -euo pipefail'), ex[:80])
        self.assertIn('leaks found: 1', ex); self.assertIn('##[error]Process completed with exit code 1.', ex)

    def test_mask_secrets(self):
        tok = 'gh' + 'p_' + 'Zq7Wm3Kx' * 4 + 'Pt9R'
        s = G.mask_secrets(f'token {tok} and Authorization: Bearer abcDEF123456789xyz head {SHA} file widget-src/x/a.test.ts '
                           'aws ' + 'AKIA' + 'ABCDEFGHIJKLMNOP' + ' rand Qm9vYmFyQmF6UXV4MTIzNDU2Nzg5MGFiY2RlZg9Zz')
        self.assertNotIn(tok, s); self.assertNotIn('abcDEF123456789xyz', s); self.assertNotIn('AKIA' + 'ABCDEFGHIJKLMNOP', s)
        self.assertNotIn('Qm9vYmFyQmF6UXV4MTIzNDU2Nzg5MGFiY2RlZg9Zz', s)
        self.assertIn(SHA, s); self.assertIn('widget-src/x/a.test.ts', s)
        self.assertEqual(G.mask_secrets('expected 1 to be 2 // Object.is equality'), 'expected 1 to be 2 // Object.is equality')


    def test_a_value_after_a_secret_key_word_is_masked_unless_a_sha_a_mask_or_a_placeholder(self):
        """A value after a secret key word is masked unless it is a commit sha, already masked, or, after : or =,
        one placeholder word; with only a space after the key word one plain lower-case word stays as prose
        (self-run R20261204-2 D-42). Synthetic values, assembled here."""
        words = '-'.join(('violet', 'harbor', 'ladder', 'pencil'))
        under = '_'.join(('violet', 'harbor', 'ladder'))
        for text, value in ((f'password={words}', words), (f'api_key: {words}', words), (f'token "{words}"', words),
                            (f'secret {words}', words), (f'Bearer {words}', words), (f'Authorization: Bearer {words}', words),
                            ('password=sunflowerfield', 'sunflowerfield'), ("client_secret='sunflowerfield'", 'sunflowerfield'),
                            ('Bearer sunflowerfield', 'sunflowerfield'), (f'access_key={under}', under),
                            ('password=Zq7Wm3Kx9', 'Zq7Wm3Kx9'), ('api_key=abc1234', 'abc1234'), ('token=Zq7Wm3K', 'Zq7Wm3K')):
            with self.subTest(text=text):
                out = G.mask_secrets(text)
                self.assertNotIn(value, out)
                self.assertIn('***', out)

    # Short token shapes with no key word before them: each is masked by its own row of the mask list, as mask_secrets'
    # docstring names them (2026-12-06, self-run R20261205-4 D-34). Assembled at run time, so this file holds no such text.
    SHAPES = (('github token', 'gh' + 'p_' + 'Zq7Wm3Kx' * 2 + 'Pt9R'),
              ('github pat', 'github' + '_pat_' + 'Zq7Wm3Kx' * 2 + 'Pt9R'),
              ('sk key', 'sk' + '-' + 'Zq7Wm3Kx' * 2),
              ('aws key id', 'AK' + 'IA' + 'ZQ7WM3KXPT9RAB12'),
              ('slack token', 'xo' + 'xb-' + '1234-Zq7Wm3Kx'),
              ('jwt', 'ey' + 'J' + 'Zq7Wm3Kx' + '.' + 'Pt9RAb12' + '.' + 'Cd34Ef56'),
              ('private key', '-----BEGIN RSA ' + 'PRIVATE KEY-----\nMIIBOgIBAAJBAK\n-----END RSA ' + 'PRIVATE KEY-----'))

    def test_each_token_shape_is_masked_with_no_key_word_before_it(self):
        for name, value in self.SHAPES:
            with self.subTest(name=name):
                out = G.mask_secrets(f'step output: {value} end')
                self.assertEqual(out, 'step output: *** end')

    def test_control_text_beside_a_masked_shape_stays(self):
        self.assertEqual(G.mask_secrets(f'step output: {SHA} end'), f'step output: {SHA} end')

    def test_control_shas_masks_placeholders_and_prose_after_a_key_word_stay(self):
        for text in ('password: required', 'token: undefined', 'api_key=missing', 'secret: redacted',
                     'Authorization: required', f'token {SHA}', 'password=********', 'token mismatch in the header',
                     'the secret scanning step', 'password protected archive', 'expected 1 to be 2'):
            with self.subTest(text=text):
                self.assertEqual(G.mask_secrets(text), text)

    def assert_masked(self, rows):
        for text, value in rows:
            with self.subTest(text=text):
                out = G.mask_secrets(text)
                self.assertNotIn(value, out)
                self.assertIn('***', out)

    def test_a_key_word_that_ends_a_name_joined_by_underscore_or_hyphen_is_a_key(self):
        """GITHUB_TOKEN, DB_PASSWORD, x-api-key: the key word is the last part of a name joined by _ or -
        (review repair of self-run R20261204-2 D-42). Synthetic values, assembled here."""
        val = ''.join(('Lm4', 'Rt8', 'Vx2', 'Np6'))
        self.assert_masked([(f'GITHUB_TOKEN={val}', val), (f'DB_PASSWORD={val}', val), (f'NPM_AUTH_TOKEN: {val}', val),
                            (f'export MY_APP_SECRET="{val}"', val), (f'x-api-key: {val}', val), (f'--password={val}', val),
                            (f'db.admin_password = {val}', val), (f'"SERVICE_CLIENT_SECRET": "{val}"', val)])

    def test_a_quoted_value_is_masked_whole_up_to_its_closing_quote(self):
        """A quoted value is masked whole, spaces and the other quote included, up to its closing quote or the end of
        the line (review repair of self-run R20261204-2 D-42). Synthetic values, assembled here."""
        phrase = ' '.join(('correct', 'horse', 'battery', 'staple'))
        self.assert_masked([(f'password="{phrase}"', 'horse battery'), (f"token: '{phrase}'", 'horse battery'),
                            (f'{{"password": "{phrase}"}}', 'horse battery'), (f'secret = "{phrase}', 'horse battery'),
                            (f'password="it\'s {phrase}"', 'horse battery'), (f'password="a\\" {phrase}"', 'horse battery'),
                            (f'DB_PASSWORD="{phrase}" next', 'horse battery')])
        self.assertEqual(G.mask_secrets(f'password="{phrase}" next'), 'password="***" next')

    def test_a_short_value_is_masked_after_a_colon_as_after_an_equals_sign(self):
        """There is no shortest value: after : or = a value of any length is masked unless it is a placeholder word
        (review repair of self-run R20261204-2 D-42). Synthetic values, assembled here."""
        short = 'hun' + 'ter2'
        self.assert_masked([(f'password: {short}', short), (f'password={short}', short), (f'token: {short}', short),
                            ('secret = x9', 'x9'), ('api_key: ab', ': ab'), (f'password {short}', short),
                            (f'Authorization: Basic {short}', short), (f'Authorization: token {short}', short),
                            (f'GITHUB_TOKEN: {short}', short), (f'api_key={SHA}', SHA), (f'token: "{SHA[:32]}"', SHA[:32])])

    @staticmethod
    def key_body(n, width=64):
        """n synthetic base64-like lines, the same on every run (no real key)."""
        import random
        rnd, a = random.Random(20261205), 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
        return [''.join(rnd.choice(a) for _ in range(width)) for _ in range(n)]

    def test_a_step_excerpt_is_masked_before_it_is_cut(self):
        """The whole log is masked before the excerpt picks its lines: a secret whose first line is dropped from the
        excerpt is masked in the lines that are kept (self-run R20261204-3 D-31). Synthetic values."""
        body = self.key_body(30)
        b, e = '-----BEGIN RSA ' + 'PRIVATE KEY-----', '-----END RSA ' + 'PRIVATE KEY-----'
        head = ['##[group]Run npm test'] + [f'step line {i}' for i in range(10)]
        err = ['##[error]Process completed with exit code 1.']
        val = ''.join(('Lm4', 'Rt8', 'Vx2', 'Np6'))
        for name, log, gone in (('key with its end', head + [b] + body + [e] + err, body),
                                ('key without its end', head + [b] + body + err, body),
                                ('value on the line after its key', head + [f'filler {i}' for i in range(40)] +
                                 ['DEPLOY_TOKEN:', f'  {val}'] + [f'after {i}' for i in range(29)] + err, [val])):
            with self.subTest(name):
                ex = G.failing_step_excerpt('\n'.join(log), 40)
                self.assertEqual([x for x in gone if x in ex], [])
                self.assertIn('***', ex)
                self.assertLessEqual(ex.count('\n') + 1, 40)
        ex = G.failing_step_excerpt('\n'.join(head + [b] + body[:2] + [e] + ['plain'] * 40 + err), 40)
        self.assertIn('##[group]Run npm test', ex); self.assertIn('##[error]Process completed', ex)

    def test_a_test_report_excerpt_is_masked_before_it_is_cut(self):
        body = self.key_body(30)
        log = (['⎯⎯ Failed Tests 1 ⎯⎯', ' FAIL  widget-src/x/a.test.ts > a case'] + [f'at line {i}' for i in range(60)] +
               ['-----BEGIN ' + 'PRIVATE KEY-----'] + body + ['      Tests  1 failed (1)'])
        ex = G.test_excerpt('\n'.join(log), 60)
        self.assertEqual([x for x in body if x in ex], [])
        self.assertIn('Failed Tests 1', ex)

    def test_a_check_output_and_a_test_name_are_masked_before_they_are_cut(self):
        """CI-RED.md keeps 1500 characters of a check's output and the outbox line 100 of a test name: each is masked
        first, so no part of a secret is left at the cut."""
        tok = 'gh' + 'p_' + 'Zq7Wm3Kx' * 4 + 'Pt9R'
        rnd = 'Qm9vYmFyQmF6UXV4MTIzNDU2Nzg5MGFiY2RlZg9Zz'
        for value in (tok, rnd):
            with self.subTest(value=value[:4]):
                det = {'failed': [{'name': 'ext', 'conclusion': 'failure', 'id': None, 'url': '',
                                   'output': 'x ' * 745 + value}], 'ci_attempt': 1}
                md = G.ci_red_md(SHA, det, [])
                self.assertNotIn(value[:8], md)
                plan = {'tests': [('unit (1)', 'a.test.ts', 'y' * 90 + ' ' + value)]}
                line = G.flaky_outbox_line(1, SHA, 1, plan)
                self.assertNotIn(value[:8], line)
                self.assertIn('***', line)

    def test_masking_a_long_log_takes_linear_time(self):
        """The whole log is masked now, not only the excerpt: long runs of the characters the rules repeat stay fast."""
        unit = 200_000
        for chunk in ('a_', 'A1', '-', 'token ', 'x' * 31 + ' ', 'password=', '"', '=' * 5, 'Ab1+'):
            with self.subTest(chunk=chunk[:9]):
                text = '##[group]Run x\n' + chunk * (unit // len(chunk)) + '\n##[error]e'
                t = time.monotonic()
                G.failing_step_excerpt(text)
                G.test_excerpt('Failed Tests 1\n' + text + '\n Tests 1 failed')
                self.assertLess(time.monotonic() - t, 2.0)

    def test_control_ordinary_text_around_a_key_word_stays(self):
        """Ordinary text is not masked: a key word inside a longer name or joined to a following word, a placeholder,
        an empty or boolean setting, a lower-case word after only a space, and punctuation after a key name."""
        for text in ('password-protected archive', 'token-based auth', 'password_hash column', 'max_tokens=1024',
                     'TOKEN_COUNT=12', 'GITHUB_TOKEN: required', 'DB_PASSWORD=********', f'GITHUB_TOKEN {SHA}',
                     'password: none', 'token: null', 'secret: false', 'api_key=empty', 'a bearer token is required',
                     'the "token" field is missing', 'token "missing"', 'password="required"', 'secrets.GITHUB_TOKEN }}',
                     'token is invalid', 'Authorization: Bearer required', 'the secret token is set'):
            with self.subTest(text=text):
                self.assertEqual(G.mask_secrets(text), text)



def failed(*names, conclusion='failure'):
    return [{'name': n, 'conclusion': conclusion, 'id': 300 + k, 'url': f'https://github.com/x/runs/{300 + k}', 'output': ''} for k, n in enumerate(names)]


class Triage(unittest.TestCase):
    UNIT_LOG = open(os.path.join(FIX, 'ci-log-unit-failure.txt')).read()
    GL_LOG = open(os.path.join(FIX, 'ci-log-gitleaks-failure.txt')).read()
    F = 'app/lib/chat-question-scrub.server.test.ts'

    def plan(self, fl, logs, infos=None):
        return G.triage_plan(fl, logs, infos or {})

    def test_plan_ignores_aggregate_and_workflow_rows(self):
        fl = failed('unit (3)', 'test') + [{'name': 'workflow CI', 'conclusion': 'failure', 'id': None, 'url': '', 'output': ''}]
        p = self.plan(fl, {300: self.UNIT_LOG, 301: 'aggregate'})
        self.assertEqual(p['files'], [self.F]); self.assertEqual(p['non_test'], [])
        self.assertEqual(p['tests'][0][0], 'unit (3)')

    def test_three_fail_is_real(self):
        p = self.plan(failed('unit (3)'), {300: self.UNIT_LOG})
        self.assertEqual(G.triage_decision(p, {self.F: [False, False, False]})[0], 'real')

    def test_three_pass_is_flaky(self):
        p = self.plan(failed('unit (3)'), {300: self.UNIT_LOG})
        k, why = G.triage_decision(p, {self.F: [True, True, True]})
        self.assertEqual(k, 'flaky'); self.assertIn('3/3 local runs passed', why[0])

    def test_mixed_is_flaky_suspect(self):
        p = self.plan(failed('unit (3)'), {300: self.UNIT_LOG})
        self.assertEqual(G.triage_decision(p, {self.F: [True, False, True]})[0], 'flaky-suspect')

    def test_one_file_real_one_flaky_is_real(self):
        p = self.plan(failed('unit (3)', 'unit (5)'), {300: self.UNIT_LOG, 301: VITEST_ANNOT})
        self.assertEqual(len(p['files']), 3)
        rr = {f: [True] * 3 for f in p['files']}; rr['widget-src/x/b.test.ts'] = [False] * 3
        self.assertEqual(G.triage_decision(p, rr)[0], 'real')

    def test_non_test_job_is_real_with_step_excerpt(self):
        fl = failed('checks', 'test')
        p = self.plan(fl, {300: self.GL_LOG, 301: ''}, {300: {'failed_steps': ['Secret scan (gitleaks)']}})
        self.assertEqual([n['job'] for n in p['non_test']], ['checks'])
        self.assertEqual(p['non_test'][0]['step'], 'Secret scan (gitleaks)'); self.assertIn('leaks found', p['non_test'][0]['excerpt'])
        k, why = G.triage_decision(p, {})
        self.assertEqual(k, 'real'); self.assertIn('Secret scan (gitleaks)', why[0])

    def test_unit_job_without_parsable_tests_is_real(self):
        p = self.plan(failed('unit (2)'), {300: ts('npm ERR! network\n##[error]Process completed with exit code 1.')})
        self.assertEqual(G.triage_decision(p, {})[0], 'real')
        p = self.plan(failed('unit (2)', conclusion='timed_out'), {300: self.UNIT_LOG})
        self.assertEqual(G.triage_decision(p, {})[0], 'real')

    def test_flaky_again_after_rerun_is_suspect(self):
        p = self.plan(failed('unit (3)'), {300: self.UNIT_LOG})
        self.assertEqual(G.triage_decision(p, {self.F: [True] * 3}, prior_flaky_files=[self.F])[0], 'flaky-suspect')

    def test_rerun_refuses_empty_or_unknown_file(self):
        for bad in ('', 'app/lib/missing.test.ts', 'package.json'):
            with self.assertRaises(G.GateError):
                G.rerun_file(tempfile.gettempdir(), bad)


class TriageRed(unittest.TestCase):
    """write_ci_result(red) -> triage_red with fake fetchers and a fake re-runner (no network, no vitest)."""
    F = Triage.F

    def run_triage(self, d, rerun_result, jobs=('unit (3)', 'test'), logs=None):
        led, ob = os.path.join(d, 'ci.jsonl'), os.path.join(d, 'outbox.txt')
        det = {'failed': failed(*jobs), 'ci_attempt': 1}
        logs = logs or {300: Triage.UNIT_LOG, 301: ''}
        G.write_ci_result(d, SHA, 'red', det, led, excerpt=lambda i: G.log_excerpt(i, text=logs.get(i, '')))
        self.assertEqual(G.red_kind(d, SHA), 'untriaged')
        calls = []

        def rerun(wt, f, logdir=None):
            calls.append(f); return list(rerun_result)
        k, line = G.triage_red(d, SHA, 794, ob, '/wt', fetch_log=lambda i: logs.get(i, ''),
                               fetch_info=lambda i: {'failed_steps': []}, rerun=rerun, aggregate='test')
        return k, line, calls, ob

    def test_flaky_writes_ci_flaky_and_outbox(self):
        with tempfile.TemporaryDirectory() as d:
            k, line, calls, ob = self.run_triage(d, [True] * 3)
            self.assertEqual((k, calls), ('flaky', [self.F]))
            self.assertEqual(G.ci_state(d, SHA), 'flaky'); self.assertFalse(os.path.exists(os.path.join(d, 'CI-RED.md')))
            fl = open(os.path.join(d, 'CI-FLAKY.md')).read()
            self.assertIn(f'- {self.F}: pass, pass, pass', fl); self.assertIn('AssertionError', fl); self.assertIn(line, fl)
            self.assertTrue(line.startswith(f'PR #794 CI flaky at head {SHA} (attempt 1): unit (3) {self.F} > '), line)
            self.assertEqual(open(ob).read(), line + '\n')
            # the same red written again for the same attempt keeps the flaky call
            G.write_ci_result(d, SHA, 'red', {'failed': failed('unit (3)'), 'ci_attempt': 1}, os.path.join(d, 'ci.jsonl'), excerpt=lambda i: '')
            self.assertEqual(G.ci_state(d, SHA), 'flaky')
            # a re-run (attempt 2) that fails again: new untriaged red, then flaky-suspect
            G.write_ci_result(d, SHA, 'red', {'failed': failed('unit (3)'), 'ci_attempt': 2}, os.path.join(d, 'ci.jsonl'), excerpt=lambda i: '')
            self.assertEqual(G.red_kind(d, SHA), 'untriaged')
            k2, _ = G.triage_red(d, SHA, 794, ob, '/wt', fetch_log=lambda i: Triage.UNIT_LOG, fetch_info=lambda i: {},
                                 rerun=lambda wt, f, logdir=None: [True] * 3, aggregate='test')
            self.assertEqual(k2, 'flaky-suspect'); self.assertEqual(G.red_kind(d, SHA), 'flaky-suspect')
            self.assertEqual(G.recorded_attempt(d, 'CI-RED.md'), 2)

    def test_real_rewrites_ci_red_kind(self):
        with tempfile.TemporaryDirectory() as d:
            k, line, calls, ob = self.run_triage(d, [False] * 3)
            self.assertEqual((k, line), ('real', None)); self.assertEqual(G.red_kind(d, SHA), 'real')
            red = open(os.path.join(d, 'CI-RED.md')).read()
            self.assertIn('0/3 local runs passed', red); self.assertIn(f'failing test: unit (3): {self.F}', red)
            self.assertFalse(os.path.exists(ob))
            G.write_ci_result(d, SHA, 'red', {'failed': failed('unit (3)'), 'ci_attempt': 1}, os.path.join(d, 'ci.jsonl'), excerpt=lambda i: '')
            self.assertEqual(G.red_kind(d, SHA), 'real')   # a later poll of the same attempt keeps the triage

    def test_a_sidecar_of_another_head_is_not_read(self):
        """2026-12-06 (self-run R20261205-4 D-25): triage_red reads the failed jobs from ci-red-detail.json only when
        the sidecar names this head; one left from an earlier head is not read, and CI-RED.md's list is."""
        with tempfile.TemporaryDirectory() as d:
            G.write_ci_result(d, SHA, 'red', {'failed': failed('unit (3)'), 'ci_attempt': 1}, os.path.join(d, 'ci.jsonl'),
                              excerpt=lambda i: '')
            with open(os.path.join(d, 'ci-red-detail.json'), 'w') as f:
                json.dump({'head': OTHER, 'detail': {'failed': [dict(failed('unit (9)')[0], id=999)]}}, f)
            fetched = []
            G.triage_red(d, SHA, 794, os.path.join(d, 'outbox.txt'), '/wt', fetch_log=lambda i: fetched.append(i) or '',
                         fetch_info=lambda i: {}, rerun=lambda wt, f, logdir=None: [False] * 3, aggregate='test')
            self.assertEqual(fetched, [300])

    TOK = 'gh' + 'p_' + 'Zq7Wm3Kx' * 4 + 'Pt9R'     # assembled at run time

    def test_every_file_of_a_red_holds_only_masked_ci_text(self):
        """Each text field of a failed check (name, url, output) is masked once, before CI-RED.md and
        ci-red-detail.json are written from it (self-run R20261204-3 D-32). Synthetic values."""
        for field in ('output', 'url', 'name'):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as d:
                f = dict(failed('ext check')[0], id=None, output='deploy failed: lint error')
                f[field] = f'{f[field]} {self.TOK}'
                det = {'failed': [f], 'ci_attempt': 1}
                G.write_ci_result(d, SHA, 'red', det, os.path.join(d, 'ci.jsonl'), excerpt=lambda i: '')
                for name in ('CI-RED.md', 'ci-red-detail.json'):
                    self.assertNotIn(self.TOK[:8], open(os.path.join(d, name)).read(), name)
                self.assertIn(self.TOK, det['failed'][0][field])    # the caller's detail is left as it was
        with tempfile.TemporaryDirectory() as d:     # control: plain text and the job id are kept for triage
            G.write_ci_result(d, SHA, 'red', {'failed': failed('unit (3)'), 'ci_attempt': 1}, os.path.join(d, 'ci.jsonl'),
                              excerpt=lambda i: '')
            rec = json.load(open(os.path.join(d, 'ci-red-detail.json')))
            self.assertEqual(rec['detail']['failed'], failed('unit (3)'))

    def test_test_names_from_a_ci_log_are_masked_in_ci_red_and_ci_flaky(self):
        fl = 'app/x.test.ts'
        for job, name, test in (('unit (1)', fl, f'keeps {self.TOK}'), ('unit (1)', f'app/{self.TOK}.test.ts', ''),
                                (f'unit {self.TOK}', fl, 'a case')):
            with self.subTest(name=name, test=test[:8], job=job[:8]):
                plan = {'tests': [(job, name, test)], 'files': [name], 'excerpts': {}}
                triage = {'why': [f'{name}: 0/3 local runs passed'], 'tests': plan['tests']}
                red = G.ci_red_md(SHA, {'failed': []}, [], kind='real', triage=triage)
                flaky = G.ci_flaky_md(SHA, 1, 1, plan, {name: [True] * 3}, 'PR worktree', 'line')
                for text in (red, flaky):
                    self.assertNotIn(self.TOK[:8], text)
        red = G.ci_red_md(SHA, {'failed': []}, [], kind='real', triage={'why': [f'{self.TOK}: 0/3'], 'tests': []})
        self.assertNotIn(self.TOK[:8], red)

    def triage_attempt(self, d, attempt, fl):
        log = ts(f' FAIL  {fl} > suite > a case\n##[error]Process completed with exit code 1.')
        G.write_ci_result(d, SHA, 'red', {'failed': failed('unit (1)'), 'ci_attempt': attempt}, os.path.join(d, 'ci.jsonl'),
                          excerpt=lambda i: '')
        return G.triage_red(d, SHA, 794, os.path.join(d, 'outbox.txt'), '/wt', fetch_log=lambda i: log,
                            fetch_info=lambda i: {}, rerun=lambda wt, f, logdir=None: [True] * 3, aggregate='test')[0]

    def test_a_file_called_flaky_before_is_flaky_suspect_whatever_the_mask_does_to_its_name(self):
        """A file called flaky on an earlier CI attempt of this head that fails CI again is flaky-suspect. CI-FLAKY.md
        holds file names masked, so the current file names are masked the same way before they are compared."""
        for fl in ('app/routes/api.google-token.test.ts', 'widget-src/auth-token.test.ts', 'app/secret.test.ts',
                   'plain.test.ts'):
            with self.subTest(fl=fl), tempfile.TemporaryDirectory() as d:
                self.assertEqual(self.triage_attempt(d, 1, fl), 'flaky')
                self.assertEqual(self.triage_attempt(d, 2, fl), 'flaky-suspect')
        with tempfile.TemporaryDirectory() as d:     # control: another file failing on the next attempt is not "again"
            self.assertEqual(self.triage_attempt(d, 1, 'plain.test.ts'), 'flaky')
            self.assertEqual(self.triage_attempt(d, 2, 'other.test.ts'), 'flaky')
        with tempfile.TemporaryDirectory() as d:     # a CI-FLAKY.md written before file names were masked is still read
            fl = 'app/routes/api.google-token.test.ts'
            open(os.path.join(d, 'CI-FLAKY.md'), 'w').write(
                f'CI FLAKY at {SHA}\nHEAD: {SHA}\nATTEMPT: 1\nPR: #794\n\nFailing in CI (job: file > test):\n'
                f'- unit (1): {fl} > suite > a case\n\nLocal re-runs at {SHA} (PR worktree):\n- {fl}: pass, pass, pass\n')
            self.assertEqual(self.triage_attempt(d, 2, fl), 'flaky-suspect')
        with tempfile.TemporaryDirectory() as d:     # control: only the re-run lines name the files called flaky
            open(os.path.join(d, 'CI-FLAKY.md'), 'w').write(
                f'CI FLAKY at {SHA}\nHEAD: {SHA}\nATTEMPT: 1\nPR: #794\n\nLocal re-runs at {SHA} (PR worktree):\n'
                f'- plain.test.ts: pass, pass, pass\n\n## unit (1) (CI log excerpt)\n```\n- other.test.ts: (log text)\n```\n')
            self.assertEqual(self.triage_attempt(d, 2, 'other.test.ts'), 'flaky')

    def test_non_test_red_skips_reruns(self):
        with tempfile.TemporaryDirectory() as d:
            k, line, calls, ob = self.run_triage(d, [True] * 3, jobs=('checks', 'test'), logs={300: Triage.GL_LOG, 301: ''})
            self.assertEqual((k, calls), ('real', []))
            self.assertIn('leaks found', open(os.path.join(d, 'CI-RED.md')).read())


class CiFilesNameOnlyKitScripts(unittest.TestCase):
    """2026-12-05 (self-run R20261204-3 D-8): the CI files the publisher's --ci writes into a fix folder are what the
    Coordinator and a repair fixer read next. They name no script the kit does not hold; an untriaged red says it is
    triaged by hand from the job logs (agents/coordinator-publish.md, step 7). Synthetic detail only."""
    KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    DETAIL = {'failed': [{'name': 'unit (1)', 'conclusion': 'failure', 'url': 'https://example.com/run/1'}],
              'ci_attempt': 1}

    @classmethod
    def kit_files(cls):
        out = set()
        for d, dirs, files in os.walk(cls.KIT):
            dirs[:] = [x for x in dirs if x != '.git']
            out |= {os.path.relpath(os.path.join(d, f), cls.KIT) for f in files}
        return out

    def missing_scripts(self, text, files):
        names = re.findall(r'[\w./-]+\.(?:py|mjs|js|sh)\b', text)
        return [n for n in names if not any(f == n or f.endswith('/' + n) for f in files)]

    def written(self):
        """Every CI file text the kit writes: CI-RED.md of each kind, CI-BLOCKED.md and CI-INCOMPLETE.md through
        write_ci_result, and CI-FLAKY.md."""
        texts = {f'CI-RED.md {k}': G.ci_red_md(SHA, self.DETAIL, [], kind=k, triage={'why': ['synthetic'], 'tests': []}
                                               if k != 'untriaged' else None)
                 for k in ('untriaged', 'real', 'flaky-suspect')}
        with tempfile.TemporaryDirectory() as d:
            led = os.path.join(d, 'ci.jsonl')
            G.write_ci_result(d, SHA, 'red', self.DETAIL, led, excerpt=lambda i: '')
            G.write_ci_result(d, SHA, 'blocked', {'why': 'synthetic'}, led)
            G.write_ci_result(d, SHA, 'incomplete', {'missing_jobs': ['unit (2)']}, led)
            for name in ('CI-RED.md', 'CI-BLOCKED.md', 'CI-INCOMPLETE.md'):
                with open(os.path.join(d, name)) as f:
                    texts[name] = f.read()
        plan = {'tests': [('unit (1)', 'app/a.test.ts', 'one')], 'files': ['app/a.test.ts'], 'excerpts': {}}
        texts['CI-FLAKY.md'] = G.ci_flaky_md(SHA, 7, 1, plan, {'app/a.test.ts': [True] * 3}, 'PR worktree', 'line')
        return texts

    def test_no_ci_file_names_a_script_the_kit_does_not_hold(self):
        files = self.kit_files()
        for name, text in self.written().items():
            with self.subTest(name=name):
                self.assertEqual(self.missing_scripts(text, files), [], text)

    def test_an_untriaged_red_is_triaged_by_hand_from_the_job_logs(self):
        nxt = [l for l in self.written()['CI-RED.md'].splitlines() if l.startswith('Next:')]
        self.assertEqual(len(nxt), 1, nxt)
        self.assertTrue(nxt[0].startswith('Next: triage by hand.'), nxt[0])
        self.assertIn('read the log of each failed job', nxt[0])

    def test_control_the_check_finds_a_script_that_is_not_there(self):
        files = self.kit_files()
        self.assertEqual(self.missing_scripts('Next: run no_such_watcher_here.py now.', files), ['no_such_watcher_here.py'])
        self.assertEqual(self.missing_scripts('Next: run new_pr.py, then gates/gates.py.', files), [])

    # 2026-12-06 (self-run R20261205-4 D-3): a CI re-run is a request to the maintainer, and "How that ask is made is
    # not written in this kit, so it is the owner's call each time" (agents/coordinator-publish.md, step 7). So no CI
    # file names an agent to ask or a person to ask, and the files that speak of a re-run say it is the owner's call.
    @staticmethod
    def asks(text):
        """The sentences of text that name an agent to ask (a word starting 'ask' and the word 'agent' in one
        sentence) or name the maintainer of the first repository; one word scan per sentence, linear in the text."""
        out = []
        for s in re.split(r'[.\n]', text):
            words = re.findall(r'\w+', s.lower())
            if 'brad' in words or ('agent' in words and any(w.startswith('ask') for w in words)):
                out.append(s.strip())
        return out

    def test_no_ci_file_names_an_agent_or_a_person_to_ask_for_a_re_run(self):
        for name, text in self.written().items():
            with self.subTest(name=name):
                self.assertEqual(self.asks(text), [], text)

    def test_a_ci_file_that_speaks_of_a_re_run_says_it_is_the_owners_call(self):
        texts = self.written()
        for name in ('CI-INCOMPLETE.md', 'CI-FLAKY.md'):
            with self.subTest(name=name):
                self.assertIn('re-run', texts[name])
                self.assertIn("the owner's call each time (agents/coordinator-publish.md, step 7)", texts[name])

    def test_control_the_ask_check_finds_an_agent_to_ask(self):
        self.assertEqual(len(self.asks("Next: ask Brad's agent for a re-run.")), 1)
        self.assertEqual(len(self.asks("the Coordinator asks the maintainer's agent for a CI re-run")), 1)
        self.assertEqual(self.asks("Next: a re-run is the owner's call each time. The agent reads it."), [])
        t0 = time.monotonic()
        self.asks('ask ' * 200000 + 'agent')
        self.assertLess(time.monotonic() - t0, 5)

    def test_the_full_suite_refusal_names_the_step_that_records_ci(self):
        """The refusal of a body that mentions the full suite says where CI's result is recorded: the publisher's
        --ci, a step the kit holds (no step adds a CI result to the body)."""
        with self.assertRaises(G.GateError) as e:
            G.no_suite_claim('Ran the full suite locally.', 'pr-body.md')
        msg = str(e.exception)
        self.assertNotIn('is added after green', msg)
        self.assertIn('publisher/new_pr.py --ci', msg)
        self.assertEqual(self.missing_scripts(msg, self.kit_files()), [])

    def test_the_gate_scripts_docstrings_name_only_scripts_the_kit_holds(self):
        """Each gate and publisher script's docstring names its callers and helpers; each named script is in the kit
        (a relative ../ path is read from the kit root)."""
        import ast
        files = self.kit_files()
        for folder in ('gates', 'publisher'):
            for f in sorted(os.listdir(os.path.join(self.KIT, folder))):
                if not f.endswith('.py') or f.startswith('test_'):
                    continue
                with open(os.path.join(self.KIT, folder, f)) as fh:
                    doc = ast.get_docstring(ast.parse(fh.read())) or ''
                with self.subTest(script=f'{folder}/{f}'):
                    self.assertEqual(self.missing_scripts(re.sub(r'(?<![\w.])(?:\.\./)+', '', doc), files), [])


class HeadLine(unittest.TestCase):
    """2026-12-06 (self-run R20261205-4 D-25): a review or adversary report passes only when line 2 is `HEAD: <sha>`
    matching the head (review_verdict); a sha is 7 to 40 hex digits (SHA_RE). Synthetic data only."""
    V = 'VER' + 'DICT:'      # split, so this file never holds the refused line start whole

    def test_a_review_head_line_of_six_digits_is_refused(self):
        self.assertFalse(G.review_verdict(f'{self.V} APPROVE\nHEAD: {SHA[:6]}\n', SHA)[0])

    def test_an_adversary_head_line_of_six_digits_is_refused(self):
        self.assertFalse(G.adversary_verdict(f'ADVERSARY: CLEAR\nHEAD: {SHA[:6]}\n', SHA)[0])

    def test_control_a_review_head_line_of_seven_digits_passes(self):
        self.assertTrue(G.review_verdict(f'{self.V} APPROVE\nHEAD: {SHA[:7]}\n', SHA)[0])


class ClassifyCiClauses(unittest.TestCase):
    """2026-12-06 (self-run R20261205-4 D-25), classify_ci's docstring: green only when the required workflows have
    runs and every required CI job is present with success; a required job missing or still running is pending; red
    as soon as anything finished badly, a commit status included; a `*` in a job name stands for one matrix value (no
    comma or bracket inside it). The CI attempt is the newest of the CI runs. Synthetic data only."""
    JOBS = [c['name'] for c in GREEN_CRS]

    def test_no_run_of_the_ci_workflow_is_pending(self):
        self.assertEqual(G.classify_ci(GREEN_CRS, [wr('Claude Review', i=101)], required_jobs=self.JOBS)[0], 'pending')

    def test_no_check_run_at_all_is_pending(self):
        self.assertEqual(G.classify_ci([], [wr('CI', i=100)], required_jobs=[])[0], 'pending')

    def test_a_required_job_still_running_in_the_ci_suite_is_pending(self):
        ci = dict(wr('CI', i=100), check_suite_id=7)
        running = dict(cr('unit (1)', status='in_progress', i=11, started='2026-11-04T05:00:00Z'), check_suite={'id': 7})
        other = dict(cr('unit (1)', i=12, started='2026-11-04T05:05:00Z'), check_suite={'id': 8})
        self.assertEqual(G.classify_ci([running, other], [ci], required_jobs=['unit (1)'])[0], 'pending')

    def test_a_wildcard_job_is_not_matched_by_a_name_with_two_more_values(self):
        crs = [cr('unit (1, UTC, extra)', i=11)]
        self.assertEqual(G.classify_ci(crs, [wr('CI', i=100)], required_jobs=['unit (1, *)'])[0], 'pending')

    def test_a_status_in_state_error_is_red(self):
        self.assertEqual(G.classify_ci(GREEN_CRS, GREEN_WRS, [{'context': 'vercel', 'state': 'error', 'id': 1}])[0], 'red')

    def test_the_ci_attempt_is_the_newest_of_the_ci_runs(self):
        wrs = [wr('CI', i=100, event='pull_request', attempt=2), wr('CI', i=99, event='push', attempt=1), wr('Claude Review', i=101)]
        self.assertEqual(G.classify_ci(GREEN_CRS, wrs)[1]['ci_attempt'], 2)

    def test_a_workflow_run_still_running_is_pending(self):
        """"Green only when every workflow run and check run finished" (classify_ci)."""
        wrs = [wr('CI', i=100), wr('Claude Review', status='in_progress', i=101)]
        self.assertEqual(G.classify_ci(GREEN_CRS, wrs)[0], 'pending')

    def test_a_workflow_run_that_finished_badly_is_red(self):
        """"Red as soon as anything finished badly" (classify_ci): a workflow run, not only a check run."""
        wrs = [wr('CI', i=100), wr('Claude Review', conclusion='failure', i=101)]
        self.assertEqual(G.classify_ci(GREEN_CRS, wrs)[0], 'red')

    def test_control_green_stays_green(self):
        self.assertEqual(G.classify_ci(GREEN_CRS, GREEN_WRS, [{'context': 'vercel', 'state': 'success', 'id': 1}])[0], 'green')


class UntriagedRedIsRewritten(unittest.TestCase):
    """2026-12-06 (self-run R20261205-4 D-25), write_ci_result's docstring: only "a red that is already triaged at this
    sha for the same CI attempt is kept"; an untriaged one is written again from the newer detail."""
    def red(self, d, names):
        detail = {'failed': [{'name': n, 'conclusion': 'failure', 'url': 'https://example.com/r'} for n in names], 'ci_attempt': 1}
        G.write_ci_result(d, SHA, 'red', detail, os.path.join(d, 'ci.jsonl'), excerpt=lambda i: '')
        with open(os.path.join(d, 'CI-RED.md')) as f:
            return f.read()

    def test_a_second_red_poll_with_one_more_failed_job_rewrites_an_untriaged_ci_red(self):
        with tempfile.TemporaryDirectory() as d:
            self.red(d, ['unit (1)'])
            self.assertIn('unit (2)', self.red(d, ['unit (1)', 'unit (2)']))

    def test_control_the_first_red_poll_lists_its_failed_job(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn('unit (1)', self.red(d, ['unit (1)']))


class CiJobsShape(unittest.TestCase):
    """2026-12-06 (self-run R20261205-4 D-25), parse_ci_jobs's docstring: None when the file is not in a shape this
    small reader trusts (multi-dimension or include/exclude matrix, expressions in names); the jobs block ends at the
    next top-level key."""
    def test_a_job_named_with_an_expression_is_not_read(self):
        self.assertIsNone(G.parse_ci_jobs('jobs:\n  test:\n    name: unit ${{ matrix.shard }}\n    runs-on: x\n'))

    def test_a_matrix_with_an_include_line_is_not_read(self):
        text = ('jobs:\n  unit:\n    name: unit\n    runs-on: x\n    strategy:\n      matrix:\n        shard: [1, 2]\n'
                '        include:\n          - shard: 3\n')
        self.assertIsNone(G.parse_ci_jobs(text))

    def test_a_top_level_key_after_the_jobs_block_is_not_read_into_the_last_job(self):
        text = 'jobs:\n  a:\n    name: alpha\n    runs-on: x\nenv:\n    name: other\n'
        self.assertEqual(G.parse_ci_jobs(text)[0], ['alpha'])

    def test_control_a_plain_job_name_is_read(self):
        self.assertEqual(G.parse_ci_jobs('jobs:\n  test:\n    name: unit\n    runs-on: x\n')[0], ['unit'])


class GptTrailer(unittest.TestCase):
    """2026-12-06 (self-run R20261205-4 D-25), GATES.md check 14: an AI tool's trailer names a word of AI_TOOL_WORDS
    "plus any word that holds gpt"."""
    def test_a_co_author_trailer_naming_a_gpt_model_is_a_hit(self):
        self.assertEqual(len(G.ai_trailer_hits('fix\n\nCo-Authored-By: GPT-5 <noreply@example.org>\n')), 1)

    def test_control_a_co_author_trailer_naming_a_person_is_no_hit(self):
        self.assertEqual(G.ai_trailer_hits('fix\n\nCo-Authored-By: Ada Lovelace <ada@example.org>\n'), [])


class PostedText(unittest.TestCase):
    """The pure parts of prepost check 13 (the gate itself is seeded in test_prepost_check.PostedText)."""
    V = 'VER' + 'DICT:'      # split, so this file never holds the refused line start whole
    H = 'Harm' + ': H'

    def test_verdict_line_start_after_whitespace_or_quote_markers(self):
        for line in (self.V + ' APPROVE abc', '  ' + self.V, '> ' + self.V + ' x', '\t>> > ' + self.V):
            self.assertEqual(G.verdict_lines('a\n' + line + '\nb'), [line.strip()], line)

    def test_verdict_elsewhere_in_a_line_or_in_lower_case_is_not_refused(self):
        for line in ('the ' + self.V + ' line stays local', '- ' + self.V + ' in a list', '`' + self.V + '`',
                     self.V.lower() + ' approve', 'VERDICT approve', 'NO-' + self.V):
            self.assertEqual(G.verdict_lines(line), [], line)

    def test_harm_class_shapes(self):
        for text in (self.H + '0', self.H + '3.', self.H.upper() + '2', 'harm:H1', 'x (' + self.H + '2)',
                     'its harm ' + 'class is', 'Harm\n  ' + 'Class', 'the harm\t' + 'class.'):
            self.assertTrue(G.harm_class_hits(text), text)

    def test_ordinary_text_is_not_a_harm_class(self):
        for text in ('an H2 heading', 'HTTP/2 over h2', 'Harm: none', self.H + '4', self.H + '20', self.H + '2x',
                     'charm: H2', 'harmless', 'harm to a first-class user', 'charm ' + 'class', 'harm ' + 'classes of drug',
                     'pharm: H1'):
            self.assertEqual(G.harm_class_hits(text), [], text)

    def test_fork_owner_setting_must_be_a_login(self):
        for ok in ('fork-owner-x', 'a', 'A1-b2'):
            self.assertEqual(G.checked(ok, G.LOGIN_RE, 'GH_FORK_OWNER'), ok)
        for bad in ('', '-x', 'a b', 'a/b', '--repo', 'a' * 40, 'a..b'):
            with self.assertRaises(G.GateError):
                G.checked(bad, G.LOGIN_RE, 'GH_FORK_OWNER')


if __name__ == '__main__':
    unittest.main(verbosity=1)
