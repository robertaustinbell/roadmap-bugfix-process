#!/usr/bin/env python3
"""Show that no rule was lost when the pipeline briefs became the v0.9 role prompts. Standard library only.

    rule_trace.py inventory        list every rule block of the old briefs, with its id
    rule_trace.py check            exit 0 when every block has a trace row that holds

The old briefs are read from git at SOURCE_REF, so the check still works after they leave the tree.
A rule block is a list item or a paragraph (with its continuation lines and any code fence under it).
Its id is <BRIEF>:<first line>, for example FIX:42.

Trace rows live in docs/rule-trace/*.tsv, tab separated, one per block:

    id <TAB> status <TAB> home <TAB> note

status  kept     the rule is in the new prompt, same meaning
        merged   it is there, joined with other rules that said the same thing
        script   a script now enforces it; home names the script
        cut      it is gone on purpose; note says why (every cut row is printed for the owner)
home    path#heading-slug for kept and merged (the heading must exist); a file path for script
note    free text. `drop: tok1, tok2` lists code-span tokens of the old block that the new home
        leaves out on purpose (a batch date, a retired path).

What check proves: every block is accounted for, every home exists, and every code-span token of a kept
or merged block (file names, section names, commands) appears in its home file. What it does not prove:
that the new sentence means what the old one did. A fresh agent reads a sample for that.
"""
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
SOURCE_REF = '33e61d7'
SOURCES = {
    'FIX': 'pipeline/briefs/FIX-BRIEF.md',
    'ADVERSARY': 'pipeline/briefs/ADVERSARY-BRIEF.md',
    'REVIEW': 'pipeline/briefs/REVIEW-BRIEF.md',
    'MAINTAINER': 'pipeline/briefs/BRAD-ADVERSARY-BRIEF.md',
    'REPAIR': 'pipeline/briefs/REPAIR-BRIEF.md',
    'ISSUE': 'pipeline/briefs/ISSUE-BRIEF.md',
    'SWEEP': 'pipeline/briefs/SWEEP-BRIEF.md',
    'TEMPLATE': 'pipeline/briefs/FIX-TEMPLATE.md',
}
TRACE_DIR = os.path.join(ROOT, 'docs', 'rule-trace')
STATUSES = ('kept', 'merged', 'script', 'cut')
_ITEM = re.compile(r'^(?:[-*] |\d+\. )')


