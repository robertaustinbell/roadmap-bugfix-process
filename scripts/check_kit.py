#!/usr/bin/env python3
"""Integrity check for this kit. Standard library only.

    python3 scripts/check_kit.py [repo_root]      exit 0 = clean, 1 = problems, 2 = not a git checkout

Checks every file git knows about (tracked, plus untracked files that are not ignored):

1. Public scrub. No local machine paths, private runtime names, personal phone numbers or
   e-mail addresses, transport artifacts or style bans, in file names or contents. Findings print the
   file, line and category only, never the matched text, so the report itself cannot leak.
2. Files that must not be published: symlinks, macOS metadata (`.DS_Store`, `._*`), empty files.
3. Relative links in Markdown resolve to a file (and to a heading, when a #fragment is given).
4. Required rules. Each rule in RULES must appear in its own file under its own heading, outside
   HTML comments and code blocks. Moving a rule into a comment, a code block or another
   section fails, so a rule cannot be quietly disabled.
5. Every agent template in agents/ is linked from at least one page, so none is orphaned. Only a Markdown link
   from another page that resolves to the template's path counts (the links check 3 reads); a file name in prose,
   a code span, a code block or an HTML comment is not a link.
6. Every skill in skills/ is valid for both the Agent Skills standard (Claude and others) and
   Hermes Agent: only standard frontmatter fields, a name that matches its folder, a
   description of 1024 characters or less whose first sentence fits Hermes's 60, string-only metadata, no links that leave the skill
   folder (it may be installed on its own), and a command named in it that exists in the kit.

What it does not prove: that the rules are followed, that the docs are correct, or that
nothing private is phrased in a way these patterns miss. A human still reviews each public change.
"""
import bisect
import os
import re
import subprocess as sp
import sys

# category -> pattern. Matching is case-insensitive.
SCRUB = {
    'local path': r'/Users/[A-Za-z]|/home/[a-z][a-z0-9_-]*/|[A-Z]:\\Users\\',
    'private runtime folder': r'\.hermes\b',
    'private agent name': r'\bbobert\b|\bherbert\b',
    'private messaging channel': r'\btelegram\b|\bdiscord\b',
    'vendor product name in docs': r'\bchatgpt\b',
    'banned phrase': r'load-bearing',
    'em dash': '\u2014',
    'phone number': r'(?<![\w.-])(?:\+?1[ .-]?)?\(?[2-9]\d{2}\)?[ .-]\d{3}[ .-]\d{4}(?![\w-])',
    # the exceptions hold only when the domain ends there (scripts/coach/export.py has the same rule)
    'e-mail address': r'[A-Za-z0-9._%+-]+@(?!(?:example\.(?:com|org|net|invalid)|users\.noreply\.github\.com)'
                      r'(?![\w-]|\.[A-Za-z0-9-]))'
                      r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}',
    'transport artifact': r'\[(?:output )?truncated\]|<truncated>|\b\d[\d,]* (?:bytes|lines|chars|characters|tokens) omitted\b',
}

# (path, category, why). Path-bound, not file-wide: only that file may contain that category.
ALLOW = [
    ('data/pr-outcomes.csv', 'private messaging channel',
     "titles of the upstream repo's own public PRs about its Discord bot"),
    ('scripts/check_kit.py', None, 'this file defines the patterns'),
    ('LICENSE', 'e-mail address', 'licence text'),
    ('gates/prepost_check.py', 'banned phrase', 'the pattern the house-prose gate refuses'),
    ('gates/fixtures/ci-log-gitleaks-failure.txt', 'local path', 'GitHub Actions runner paths (/home/runner) in a public CI log'),
    ('gates/fixtures/ci-log-unit-failure.txt', 'local path', 'GitHub Actions runner paths (/home/runner) in a public CI log'),
    ('gates/fixtures/ci-log-unit-failure.txt', 'em dash', 'an upstream test name, kept byte for byte so the log parser test is real'),
    ('gates/test_gates.py', 'local path', 'a GitHub Actions runner path (/home/runner) in a CI log sample'),
]

