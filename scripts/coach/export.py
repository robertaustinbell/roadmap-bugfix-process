#!/usr/bin/env python3
"""Export the Coach's proposed trials as a bundle an operator can paste into the kit's issue form.

The Coach writes <run>/coach/TRIALS-PROPOSED.md (agents/coach.md, "The proposed trials"). No agent posts it
anywhere. An operator who wants to send those proposals to the kit repository runs this script and pastes
the bundle into the "Coach proposal" issue form (docs/coach-proposals-upstream.md).

  python3 -I scripts/coach/export.py --run RUN [--out FILE]   write the bundle (default RUN/coach/EXPORT.md)
  python3 -I scripts/coach/export.py --run RUN --check        check only; write nothing

The bundle holds the kit commit this script lives in (or `unknown`), marked ` (with local changes)` when `git status`
lists a changed tracked file and ` (local changes not read)` when that read fails or takes over 20 seconds, the run
folder's name, the time the proposals were written, the export date, and every `## <n>. <change>` block with its
fields. The rest of the file (`## Results to record` and the preamble) is not exported.

It refuses, exits 1 and writes nothing, rather than strip anything, when a block or the header line holds:
  harm class        a class label (H0 to H4, `Harm: U`), a rater pair, or the words "harm class"
  security route    SECURITY-ROUTE, security-private, PRIVATE-by-item, private/LEADS, or a private route,
                    item or lead
  test-set answer   the answer key (KEY.md), an answer key, list or line, an expected, sealed, held-out or
                    planted answer, or a K-item label such as K4
  secret            secret-shaped text, by the kit's shape rules (gates/gates.py KIT_SHAPES); checked over
                    the whole file, not only the blocks
  personal data     an e-mail address other than a GitHub noreply or example address
A phrase counts also when a line break falls inside it: the rules read each block as one text. A block that
lacks a field, or has a Kind outside the Coach's list, is refused too. Each problem prints as
`<file>:<line>: <rule>`, never with the matched text, so the report itself cannot leak.

Absolute paths are redacted: a path inside the run folder or the kit becomes relative to it; any other
path under a known top folder (/Users, /home, /tmp, /var, /opt and the rest of ABS_PATH's list), a ~/ path and
a Windows drive path become `<path>`.

Exit 0 = bundle written (or check passed), 1 = refused, 2 = no TRIALS-PROPOSED.md or bad arguments.
Configuration: arguments only. Standard library only.
"""
import argparse
import importlib.util
import os
import re
import subprocess as sp
import sys
import tempfile
import time

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FIELDS = ('Kind', 'Count behind it', 'Run on the defect commit', 'Bar', 'Feeds', 'Removal condition',
          'Removes or merges', 'Test-set rerun needed', 'Row for memory/trials.md')
KINDS = ('gate script', 'prompt rule', 'tooling', 'method standing', 'removal', 'graduate')

HEADER = re.compile(r'^#\s+Proposed trials,(?P<run>[^,]*),(?P<at>[^\n]*)$')
BLOCK = re.compile(r'^##\s+\d+\.\s+\S')
SECTION = re.compile(r'^##\s')
FIELD_LINE = re.compile(r'^([A-Za-z][A-Za-z /.-]*):([^\n]*)$')

