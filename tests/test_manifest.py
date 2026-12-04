"""manifest.py: the Coordinator's small edits to MANIFEST.json, each checked against the shape, and coverage rows
marked from a finished Hunter's run.json. Every file here is made up for the test."""
import contextlib
import io
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

os.environ['LOOP_CONFIG'] = os.devnull  # never read a real loop.env in tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import manifest as M  # noqa: E402

T0 = 1796188199          # 2026-12-02T05:09:59Z
PIN = 'a' * 40


class Base(unittest.TestCase):
    def setUp(self):
        self.sd = tempfile.mkdtemp(prefix='manifest-state-')
        self.addCleanup(shutil.rmtree, self.sd, True)
        self.env = {'STATE_DIR': self.sd}
        self.run_dir = os.path.join(os.path.realpath(self.sd), 'runs', 'R1')
        self.clock = T0
        rc, out = self.do('init', '--pin', PIN, '--kind', 'map', '--kind', 'hunt')
        self.assertEqual(rc, 0, out)

    def do(self, *argv, run='R1'):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = M.main([*argv, '--run', run], environ=self.env, now=lambda: self.clock)
        return rc, out.getvalue()

    def ok(self, *argv):
        rc, out = self.do(*argv)
        self.assertEqual(rc, 0, out)
        return out

    def manifest(self):
        with open(os.path.join(self.run_dir, 'MANIFEST.json')) as f:
            return json.load(f)

    def put(self, rel, data):
        p = os.path.join(self.run_dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w') as f:
            f.write(data if isinstance(data, str) else json.dumps(data))

    def hunter(self, hid, status='ok', key='run_status', **more):
        method, _, area = hid.partition('-on-')
        data = {'method': method, 'area': area, 'pin': PIN, 'ended': '2026-12-02T05:34:55Z', key: status,
                'bounds': 'two lenses, one browser', 'files': [{'path': 'src/a.ts', 'read': 'full'}, {'path': 'src/b.ts', 'read': 'full'}]}
        data.update(more)
        self.put(f'hunt/{hid}/run.json', data)


class Init(Base):
    def test_the_first_manifest_has_every_key_of_the_template_and_fits_the_shape(self):
        with open(os.path.join(ROOT, 'templates', 'manifest.json')) as f:
            template = json.load(f)
        m = self.manifest()
        self.assertEqual(sorted(m), sorted(template))
        self.assertEqual(sorted(M.KEYS + M.OPTIONAL_KEYS), sorted(template), 'the shape the script checks is the template\'s')
        self.assertEqual((m['run'], m['pin'], m['kinds'], m['start']['at'], m['end']), ('R1', PIN, ['map', 'hunt'], '2026-12-02T05:09:59Z', None))
        self.assertEqual(self.do('check')[0], 0)

    def test_it_never_writes_over_a_manifest(self):
        rc, out = self.do('init', '--pin', PIN)
        self.assertEqual(rc, 2)
        self.assertIn('exists already', out)

    def test_the_template_as_it_stands_is_not_a_filled_manifest(self):
        shutil.copy(os.path.join(ROOT, 'templates', 'manifest.json'), os.path.join(self.run_dir, 'MANIFEST.json'))
        rc, out = self.do('check')
        self.assertEqual(rc, 1)
        self.assertIn("PROBLEM: `run` is 'R20261201-1', and the folder is 'R1'", out)
        self.assertIn('PROBLEM: roles[0].status', out)
        self.assertIn('PROBLEM: `pin` is not a commit sha', out)


class Roles(Base):
    def test_a_role_gets_its_times_from_the_clock_at_start_and_at_end(self):
        self.ok('role-start', 'mapper', '--id', 'mapper', '--model', 'opus')
        r = self.manifest()['roles'][0]
        self.assertEqual((r['started'], r['ended'], r['status'], r['log']), ('2026-12-02T05:09:59Z', None, None, 'logs/mapper-mapper.log'))
        self.put('logs/mapper-mapper.log', 'claude-code.sh: turns 63 | wall seconds 679 | ended as success\n')
        self.clock = T0 + 750
        out = self.ok('role-end', 'mapper', '--id', 'mapper', '--status', 'ok')
        r = self.manifest()['roles'][0]
        self.assertEqual((r['ended'], r['status'], r['wall_minutes'], r['turns'], r['model']), ('2026-12-02T05:22:29Z', 'ok', 12.5, 63, 'opus'))
        self.assertIn('status ok', out)

    def pid(self, rid, ended, state='ended', name=None, **more):
        self.put(f'pids/{name or rid}.json', dict({'role': 'hunter', 'id': rid, 'run': 'R1', 'pid': 42, 'state': state,
                                                   'exit': 0, 'ended': ended}, **more))

    def test_the_end_time_is_read_from_the_pid_file(self):
        # cold-start run R20261203-1: a detached Hunter that ran 9.4 minutes was recorded at 18.7, read late
        self.ok('role-start', 'mapper', '--id', 'mapper')
        self.pid('mapper', '2026-12-02T05:19:23Z', role='mapper')        # 9.4 minutes after T0
        self.clock = T0 + 1122                                             # read 18.7 minutes after T0
        out = self.ok('role-end', 'mapper', '--id', 'mapper', '--status', 'ok')
        r = self.manifest()['roles'][0]
        self.assertEqual((r['ended'], r['wall_minutes']), ('2026-12-02T05:19:23Z', 9.4))
        self.assertIn('from the pid file pids/mapper.json', out)

    def test_a_named_pid_file_is_read_and_must_lie_in_the_run_folder(self):
        self.ok('role-start', 'hunter', '--id', 'break-it-on-forms')
        self.hunter('break-it-on-forms', 'ok')
        self.pid('break-it-on-forms', '2026-12-02T05:14:59Z', name='break-it-on-forms-r2')
        self.clock = T0 + 900
        rc, out = self.do('role-end', 'hunter', '--id', 'break-it-on-forms', '--pid-file', '../../../elsewhere.json')
        self.assertEqual(rc, 2, out)
        self.assertIn('inside the run folder', out)
        rc, out = self.do('role-end', 'hunter', '--id', 'break-it-on-forms', '--pid-file', 'pids/none.json')
        self.assertEqual(rc, 2, out)
        self.assertIsNone(self.manifest()['roles'][0]['ended'])
        self.ok('role-end', 'hunter', '--id', 'break-it-on-forms', '--pid-file', 'pids/break-it-on-forms-r2.json')
        r = self.manifest()['roles'][0]
        self.assertEqual((r['ended'], r['wall_minutes']), ('2026-12-02T05:14:59Z', 5.0))

    def test_the_clock_is_used_when_the_pid_file_cannot_give_the_end(self):
        cases = (
            ('no pid file', None, 'no pid file at pids/m.json'),
            ('still running', dict(ended=None, state='running'), 'does not say the role ended'),
            ('no time', dict(ended='soon'), 'has no end time'),
            ('earlier run', dict(ended='2026-12-02T05:00:00Z'), 'of an earlier run of the role'),
            ('after now', dict(ended='2026-12-02T06:00:00Z'), 'ends after now'),
            ('another role', dict(ended='2026-12-02T05:12:00Z', id='other'), 'of another role or run'),
            ('another run', dict(ended='2026-12-02T05:12:00Z', run='R0'), 'of another role or run'),
        )
        for n, (label, pid, why) in enumerate(cases):
            rid = f'm{n}' if n else 'm'
            self.ok('role-start', 'mapper', '--id', rid)
            if pid is not None:
                self.pid(rid, **pid)
            self.clock = T0 + 600
            out = self.ok('role-end', 'mapper', '--id', rid, '--status', 'ok')
            r = self.manifest()['roles'][-1]
            self.assertEqual((r['ended'], r['wall_minutes']), ('2026-12-02T05:19:59Z', 10.0), label)
            self.assertIn('now: ', out, label)
            self.assertIn(why.replace('pids/m.json', f'pids/{rid}.json'), out, label)
            self.clock = T0

    def test_a_hunters_status_is_read_from_run_status_in_its_run_json(self):
        # the first dry run on the home repository: the Coordinator looked for `status` and the Hunters wrote `run_status`
        self.ok('role-start', 'hunter', '--id', 'break-it-on-forms')
        self.hunter('break-it-on-forms', 'empty_valid')
        out = self.ok('role-end', 'hunter', '--id', 'break-it-on-forms')
        self.assertEqual(self.manifest()['roles'][0]['status'], 'empty_valid')
        self.assertIn('read from hunt/break-it-on-forms/run.json', out)

    def test_the_older_key_status_is_read_when_run_status_is_absent(self):
        self.ok('role-start', 'hunter', '--id', 'break-it-on-forms')
        self.hunter('break-it-on-forms', 'truncated', key='status')
        self.ok('role-end', 'hunter', '--id', 'break-it-on-forms')
        self.assertEqual(self.manifest()['roles'][0]['status'], 'truncated')

    def test_the_coordinator_cannot_write_a_better_status_than_the_hunter_did(self):
        self.ok('role-start', 'hunter', '--id', 'break-it-on-forms')
        self.hunter('break-it-on-forms', 'truncated')
        rc, out = self.do('role-end', 'hunter', '--id', 'break-it-on-forms', '--status', 'ok')
        self.assertEqual(rc, 2)
        self.assertIn('not what the Hunter wrote (truncated)', out)
        self.assertIsNone(self.manifest()['roles'][0]['ended'])
        self.ok('role-end', 'hunter', '--id', 'break-it-on-forms', '--status', 'timeout')    # its own two are allowed
        self.assertEqual(self.manifest()['roles'][0]['status'], 'timeout')

    def test_no_run_json_is_empty_invalid_and_never_ok(self):
        self.ok('role-start', 'hunter', '--id', 'break-it-on-forms')
        rc, out = self.do('role-end', 'hunter', '--id', 'break-it-on-forms', '--status', 'ok')
        self.assertEqual(rc, 2)
        self.put('hunt/break-it-on-forms/run.json', '{broken')
        self.ok('role-end', 'hunter', '--id', 'break-it-on-forms')
        self.assertEqual(self.manifest()['roles'][0]['status'], 'empty_invalid')

    def test_never_two_copies_and_an_end_needs_a_start(self):
        self.ok('role-start', 'fixer', '--id', 'fix-D-1', '--item', 'D-1')
        rc, out = self.do('role-start', 'fixer', '--id', 'fix-D-1')
        self.assertEqual(rc, 2)
        self.assertIn('never two copies', out)
        self.assertEqual(self.do('role-end', 'fixer', '--id', 'fix-D-2', '--status', 'ok')[0], 2)
        self.assertEqual(self.do('role-end', 'fixer', '--id', 'fix-D-1')[0], 2, 'a role that is not a Hunter needs --status')
        self.ok('role-end', 'fixer', '--id', 'fix-D-1', '--status', 'killed')
        self.ok('role-start', 'fixer', '--id', 'fix-D-1', '--item', 'D-1')                     # the fresh restart
        self.assertEqual([r['status'] for r in self.manifest()['roles']], ['killed', None])

    def test_unknown_roles_and_names_that_are_not_plain_are_refused(self):
        for argv in (['role-start', 'wizard', '--id', 'x'], ['role-start', 'mapper', '--id', '../x'],
                     ['role-start', 'mapper', '--id', 'm', '--model', 'a b'], ['role-end', 'wizard', '--id', 'x', '--status', 'ok']):
            self.assertEqual(self.do(*argv)[0], 2, argv)
        self.assertEqual(self.manifest()['roles'], [])
        self.assertEqual(self.do('check', run='../R1')[0], 2)


class LauncherAndModel(Base):
    """v0.9.2: each role entry records the launcher and the model it was started with (ROLE_MODELS or ROLE_CMD)."""
    def test_role_end_copies_the_launcher_and_model_run_role_started_and_the_model_the_log_names(self):
        self.ok('role-start', 'hunter', '--id', 'break-it-a', '--model', 'asked-for')
        self.put('dispatch.json', {'agents': [
            {'role': 'hunter', 'id': 'break-it-a', 'launcher': 'claude-code', 'model': 'old'},
            {'role': 'hunter', 'id': 'break-it-a', 'launcher': 'codex', 'model': 'gpt-5.6-terra', 'via': 'ROLE_MODELS',
             'skill': 'fmsm'},
            {'role': 'fixer', 'id': 'fix-1', 'launcher': 'claude-code', 'model': 'opus'}]})
        self.put('logs/hunter-break-it-a.log', 'codex.sh: model gpt-5.6-terra\ncodex.sh: turns not reported | steps 4\n')
        self.hunter('break-it-a', 'ok')
        self.ok('role-end', 'hunter', '--id', 'break-it-a')
        entry = self.manifest()['roles'][-1]
        self.assertEqual((entry['launcher'], entry['model'], entry['model_reported'], entry['turns'], entry['skill']),
                         ('codex', 'gpt-5.6-terra', 'gpt-5.6-terra', None, 'fmsm'))

    def test_without_a_dispatch_record_the_entry_keeps_what_role_start_gave(self):
        self.ok('role-start', 'fixer', '--id', 'fix-1', '--model', 'opus')
        self.ok('role-end', 'fixer', '--id', 'fix-1', '--status', 'ok')
        entry = self.manifest()['roles'][-1]
        self.assertEqual(entry['model'], 'opus')
        self.assertNotIn('launcher', entry)


class EarlyStopsAndStart(Base):
    def test_a_role_that_names_its_budget_and_stops_on_a_fifth_of_it_is_flagged(self):
        self.hunter('unwritten-rules-on-value-grading', 'truncated')
        self.ok('role-start', 'hunter', '--id', 'unwritten-rules-on-value-grading')
        self.clock += 256                                   # 4.3 of 20 minutes, as in the third dry run
        out = self.ok('role-end', 'hunter', '--id', 'unwritten-rules-on-value-grading', '--budget-minutes', '20')
        self.assertIn('WARN: hunter unwritten-rules-on-value-grading ended truncated after 4.3 of its 20 budget minutes (22%)', out)
        self.assertIn('Restart it once', out)
        self.assertEqual(self.manifest()['roles'][0]['budget_minutes'], 20)
        self.assertEqual(self.do('check')[0], 0)

    def test_a_full_run_a_late_stop_and_a_role_with_no_budget_named_are_not_flagged(self):
        for rid, status, secs, budget in (('a', 'ok', 60, '20'), ('b', 'out_of_budget', 17 * 60, '20'), ('c', 'truncated', 60, None)):
            self.ok('role-start', 'mapper', '--id', rid)
            self.clock += secs
            out = self.ok('role-end', 'mapper', '--id', rid, '--status', status, *(['--budget-minutes', budget] if budget else []))
            self.assertNotIn('WARN', out, rid)
        self.ok('role-start', 'mapper', '--id', 'd')
        self.assertEqual(self.do('role-end', 'mapper', '--id', 'd', '--status', 'ok', '--budget-minutes', '0')[0], 2)

    def test_start_fills_what_init_left_as_placeholders(self):
        self.assertEqual(self.manifest()['start']['isolation_probe'], 'pending')
        self.ok('start', '--probe', 'signed out,  push refused', '--self-test', 'pass in a role and outside one')
        self.ok('start', '--preflight', 'ready (6 NOTE lines)')
        start = self.manifest()['start']
        self.assertEqual((start['isolation_probe'], start['harness_self_test'], start['preflight'], start['at']),
                         ('signed out, push refused', 'pass in a role and outside one', 'ready (6 NOTE lines)', '2026-12-02T05:09:59Z'))
        self.assertEqual(self.do('start')[0], 2)


class ItemsLeadsLimitsNext(Base):
    def test_handed_over_and_not_yet_checked_has_its_own_state(self):
        self.ok('item', 'D-1', '--route', 'fix', '--state', 'ready-for-checks', '--head', 'b' * 40)
        self.assertEqual(self.manifest()['items'][0]['state'], 'ready-for-checks')
        with open(os.path.join(ROOT, 'templates', 'manifest.json')) as f:
            listed = json.load(f)['items'][0]['state'].split(' | ')
        self.assertEqual(listed, list(M.STATES), 'the template lists the states the script accepts, in its order')

    def test_an_item_is_added_once_and_then_updated(self):
        self.ok('item', 'D-R1-1', '--route', 'question', '--state', 'queued')
        self.ok('item', 'D-R1-1', '--route', 'fix', '--state', 'ready', '--head', 'b' * 40, '--waits-on', 'the  owner\'s go')
        self.ok('item', 'D-R1-2', '--route', 'security-private', '--state', 'on-hold', '--stop-file', 'SECURITY-ROUTE.md')
        items = self.manifest()['items']
        self.assertEqual([(i['id'], i['route'], i['state']) for i in items], [('D-R1-1', 'fix', 'ready'), ('D-R1-2', 'security-private', 'on-hold')])
        self.assertEqual((items[0]['head'], items[0]['waits_on'], items[1]['stop_file']), ('b' * 40, "the owner's go", 'SECURITY-ROUTE.md'))
        self.ok('held-private', '1')
        self.assertEqual(self.manifest()['held_private'], 1)

    def test_released_items_are_counted_from_the_decision_log(self):
        self.assertEqual(self.manifest()['released_from_private'], 0, 'init writes the key')
        self.put('decider/decisions.json', [
            {'id': 'D-R1-1', 'route': 'fix', 'released_from_private': True, 'release_reason': 'made up'},
            {'id': 'D-R1-2', 'route': 'question', 'released_from_private': True, 'release_reason': 'made up'},
            {'id': 'D-R1-3', 'route': 'security-private', 'released_from_private': False},
            {'id': 'D-R1-4', 'route': 'fix', 'released_from_private': 'true'},
            {'id': 'D-R1-5', 'route': 'fix'}])
        self.put('items/D-R1-1/RELEASED-AWAITING-OWNER.md', 'released by rule 3\n')
        self.put('items/D-R1-2/SOURCE.md', '# made up\n')
        out = self.ok('released', '--count')
        self.assertIn('manifest: released_from_private 2; 1 still hold RELEASED-AWAITING-OWNER.md: D-R1-1', out)
        self.assertEqual(self.manifest()['released_from_private'], 2)
        self.assertIn('manifest: released_from_private 3\n', self.ok('released', '3'))
        self.assertEqual(self.manifest()['released_from_private'], 3)

    def test_a_released_count_that_cannot_be_read_changes_nothing(self):
        self.ok('released', '1')
        for argv in (('released',), ('released', '2', '--count'), ('released', '--count')):      # the last: no log yet
            with self.subTest(argv=argv):
                rc, out = self.do(*argv)
                self.assertEqual(rc, 2, out)
        self.assertEqual(self.do('released', '-1')[0], 1)
        self.put('decider/decisions.json', [{'id': '../x', 'released_from_private': True}])
        self.assertEqual(self.do('released', '--count')[0], 2)
        self.put('decider/decisions.json', {'id': 'D-R1-1', 'released_from_private': True})
        self.assertEqual(self.do('released', '--count')[0], 2)
        self.assertEqual(self.manifest()['released_from_private'], 1)

    def test_a_manifest_from_before_the_released_count_is_still_valid(self):
        m = self.manifest()
        del m['released_from_private']
        self.put('MANIFEST.json', m)
        self.assertIn('0 problem', self.ok('check'))
        self.ok('held-private', '2')
        self.assertNotIn('released_from_private', self.manifest())
        m['released_from_private'] = True
        self.put('MANIFEST.json', m)
        rc, out = self.do('check')
        self.assertEqual(rc, 1, out)
        self.assertIn('`released_from_private` is not a count', out)

    def test_a_route_or_state_outside_the_lists_is_refused(self):
        self.assertEqual(self.do('item', 'D-R1-1', '--route', 'fixed', '--state', 'queued')[0], 2)
        self.assertEqual(self.do('item', 'D-R1-1', '--route', 'fix', '--state', 'done')[0], 2)
        self.assertEqual(self.manifest()['items'], [])

    def test_leads_limits_and_next(self):
        self.ok('leads', '--in', '6', '--resolved', '5', '--open', 'src/a.ts:12')
        self.assertEqual(self.manifest()['leads'], {'in': 6, 'resolved': 5, 'open': ['src/a.ts:12']})
        rc, out = self.do('leads', '--in', '2', '--resolved', '3')
        self.assertEqual(rc, 1)
        self.assertIn('PROBLEM: `leads.resolved` is more than `leads.in`', out)
        self.assertEqual(self.manifest()['leads']['in'], 6, 'an edit that breaks the shape is not written')
        self.ok('limit', 'one vendor\'s models in every seat')
        self.ok('limit', 'one vendor\'s models in every seat')
        self.assertEqual(self.manifest()['limits'], ["one vendor's models in every seat"])
        self.ok('next', 'start the Decider (prove)', 'run the raters')
        self.ok('next', 'run the raters')
        self.assertEqual(self.manifest()['next'], ['run the raters'])

    def test_leads_are_counted_from_the_lead_files_and_the_run_records(self):
        self.put('map/LEADS.md', 'src/a.ts:12 | forms | looks off\nsrc/b.ts:3 | forms | odd\nsrc/c.ts:9 | blocked | being changed\nsrc/d.ts:1 | lists | hm\n')
        self.put('map/private/LEADS.md', 'x.ts:1 | forms | (made up)\n')
        self.hunter('break-it-on-forms', leads=[{'lead': 'src/a.ts:12 | forms | looks off', 'outcome': 'candidate break-it-on-forms-1'},
                                                 {'lead': 'src/b.ts:3 | forms | odd', 'outcome': 'fine'},
                                                 {'lead': 'private lead 1', 'outcome': 'fine'},
                                                 {'lead': 'never given', 'outcome': 'not checked'}])
        out = self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 5, 'resolved': 4, 'open': ['src/d.ts:1']})
        self.assertIn('leads in 5, resolved 4, open 1', out)
        self.hunter('unwritten-rules-on-lists', leads=[{'lead': 'made up elsewhere', 'outcome': 'fine'}])
        rc, out = self.do('leads', '--count')
        self.assertEqual(rc, 2)
        self.assertIn('the files disagree', out)

    def test_a_lead_outcome_answers_only_the_lead_with_its_own_site(self):
        # self-run R20261204-1 D-1: the row for a.ts:12 was taken by the lead a.ts:1 listed before it
        pairs = (('src/a.ts:1', 'src/a.ts:12'), ('x.py:12', 'x.py:120'), ('notes/2026-12-04.md:3', 'notes/2026-12-04.md:31'))
        for short, long_ in pairs:
            for first, second in ((short, long_), (long_, short)):
                with self.subTest(first=first, second=second):
                    self.put('map/LEADS.md', f'{first} | forms | one\n{second} | forms | two\n')
                    self.hunter('break-it-on-forms', leads=[{'lead': f'{long_} | forms | x', 'outcome': 'fine'}])
                    self.ok('leads', '--count')
                    self.assertEqual(self.manifest()['leads'], {'in': 2, 'resolved': 1, 'open': [short]})

    def test_a_lead_with_no_outcome_is_never_counted_resolved(self):
        self.put('map/LEADS.md', 'src/a.ts:1 | forms | first\nsrc/a.ts:12 | forms | second\n')
        self.hunter('break-it-on-forms', leads=[{'lead': 'src/a.ts:12 | forms | second', 'outcome': 'fine'}])
        self.hunter('unwritten-rules-on-forms', leads=[{'lead': 'src/a.ts:12 | forms | second', 'outcome': 'fine'}])
        rc, out = self.do('leads', '--count')
        self.assertEqual(rc, 2, out)
        self.assertIn('the files disagree', out)

    def test_a_row_pairs_by_its_site_field_whatever_its_list_mark_or_spacing(self):
        self.put('map/LEADS.md', 'src/a.ts:1 | forms | first\nsrc/a.ts:12 | forms | second\n')
        self.hunter('break-it-on-forms', leads=[{'lead': '- src/a.ts:1  | forms | first', 'outcome': 'fine'},
                                                 {'lead': '* src/a.ts:12 | forms | second', 'outcome': 'candidate b-1'}])
        self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 2, 'resolved': 2, 'open': []})
        self.hunter('break-it-on-forms', leads=[{'lead': 'src/a.ts:12 looked fine', 'outcome': 'fine'}])
        rc, out = self.do('leads', '--count')
        self.assertEqual(rc, 2, 'a row whose site is not a lead\'s site is refused, not guessed at')
        self.assertIn('the files disagree', out)

    def test_a_lead_outside_the_start_scope_sent_to_the_sweep_is_resolved(self):
        # cold-start run R20261203-1: a one-area scope left three Mapper leads in other areas, and the run closed partial
        self.put('map/LEADS.md', 'src/a.ts:12 | forms | looks off\nsrc/d.ts:1 | lists | hm\nsrc/e.ts:7 | grid | odd\n')
        self.hunter('break-it-on-forms', leads=[{'lead': 'src/a.ts:12 | forms | looks off', 'outcome': 'fine'}])
        self.put('sweep/LEADS.md', '- Mapper lead, src/d.ts:1, area lists: Outside scope (start scope: forms)\n'
                                   '- Mapper lead, src/e.ts:70, area grid: outside scope\n'
                                   '- Mapper lead, src/e.ts:7, area grid: no Hunter this run\n')
        out = self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 3, 'resolved': 2, 'open': ['src/e.ts:7'], 'outside_scope': ['src/d.ts:1']})
        self.assertIn('leads in 3, resolved 2 (1 outside scope, in sweep/LEADS.md), open 1', out)
        self.put('sweep/LEADS.md', '- Mapper lead, src/d.ts:1, area lists: outside scope\n'
                                   '- Mapper lead, `src/e.ts:7`, area grid: outside scope\n')
        self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 3, 'resolved': 3, 'open': [], 'outside_scope': ['src/d.ts:1', 'src/e.ts:7']})
        self.assertEqual(M.clean_end_problems(dict(self.manifest(), coach_report='coach/REPORT-1.md')), [])

    def test_only_a_public_lead_can_be_outside_scope(self):
        self.put('map/LEADS.md', 'none\n')
        self.put('map/private/LEADS.md', 'x.ts:1 | forms | (made up)\n')
        self.put('sweep/LEADS.md', '1 private lead, see the private route: x.ts:1 outside scope\n')
        self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 1, 'resolved': 0, 'open': ['private: 1 without an outcome']})

    def test_the_site_is_matched_whole(self):
        for line, want in (('src/a.ts:1 outside scope', True), ('`src/a.ts:1`, outside scope', True),
                           ('src/a.ts:12 outside scope', False), ('xsrc/a.ts:1 outside scope', False),
                           ('lib/src/a.ts:1 outside scope', False)):
            self.assertEqual(M.names_site(line, 'src/a.ts:1'), want, line)
        self.assertFalse(M.names_site('anything outside scope', ''))

    def test_an_open_private_lead_is_a_count_and_nothing_more(self):
        self.put('map/LEADS.md', 'none\n')
        self.put('map/private/LEADS.md', 'x.ts:1 | forms | (made up detail)\n')
        self.ok('leads', '--count')
        self.assertEqual(self.manifest()['leads'], {'in': 1, 'resolved': 0, 'open': ['private: 1 without an outcome']})
        self.assertNotIn('made up detail', json.dumps(self.manifest()))


