#!/usr/bin/env python3
"""prepost_check.py: mechanical first-try checks for a roadmap fix before push (2026-11-11).

Catches the return reasons a script can see (REVISION-DIAGNOSIS.md): AC ids that disagree
across title/story/tests, AC ids already taken on main, in open PRs or in Brad's recent
claude/* branches, PR bodies calling a changed file untouched, AC examples with no test,
oversized diffs, and retyped string lists that already exist elsewhere.

Usage: prepost_check.py --worktree W --title-file T --body-file B [--base upstream/main] [--pr N]
Exit 0 = no FAIL (WARN lines still need a look). Exit 1 = at least one FAIL.
"""
import argparse, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # callers run python3 -I
import gates as G  # noqa: E402  (safe_path / checked: the arguments are agent-chosen)

def sh(args, cwd=None, check=True):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and p.returncode:
        raise SystemExit(f'command failed: {args}: {p.stderr.strip()[:300]}')
    return p.stdout

ap = argparse.ArgumentParser()
ap.add_argument('--worktree', required=True)
ap.add_argument('--title-file', required=True)
ap.add_argument('--body-file', required=True)
ap.add_argument('--base', default='upstream/main')
ap.add_argument('--pr', type=int, default=0, help='this PR number, if it already exists')
ap.add_argument('--repo', default='DrBradStanfield/roadmap')
a = ap.parse_args()
try:
    W, title_file, body_file = G.safe_path(a.worktree), G.safe_path(a.title_file), G.safe_path(a.body_file)
    BASE, REPO = G.checked(a.base, G.REF_RE, 'ref'), G.checked(a.repo, G.REPO_RE, 'repo')
except G.GateError as e:
    raise SystemExit(f'prepost_check: {e}')
title = open(title_file).read().strip()
body = open(body_file).read()
out = []
def res(level, msg): out.append((level, msg))

# --- coordination guards (2026-11-13): a pause file or a HOLD.md beside the PR text blocks posting
import os as _os
_slug_dir = _os.path.dirname(title_file)
_batch_dir = _os.path.dirname(_slug_dir)
if _os.path.exists(_os.path.join(_slug_dir, 'HOLD.md')):
    res('FAIL', f'HOLD.md in {_slug_dir}: this fix is held; read it before posting')
if _os.path.exists(_os.path.join(_batch_dir, 'POSTING-PAUSED.md')) and not _os.path.exists(_os.path.join(_batch_dir, 'DIRECTIVES-ACK.md')):
    res('FAIL', f'POSTING-PAUSED.md in {_batch_dir} and no DIRECTIVES-ACK.md: read the directives file there and write the ack first')

base = sh(['git', 'merge-base', BASE, 'HEAD'], cwd=W).strip()
files = [f for f in sh(['git', 'diff', '--name-only', f'{base}...HEAD'], cwd=W).split() if f]
diff = sh(['git', 'diff', '-U0', f'{base}...HEAD'], cwd=W)

# --- added AC lines in the story
STORY = 'docs/user-stories.md'
story_diff = sh(['git', 'diff', '-U0', f'{base}...HEAD', '--', STORY], cwd=W)
added_ac = [l[1:] for l in story_diff.splitlines() if l.startswith('+') and not l.startswith('+++') and re.search(r'\bAC\d+[a-z]?\b', l)]
ac_ids_story = sorted(set(re.findall(r'\bAC(\d+[a-z]?)\b', ' '.join(l.split(':')[0] for l in added_ac))))
us_in_title = re.findall(r'\bUS-(\d+)\b', title)
ac_in_title = re.findall(r'\bAC(\d+[a-z]?)\b', title)

# 1. title, story, tests and comments agree on the AC id
if not ac_in_title:
    res('WARN', 'title names no AC id')
for ac in ac_in_title:
    if added_ac and ac not in ac_ids_story:
        res('FAIL', f'title says AC{ac} but the story diff adds {["AC"+x for x in ac_ids_story]}')
test_files = [f for f in files if re.search(r'\.test\.(t|j)sx?$', f)]
for ac in ac_in_title:
    hits = [f for f in test_files if re.search(rf'\bAC{ac}\b', open(f'{W}/{f}', errors='ignore').read())]
    if test_files and not hits:
        res('FAIL', f'no changed test file names AC{ac}')
