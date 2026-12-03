#!/usr/bin/env python3
"""Build and check $STATE_DIR/memory/trials.md from the trial marks in the role prompts and the method cards.

    trials.py build     write a row for every mark that has none. A file that exists is only added to: no row in it
                        is changed or removed, so a result or a row the owner approved stays as written
    trials.py check     say which marks have no row and which rows match no mark. It warns only: every problem is a
                        line that starts `WARN:`, and the exit status is 0, also when the file is missing. It
                        never blocks a run. (Exit 2 is for a setup fault alone: STATE_DIR unset, or a memory
                        folder that lies outside the state folder.)
    trials.py marks     print the marks as build would write them, and touch nothing (needs no STATE_DIR)

What a mark is, and what is copied:
- In agents/*.md and agents/methods/*.md (README.md left out; folders below those are not read), outside code
  blocks: a line where the word `Trial` is followed by `(`, by a comma, by a full stop, or by `on the next`.
  That is how the prompts mark a rule on trial (agents/README.md, "How a prompt is written", rule 6). The row holds
  the text from that word to the end of its sentence, word for word, with wrapped lines joined by one space.
- Where that sentence holds no `keep if` or `kept if`, the bar is the section's shared sentence: the nearest
  sentence above it in the same file that holds the words `marked Trial`. It is copied whole beside the mark. A
  mark with neither gets a WARN.
- Where the sentence points at a row of evidence/lessons/TRIALS.md (`TRIALS.md), row N` or `..., trial N`), that
  line of the list is copied too, as it stands in the kit: the table row that starts `| N |`, or the line that
  starts `- TRIAL N`.
- In a method card: the line that holds `Standing:` and the word `trial`. The cards carry no bar, so the row
  says so. A method on trial runs only after the owner has written its bar on that row.

A row matches a mark when its `where` names the same file and its `text` is the same, letter for letter. The line
number in `where` is for the reader and is not compared. So when a prompt's trial sentence changes, check reports
the new sentence as a mark with no row and the old row as a row with no mark: the owner decides what becomes of
the old result.

Settings (loop.env, or the environment): STATE_DIR. The kit is the one this script sits in.
"""
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from save_reads import BadInput, inside  # noqa: E402

FOLDERS = ('agents', os.path.join('agents', 'methods'))
TRIAL_LIST = os.path.join('evidence', 'lessons', 'TRIALS.md')
MARK_RE = re.compile(r'(?<![`\w])Trial(?=\s*\(|,|\.(?:\s|$)|\s+on\s+the\s+next\b)')
BAR_RE = re.compile(r'\bkee?pt? if\b')
SHARED_RE = re.compile(r'marked Trial\b')
STANDING_RE = re.compile(r'Standing:.*\btrial\b', re.I)
ROW_REF_RE = re.compile(r'TRIALS\.md[^,;]*,\s*(?:row|trial)\s+(\d+)')
BOLD_RE = re.compile(r'\*\*([^*]+?)\.?\*\*')
BLOCK_END_RE = re.compile(r'\s*(?:[-*]\s|\d+\.\s|#{1,6}\s|\|)')
NO_CARD_BAR = 'none on the card. The method runs only after the owner has written its bar on this line.'
NO_RESULT = 'none yet'


def _loop_settings():
    """Fill unset settings from the kit's loop.env (scripts/loopenv.py)."""
    import loopenv
    loopenv.load()


def sentence(text):
    """text up to and with the first full stop that ends a sentence outside every bracket, or all of it."""
    depth = 0
    for i, ch in enumerate(text):
        if ch in '([':
            depth += 1
        elif ch in ')]':
            depth = max(0, depth - 1)
        elif ch == '.' and depth == 0 and (i + 1 == len(text) or text[i + 1].isspace()):
            return text[:i + 1]
    return text


def paragraph(lines, n, col):
    """The text from column col of line n to the end of its paragraph or list item, lines joined by one space."""
    parts = [lines[n][col:].strip()]
    for line in lines[n + 1:]:
        if not line.strip() or BLOCK_END_RE.match(line) or line.lstrip().startswith('```'):
            break
        parts.append(line.strip())
    return ' '.join(p for p in parts if p)


def shared_bar(lines, n):
    """The nearest sentence above line n that holds `marked Trial`, or ''."""
    for k in range(n - 1, -1, -1):
        m = SHARED_RE.search(lines[k])
        if m:
            start = lines[k].rfind('. ', 0, m.start()) + 2 if '. ' in lines[k][:m.start()] else 0
            return sentence(paragraph(lines, k, start))
    return ''


def trial_list_rows(kit):
    """{number: the line} of the kit's trial list (a table row `| N |` or a line `- TRIAL N`), or {} when the file
    cannot be read. The first line with a number wins."""
    rows = {}
    try:
        with open(os.path.join(kit, TRIAL_LIST), encoding='utf-8') as f:
            for line in f:
                m = re.match(r'\|\s*(\d+)\s*\|', line) or re.match(r'-\s+TRIAL\s+(\d+)\b', line)
                if m:
                    rows.setdefault(m.group(1), line.strip())
    except OSError:
        pass
    return rows