# (file, heading text, phrase). The phrase must sit under that heading (any level), outside
# comments and code, exactly once in the file's active text.
RULES = [
    ('README.md', 'Hard nevers', 'Never merge'),
    ('README.md', 'Hard nevers', 'One fix per PR'),
    ('README.md', 'Hard nevers', 'never contain a `VERDICT:` line'),
    ('docs/scorecard-and-test-set.md', 'Sealed answers and held-out cases', 'never in this repo'),
    ('docs/scorecard-and-test-set.md', 'What counts as evidence', 'Failures count the same as passes'),
]

TEXT_EXT = {'.example', '.tsv', '.md', '.py', '.json', '.txt', '.csv', '.css', '.tsx', '.ts', '.js', '.mjs', '.yml', '.yaml', '.toml', '.sh', ''}
TEXT_EXT |= {'.log', '.html'}   # 2026-12-02: the publisher's fixture (publisher/fixture/) holds an item folder's logs and a page
BINARY_OK = {'.png', '.mp4', '.jpg', '.jpeg', '.gif', '.svg', '.pdf'}


class NotACheckout(Exception):
    """The folder is not the top of a git checkout, so the files to check cannot be listed."""


def git_files(root):
    """Every file git knows about in the checkout whose top folder is root. NotACheckout when root is a plain copy,
    a folder inside some other checkout, or git cannot be run."""
    try:
        top = sp.run(['git', 'rev-parse', '--show-toplevel'], cwd=root, capture_output=True, text=True)
        if top.returncode or os.path.realpath(top.stdout.rstrip('\n')) != os.path.realpath(root):
            raise NotACheckout(root)
        out = sp.run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=root,
                     capture_output=True, text=True)
    except OSError:
        raise NotACheckout(root)
    if out.returncode:
        raise NotACheckout(root)
    return sorted({f for f in out.stdout.split('\0') if f and os.path.lexists(os.path.join(root, f))})


FENCE_RE = re.compile(r'( *)(`{3,}|~{3,})')
LIST_ITEM_RE = re.compile(r'( *)([-+*]|[0-9]{1,9}[.)])( +|$)')
HEADING_RE = re.compile(r' {0,3}(#{1,6})(?:[ \t]+|$)')   # the one heading rule: active(), anchors(), sections()


def heading(ln):
    """(level, text) when the line is a heading as GitHub (CommonMark) reads it, else None: up to 3 spaces, 1 to 6
    '#', then a space, a tab or the end of the line. An optional closing run of '#' is not part of the text when a
    space or a tab comes before it, or when it is all there is. A line scan: linear on any line (self-run
    R20261205-4 D-15; the old pattern `^(#{1,6})\\s+(.+?)\\s*#*\\s*$` took no indented heading and was super-linear)."""
    m = HEADING_RE.match(ln)
    if not m:
        return None
    text = ln[m.end():].rstrip(' \t')
    core = text.rstrip('#')
    if core and core[-1] not in ' \t':     # a '#' with no space or tab before it is part of the text
        return len(m.group(1)), text
    return len(m.group(1)), core.rstrip(' \t')