stale = set(re.findall(r'\bAC(\d+[a-z]?)\b', diff)) - set(ac_in_title) - set(ac_ids_story)
for f in files:
    if f == STORY: continue
    for l in sh(['git', 'diff', '-U0', f'{base}...HEAD', '--', f], cwd=W).splitlines():
        if l.startswith('+') and not l.startswith('+++'):
            for ac in re.findall(r'\b(?:US-\d+ )?AC(\d+[a-z]?)\b', l):
                if ac_in_title and ac not in ac_in_title and ac not in ac_ids_story:
                    res('WARN', f'{f} adds a line naming AC{ac}, not the title AC (check it is a reference, not a stale id): {l[1:80].strip()}')

# 2. AC id free on main, open PRs, recent claude/* branches
_STORY_HEAD = re.compile(r'(#+)\s*US-(\d+)\b')
_ANY_HEAD = re.compile(r'(#+)\s')
# A criterion is defined by a line indented at most 3 spaces that starts with its label, unless a plain word follows
# the label ("- AC12c (2026-11-30, ...): ..." and "- AC2: ..." define; "AC39 note", "AC5 RETIRED" and "AC41 tests:"
# annotate). A per-criterion test list indented 4 or more adds no id either. On main 2026-12-01: 1,382 defining
# lines, 10 annotations, 3 indented test-list lines.
_DEFINES = re.compile(r' {0,3}[-*]?\s*\**AC(\d+[a-z]?)\b(?!\**\s+[A-Za-z])')

def story_of_lines(text):
    """{line number: story id or None}. A story runs from its heading to the next heading of the same or a higher
    level, so a later "## Epic" or "## Coverage" section belongs to no story."""
    out, current, level = {}, None, 0
    for n, line in enumerate(text.splitlines(), 1):
        m = _STORY_HEAD.match(line)
        if m:
            current, level = m.group(2), len(m.group(1))
        else:
            h = _ANY_HEAD.match(line)
            if h and current is not None and len(h.group(1)) <= level:
                current = None
        out[n] = current
    return out

def story_block(ref_text, us):
    """Every line under a heading for story US-<us> (main has carried two blocks with one id). None when the story
    is not there. Line scan, not one regex: with re.S a heading's '.*$' ran to the end of the file, so the old check
    could not fire for a story that exists and fired for any new story (2026-12-01)."""
    owner = story_of_lines(ref_text)
    found = any(o is not None and int(o) == int(us) for o in owner.values())
    if not found: return None
    return [l for n, l in enumerate(ref_text.splitlines(), 1)
            if owner[n] is not None and int(owner[n]) == int(us) and not _STORY_HEAD.match(l)]

def story_has(ref_text, us, ac):
    """True when story US-<us> on the ref already defines AC<ac>."""
    block = story_block(ref_text, us)
    return bool(block) and any(m and m.group(1) == ac for m in map(_DEFINES.match, block))

def new_labels(story_diff, head_story, base_story):
    """(us, ac) for every criterion this diff newly defines. The story is the heading above the line, not the title's.
    The same (story, id) on a removed line is an edit of that criterion, so it is not new."""
    us_new, us_old = story_of_lines(head_story), story_of_lines(base_story)
    removed, added, old_n, new_n = set(), [], 0, 0
    for l in story_diff.splitlines():
        h = re.match(r'@@ -(\d+)(?:,\d+)? \+(\d+)', l)
        if h:
            old_n, new_n = int(h.group(1)), int(h.group(2)); continue
        if l.startswith('+') and not l.startswith('+++'):
            m = _DEFINES.match(l[1:])
            if m: added.append((us_new.get(new_n), m.group(1)))
            new_n += 1
        elif l.startswith('-') and not l.startswith('---'):
            m = _DEFINES.match(l[1:])
            if m: removed.add((us_old.get(old_n), m.group(1)))
            old_n += 1
    return sorted({(us, ac) for us, ac in added if us and (us, ac) not in removed})

def taken_labels(story_diff, head_story, base_story, main_story):
    """New criterion ids that the story already defines on main."""
    return [(us, ac) for us, ac in new_labels(story_diff, head_story, base_story) if story_has(main_story, us, ac)]

main_story = sh(['git', 'show', f'{BASE}:{STORY}'], cwd=W)
us = us_in_title[0] if us_in_title else None
_head_story = sh(['git', 'show', f'HEAD:{STORY}'], cwd=W, check=False) if STORY in files else ''
_base_story = sh(['git', 'show', f'{base}:{STORY}'], cwd=W, check=False) if STORY in files else ''
for _us, _ac in taken_labels(story_diff, _head_story, _base_story, main_story):
    res('FAIL', f'US-{_us} AC{_ac} already exists on {BASE}; pick the next free id or a letter suffix')
