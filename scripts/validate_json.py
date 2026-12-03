#!/usr/bin/env python3
"""Check a JSON file against one of the kit's schemas (templates/*.schema.json), with the standard library only.

    validate_json.py SCHEMA FILE           FILE is one instance of the schema
    validate_json.py --each SCHEMA FILE    FILE is a JSON list, and each entry is an instance (decider/decisions.json)

Prints one line per problem, `<where>: <what>` (where is a JSON path such as `[2].route`), then
`validate_json: N problem(s) in FILE`. Exit 0 with no problem, 1 with any, 2 when the schema or the file cannot be
read, or the schema uses a keyword this script does not check.

Why: in dry run R20261202-1 the machine had neither `jsonschema` nor `ajv`, and the Decider checked its decision log
against the schema by hand (2026-12-02).

What it checks: the keywords the kit's schemas use, of JSON Schema draft 2020-12: type, enum, const, required,
properties, additionalProperties, patternProperties, propertyNames, items, minItems, maxItems, contains,
minContains, minLength, maxLength, pattern, minimum, maximum, allOf, anyOf, oneOf, not, if/then/else, and $ref to a
place inside the same schema ("#/$defs/<name>"). `format` is an annotation in that draft and is not checked; nor
are title, description, default, examples, $comment, $schema and $id. A schema with any other keyword is refused
(exit 2), so a schema is never passed by a keyword this script skips. A pattern is a Python regular expression
searched in the string, which matches JSON Schema's patterns for the ones the kit uses.
"""
import argparse
import json
import os
import re
import sys
import tempfile

ANNOTATIONS = {'$schema', '$id', 'title', 'description', 'default', 'examples', '$comment', 'format', '$defs',
               'definitions'}
CHECKED = {'type', 'enum', 'const', 'required', 'properties', 'additionalProperties', 'patternProperties',
           'propertyNames', 'items', 'minItems', 'maxItems', 'contains', 'minContains', 'minLength', 'maxLength',
           'pattern', 'minimum', 'maximum', 'allOf', 'anyOf', 'oneOf', 'not', 'if', 'then', 'else', '$ref'}


class SchemaError(Exception):
    """The schema itself cannot be used: a keyword this script does not check, or a $ref it cannot follow."""


# The regular expressions the kit's own schemas use, compiled from these literals. A schema pattern is looked up
# here, never compiled from the file: a pattern read from a file could backtrack without end (ReDoS).
KNOWN_PATTERNS = {p: re.compile(p) for p in (
    r'^D-',
    r'^[0-9a-f]{40}$',
    r'^[0-9a-f]{64}$',
    r'^[A-Za-z0-9][A-Za-z0-9._-]{2,79}$',
    r'^[A-Za-z0-9][A-Za-z0-9._/-]{2,99}$',
    r'^(?!/)(?!~)[^\s].*$',
    r'.*',
    r'VERDICT:',
    r'^R[0-9]+-[0-9]+$',
    r'^(?!/)(?!~).*$',
)}


def known_pattern(pat):
    try:
        return KNOWN_PATTERNS[pat]
    except (KeyError, TypeError):
        raise SchemaError(f'the pattern {pat!r} is not one this validator knows; add it to KNOWN_PATTERNS') from None


def is_type(value, name):
    if name == 'null':
        return value is None
    if name == 'boolean':
        return isinstance(value, bool)
    if isinstance(value, bool):
        return False
    if name == 'integer':
        return isinstance(value, int) or isinstance(value, float) and value.is_integer()
    if name == 'number':
        return isinstance(value, (int, float))
    return isinstance(value, {'string': str, 'object': dict, 'array': list}.get(name, ()))


def resolve(root, ref):
    if not ref.startswith('#/'):
        raise SchemaError(f'$ref {ref!r} is not a place inside this schema')
    node = root
    for part in ref[2:].split('/'):
        part = part.replace('~1', '/').replace('~0', '~')
        if not isinstance(node, dict) or part not in node:
            raise SchemaError(f'$ref {ref!r} does not resolve')
        node = node[part]
    return node


def check_keywords(schema):
    """Refuse a schema that uses a keyword this script does not check, anywhere in it."""
    def walk(node, where):
        if isinstance(node, bool):
            return
        if not isinstance(node, dict):
            raise SchemaError(f'{where or "the schema"} is not a schema object')
        unknown = sorted(set(node) - CHECKED - ANNOTATIONS)
        if unknown:
            raise SchemaError(f'{where or "the schema"} uses {", ".join(unknown)}, which this script does not check')
        for key in ('properties', 'patternProperties', '$defs', 'definitions'):
            for name, sub in (node.get(key) or {}).items():
                walk(sub, f'{where}/{key}/{name}')
        for key in ('additionalProperties', 'propertyNames', 'items', 'contains', 'not', 'if', 'then', 'else'):
            if key in node:
                walk(node[key], f'{where}/{key}')
        for key in ('allOf', 'anyOf', 'oneOf'):
            for i, sub in enumerate(node.get(key) or []):
                walk(sub, f'{where}/{key}/{i}')
    walk(schema, '')