def active(md, indented=True):
    """Markdown with HTML comments and fenced code blocks blanked, line numbers kept.

    With indented (the default) indented code blocks are blanked too, as GitHub (CommonMark) renders them: a line
    indented 4 or more spaces past the content of the open list item (0 outside a list) that follows a blank line, a
    heading or another such line. A paragraph's own lines are text whatever their indent, and so is a list item's
    second paragraph indented to its content. A fence and its closing fence may sit up to 3 spaces past that content.
    Tabs count to the next multiple of 4. Self-run R20261204-3 D-1: a rule or a template link kept only in an
    indented code block read as live. indented=False is the reading of the checks that must fail closed on such text
    (the links check 3 and check 6 test, the "one home" count of check 4)."""
    md = re.sub(r'<!--.*?(?:-->|\Z)', lambda m: '\n' * m.group(0).count('\n'), md, flags=re.S)
    out, fence, fence_at = [], None, 0
    items, opens = [], True   # content indents of the open list items; a code block may open (or goes on) here
    for raw in md.split('\n'):
        ln = raw.expandtabs(4) if indented else raw
        lead = len(ln) - len(ln.lstrip(' '))
        if fence:
            m = FENCE_RE.match(ln)
            if m and m.group(2)[0] == fence[0] and ln.strip() == m.group(2) and len(m.group(2)) >= len(fence) \
                    and len(m.group(1)) <= fence_at:
                fence, opens = None, True
            out.append('')
            continue
        if not ln.strip():
            out.append('')
            opens = True
            continue
        if indented and (opens or HEADING_RE.match(ln) or FENCE_RE.match(ln)):
            while items and lead < items[-1]:      # a block left of an open item's content closes that item
                items.pop()
        base = items[-1] if items else 0
        if indented and opens and lead >= base + 4:   # opens stays true through the code block's own lines
            out.append('')
            continue
        m = FENCE_RE.match(ln)
        if m and len(m.group(1)) <= base + 3:
            fence, fence_at = m.group(2), base + 3   # its closing fence: up to 3 spaces past the same content
            out.append('')
            continue
        m = LIST_ITEM_RE.match(ln) if indented else None
        if m and lead < base + 4:
            gap = len(m.group(3))
            items.append(lead + len(m.group(2)) + (gap if 1 <= gap <= 4 else 1))
        out.append(raw)
        opens = bool(HEADING_RE.match(ln))
    return '\n'.join(out)


def drop_code_spans(text):
    """text with each code span replaced by the line breaks it held, as GitHub (CommonMark) reads spans: a run of n
    backticks opens a span that the next run of exactly n backticks closes, across line breaks but not past a blank
    line; a run with no such closer is text. A backslash before an opening run makes its first backtick text (inside
    a span a backslash is text). Linear in the length of text, whatever the backticks. Self-run R20261204-3 D-1: a
    link in a span opened by two backticks, or wrapped over a line break, read as a link."""
    out = []
    for part in re.split(r'(\n[ \t]*\n)', text):
        runs = [(m.start(), m.end()) for m in re.finditer(r'`+', part)]
        by_len = {}
        for i, (a, b) in enumerate(runs):
            by_len.setdefault(b - a, []).append(i)
        keep, at, i = [], 0, 0
        while i < len(runs):
            a, b = runs[i]
            k = a
            while k > 0 and part[k - 1] == '\\':
                k -= 1
            if (a - k) % 2:                        # an escaped first backtick: the run opens one shorter
                a += 1
            later = by_len.get(b - a, [])
            j = later[bisect.bisect_right(later, i)] if bisect.bisect_right(later, i) < len(later) else None
            if j is None:
                i += 1
                continue
            keep += [part[at:a], '\n' * part.count('\n', a, runs[j][1])]
            at, i = runs[j][1], j + 1
        keep.append(part[at:])
        out.append(''.join(keep))
    return ''.join(out)


# An inline link or image, [text](path) or ![text](path "title"). The text holds no bracket, so a link whose text holds
# one is read from its last [, with the same path. The path holds no unescaped parenthesis but a balanced pair with
# none inside, as in a(1).md, and a backslash takes the next character into it, as GitHub reads x\(1.md. A scan from one
# [ stops at the next unescaped ( or ): each character is read a bounded number of times.
INLINE_LINK_RE = re.compile(r'\[[^\[\]\n]*\]\(((?:[^()\s\\]|\\.|\((?:[^()\s\\]|\\.)*\))+)(?:\s+"[^"]*")?\)')
LINK_ESCAPE_RE = re.compile(r'\\([!-/:-@\[-`{-~])')   # CommonMark: a backslash escapes ASCII punctuation only