prs = json.loads(sh(['gh', 'pr', 'list', '-R', REPO, '--state', 'open', '--limit', '100', '--json', 'number,files']))
for p in prs:
    if p['number'] == a.pr or not any(x['path'] == STORY for x in p['files']): continue
    d = sh(['gh', 'pr', 'diff', str(p['number']), '-R', REPO], check=False)
    for ac in ac_ids_story:
        if us and re.search(rf'^\+\s*[-*]?\s*\**AC{ac}\b', d, re.M) and re.search(rf'\bUS-{us}\b', d):  # label at line start only (2026-11-27: '+... US-16 AC2a' inside another AC is a reference, not a claim)
            res('FAIL', f'open PR #{p["number"]} also adds a line with AC{ac} in a US-{us} story diff')
refs = sh(['git', 'ls-remote', 'https://github.com/DrBradStanfield/roadmap.git', 'refs/heads/claude/*'], cwd=W, check=False).split('\n')
br = [r.split('\t')[1] for r in refs if '\t' in r]
if br:
    sh(['git', 'fetch', '-q', 'https://github.com/DrBradStanfield/roadmap.git'] + [f'+{b}:refs/remotes/brad/{b[len("refs/heads/"):]}' for b in br], cwd=W, check=False)
    for b in br:
        name = 'brad/' + b[len('refs/heads/'):]
        age = sh(['git', 'log', '-1', '--format=%ct', name], cwd=W, check=False).strip()
        if not age or int(age) < int(sh(['date', '+%s']).strip()) - 7 * 86400: continue
        d = sh(['git', 'diff', '-U0', f'{BASE}...{name}', '--', STORY], cwd=W, check=False)
        if not d.strip(): continue
        btext = sh(['git', 'show', f'{name}:{STORY}'], cwd=W, check=False).split('\n')
        heads = [(i, m.group(1)) for i, l in enumerate(btext) for m in [re.match(r'^#+ .*?\bUS-(\d+)\b', l)] if m]
        def story_at(i):  # the US id whose section holds 0-based line i of the branch's story file
            prev = [u for j, u in heads if j <= i]
            return prev[-1] if prev else None
        for hunk in re.finditer(r'^@@ -\S+ \+(\d+)(?:,(\d+))? @@.*\n((?:[-+].*\n?)*)', d, re.M):
            start = int(hunk.group(1)) - 1
            added = [l[1:] for l in hunk.group(3).split('\n') if l.startswith('+')]
            for k, line in enumerate(added):
                for ac in ac_ids_story:
                    if us and re.match(rf'^\s*[-*]?\s*\**AC{ac}\b', line) and story_at(start + k) == us:
                        res('FAIL', f"Brad's branch {name} adds US-{us} AC{ac} in the story; it will take the id first")

# 3. body calls a changed file untouched
for m in re.finditer(r'`([\w./-]+\.\w+)`((?:(?!\.\s)[^\n]){0,80}?)\b(untouched|unchanged|not touched|not changed|no change)', body, re.I):
    path = m.group(1)
    if any(f.endswith(path) for f in files):
        res('FAIL', f'body says `{path}` is {m.group(3)}, but the diff changes it')
    for extra in re.findall(r'`([\w./-]+\.\w+)`', m.group(2)):
        if any(f.endswith(extra) for f in files):
            res('FAIL', f'body says `{extra}` is {m.group(3)}, but the diff changes it')
for m in re.finditer(r'\b(untouched|unchanged|not touched|no change)[^.\n]{0,40}`([\w./-]+\.\w+)`', body, re.I):
    path = m.group(2)
    if any(f.endswith(path) for f in files):
        res('FAIL', f'body says `{path}` is {m.group(1)}, but the diff changes it')

# 4. AC examples appear in a test
tests_text = '\n'.join(open(f'{W}/{f}', errors='ignore').read() for f in test_files)
for l in added_ac:
    for ex in re.findall(r'`([^`]{2,30})`|"([^"]{2,30})"', l):
        ex = next(x for x in ex if x)
        if re.search(r'\.(tsx?|jsx?|mjs|md|json|swift)$', ex): continue
        if ex.lower() not in tests_text.lower():
            res('WARN', f'AC example "{ex}" does not appear in any changed test file')