class End(Base):
    def close_one_role(self, status='ok'):
        self.ok('role-start', 'mapper', '--id', 'mapper')
        self.ok('role-end', 'mapper', '--id', 'mapper', '--status', status)

    def test_partial_is_never_clean(self):
        self.close_one_role('error')
        self.put('coach/REPORT-1.md', '# report\n')
        rc, out = self.do('end', '--state', 'done', '--coach-report', 'REPORT-1.md')
        self.assertEqual(rc, 1)
        self.assertIn('PROBLEM: `end` is done, but mapper mapper ended error', out)
        self.assertIsNone(self.manifest()['end'])
        self.ok('end', '--state', 'partial', '--coach-report', 'REPORT-1.md', '--left', 'the map: Mapper errored')
        m = self.manifest()
        self.assertEqual((m['end'], m['left'], m['coach_report']), ({'at': '2026-12-02T05:09:59Z', 'state': 'partial'}, ['the map: Mapper errored'], 'coach/REPORT-1.md'))

    def test_a_clean_end_needs_every_role_ended_every_lead_resolved_and_a_coach_report(self):
        self.close_one_role()
        self.ok('role-start', 'hunter', '--id', 'break-it-on-forms')
        self.ok('leads', '--in', '1', '--resolved', '0', '--open', 'src/a.ts:12')
        rc, out = self.do('end', '--state', 'nothing_found')
        self.assertEqual(rc, 1)
        for why in ('hunter break-it-on-forms has no end', 'a Mapper lead has no outcome', 'no Coach report is named'):
            self.assertIn(why, out)
        self.hunter('break-it-on-forms', 'empty_valid')
        self.ok('role-end', 'hunter', '--id', 'break-it-on-forms')
        self.ok('leads', '--in', '1', '--resolved', '1')
        self.put('coach/REPORT-1.md', '# report\n')
        self.ok('end', '--state', 'nothing_found', '--coach-report', 'REPORT-1.md')
        self.assertEqual(self.manifest()['end']['state'], 'nothing_found')

    def test_a_coach_report_that_is_not_there_and_an_unknown_state_are_refused(self):
        self.assertEqual(self.do('end', '--state', 'partial', '--coach-report', 'REPORT-9.md')[0], 2)
        self.assertEqual(self.do('end', '--state', 'finished')[0], 2)
        self.assertIsNone(self.manifest()['end'])

    def test_check_warns_on_a_value_that_looks_like_a_harm_class(self):
        self.ok('limit', 'the H3 item waits')
        self.assertIn('WARN: a value in `limits` looks like a harm class', self.do('check')[1])


