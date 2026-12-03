"""scripts/validate_json.py: the kit's schemas checked with the standard library (2026-12-02, dry run R20261202-1:
no jsonschema or ajv on the machine, and the Decider checked its decision log by hand). Every record here is made up."""
import contextlib
import copy
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import validate_json as V  # noqa: E402


def schema(name):
    with open(os.path.join(ROOT, 'templates', name), encoding='utf-8') as f:
        return json.load(f)


FIX = {'id': 'D-R1-1', 'merged_from': ['break-it-forms-1'], 'title': 'The date box saves the wrong month',
       'claim_verbatim': 'The 31st of a short month is saved as the 1st of the next.', 'requirement': 'US-1 AC2',
       'root_cause_key': 'day-box-overflow', 'status': 'confirmed', 'route': 'fix', 'expectation_source': 'maintainer-written',
       'evidence_level': 'failing-test', 'reason': 'made up for the test',
       'witness': {'path': 'witness/day.test.ts', 'sha256': 'a' * 64}, 'prediction': {'failing_test': 'day box', 'maintainer_outcome': 'merge'},
       'fix_level': 'component', 'history': 'none found', 'severity': 'medium', 'risk': 'low',
       'sites': [{'path': 'src/forms/day.ts', 'line': 4, 'status': 'confirmed'}]}


class Keywords(unittest.TestCase):
    def bad(self, value, sch):
        return V.validate(sch, value)

    def test_each_keyword_passes_its_good_value_and_names_its_bad_one(self):
        cases = [
            ({'type': 'integer'}, 3, 3.5, 'is float, not integer'),
            ({'type': 'integer'}, 2.0, True, 'is bool, not integer'),
            ({'type': ['string', 'null']}, None, 1, 'not string or null'),
            ({'enum': ['a', 'b']}, 'a', 'c', "'c' is not one of"),
            ({'const': 'fix'}, 'fix', 'drop', "'drop' is not 'fix'"),
            ({'minLength': 1}, 'x', '', 'is shorter than 1'),
            ({'maxLength': 2}, 'xy', 'xyz', 'is longer than 2'),
            ({'pattern': '^D-'}, 'D-1', 'X-1', "does not match '^D-'"),
            ({'minimum': 0}, 0, -1, '-1 is below 0'),
            ({'maximum': 5}, 5, 6, '6 is above 5'),
            ({'required': ['a']}, {'a': 1}, {}, "lacks the required field 'a'"),
            ({'properties': {'a': {'type': 'string'}}, 'additionalProperties': False}, {'a': 'x'}, {'a': 'x', 'b': 1}, 'a field the schema does not have'),
            ({'additionalProperties': {'type': 'string'}}, {'b': 'x'}, {'b': 1}, 'is int, not string'),
            ({'patternProperties': {'^D-': {'type': 'string'}}, 'additionalProperties': False}, {'D-a': 'y'}, {'D-a': 2}, 'is int, not string'),
            ({'propertyNames': {'pattern': '^D-'}}, {'D-x': 1}, {'A': 1}, "the name 'A'"),
            ({'items': {'type': 'string'}}, ['a'], ['a', 2], 'is int, not string'),
            ({'minItems': 1}, [1], [], 'fewer than 1'),
            ({'maxItems': 1}, [1], [1, 2], 'more than 1'),
            ({'contains': {'const': 'x'}, 'minContains': 2}, ['x', 'x'], ['x', 'y'], 'fewer than 2'),
            ({'allOf': [{'type': 'string'}, {'minLength': 2}]}, 'ab', 'a', 'is shorter than 2'),
            ({'anyOf': [{'type': 'string'}, {'type': 'integer'}]}, 1, 1.5, 'matches none of the anyOf choices'),
            ({'oneOf': [{'type': 'integer'}, {'minimum': 0}]}, -1, 1, 'matches 2 of the oneOf choices'),
            ({'not': {'const': 'x'}}, 'y', 'x', 'matches a schema it must not match'),
            ({'if': {'properties': {'r': {'const': 'q'}}}, 'then': {'required': ['w']}}, {'r': 'p'}, {'r': 'q'}, "lacks the required field 'w' (then of an if)"),
            ({'if': {'const': 1}, 'then': True, 'else': {'type': 'string'}}, 'z', 2, '(else of an if)'),
            ({'$defs': {'s': {'type': 'string'}}, 'properties': {'a': {'$ref': '#/$defs/s'}}}, {'a': 'x'}, {'a': 1}, 'is int, not string'),
        ]
        for sch, good, bad, needle in cases:
            with self.subTest(schema=sch):
                self.assertEqual(self.bad(good, sch), [])
                got = self.bad(bad, sch)
                self.assertTrue(got and any(needle in m for _, m in got), got)

    def test_a_keyword_it_does_not_check_refuses_the_schema(self):
        for sch in ({'type': 'object', 'dependentRequired': {'a': ['b']}}, {'properties': {'a': {'uniqueItems': True}}}):
            with self.subTest(schema=sch), self.assertRaises(V.SchemaError):
                V.validate(sch, {})
        with self.assertRaises(V.SchemaError):
            V.validate({'$ref': 'other.json#/x'}, 1)
        self.assertEqual(V.validate({'format': 'date-time', 'title': 't'}, 'not a date'), [], 'format is an annotation')