# 5. size budget
# Golden files regenerated by the repo's own golden test (*.golden.json) are generated data: they are counted and
# reported, but not against the budget, since they must move in the same commit as the behaviour (2026-11-18, Austin's
# session; the body must still explain them).
_num = [x.split('\t') for x in sh(['git', 'diff', '--numstat', f'{base}...HEAD'], cwd=W).splitlines() if x]
gen = sum(int(n[0]) for n in _num if n[0].isdigit() and n[-1].endswith('.golden.json'))
add = sum(int(n[0]) for n in _num if n[0].isdigit() and n[-1] != STORY and not n[-1].endswith('.golden.json'))
if gen: res('WARN', f'{gen} added lines in regenerated *.golden.json, outside the budget; the body must say why it moved')
if add > 250: res('FAIL', f'{add} added lines outside the story (budget 150; over 250 is split)')
elif add > 150:
    # 2026-11-30 (Austin approved: a warning that forces a stated reason, not a hard stop): 151 to 250 lines pass only when the
    # body has a line starting 'Size:' that gives the count and why the change is not split.
    # Only text a reader sees counts: no code fences, HTML comments or generated block. Any 'Size:' line may qualify.
    # It must give the count as '<count> added lines' or '<count> lines' and a reason after 'because' (not the
    # '<why ...>' placeholder from the message below).
    import pr_facts as _PF0
    _seen = re.sub(r'```.*?```|<!--.*?-->', '', _PF0.outside_block(body), flags=re.S)
    _size = [l for l in re.findall(r'^Size:.*$', _seen, re.M)
             if re.search(r'(?<![\w.,#])' + str(int(add)) + r'\s+(?:added\s+)?lines\b', l)
             and re.search(r'\bbecause\s+(?!<)\S', l)]
    if _size:
        res('WARN', f'{add} added lines outside the story (budget 150); the body explains: "{_size[0].strip()[:120]}"')
    else:
        res('FAIL', f'{add} added lines outside the story (budget 150): add a body line "Size: {add} added lines outside '
                    f'the story, over the 150 aim, because <why it is not split>"')

# 6. retyped string lists that already exist on base
for l in diff.splitlines():
    if not l.startswith('+') or l.startswith('+++'): continue
    strs = re.findall(r"'([^'\n]{2,30})'|\"([^\"\n]{2,30})\"", l)
    strs = [next(x for x in s if x) for s in strs]
    if len(strs) >= 3:
        pat = '.{0,12}'.join(re.escape(s) for s in strs[:3])
        hit = sh(['git', 'grep', '-n', '-P', '-I', '-e', pat, base, '--', ':!*.test.*', ':!docs/', ':!extensions/*/assets/*', ':!**/*.min.js'], cwd=W, check=False).strip()
        if hit:
            res('WARN', f'added list starting {strs[:3]} already exists on base ({hit.splitlines()[0][:120]}); import it instead of retyping')

# 7. house prose
for name, text in (('title', title), ('body', body), ('story', '\n'.join(added_ac))):
    if '\u2014' in text: res('FAIL', f'{name} contains an em dash')
    if re.search(r'load-bearing', text, re.I): res('FAIL', f'{name} says "load-bearing"')
# Sign-off line: the agent's name is a setting in the public kit (AGENT_NAME); unset fails closed.
_agent = _os.environ.get('AGENT_NAME', '')
if not _agent: res('FAIL', 'AGENT_NAME is not set, so the "Prepared by" attribution line cannot be checked')
elif f'Prepared by {_agent}' not in body: res('FAIL', f'body lacks the "Prepared by {_agent}" attribution line')

# 8. facts that go stale are generated, not hand-written (2026-11-19: about a third of review blocks in the Nov 17-19
# batches were overlap sentences, open-PR counts or test totals that had gone false by publish time).
import pr_facts as _PF
if _PF.MARKER not in body and _PF.START not in body:
    res('FAIL', f'body has no "{_PF.MARKER}" line; put it where the overlap / files / test-count facts go (new_pr.py fills it)')
hand = _PF.outside_block(body)
for pat, what in ((r'\b(?:\d+|no|none of the|no other|one|two|three) (?:other )?open (?:pull requests?|PRs?)\b', 'an open-PR count or overlap claim'),
                  (r'\bopen PRs? (?:also )?(?:edits?|touch(?:es)?|lists?|changes?)\b', 'an overlap claim'),
                  (r'\b\d+ commits? behind\b', 'a behind-main count')):
    m = re.search(pat, hand, re.I)
    if m: res('FAIL', f'body states {what} by hand ("{m.group(0)}"); the generated block says it at posting time')