class Coverage(Base):
    def setUp(self):
        super().setUp()
        self.put('map/coverage.json', {'pin': PIN, 'built': '2026-12-02T05:21Z', 'rows': [
            {'area': 'forms', 'method': 'Break-it personas', 'state': 'not-looked-at'},
            {'area': 'forms', 'method': 'Unwritten rules, whole sweep', 'state': 'not-looked-at'},
            {'area': 'forms', 'method': 'Checklist audit skills', 'state': 'not-looked-at'},
            {'area': 'lists', 'method': 'Break-it personas', 'state': 'not-looked-at'}]})

    def rows(self):
        with open(os.path.join(self.run_dir, 'map', 'coverage.json')) as f:
            return {(r['area'], r['method']): r for r in json.load(f)['rows']}

    def hunter(self, hid, status='ok', **more):        # ids here are <method>-<area> as the launcher has them
        method = hid.rsplit('-', 1)[0]
        data = {'method': method, 'area': hid.rsplit('-', 1)[1], 'pin': PIN, 'ended': '2026-12-02T05:34:55Z', 'run_status': status,
                'bounds': 'two lenses, one browser', 'files': [{'path': 'src/a.ts', 'read': 'full'}, {'path': 'src/b.ts', 'read': 'full'}]}
        data.update(more)
        self.put(f'hunt/{hid}/run.json', data)

    def test_a_full_run_marks_its_row_looked_at_with_the_proof_and_no_other_row(self):
        # the first dry run on the home repository: every row still read not-looked-at after three full Hunter runs
        self.hunter('break-it-forms')
        out = self.ok('coverage')
        r = self.rows()
        row = r[('forms', 'Break-it personas')]
        self.assertEqual((row['state'], row['files_read'], row['files_not_read'], row['run'], row['pin'], row['date'], row['bounds'], row['changed_since_pin']),
                         ('looked-at', {'n': 2, 'of': 2}, [], 'R1', PIN, '2026-12-02', 'two lenses, one browser', 0))
        self.assertEqual([x['state'] for k, x in r.items() if k != ('forms', 'Break-it personas')], ['not-looked-at'] * 3)
        self.assertIn('break-it-forms: forms / Break-it personas is looked-at', out)
        self.assertIn('coverage: 3 not-looked-at, 1 looked-at, 0 finding', out)

    def test_a_run_that_is_not_full_changes_nothing(self):
        self.hunter('break-it-forms', 'truncated')
        self.hunter('unwritten-rules-forms', 'ok', files=[])
        self.put('hunt/break-it-lists/run.json', '{broken')
        out = self.ok('coverage')
        self.assertEqual({x['state'] for x in self.rows().values()}, {'not-looked-at'})
        self.assertIn("break-it-forms: run_status 'truncated' is not a full run", out)
        self.assertIn('unwritten-rules-forms: run.json names no files read', out)
        self.assertIn('break-it-lists: run.json does not parse', out)

    def test_an_item_built_on_the_hunters_candidate_makes_the_row_a_finding(self):
        self.hunter('unwritten-rules-forms')
        self.hunter('break-it-forms')
        self.put('decider/decisions.json', [
            {'id': 'D-R1-1', 'route': 'question', 'merged_from': ['unwritten-rules-forms-2']},
            {'id': 'D-R1-2', 'route': 'drop', 'merged_from': ['break-it-forms-1']},
            {'id': 'D-R1-3', 'route': 'fix', 'merged_from': ['break-it-forms-2']}])       # no folder yet: not a finding
        self.put('items/D-R1-1/SOURCE.md', '# made up\n')
        self.ok('coverage')
        r = self.rows()
        self.assertEqual((r[('forms', 'Unwritten rules, whole sweep')]['state'], r[('forms', 'Unwritten rules, whole sweep')]['item_ids']), ('finding', ['D-R1-1']))
        self.assertEqual(r[('forms', 'Break-it personas')]['state'], 'looked-at', 'all its candidates were dropped or have no folder')

    def test_a_run_on_an_area_the_map_gave_no_row_gets_one_and_says_so(self):
        self.hunter('unwritten-rules-lists')
        out = self.ok('coverage', '--id', 'unwritten-rules-lists')
        self.assertIn('(row added: the map had none)', out)
        self.assertEqual(self.rows()[('lists', 'Unwritten rules, whole sweep')]['state'], 'looked-at')

    def test_a_leads_only_run_is_never_a_look(self):
        self.put('hunt/leads-lists/run.json', {'method': 'break-it', 'area': 'lists', 'run_status': 'ok', 'files': [{'path': 'a', 'read': 'full'}]})
        out = self.ok('coverage')
        self.assertIn('leads-lists: a leads-only run is not a look', out)
        self.assertEqual(self.rows()[('lists', 'Break-it personas')]['state'], 'not-looked-at')

    def test_unread_files_are_listed_and_a_missing_map_is_bad_input(self):
        self.hunter('break-it-forms', files=[{'path': 'src/a.ts', 'read': 'full'}, {'path': 'src/b.ts', 'read': 'partial'}])
        self.ok('coverage')
        row = self.rows()[('forms', 'Break-it personas')]
        self.assertEqual((row['files_read'], row['files_not_read']), ({'n': 1, 'of': 2}, ['src/b.ts']))
        os.remove(os.path.join(self.run_dir, 'map', 'coverage.json'))
        self.assertEqual(self.do('coverage')[0], 2)

    # 2026-12-02, dry run R20261202-1: a restart on the 11 files a cut-short run did not reach marked the whole area of 66
    # looked at from its own list. A cut-short run and its restart now count together, and only when they cover the area.
    def superseded(self, hid, n, status, files, **more):
        data = {'method': hid.rsplit('-', 1)[0], 'area': hid.rsplit('-', 1)[1], 'pin': PIN, 'ended': '2026-12-02T05:20:00Z',
                'run_status': status, 'bounds': 'attempt 1', 'files': files}
        data.update(more)
        self.put(f'hunt-superseded/{hid}-attempt{n}/run.json', data)

    def area(self, name, paths):
        self.put('map/areas.json', {'pin': PIN, 'areas': [{'area': name, 'files': [{'path': p} for p in paths]}]})

    def test_a_restart_on_the_rest_and_the_cut_short_run_together_are_a_look(self):
        self.area('forms', ['src/a.ts', 'src/b.ts', 'src/c.ts'])
        self.superseded('break-it-forms', 1, 'truncated', [{'path': 'src/a.ts', 'read': 'full'},
                                                          {'path': 'src/b.ts', 'read': 'full'}, {'path': 'src/c.ts', 'read': 'not'}])
        self.hunter('break-it-forms', 'empty_valid', files=[{'path': 'src/c.ts', 'read': 'full'}], bounds='the rest')
        out = self.ok('coverage')
        row = self.rows()[('forms', 'Break-it personas')]
        self.assertEqual((row['state'], row['files_read'], row['files_not_read'], row['combined']),
                         ('looked-at', {'n': 3, 'of': 3}, [], ['break-it-forms', 'break-it-forms-attempt1']))
        self.assertEqual(row['bounds'], 'break-it-forms: the rest | break-it-forms-attempt1: attempt 1')
        self.assertIn('forms / Break-it personas is looked-at (read with break-it-forms-attempt1)', out)

    def test_a_restart_alone_is_not_a_look_at_the_area(self):
        self.area('forms', ['src/a.ts', 'src/b.ts', 'src/c.ts'])
        self.hunter('break-it-forms', 'empty_valid', files=[{'path': 'src/c.ts', 'read': 'full'}])     # attempt 1 not kept
        out = self.ok('coverage')
        self.assertEqual(self.rows()[('forms', 'Break-it personas')]['state'], 'not-looked-at')
        self.assertIn('break-it-forms: forms: 2 of its 3 files are in no full run of break-it, first src/a.ts; its row keeps its state', out)

    def test_files_the_cut_short_run_read_only_in_part_do_not_count(self):
        self.superseded('break-it-forms', 1, 'truncated', [{'path': 'src/a.ts', 'read': 'full'}, {'path': 'src/b.ts', 'read': 'partial'},
                                                          {'path': 'src/c.ts', 'read': 'not'}])
        self.hunter('break-it-forms', 'ok', files=[{'path': 'src/c.ts', 'read': 'full'}])    # the map lists no area: the runs' lists
        out = self.ok('coverage')
        self.assertEqual(self.rows()[('forms', 'Break-it personas')]['state'], 'not-looked-at')
        self.assertIn('1 of its 3 files are in no full run of break-it (read with break-it-forms-attempt1), first src/b.ts', out)

    def test_a_cut_short_run_of_another_pin_or_method_is_not_combined(self):
        self.area('forms', ['src/a.ts', 'src/b.ts'])
        self.superseded('break-it-forms', 1, 'truncated', [{'path': 'src/a.ts', 'read': 'full'}], pin='b' * 40)
        self.put('hunt-superseded/unwritten-rules-forms-attempt1/run.json', {
            'method': 'unwritten-rules', 'area': 'forms', 'pin': PIN, 'run_status': 'truncated', 'files': [{'path': 'src/a.ts', 'read': 'full'}]})
        self.hunter('break-it-forms', 'ok', files=[{'path': 'src/b.ts', 'read': 'full'}])
        self.ok('coverage')
        self.assertEqual(self.rows()[('forms', 'Break-it personas')]['state'], 'not-looked-at')

    def test_the_parts_of_a_split_area_count_only_together(self):
        self.area('forms', ['src/a.ts', 'src/b.ts'])
        self.put('hunt/break-it-forms-part1/run.json', {'method': 'break-it', 'area': 'forms', 'pin': PIN, 'run_status': 'ok',
                                                       'files': [{'path': 'src/a.ts', 'read': 'full'}]})
        out = self.ok('coverage')
        self.assertEqual(self.rows()[('forms', 'Break-it personas')]['state'], 'not-looked-at')
        self.assertIn('break-it-forms-part1: forms: 1 of its 2 files are in no full run of break-it, first src/b.ts', out)
        self.put('hunt/break-it-forms-part2/run.json', {'method': 'break-it', 'area': 'forms', 'pin': PIN, 'run_status': 'truncated',
                                                       'files': [{'path': 'src/b.ts', 'read': 'not'}]})
        self.ok('coverage')
        self.assertEqual(self.rows()[('forms', 'Break-it personas')]['state'], 'not-looked-at', 'part 2 was cut short')
        self.put('hunt/break-it-forms-part2/run.json', {'method': 'break-it', 'area': 'forms', 'pin': PIN, 'run_status': 'empty_valid',
                                                       'files': [{'path': 'src/b.ts', 'read': 'full'}]})
        self.ok('coverage')
        row = self.rows()[('forms', 'Break-it personas')]
        self.assertEqual((row['state'], row['files_read'], row['combined']), ('looked-at', {'n': 2, 'of': 2}, ['break-it-forms-part1', 'break-it-forms-part2']))

    def test_a_candidate_of_the_superseded_run_makes_the_row_a_finding(self):
        self.superseded('unwritten-rules-forms', 1, 'truncated', [{'path': 'src/a.ts', 'read': 'full'}])
        self.hunter('unwritten-rules-forms', 'empty_valid', files=[{'path': 'src/b.ts', 'read': 'full'}])
        self.put('decider/decisions.json', [{'id': 'D-R1-6', 'route': 'question', 'merged_from': ['unwritten-rules-forms-1']}])
        self.put('items/D-R1-6/SOURCE.md', '# made up\n')
        self.ok('coverage')
        row = self.rows()[('forms', 'Unwritten rules, whole sweep')]
        self.assertEqual((row['state'], row['item_ids']), ('finding', ['D-R1-6']))

    def test_a_full_run_that_misses_area_files_of_the_map_is_not_a_look(self):
        self.area('forms', ['src/a.ts', 'src/b.ts', 'src/z.ts'])
        self.hunter('break-it-forms')
        out = self.ok('coverage')
        self.assertEqual(self.rows()[('forms', 'Break-it personas')]['state'], 'not-looked-at')
        self.assertIn('1 of its 3 files are in no full run of break-it, first src/z.ts', out)

    def test_every_card_of_the_kit_has_a_name_the_rows_can_carry(self):
        names = M.method_names()
        cards = sorted(f[:-3] for f in os.listdir(os.path.join(ROOT, 'agents', 'methods')) if f.endswith('.md') and f != 'README.md')
        self.assertEqual(sorted(names), cards)
        self.assertTrue(M.same_method('Checklist audit skills', 'checklist-audit', names['checklist-audit']))
        self.assertFalse(M.same_method('Break-it personas', 'unwritten-rules', names['unwritten-rules']))