def errors(value, schema, root, path='$'):
    """Every way value fails schema, as (path, message)."""
    if schema is True:
        return []
    if schema is False:
        return [(path, 'no value is allowed here')]
    out = []
    if '$ref' in schema:
        out += errors(value, resolve(root, schema['$ref']), root, path)
    if 'type' in schema:
        names = schema['type'] if isinstance(schema['type'], list) else [schema['type']]
        if not any(is_type(value, n) for n in names):
            return out + [(path, f'is {type(value).__name__}, not {" or ".join(names)}')]
    if 'enum' in schema and value not in schema['enum']:
        out.append((path, f'{value!r} is not one of {schema["enum"]}'))
    if 'const' in schema and value != schema['const']:
        out.append((path, f'{value!r} is not {schema["const"]!r}'))
    if isinstance(value, str):
        if 'minLength' in schema and len(value) < schema['minLength']:
            out.append((path, f'is shorter than {schema["minLength"]}'))
        if 'maxLength' in schema and len(value) > schema['maxLength']:
            out.append((path, f'is longer than {schema["maxLength"]}'))
        if 'pattern' in schema and not known_pattern(schema['pattern']).search(value):
            out.append((path, f'{value[:60]!r} does not match {schema["pattern"]!r}'))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if 'minimum' in schema and value < schema['minimum']:
            out.append((path, f'{value} is below {schema["minimum"]}'))
        if 'maximum' in schema and value > schema['maximum']:
            out.append((path, f'{value} is above {schema["maximum"]}'))
    if isinstance(value, dict):
        for name in schema.get('required', []):
            if name not in value:
                out.append((path, f'lacks the required field {name!r}'))
        props, pats = schema.get('properties', {}), schema.get('patternProperties', {})
        for name, sub in value.items():
            where = f'{path}.{name}'
            if 'propertyNames' in schema:
                out += [(where, f'the name {name!r} {msg}') for _, msg in errors(name, schema['propertyNames'], root, where)]
            matched = False
            if name in props:
                matched = True
                out += errors(sub, props[name], root, where)
            for pat, pschema in pats.items():
                if known_pattern(pat).search(name):
                    matched = True
                    out += errors(sub, pschema, root, where)
            if not matched and 'additionalProperties' in schema:
                extra = schema['additionalProperties']
                if extra is False:
                    out.append((where, 'is a field the schema does not have'))
                else:
                    out += errors(sub, extra, root, where)
    if isinstance(value, list):
        if 'minItems' in schema and len(value) < schema['minItems']:
            out.append((path, f'has {len(value)} entries, fewer than {schema["minItems"]}'))
        if 'maxItems' in schema and len(value) > schema['maxItems']:
            out.append((path, f'has {len(value)} entries, more than {schema["maxItems"]}'))
        if 'items' in schema:
            for i, sub in enumerate(value):
                out += errors(sub, schema['items'], root, f'{path}[{i}]')
        if 'contains' in schema:
            hits = sum(1 for sub in value if not errors(sub, schema['contains'], root))
            least = schema.get('minContains', 1)
            if hits < least:
                out.append((path, f'has {hits} entries that match "contains", fewer than {least}'))
    for sub in schema.get('allOf', []):
        out += errors(value, sub, root, path)
    if 'anyOf' in schema and all(errors(value, sub, root, path) for sub in schema['anyOf']):
        out.append((path, 'matches none of the anyOf choices'))
    if 'oneOf' in schema:
        n = sum(1 for sub in schema['oneOf'] if not errors(value, sub, root, path))
        if n != 1:
            out.append((path, f'matches {n} of the oneOf choices, not exactly 1'))
    if 'not' in schema and not errors(value, schema['not'], root, path):
        out.append((path, 'matches a schema it must not match'))
    if 'if' in schema:
        branch = 'then' if not errors(value, schema['if'], root, path) else 'else'
        if branch in schema:
            out += [(p, f'{m} ({branch} of an if)') for p, m in errors(value, schema[branch], root, path)]
    return out


def validate(schema, instance, each=False):
    """Every problem, as (path, message). SchemaError when the schema cannot be used."""
    check_keywords(schema)
    if not each:
        return errors(instance, schema, schema)
    if not isinstance(instance, list):
        return [('$', 'is not a list, and --each needs one')]
    out = []
    for i, entry in enumerate(instance):
        out += errors(entry, schema, schema, f'$[{i}]')
    return out


def allowed_roots():
    """The folders a schema or file may sit in: the kit, the loop's ROOT, SCRATCH and state folder, the temp folder."""
    kit = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    roots = [kit, tempfile.gettempdir()] + [os.environ.get(k) for k in ('ROOT', 'SCRATCH', 'STATE_DIR')]
    return [os.path.realpath(r) for r in roots if r]


def load(path, what):
    real = os.path.realpath(path)
    if not any(real.startswith(r.rstrip(os.sep) + os.sep) for r in allowed_roots()):
        raise SchemaError(f'the {what} {path} is outside the kit, ROOT, SCRATCH, the state folder and the temp folder')
    try:
        with open(real, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise SchemaError(f'the {what} {path} cannot be read as JSON ({e})')


def _loop_settings():
    """Fill unset settings (ROOT, SCRATCH, STATE_DIR) from the kit's loop.env (scripts/loopenv.py)."""
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import loopenv
    loopenv.load()


def main(argv=None):
    _loop_settings()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--each', action='store_true', help='the file is a JSON list; check each entry')
    ap.add_argument('schema')
    ap.add_argument('file')
    a = ap.parse_args(argv)
    try:
        problems = validate(load(a.schema, 'schema'), load(a.file, 'file'), a.each)
    except SchemaError as e:
        print(f'validate_json: could not check: {e}')
        return 2
    for where, what in problems:
        print(f'{where}: {what}')
    print(f'validate_json: {len(problems)} problem(s) in {a.file}')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