class KitSchemas(unittest.TestCase):
    def test_every_template_schema_uses_only_keywords_it_checks(self):
        for name in sorted(os.listdir(os.path.join(ROOT, 'templates'))):
            if name.endswith('.schema.json'):
                with self.subTest(name=name):
                    V.check_keywords(schema(name))

    def test_a_decision_record_and_its_rules(self):
        s = schema('decision.schema.json')
        self.assertEqual(V.validate(s, FIX), [])
        for change, needle in ((lambda r: r.pop('witness'), "lacks the required field 'witness' (then of an if)"),
                               (lambda r: r.update(status='suspected'), "'suspected' is not 'confirmed' (then of an if)"),
                               (lambda r: r.update(route='mend'), "'mend' is not one of"),
                               (lambda r: r.update(extra=1), 'is a field the schema does not have'),
                               (lambda r: r.update(risk='high', evidence_level='traced-path', independent_checks=[]),
                                "'traced-path' is not one of ['failing-test', 'reproduction'] (then of an if)"),
                               (lambda r: r.update(released_from_private=True), "lacks the required field 'release_reason'")):
            r = copy.deepcopy(FIX)
            change(r)
            with self.subTest(needle=needle):
                self.assertTrue(any(needle in m for _, m in V.validate(s, r)), V.validate(s, r))


class Command(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(prefix='validate-json-')
        self.addCleanup(shutil.rmtree, self.t, True)

    def put(self, name, data):
        p = os.path.join(self.t, name)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(data if isinstance(data, str) else json.dumps(data))
        return p

    def run_it(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = V.main(list(argv))
        return rc, out.getvalue()

    def test_each_checks_every_record_of_a_decision_log(self):
        s = os.path.join(ROOT, 'templates', 'decision.schema.json')
        bad = dict(copy.deepcopy(FIX), id='X-2')
        rc, out = self.run_it('--each', s, self.put('decisions.json', [FIX, bad]))
        self.assertEqual(rc, 1, out)
        self.assertIn("$[1].id: 'X-2' does not match '^D-'", out)
        self.assertTrue(out.endswith('validate_json: 1 problem(s) in ' + os.path.join(self.t, 'decisions.json') + '\n'))
        rc, out = self.run_it('--each', s, self.put('ok.json', [FIX]))
        self.assertEqual(rc, 0, out)
        rc, out = self.run_it('--each', s, self.put('one.json', FIX))
        self.assertIn('$: is not a list, and --each needs one', out)

    def test_a_file_that_is_not_json_or_a_schema_it_cannot_check_is_exit_2(self):
        s = os.path.join(ROOT, 'templates', 'decision.schema.json')
        rc, out = self.run_it(s, self.put('broken.json', '{'))
        self.assertEqual(rc, 2)
        self.assertIn('validate_json: could not check: the file', out)
        rc, out = self.run_it(self.put('s.json', {'uniqueItems': True}), self.put('x.json', []))
        self.assertEqual(rc, 2)
        self.assertIn('uses uniqueItems, which this script does not check', out)

    def test_a_pattern_it_does_not_know_is_exit_2_not_compiled(self):
        # SonarCloud 2026-12-02: a pattern read from a file is never compiled (ReDoS); only KNOWN_PATTERNS run
        rc, out = self.run_it(self.put('s.json', {'pattern': '^(a+)+$'}), self.put('x.json', '"aaaa"'))
        self.assertEqual(rc, 2, out)
        self.assertIn("the pattern '^(a+)+$' is not one this validator knows", out)
        rc, out = self.run_it(self.put('p.json', {'patternProperties': {'^(a+)+$': {}}}), self.put('y.json', {'a': 1}))
        self.assertEqual(rc, 2, out)

    def test_a_file_outside_the_loop_folders_is_refused(self):
        # SonarCloud 2026-12-02: paths from the command line stay inside the kit, ROOT, SCRATCH, the state folder
        # or the temp folder
        s = os.path.join(ROOT, 'templates', 'decision.schema.json')
        saved = {k: os.environ.pop(k, None) for k in ('ROOT', 'SCRATCH', 'STATE_DIR')}
        self.addCleanup(os.environ.update, {k: v for k, v in saved.items() if v is not None})
        rc, out = self.run_it(s, '/etc/hosts')
        self.assertEqual(rc, 2, out)
        self.assertIn('is outside the kit, ROOT, SCRATCH, the state folder and the temp folder', out)


if __name__ == '__main__':
    unittest.main()