class NoRunOpen(Base):
    def test_after_pass_done_it_takes_the_newest_run_the_session_recorded_and_says_so(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = M.main(['limit', 'x'], environ=self.env, now=lambda: self.clock)
        self.assertEqual(rc, 2, 'no session file: nothing to fall back on')
        with open(os.path.join(self.sd, 'session.json'), 'w') as f:
            json.dump({'round_in_progress': None, 'rounds': ['R0-gone', 'R1']}, f)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = M.main(['limit', 'the Coach did not report'], environ=self.env, now=lambda: self.clock)
        self.assertEqual(rc, 0, out.getvalue())
        self.assertIn('no run is open, so this is the newest run the session recorded, R1', out.getvalue())
        self.assertEqual(self.manifest()['limits'], ['the Coach did not report'])


class CommandLine(Base):
    def test_the_command_takes_the_open_run_from_the_session_and_the_clock_from_the_machine(self):
        with open(os.path.join(self.sd, 'session.json'), 'w') as f:
            json.dump({'round_in_progress': 'R1'}, f)
        env = {'PATH': os.environ['PATH'], 'STATE_DIR': self.sd, 'LOOP_CONFIG': os.devnull}
        r = sp.run([sys.executable, '-I', os.path.join(ROOT, 'scripts', 'manifest.py'), 'role-start', 'mapper', '--id', 'mapper'],
                   env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(self.manifest()['roles'][0]['started'], r'^20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ$')


if __name__ == '__main__':
    unittest.main()