# A reference definition, `[label]: path` (the path may sit on the next line, or in <>), and a reference use:
# `[text][label]`, `[label][]` or `[label]`. Brackets are not allowed in a label, so each scan stops at the next one.
REF_DEF_RE = re.compile(r'^ {0,3}\[([^\[\]\n]+)\]:(?:[ \t]*\n)?[ \t]*(?:<([^<>\n]*)>|([^\s<]\S*))', re.M)
REF_USE_RE = re.compile(r'\[([^\[\]\n]+)\](?:\[([^\[\]\n]*)\])?')


def _label(text):
    return ' '.join(text.split()).casefold()


def link_targets(text, used_only=False):
    """(offset, target) of every link in text: inline links and images, and reference definitions. With used_only,
    only the definitions a reference on the page uses (GitHub renders no link for an unused one). Self-run
    R20261204-3 D-2: reference-style links were not read at all."""
    out = [(m.start(), LINK_ESCAPE_RE.sub(r'\1', m.group(1))) for m in INLINE_LINK_RE.finditer(text)]
    defs = ref_definitions(text)
    if used_only:
        used = set()
        for m in REF_USE_RE.finditer(text):
            if m.group(2) is None and text[m.end():m.end() + 1] in ('(', ':'):
                continue                       # an inline link's text, or a definition's label
            used.add(_label(m.group(2) or m.group(1)))
        defs = [d for d in defs if d[1] in used]
    return sorted(out + [(at, target) for at, _, target in defs])


def ref_definitions(text):
    """(offset, label, target) of every reference definition in text; the label as GitHub matches it (case and runs
    of white space do not count)."""
    return [(m.start(), _label(m.group(1)), m.group(2) if m.group(2) is not None else m.group(3))
            for m in REF_DEF_RE.finditer(text)]


def _plain(text):
    """Heading text outside code spans, as it is rendered: a link is its text, and * and _ that mark emphasis are
    gone. An underscore inside a word (snake_case) is not emphasis and stays."""
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = text.replace('*', '')
    return re.sub(r'(?<![A-Za-z0-9_])_{1,2}([^_]+)_{1,2}(?![A-Za-z0-9_])', r'\1', text)


def slug(h):
    """The anchor GitHub gives a heading: the rendered text in lower case, every character dropped that is not a
    letter, a digit, an underscore, a hyphen or a space, then each space turned into a hyphen. Text in a code span
    is kept as written, so `check_kit.py` keeps its underscore."""
    parts = re.split(r'(`[^`]*`)', h.strip())
    text = ''.join(p[1:-1] if len(p) >= 2 and p[0] == '`' == p[-1] else _plain(p) for p in parts)
    return re.sub(r'[^\w\- ]', '', text.lower()).replace(' ', '-')


def anchors(md):
    """Every anchor of a Markdown page. A heading text that repeats gets -1, -2 and so on, as on GitHub."""
    seen, out = {}, set()
    for h in headings(md):
        s = slug(h)
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.add(f'{s}-{n}' if n else s)
    return out


def headings(md):
    """The text of every heading with text, outside comments and code (heading())."""
    return [h[1] for h in map(heading, active(md).split('\n')) if h and h[1]]


def sections(md):
    """heading -> text until the next heading of the same or higher level. A heading with no text has no entry of its
    own but still ends the section above it."""
    a = active(md).split('\n')
    hs = [(i, h[0], h[1]) for i, ln in enumerate(a) for h in [heading(ln)] if h]
    out = {}
    for k, (i, lvl, name) in enumerate(hs):
        end = next((j for j, lv, _ in hs[k + 1:] if lv <= lvl), len(a))
        if name:
            out.setdefault(name, []).append('\n'.join(a[i + 1:end]))
    return out


def allowed(path, cat):
    return any(p == path and (c is None or c == cat) for p, c, _ in ALLOW)