m = re.search(r'\b\d+ (?:test )?files?\W{1,3}\d+ tests\b', hand, re.I)
if m: res('WARN', f'body states a test total by hand ("{m.group(0)}"); keep it only if it is the new tests, not a suite total')

# 9. claims first: claims.md beside the body, an untested section, and readers of a changed shared rule
claims_p = _os.path.join(_slug_dir, 'claims.md')
if not _os.path.exists(claims_p):
    res('FAIL', 'no claims.md beside the PR text: write claims (input -> result -> test) before the body')
if not re.search(r'^#+\s*(not tested|further testing needed)', body, re.I | re.M):
    res('FAIL', 'body has no "Not tested" (or "Further testing needed") section; what no test shows goes there')
if any(f.startswith('packages/health-core/src/') and not re.search(r'\.test\.tsx?$', f) for f in files):
    ct = open(claims_p, errors='ignore').read() if _os.path.exists(claims_p) else ''
    if not re.search(r'^#+\s*readers\b', ct, re.I | re.M):
        res('FAIL', 'shared health logic changed: claims.md needs a "## Readers" section listing every reader of the '
                    'changed rule (plan, reminders, form, upload, iPhone engine, MCP/CLI) and the test that makes them agree')

# 10. universal claims (2026-11-28, Austin approved): the commonest send-back was a claim broader than its test
# (#2262 "any import form" took five rounds; #2255 "as on main"). Each sentence in the body or the added story lines
# that says any/every/all <forms|inputs|cases|...>, never/always, or "as on main" must be listed in claims.md under
# "## Universal claims" with the test or enumeration that proves it, or be narrowed.
def _sents(t):
    t = re.sub(r'```.*?```', '', t, flags=re.S); t = re.sub(r'`[^`]*`', '', t)
    t = re.sub(re.escape(_PF.START) + r'.*?' + re.escape(getattr(_PF, 'END', _PF.START)), '', t, flags=re.S) if _PF.START in t else t
    t = ' '.join(l for l in t.splitlines() if not l.lstrip().startswith('>'))
    return [x.strip() for x in re.split(r'(?<=[.!?])\s+', t) if x.strip()]
_UNIV = re.compile(r"\b(any|every|all)\b[^.;:]{0,40}?\b(forms?|inputs?|cases?|ways?|paths?|variants?|shapes?|values?)\b"
                   r"|\b(never|always)\b|\b(as on main|same as (?:on )?main|unchanged from main|as main does)\b", re.I)
_SKIP = re.compile(r'invented|made-up|mutant|never opened as a PR', re.I)
_univ = [x for x in _sents(body + '\n' + '\n'.join(added_ac)) if _UNIV.search(x) and not _SKIP.search(x)]
if _univ:
    _ct = open(claims_p, errors='ignore').read() if _os.path.exists(claims_p) else ''
    if not re.search(r'^#+\s*universal claims\b', _ct, re.I | re.M):
        res('FAIL', f'{len(_univ)} universal claim(s) in the body/story and claims.md has no "## Universal claims" section '
                    'listing each with its proof (test, enumeration or probe), e.g. "' + _univ[0][:90] + '"')
    for x in _univ:
        res('WARN', f'universal claim, check it is proven or narrowed: "{x[:140]}"')

# 11. self-mock (2026-11-29, loop-lessons A1, Austin approved): a changed test that vi.mock()s a module this diff
# changes cannot see the change (#1968: the pin test mocked ./reminders with its own copy of the sentence; Brad asked
# for an assertion on the real class). Let through when another changed test imports the module unmocked.
_MOCK = re.compile(r"""vi\.(?:do)?[mM]ock\(\s*['"](\.[^'"]+)['"]""")
_prod = {f for f in files if not re.search(r'\.(test|spec)\.[cm]?[jt]sx?$', f)}
_tsrc = {t: open(f'{W}/{t}', errors='ignore').read() for t in files
         if re.search(r'\.(test|spec)\.[cm]?[jt]sx?$', t) and _os.path.exists(f'{W}/{t}')}
def _mock_target(t, spec):
    p = _os.path.normpath(_os.path.join(_os.path.dirname(t), spec))
    return next((p + e for e in ('', '.ts', '.tsx', '.js', '.mjs', '.jsx', '/index.ts', '/index.tsx') if p + e in _prod), None)