def marks_in(rel, text, rows):
    """The marks of one file, each a dict: file, line, label, text, shared, row, bar."""
    lines, out, fenced, heading = text.splitlines(), [], False, ''
    card = os.path.dirname(rel).endswith('methods')
    for n, line in enumerate(lines):
        if line.lstrip().startswith('```'):
            fenced = not fenced
            continue
        if fenced or line.startswith('    '):
            continue
        if line.startswith('#'):
            heading = line.lstrip('#').strip()
            continue
        if card and STANDING_RE.search(line):
            start = line.index('Standing:')
            out.append({'file': rel, 'line': n + 1, 'label': 'method standing', 'text': line[start:].strip(),
                        'shared': '', 'row': '', 'bar': NO_CARD_BAR})
            continue
        m = MARK_RE.search(line)
        if not m:
            continue
        said = sentence(paragraph(lines, n, m.start()))
        bold = BOLD_RE.search(line[:m.start()])
        ref = ROW_REF_RE.search(said)
        out.append({'file': rel, 'line': n + 1, 'label': bold.group(1).strip() if bold else heading or 'rule on trial',
                    'text': said, 'shared': '' if BAR_RE.search(said) else shared_bar(lines, n),
                    'row': rows.get(ref.group(1), '') if ref else '', 'bar': ''})
    return out


def marks(kit=KIT):
    """Every mark of the kit, in file and line order."""
    rows, out = trial_list_rows(kit), []
    for folder in FOLDERS:
        base = os.path.join(kit, folder)
        for name in sorted(os.listdir(base)) if os.path.isdir(base) else []:
            if name.endswith('.md') and name != 'README.md':
                rel = os.path.join(folder, name).replace(os.sep, '/')
                with open(os.path.join(base, name), encoding='utf-8') as f:
                    out += marks_in(rel, f.read(), rows)
    return out


def block(mark):
    """One row of trials.md, as text."""
    out = [f'### {mark["file"]}: {mark["label"]}', f'- where: {mark["file"]}:{mark["line"]}', f'- text: {mark["text"]}']
    if mark['shared']:
        out.append(f'- shared bar: {mark["shared"]}')
    if mark['row']:
        out.append(f'- trial list row: {mark["row"]}')
    if mark['bar']:
        out.append(f'- bar: {mark["bar"]}')
    out.append(f'- result: {NO_RESULT}')
    return '\n'.join(out) + '\n'


def rows_of(text):
    """(rows, by_hand). rows: the (file, text) of every block that has both a `- where:` and a `- text:` line.
    by_hand: how many `###` blocks have not both, which is how a row the owner approved by hand looks."""
    rows, by_hand = [], 0
    for part in re.split(r'^### ', text, flags=re.M)[1:]:
        where = re.search(r'^- where: (\S+?):\d+\s*$', part, re.M)
        said = re.search(r'^- text: (.*)$', part, re.M)
        if where and said:
            rows.append((where.group(1), said.group(1).strip()))
        else:
            by_hand += 1
    return rows, by_hand


def compare(found, text):
    """(missing, stale, by_hand): marks with no row, rows that match no mark, and the count of rows made by hand."""
    rows, by_hand = rows_of(text)
    have = set(rows)
    want = {(m['file'], m['text']) for m in found}
    return [m for m in found if (m['file'], m['text']) not in have], [r for r in rows if r not in want], by_hand


def memory_file(env):
    """The real path of $STATE_DIR/memory/trials.md, checked to lie inside the state folder."""
    sd = env.get('STATE_DIR')
    if not sd:
        raise BadInput('STATE_DIR is not set (loop.env)')
    base = os.path.realpath(os.path.expanduser(sd))
    return inside(os.path.join(base, 'memory', 'trials.md'), base)


HEAD = ('# Trials\n\nOne row per rule that a role prompt or a method card puts on trial, with its bar, word for word.\n'
        'Built by `scripts/trials.py build` from the kit; `scripts/trials.py check` warns when a mark has no row.\n'
        'A result is written on a row only on the owner\'s word. A row the owner approved from a Coach proposal is\n'
        'added by hand under its own `###` heading.\n\n')


def build(env, kit, now):
    path = memory_file(env)
    found = marks(kit)
    old = ''
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            old = f.read()
    missing, stale, _ = compare(found, old)
    if missing:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        day = time.strftime('%Y-%m-%d', time.gmtime(now))
        with open(path, 'a', encoding='utf-8') as f:
            f.write(HEAD if not old else f'\n## Added {day} by trials.py build\n\n')
            f.write('\n'.join(block(m) for m in missing))
    print(f'trials: {len(found)} mark(s); {len(missing)} row(s) added; {len(stale)} row(s) match no mark and were left as they are')
    return 0


def check(env, kit):
    path = memory_file(env)
    found = marks(kit)
    text = ''
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            text = f.read()
    else:
        print('WARN: memory/trials.md does not exist: run `trials.py build`')
    missing, stale, by_hand = compare(found, text)
    for m in missing:
        print(f'WARN: no row for the mark at {m["file"]}:{m["line"]} ({m["label"]})')
    for name, said in stale:
        print(f'WARN: a row matches no mark: {name}: {said[:80]}')
    for m in found:
        if not m['bar'] and not m['shared'] and not BAR_RE.search(m['text']):
            print(f'WARN: the mark at {m["file"]}:{m["line"]} states no bar and no sentence above it holds `marked Trial`')
    print(f'trials: {len(found)} mark(s), {len(found) - len(missing)} with a row, {len(missing)} with no row, '
          f'{len(stale)} row(s) with no mark, {by_hand} row(s) by hand; warnings only')
    return 0


def main(argv, environ=None, kit=KIT, now=time.time):
    env = os.environ if environ is None else environ
    cmd = argv[0] if len(argv) == 1 else ''
    try:
        if cmd == 'build':
            return build(env, kit, now())
        if cmd == 'check':
            return check(env, kit)
        if cmd == 'marks':
            print('\n'.join(block(m) for m in marks(kit)), end='')
            return 0
    except BadInput as e:
        print(f'trials: {e}; nothing was read or written')
        return 2
    print(__doc__)
    return 2


if __name__ == '__main__':
    _loop_settings()
    sys.exit(main(sys.argv[1:]))