def check(root):
    problems = []
    files = git_files(root)
    if len(files) < 20:
        problems.append(f'only {len(files)} files found; wrong folder or not a git checkout?')
    texts = {}
    for f in files:
        full = os.path.join(root, f)
        base = os.path.basename(f)
        ext = os.path.splitext(f)[1].lower()
        if os.path.islink(full):
            problems.append(f'{f}: symlink (publish the file itself, or nothing)')
            continue
        if base == '.DS_Store' or base.startswith('._'):
            problems.append(f'{f}: macOS metadata file')
            continue
        if os.path.getsize(full) == 0:
            problems.append(f'{f}: empty file')
            continue
        for cat, pat in SCRUB.items():
            if re.search(pat, f, re.I) and not allowed(f, cat):
                problems.append(f'{f}: file name matches "{cat}"')
        if ext in BINARY_OK:
            continue
        if ext not in TEXT_EXT:
            problems.append(f'{f}: unknown file type; add it to TEXT_EXT or BINARY_OK after review')
            continue
        try:
            t = open(full, encoding='utf-8').read()
        except UnicodeDecodeError:
            problems.append(f'{f}: not UTF-8 text')
            continue
        texts[f] = t
        for cat, pat in SCRUB.items():
            if allowed(f, cat):
                continue
            for m in re.finditer(pat, t, re.I):
                problems.append(f'{f}:{t.count(chr(10), 0, m.start()) + 1}: {cat}')

    mds = {f: t for f, t in texts.items() if f.endswith('.md')}
    heads = {f: anchors(t) for f, t in mds.items()}
    linked = set()  # paths some other page links to (check 5)
    for f, t in mds.items():
        # Check 3 reads every link outside comments, fences and one-line single-backtick spans, so text that may be
        # code is still checked (fails closed). Check 5 counts only links GitHub renders: no code block or span.
        a = re.sub(r'`[^`\n]*`', '', active(t, indented=False))
        for at, target in link_targets(a):
            if re.match(r'[a-z]+:', target) or target.startswith('mailto:'):
                continue
            line = a.count('\n', 0, at) + 1
            path, _, frag = target.partition('#')
            dest = os.path.normpath(os.path.join(os.path.dirname(f), path)) if path else f
            if dest.startswith('..'):
                problems.append(f'{f}:{line}: link leaves the repo')
                continue
            if not os.path.exists(os.path.join(root, dest)):
                problems.append(f'{f}:{line}: broken link to {dest}')
            elif frag and dest.endswith('.md') and dest in heads and frag not in heads[dest]:
                problems.append(f'{f}:{line}: no heading #{frag} in {dest}')
        live = drop_code_spans(active(t))
        for _, target in link_targets(live, used_only=True):
            path = target.partition('#')[0]
            dest = os.path.normpath(os.path.join(os.path.dirname(f), path)) if path else f
            if not re.match(r'[a-z]+:', target) and dest != f:
                linked.add(dest)

    for f, heading, phrase in RULES:
        if f not in mds:
            problems.append(f'rule file missing: {f}')
            continue
        secs = sections(mds[f]).get(heading, [])
        if len(secs) != 1:
            problems.append(f'{f}: needs exactly one "{heading}" heading (found {len(secs)})')
            continue
        n_all = active(mds[f], indented=False).count(phrase)   # a copy in any block still counts against one home
        if phrase not in secs[0]:
            problems.append(f'{f}: rule "{phrase}" is not under "{heading}" (outside comments and code)')
        elif n_all != 1:
            problems.append(f'{f}: rule "{phrase}" appears {n_all} times; keep one home for it')

    problems += check_skills(root, files)

    for f in files:
        if f.startswith('agents/') and f.endswith('.md') and os.path.basename(f) != 'README.md':
            if f not in linked:
                problems.append(f'{f}: no page links to this agent template')
    return problems


SKILL_FIELDS = {'name', 'description', 'license', 'compatibility', 'metadata', 'allowed-tools'}
SKILL_NAME = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')