# rule -> patterns. Each pattern sets its own flags: re.I where it has it. A bare label (H2, K12, KEY.md) is matched in
# capitals only, and the personal-data pattern has no re.I, so its example and noreply exceptions hold in lower case
# only; it is the same pattern text as check_kit.py's address rule (tests/test_scrub_address_twins.py). The patterns
# run over a whole block at once, and the space between two words may be any run of white space, a line break
# included: a phrase the Coach's hard wrap splits over two lines is the same phrase.
_NB = r'(?<![A-Za-z0-9_])'     # not inside a word
_NA = r'(?![A-Za-z0-9_])'
_S = r'[\s_-]'                 # between two words: white space (line breaks too), `_` or `-`
RULES = (
    ('harm class', (
        re.compile(_NB + r'harm:\s*(?:H[0-4]|U)' + _NA, re.I),         # the SOURCE.md line, rater.md
        re.compile(_NB + r'harm' + _S + r'+class(?:es)?' + _NA, re.I),  # the words (prepost_check.py check 13)
        re.compile(_NB + r'H[0-4]' + _NA),                             # a bare label: H2, "classed H3"
        re.compile(_NB + r'raters\s+(?:H[0-4]|U)\s*/', re.I),
    )),
    ('security route', (
        re.compile(r'security' + _S + r'*route', re.I),
        re.compile(r'security' + _S + r'*private', re.I),
        re.compile(r'private' + _S + r'*by' + _S + r'*item', re.I),
        re.compile(r'private/\s*leads', re.I),
        re.compile(_NB + r'private' + _S + r'+(?:security' + _S + r'+)?(?:route|routes|routed|items?|leads?|findings?)'
                   + _NA, re.I),
        re.compile(_NB + r'released' + _S + r'+from' + _S + r'+private' + _NA, re.I),
    )),
    ('test-set answer', (
        re.compile(_NB + r'KEY\.md' + _NA),
        re.compile(_NB + r'answer' + _S + r'*(?:key|keys|list|lists|lines?)' + _NA, re.I),
        re.compile(_NB + r'(?:expected|sealed|held' + _S + r'*out|planted|known)\s+(?:\w+\s+){0,4}answers?' + _NA,
                   re.I),
        re.compile(_NB + r'K\d{1,3}' + _NA),
    )),
    ('personal data', (
        # the exceptions hold only when the domain ends there: example.com.<country> is a real domain
        re.compile(r'[A-Za-z0-9._%+-]+@(?!(?:example\.(?:com|org|net|invalid)|users\.noreply\.github\.com)'
                   r'(?![\w-]|\.[A-Za-z0-9-]))'
                   r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}'),
    )),
)


def rule_hits(start, lines):
    """(line number, rule) for each rule a pattern finds in lines, read as one text; start is the first line's
    number. A hit is reported at the line where it begins."""
    text = '\n'.join(lines)
    out = []
    for rule, pats in RULES:
        for p in pats:
            for m in p.finditer(text):
                out.append((start + text.count('\n', 0, m.start()), rule))
    return out


# The kit's shape rules, copied from gates/gates.py for when that file cannot be loaded. _shape_rules() uses the
# kit's own function when it can.
_LOCAL_SHAPES = (
    ('github_token', re.compile(r'(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{36,}')),
    ('github_pat', re.compile(r'(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{22,}')),
    ('sk_key', re.compile(r'(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{20,}')),
    ('aws_key_id', re.compile(r'(?<![A-Z0-9])A[KS]IA[0-9A-Z]{16}(?![0-9A-Z])')),
    ('slack_token', re.compile(r'(?<![A-Za-z0-9])xox[abprs]-[A-Za-z0-9-]{10,}')),
    ('jwt', re.compile(r'(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{8,}[.][A-Za-z0-9_-]{8,}[.][A-Za-z0-9_-]{8,}')),
    ('private_key', re.compile(r'-----BEGIN [A-Z ]{0,40}PRIVATE KEY-----')),
)


def _local_shape_rules(line):
    hits = []
    for name, rx in _LOCAL_SHAPES:
        for m in rx.finditer(line):
            t = m.group(0)
            if name == 'sk_key' and not (any(c.isdigit() for c in t) and any(c.islower() for c in t)
                                         and any(c.isupper() for c in t)):
                continue
            hits.append(name)
            break
    return hits