for _t, _s in _tsrc.items():
    for _spec in _MOCK.findall(_s):
        _hit = _mock_target(_t, _spec)
        if not _hit:
            continue
        _stem = re.escape(_os.path.splitext(_os.path.basename(_hit))[0])
        _real = any(re.search(rf"""(from\s*|import\(\s*)['"][^'"]*/{_stem}(\.[cm]?[jt]sx?)?['"]""", _o)
                    and not re.search(rf"""vi\.(?:do)?[mM]ock\(\s*['"][^'"]*/{_stem}(\.[cm]?[jt]sx?)?['"]""", _o)
                    for _u, _o in _tsrc.items() if _u != _t)
        if not _real:
            res('WARN', f'{_t} mocks {_spec}, which this diff changes ({_hit}); add one assertion on the real module '
                        'or say in NOTES why the mock is enough (#1968)')

# 12. net prod-LOC by script (2026-11-29, Meta catching-tests paper re-read, Austin approved). The maintainer sent
# back #2235, #2244, #2255 and #2257 for a wrong or missing net prod-LOC; three of the four were raised by none of our
# checkers, and hand counts kept folding comment lines in. netloc.py counts code lines only (CLAUDE.md: tests and
# comments never count). The newest commit's whole-branch number, and every number in the body's own text, must match;
# '(netloc.py +N: reason)' in that message turns a difference into a WARN with the reason shown.
import netloc as _NL
_nl = _NL.count(W, BASE, 'HEAD')
_msgs = [m for m in sh(['git', 'log', '--no-merges', '--format=%B%x00', f'{base}..HEAD'], cwd=W).split('\0') if m.strip()]   # merges bring in the maintainer's messages
_newest = _msgs[0] if _msgs else ''
_net = _nl['net']
_said = _NL.branch_number(_newest)   # the newest commit only: an older commit's number is stale by definition
_dataf = ', '.join(_nl['data_files'])
res('INFO', f'netloc.py net prod-LOC {_NL.fmt(_nl)}' + (f'; data files not counted: {_dataf}' if _dataf else ''))
if _nl['files'] and _said is None:
    res('WARN', f'the newest commit message states no net prod-LOC for the whole branch (CLAUDE.md: every change states it); '
                f'netloc.py counts {_NL.fmt(_nl)}')
elif _said is not None and _said != _nl['net']:
    if _NL.override(_newest) == _nl['net']:
        res('WARN', f'newest commit message states net prod-LOC {_said:+d} and explains the netloc.py count {_nl["net"]:+d}; '
                    'check the reason holds')
    else:
        res('FAIL', f'newest commit message states net prod-LOC {_said:+d}; netloc.py counts {_NL.fmt(_nl)} '
                    '(comments, tests, blank lines and docs never count). Write the script\'s number, or keep yours and add '
                    f'"(netloc.py {_nl["net"]:+d}: <why a line counts differently>)"')
for _n in _NL.stated_numbers(hand):
    if _n != _nl['net']:
        res('FAIL', f'body states net prod-LOC {_n:+d} by hand; netloc.py counts {_NL.fmt(_nl)}. The generated block prints it')

# 13. nothing posted carries a 'VERDICT:' line or the loop's private harm class (v0.9, process.md rules 8 and 11).
# What is posted: the title, the body file as given (new_pr.py passes the final one) and the message of every commit
# the branch adds to its base, merge commits included (their messages are pushed too).
_posted = [('title', title), ('body', body)]
for _c in sh(['git', 'log', '--format=%h%x01%B%x00', f'{base}..HEAD'], cwd=W).split('\0'):
    _h, _sep, _m = _c.strip().partition('\x01')
    if _sep: _posted.append((f'commit message {_h}', _m))
for _what, _text in _posted:
    for _l in G.verdict_lines(_text):
        res('FAIL', f'{_what} has a line starting "VERDICT:" (the auto-ship workflow reacts to one; never post it): {_l[:60]!r}')
    for _hit in G.harm_class_hits(_text):
        res('FAIL', f'{_what} names the private harm class ({_hit!r}); it is the loop\'s own estimate and is never posted')

fails = [m for l, m in out if l == 'FAIL']
for l, m in out: print(f'{l}: {m}')
print(f'prepost_check: {len(fails)} FAIL, {sum(l == "WARN" for l, _ in out)} WARN; files={len(files)} added={add} AC(story)={ac_ids_story} title AC={ac_in_title}')
sys.exit(1 if fails else 0)