def frontmatter(text):
    """Parse the small YAML subset skills use: top-level `key: value` and one level of
    `  key: value` under a mapping key. Returns (dict, error)."""
    if not text.startswith('---\n'):
        return None, 'must start with --- on the first line'
    end = text.find('\n---\n', 4)
    if end < 0:
        return None, 'frontmatter is not closed with ---'
    if not text[end + 5:].strip():
        return None, 'empty body'
    fm, cur = {}, None
    for line in text[4:end].split('\n'):
        if not line.strip():
            continue
        m = re.match(r'^( {2})?([A-Za-z][\w-]*):(?: (.*))?$', line)
        if not m:
            return None, f'unparsed frontmatter line: {line[:40]}'
        indent, key, val = m.groups()
        val = (val or '').strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in '"\'':
            val = val[1:-1]
        elif val and val[0] in '[{':
            return None, f'{key}: lists and inline maps are not plain strings'
        if indent:
            if cur is None:
                return None, f'{key}: indented key without a parent'
            fm[cur][key] = val
        elif val:
            fm[key], cur = val, None
        else:
            fm[key], cur = {}, key
    return fm, None


def check_skills(root, files):
    problems = []
    for f in files:
        if not (f.startswith('skills/') and f.endswith('/SKILL.md')):
            continue
        folder = f.split('/')[-2]
        with open(os.path.join(root, f), encoding='utf-8') as fh:
            text = fh.read()
        fm, err = frontmatter(text)
        if err:
            problems.append(f'{f}: {err}')
            continue
        extra = set(fm) - SKILL_FIELDS
        if extra:
            problems.append(f'{f}: fields outside the Agent Skills standard: {", ".join(sorted(extra))}')
        name, desc = fm.get('name', ''), fm.get('description', '')
        if not isinstance(name, str) or not SKILL_NAME.match(name) or len(name) > 64:
            problems.append(f'{f}: name must be lowercase letters, digits and single hyphens, 64 or less')
        elif name != folder:
            problems.append(f'{f}: name "{name}" must match its folder "{folder}"')
        first = desc.split('. ')[0].rstrip('.') + '.' if isinstance(desc, str) else ''
        if not isinstance(desc, str) or not desc or len(desc) > 1024:
            problems.append(f'{f}: description must be 1 to 1024 characters')
        elif len(first) > 60:
            problems.append(f'{f}: the description\'s first sentence must be 60 characters or less '
                            '(the Hermes index shows 60; the rest is for matching requests)')
        comp = fm.get('compatibility', '')
        if comp and (not isinstance(comp, str) or len(comp) > 500):
            problems.append(f'{f}: compatibility must be a string of 500 characters or less')
        meta = fm.get('metadata', {})
        if not isinstance(meta, dict) or any(not isinstance(v, str) or not v for v in meta.values()):
            problems.append(f'{f}: metadata must map keys to plain strings')
        elif not re.fullmatch(r'[0-9a-f]{40}|v\d+\.\d+\.\d+', str(meta.get('kit_ref', ''))):
            problems.append(f'{f}: metadata.kit_ref must name the approved kit as a full commit SHA or a vX.Y.Z tag')
        body = active(text, indented=False)
        targets = [m.group(1) for m in re.finditer(r'\]\(([^)#\s]+)', body)] + [t for _, _, t in ref_definitions(body)]
        for target in targets:
            dest = target.partition('#')[0]
            if '://' in dest:
                continue
            if os.path.normpath(os.path.join(os.path.dirname(f), dest)).split(os.sep)[:2] != f.split('/')[:2]:
                problems.append(f'{f}: link {dest} leaves the skill folder; name kit paths as text')
        for script in set(re.findall(r'(scripts/[\w/]+\.py)', text)):
            if script not in files:
                problems.append(f'{f}: names {script}, which is not in the kit')
    return problems


def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..'))
    try:
        problems = check(root)
    except NotACheckout:
        print(f'check_kit: {root} is not a git checkout, so nothing was checked. The kit must be a git checkout at the '
              'approved release (git clone, then git checkout of the approved tag or commit); a plain copy cannot be checked.')
        sys.exit(2)
    for p in problems:
        print(p)
    print(f'{len(problems)} problem(s)')
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