def source_text(path):
    r = subprocess.run(['git', 'show', SOURCE_REF + ':' + path], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit('cannot read ' + path + ' at ' + SOURCE_REF + ': ' + r.stderr.strip()[:200])
    return r.stdout


def blocks(text):
    """[(first line number, text)] for every list item and paragraph; headings are skipped."""
    out, cur, start, fence = [], [], 0, False
    lines = text.split('\n')

    def flush():
        if cur:
            out.append((start, '\n'.join(cur)))
        del cur[:]

    prev_blank = True
    for n, line in enumerate(lines, 1):
        if line.lstrip().startswith('```'):
            if not cur:
                start = n
            cur.append(line)
            fence = not fence
            prev_blank = False
            continue
        if fence:
            cur.append(line)
            continue
        if not line.strip():
            prev_blank = True
            continue
        if line.startswith('#'):
            flush()
            prev_blank = True
            continue
        new = bool(_ITEM.match(line)) or (prev_blank and not line.startswith((' ', '\t')))
        if new:
            flush()
            start = n
        elif not cur:
            start = n
        cur.append(line)
        prev_blank = False
    flush()
    return out


def all_blocks():
    out = {}
    for key in sorted(SOURCES):
        for n, text in blocks(source_text(SOURCES[key])):
            out['%s:%d' % (key, n)] = text
    return out


def tokens(text):
    """Code-span tokens that name something checkable: files, sections, commands, markers."""
    found = set()
    for tok in re.findall(r'`([^`\n]+)`', text):
        tok = tok.strip()
        if 2 < len(tok) <= 60:
            found.add(tok)
    return found


def slug(heading):
    h = re.sub(r'[`*_]', '', heading.strip().lower())
    h = re.sub(r'[^\w\- ]', '', h)
    return h.replace(' ', '-')


def heading_texts(text):
    """Heading texts of a Markdown text, the same list the old pattern gave:
    re.finditer(r'^#{1,6}\\s+(.+?)\\s*#*\\s*$', text, re.M), group 1. A line scan, because Sonar rule S8786 flagged
    that pattern as super-linear. One oddity of the pattern is kept: an ATX heading with no text takes the next
    line that has text as its text, and that line is then not read as a heading itself (slug() of white space is '').
    The other: a line of only '#' after a heading that has no closing '#' is that heading's closing run, not a heading."""
    out, lines, i = [], text.split('\n'), 0
    while i < len(lines):
        line = lines[i]
        i += 1
        rest = line.lstrip('#')
        if not 1 <= len(line) - len(rest) <= 6 or rest[:1].strip():
            continue                      # no '#', more than six, or no space after them
        blank = [rest]
        while not rest.strip() and i < len(lines):
            rest = lines[i]               # empty heading: the pattern's \s+ ran on over the line end
            blank.append(rest)
            i += 1
        if rest.strip():
            rest = rest.strip()
            out.append(rest.rstrip('#').rstrip() or rest[0])
            if len(out[-1]) == len(rest):         # no closing '#' on the line: the pattern's \s*#* ran on over
                k = i                             # blank lines and took a line of only '#' as the closing ones
                while k < len(lines) and not lines[k].strip():
                    k += 1
                if k < len(lines) and not lines[k].strip().strip('#'):
                    i = k + 1
        else:                             # only white space up to the end of the text: the pattern gave its last
            tail = '\n'.join(blank)[1:].replace('\n', '')   # character that is neither the first nor a line end
            out += [tail[-1]] if tail else []
    return out


def heading_slugs(path):
    with open(path, encoding='utf-8') as fh:
        return {slug(h) for h in heading_texts(fh.read())}


def read_rows():
    rows, problems = {}, []
    for path in sorted(glob.glob(os.path.join(TRACE_DIR, '*.tsv'))):
        with open(path, encoding='utf-8') as fh:
            for n, line in enumerate(fh, 1):
                line = line.rstrip('\n')
                if not line.strip() or line.startswith('#'):
                    continue
                cells = line.split('\t')
                where = '%s:%d' % (os.path.basename(path), n)
                if len(cells) < 3:
                    problems.append(where + ': needs id, status, home')
                    continue
                cells += [''] * (4 - len(cells))
                rid, status, home, note = [c.strip() for c in cells[:4]]
                if rid in rows:
                    problems.append(where + ': ' + rid + ' has a second row')
                    continue
                rows[rid] = (status, home, note, where)
    return rows, problems


def check():
    src = all_blocks()
    rows, problems = read_rows()
    cuts = []
    for rid in sorted(src, key=lambda r: (r.split(':')[0], int(r.split(':')[1]))):
        if rid not in rows:
            problems.append(rid + ': no trace row')
            continue
        status, home, note, where = rows[rid]
        if status not in STATUSES:
            problems.append(where + ': status must be one of ' + ', '.join(STATUSES))
            continue
        if status == 'cut':
            if len(note) < 15:
                problems.append(where + ': a cut needs its reason in the note')
            cuts.append((rid, note))
            continue
        path, _, frag = home.partition('#')
        full = os.path.normpath(os.path.join(ROOT, path))
        if not path or not full.startswith(ROOT + os.sep) or not os.path.isfile(full):
            problems.append(where + ': home file does not exist: ' + home)
            continue
        if status == 'script':
            continue
        if not frag or frag not in heading_slugs(full):
            problems.append(where + ': no heading #' + frag + ' in ' + path)
            continue
        dropped = set()
        _, found, listed = note.partition('drop:')   # was r'drop:\s*(.*)$' (Sonar S8786); a note has no line break
        if found:
            dropped = {t.strip().strip('`') for t in listed.split(',') if t.strip()}
        with open(full, encoding='utf-8') as fh:
            body = fh.read()
        for tok in sorted(tokens(src[rid]) - dropped):
            if tok not in body:
                problems.append('%s (%s): `%s` is not in %s' % (rid, where, tok, path))
    for rid in sorted(set(rows) - set(src)):
        problems.append(rows[rid][3] + ': ' + rid + ' is not a rule block at ' + SOURCE_REF)
    for p in problems:
        print(p)
    by = {}
    for rid in src:
        if rid in rows:
            by[rows[rid][0]] = by.get(rows[rid][0], 0) + 1
    print('%d rule blocks; traced %d (%s); %d problem(s)' % (
        len(src), sum(by.values()), ', '.join('%s %d' % kv for kv in sorted(by.items())) or 'none', len(problems)))
    if cuts:
        print('cut on purpose (%d):' % len(cuts))
        for rid, note in cuts:
            print('  %s  %s' % (rid, note))
    return 1 if problems else 0


def main(argv):
    if argv == ['inventory']:
        for rid, text in sorted(all_blocks().items(), key=lambda kv: (kv[0].split(':')[0], int(kv[0].split(':')[1]))):
            print('%s\t%s' % (rid, ' '.join(text.split())[:110]))
        return 0
    if argv == ['check']:
        return check()
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
