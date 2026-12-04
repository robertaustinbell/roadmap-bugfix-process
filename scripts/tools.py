#!/usr/bin/env python3
"""The outside tools the kit uses: one table, and (v0.9.2) checking them and bringing them up to date.

TOOLS below is the one table. A new tool is one entry. Each entry names the tool, the loop.env setting that says
where it is on this machine, what that setting holds (a command, a folder, a file), where it comes from upstream, and
whether it is a checklist-audit skill that HUNT_SKILLS may name (agents/methods/checklist-audit.md).

Standard library only. Importing this file reads no settings file and starts nothing.
"""
import os
import re


class Tool:
    """One outside tool.

    name      the tool's name; for a skill, the name HUNT_SKILLS and a Hunter's task file use
    setting   the loop.env setting that says where it is here
    form      'cmd' (a command on PATH or a path), 'dir' (a folder) or 'file' (a file in the skill's folder)
    upstream  where it comes from: a git URL. Empty when only the folder's own clone or PROVENANCE file can say
    folder    for a skill copied out of a larger repository: the folder inside upstream it is a copy of
    brew      for a command installed by Homebrew: the formula
    skill     True for a checklist-audit skill
    """
    def __init__(self, name, setting, form, upstream='', folder='', brew='', skill=False):
        self.name, self.setting, self.form = name, setting, form
        self.upstream, self.folder, self.brew, self.skill = upstream, folder, brew, skill


# The one table. The order of the skills is the default preference order of HUNT_SKILLS: the card's order.
TOOLS = (
    Tool('fmsm', 'FMSM_SKILL_DIR', 'dir', upstream='https://github.com/XiNian-dada/Fuck_My_Shit_Mountain',
         folder='fuck-my-shit-mountain', skill=True),
    Tool('trail-of-bits', 'TOB_SKILLS_DIR', 'dir', upstream='https://github.com/trailofbits/skills', skill=True),
    Tool('tech-debt-audit', 'TECH_DEBT_SKILL', 'file', skill=True),
    Tool('open-code-review', 'OCR_BIN', 'cmd', upstream='https://github.com/alibaba/open-code-review',
         brew='open-code-review', skill=True),
)
SKILLS = tuple(t.name for t in TOOLS if t.skill)
SKILL_RE = re.compile(r'[a-z][a-z0-9-]{0,40}')


def tool(name):
    return next((t for t in TOOLS if t.name == name), None)


def setup_problem(t, get, which=None):
    """'' when the tool's setting names something that is there, else why not. get(key) reads a setting; which(cmd)
    finds a command (default shutil.which)."""
    import shutil
    val = get(t.setting) or ''
    if not val:
        return f'{t.setting} is not set'
    if t.form == 'dir':
        ok = os.path.isdir(val)
    elif t.form == 'file':
        ok = os.path.isfile(val)
    else:
        ok = bool((which or shutil.which)(val))
    return '' if ok else f'{t.setting}={val} is not {"a folder" if t.form == "dir" else "a file" if t.form == "file" else "a command"}'


def hunt_skills(text):
    """(skills, problems) for a comma-separated list of skill names, in the order given. problems: lines that start
    `ERROR:`. An empty text gives no skills and no problem."""
    out, probs = [], []
    for raw in (text or '').split(','):
        name = raw.strip().lower()
        if not name:
            continue
        m = SKILL_RE.fullmatch(name)
        known = next((s for s in SKILLS if m and s == m.group(0)), '')
        if not known:
            probs.append(f'ERROR: HUNT_SKILLS: unknown skill {name[:40]!r} (one of {", ".join(SKILLS)})')
        elif known in out:
            probs.append(f'ERROR: HUNT_SKILLS: the skill {known} is named twice')
        else:
            out.append(known)
    return out, probs


def skill_lines(text, get, source='HUNT_SKILLS'):
    """Every ERROR:, MISSING: and NOTE: line about the skills a run's Hunters may use. text: the owner's words for
    the run, else HUNT_SKILLS. Unset: the card's four skills as before, and a NOTE."""
    if not (text or '').strip():
        return [f'NOTE: HUNT_SKILLS is not set: a checklist-audit Hunter may use any of {", ".join(SKILLS)}, as before; '
                'no skill folder was checked. Set it to choose, for example HUNT_SKILLS=fmsm']
    skills, probs = hunt_skills(text)
    probs = [p.replace('HUNT_SKILLS', source, 1) for p in probs]
    for name in skills:
        why = setup_problem(tool(name), get)
        if why:
            probs.append(f'MISSING: {source}: {name} is named but not set up ({why})')
    return probs