def _shape_rules():
    """The kit's own kit_shape_rules from gates/gates.py, loaded by path (that module only reads settings at
    import; it starts no process and writes nothing). The local copy when the file is missing or fails."""
    p = os.path.join(KIT, 'gates', 'gates.py')
    if os.path.exists(p):
        try:
            spec = importlib.util.spec_from_file_location('kit_gates_for_export', p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod.kit_shape_rules
        except Exception:   # any failure falls back to the same rules, kept here
            pass
    return _local_shape_rules


def kit_commit():
    try:
        r = sp.run(['git', '-C', KIT, 'rev-parse', 'HEAD'], capture_output=True, text=True, timeout=20)
    except (OSError, sp.SubprocessError):
        return 'unknown'
    head = r.stdout.strip()
    if r.returncode or not re.fullmatch(r'[0-9a-f]{40}', head):
        return 'unknown'
    try:
        st = sp.run(['git', '-C', KIT, 'status', '--porcelain', '--untracked-files=no'], capture_output=True,
                    text=True, timeout=20)
    except (OSError, sp.SubprocessError):
        st = None
    if st is None or st.returncode:     # unknown is never shown as a clean copy (self-run R20261204-3 D-5)
        return head + ' (local changes not read)'
    return head + ' (with local changes)' if st.stdout.strip() else head


# An absolute path: a Unix path starting at a known top folder, ~/..., or a Windows drive path. The look-behind
# keeps URLs (https://host/path) and relative paths (a/b) out. A path may follow a colon (`see:<path>`) or
# `file://`: the `//` of any other scheme is never followed by a top folder at its first slash.
_PATH_END = r'[^\s`\'"<>()\[\]{},;|]*'
ABS_PATH = re.compile(
    r'(?:(?<![\w.~/$-])|(?<=file://))'
    r'/(?:Users|home|root|private|tmp|var|opt|Volumes|mnt|srv|etc|usr|nix|workspace|data|media|run|net|afs|scratch'
    r'|cygdrive|Library)'
    r'(?=/|\b)' + _PATH_END
    + r'|(?<![\w/])~/' + _PATH_END
    + r'|(?<![\w])[A-Za-z]:\\' + r'[^\s`\'"<>()\[\]{},;|]*')


class Redactor:
    """Rewrites absolute paths in a line. Counts what it changed."""

    def __init__(self, run_dir):
        self.count = 0
        roots = {d.rstrip('/') for d in (run_dir, os.path.realpath(run_dir), KIT, os.path.realpath(KIT)) if d}
        self.roots = sorted((r for r in roots if r not in ('', '/')), key=len, reverse=True)
        home = os.path.expanduser('~')
        self.homes = sorted({h.rstrip('/') for h in (home, os.path.realpath(home)) if h not in ('', '/', '~')},
                            key=len, reverse=True)

    def _relative(self, root):
        def sub(m):
            self.count += 1
            rel = m.group(0)[len(root) + 1:]
            return rel or '.'
        return sub

    def _redact(self, m):
        self.count += 1
        return '<path>'

    def line(self, text):
        # Paths under the run folder or the kit first (they may sit under home), then home, then any absolute path.
        for root in self.roots:
            if root in text:
                text = re.sub(re.escape(root) + r'(?![\w.-])(?:/' + _PATH_END + r')?', self._relative(root), text)
        for h in self.homes:
            if h in text:
                text = re.sub(re.escape(h) + r'(?![\w.-])(?:/' + _PATH_END + r')?', self._redact, text)
        return ABS_PATH.sub(self._redact, text)


def parse(lines):
    """(header match or None, its line number or None, [(start line number, [lines])]) for each `## <n>.` block.
    A block ends at the next `## ` heading. Line numbers are 1-based."""
    header = header_n = None
    blocks, cur = [], None
    for i, ln in enumerate(lines, 1):
        if header is None and i <= 3:
            header = HEADER.match(ln) or None
            header_n = i if header else None
        if SECTION.match(ln):
            cur = None
            if BLOCK.match(ln):
                cur = (i, [ln])
                blocks.append(cur)
            continue
        if cur is not None:
            cur[1].append(ln)
    return header, header_n, blocks


def problems(path, lines, blocks, header_n):
    """Every (line number, rule) that refuses the export. The rules run over every line that reaches the bundle:
    the header line (its time is copied) and each block."""
    out = []
    shapes = _shape_rules()
    for i, ln in enumerate(lines, 1):        # secrets: the whole file
        for rule in shapes(ln):
            out.append((i, f'secret-shaped text ({rule})'))
    if header_n is not None:
        out += rule_hits(header_n, [lines[header_n - 1]])
    for start, blk in blocks:
        out += rule_hits(start, blk)
        seen = {}
        for k, ln in enumerate(blk):
            n = start + k
            m = FIELD_LINE.match(ln)
            if m and m.group(1) in FIELDS:
                seen.setdefault(m.group(1), (n, m.group(2).strip()))
        for f in FIELDS:
            if f not in seen:
                out.append((start, f'block lacks the field "{f}:"'))
            elif not seen[f][1]:
                out.append((seen[f][0], f'field "{f}:" is empty'))
        kind = seen.get('Kind')
        if kind and kind[1] and kind[1].strip().lower() not in KINDS:
            out.append((kind[0], f'Kind is not one of: {", ".join(KINDS)}'))
    return sorted(set(out))


def bundle(run_dir, header, blocks, red):
    at = (header.group('at').strip() or 'not recorded') if header else 'not recorded'
    kinds = {}
    for _, blk in blocks:
        k = next((ln.split(':', 1)[1].strip() for ln in blk if ln.startswith('Kind:')), '?')
        kinds[k] = kinds.get(k, 0) + 1
    out = ['# Coach proposals from an operator run', '',
           f'Kit commit: {kit_commit()}',
           f'Run folder: {os.path.basename(os.path.normpath(run_dir))}',
           f'Proposals written: {red.line(at)}',
           f'Exported: {time.strftime("%Y-%m-%d")}',
           f'Proposals: {len(blocks)} ({", ".join(f"{k} {n}" for k, n in sorted(kinds.items()))})',
           '',
           'Made by scripts/coach/export.py from the run\'s coach/TRIALS-PROPOSED.md. Absolute paths are shown as '
           '<path> or relative to the run folder. Nothing here has been applied anywhere. Each proposal is '
           'evidence from one run, for the kit owner to check (docs/coach-proposals-upstream.md).', '']
    for _, blk in blocks:
        body = [red.line(ln.rstrip()) for ln in blk]
        while body and not body[-1].strip():
            body.pop()
        out += body + ['']
    return '\n'.join(out).rstrip('\n') + '\n'


def _inside(path, roots):
    """The real path when it lies inside one of roots, else None."""
    real = os.path.realpath(path)
    for r in roots:
        r = os.path.realpath(r).rstrip(os.sep) + os.sep
        if real.startswith(r):
            return real
    return None


def main(argv):
    ap = argparse.ArgumentParser(prog='export.py', description='Export the Coach\'s proposed trials as an issue bundle.')
    ap.add_argument('--run', required=True, help='the run folder (holds coach/TRIALS-PROPOSED.md)')
    ap.add_argument('--out', help='where to write the bundle (default RUN/coach/EXPORT.md)')
    ap.add_argument('--check', action='store_true', help='check only; write nothing')
    a = ap.parse_args(argv)
    run_dir = os.path.realpath(os.path.expanduser(a.run))
    src = _inside(os.path.join(run_dir, 'coach', 'TRIALS-PROPOSED.md'), [run_dir])
    if src is None or not os.path.isfile(src):
        print(f'export.py: no coach/TRIALS-PROPOSED.md in {a.run}: is --run a run folder, and has the Coach '
              'written its proposed trials?', file=sys.stderr)
        return 2
    try:
        with open(src, encoding='utf-8') as f:
            lines = f.read().split('\n')
    except (OSError, UnicodeDecodeError) as e:
        print(f'export.py: cannot read {src}: {type(e).__name__}', file=sys.stderr)
        return 2
    header, header_n, blocks = parse(lines)
    shown = os.path.join(a.run, 'coach', 'TRIALS-PROPOSED.md')
    if not blocks:
        print(f'export.py: {shown}: no proposal blocks (## <n>. <change>); nothing to export', file=sys.stderr)
        return 1
    found = problems(src, lines, blocks, header_n)
    if found:
        for n, rule in found:
            print(f'{shown}:{n}: {rule}', file=sys.stderr)
        print(f'export.py: refused, {len(found)} problem(s); nothing written. Reword the block in your own copy '
              'and run again: nothing is stripped for you.', file=sys.stderr)
        return 1
    red = Redactor(run_dir)
    text = bundle(run_dir, header, blocks, red)
    if a.check:
        print(f'export.py: ok: {len(blocks)} proposal(s), {red.count} path(s) would be redacted; nothing written')
        return 0
    want = os.path.expanduser(a.out) if a.out else os.path.join(run_dir, 'coach', 'EXPORT.md')
    out = _inside(want, [run_dir, os.getcwd(), tempfile.gettempdir()])
    if out is None:
        print(f'export.py: --out {a.out} is outside the run folder, the current folder and the temp folder; '
              'nothing written', file=sys.stderr)
        return 2
    tmp = out + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(tmp, out)
    print(f'export.py: wrote {out}: {len(blocks)} proposal(s), {red.count} path(s) redacted. Read it whole before '
          'you paste it into the issue form.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
