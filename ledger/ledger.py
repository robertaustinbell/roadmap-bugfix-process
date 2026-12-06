#!/usr/bin/env python3
"""Problem ledger for the roadmap fix pipeline (2026-12-01).

One row per issue or PR the loop's owner authored on the maintainer's repo, each with a harm
class from HARM-RUBRIC.md set by two fresh raters. The class is the loop's estimate. It orders
work and scales checking. It is never a clinical judgment and never the maintainer's severity.

  ledger.py refresh        fetch from GitHub, rate what is new, rebuild the ledger, log outcomes
  ledger.py report         print what changed in the open H3/H2 rows since the last report
                           (prints nothing when nothing changed)
  ledger.py rate-source F  class one finding: put the Harm lines at the top of SOURCE.md in folder F. A folder
                           that holds SECURITY-ROUTE.md is a private item: it is rated from that file, the lines
                           go to the top of that file, and neither the class nor the reason is printed
  ledger.py held           list test files from merged PRs that are gone from main
  ledger.py trend          count escape notes by class and component; report clusters

Settings: run as a command, this script fills unset settings from the kit's loop.env through
scripts/loopenv.py, as scripts/loop.py does, so `ledger.py rate-source <folder>` works in a shell that
exported nothing. A variable set in the environment wins over the file. Imported as a module it reads
the environment only. ledger/weekly_report.py does not read the file.

State lives in $LEDGER_STATE (default: local-audits/problem-ledger beside the contributions
folder). The GitHub repository is $UPSTREAM_REPO, as for the gates and the publisher; the older
name $LEDGER_REPO is read when that is unset. Raters are Claude Code runs with Read and Write only,
in a temporary folder. Their two models are the setting $RATER_MODELS (two names with one comma, rater A's
first; unset: opus,sonnet). The pair stays the same from run to run so that ratings can be compared. When
it is not the default pair, rate-source and refresh print one NOTE line that names it, for the run's record:
ratings made with another pair are not comparable with these.
"""
import datetime as dt
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def _loop_settings():
    """Fill unset settings from the kit's loop.env (scripts/loopenv.py). The file is found from this script's own
    place, never from an argument."""
    p = os.path.join(HERE, "..", "scripts", "loopenv.py")
    if os.path.exists(p):
        import importlib.util
        spec = importlib.util.spec_from_file_location("loopenv", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.load()
    elif os.environ.get("LOOP_CONFIG"):
        sys.exit("LOOP_CONFIG is set but scripts/loopenv.py is not beside this kit's ledger folder")


if __name__ == "__main__":
    _loop_settings()      # before the settings below are read

# The working root: ROADMAP_CONTRIB, else ROOT (the name the gates and the publisher use), else the first install's path.
CONTRIB = os.environ.get("ROADMAP_CONTRIB") or os.environ.get("ROOT") or os.path.expanduser("~/Projects/roadmap-contributions")
# The ledger state folder: LEDGER_STATE (weekly_report.py reads the same variable), else under the working root.
STATE = os.environ.get("LEDGER_STATE") or os.path.join(CONTRIB, "local-audits", "problem-ledger")
DEFAULT_REPO = "DrBradStanfield/roadmap"
REPO_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+")   # owner/name, as gates/gates.py checks it


def repo_setting(env):
    """(repository, error). The GitHub repository: UPSTREAM_REPO, the name every other script reads; when that is
    unset or empty, LEDGER_REPO, this script's older name for it; else the first install's. The value is checked as
    the gates check theirs, since it goes into `gh api` paths: a plain owner/name, no '..', no leading '/'. A value
    that is not one gives the default and an error text, and the command line refuses to run while there is one."""
    for name in ("UPSTREAM_REPO", "LEDGER_REPO"):
        value = env.get(name)
        if value:
            if not REPO_RE.fullmatch(value) or ".." in value or value.startswith("/"):
                return DEFAULT_REPO, f"setting {name}={value!r} is not a plain repository name (owner/name)"
            return value, None
    return DEFAULT_REPO, None


REPO, REPO_ERROR = repo_setting(os.environ)
DEFAULT_AUTHOR = "robertaustinbell"
LOGIN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")   # a GitHub login, as gates/gates.py checks GH_FORK_OWNER


def author_setting(env):
    """(login, error). Whose issues and pull requests the ledger follows: LEDGER_AUTHOR, else the fork owner setting
    GH_FORK_OWNER, else the first install's login. The login goes into `gh api` paths and jq filters, so it must be a
    plain GitHub login: letters, digits and hyphens, 39 at most, not starting with a hyphen. A value that is not one
    gives the default and an error text, and the command line refuses to run while there is one. GitHub compares
    logins without letter case, and so do the filters: each lower-cases both sides (self-run R20261205-4 D-38)."""
    for name in ("LEDGER_AUTHOR", "GH_FORK_OWNER"):
        value = env.get(name)
        if value:
            if not LOGIN_RE.fullmatch(value):
                return DEFAULT_AUTHOR, f"setting {name}={value!r} is not a plain GitHub login"
            return value, None
    return DEFAULT_AUTHOR, None


AUTHOR, AUTHOR_ERROR = author_setting(os.environ)
CLONE = os.environ.get("LEDGER_CLONE", os.path.join(CONTRIB, "repo"))
# The raters' two models: the setting RATER_MODELS, two names with one comma, the first for rater A (Austin decided
# 2026-12-02). Unset keeps the pair this script has always used. Ratings are comparable only within one pair, so the
# pair stays the same from run to run until the owner changes it, and a change is said out loud (pair_note()).
DEFAULT_RATER_MODELS = ("opus", "sonnet")
MODEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}")   # a plain model name, as scripts/loop.py checks --model


def raters_setting(env):
    """(the two raters as ((seat, model), (seat, model)), error). RATER_MODELS names the two models, A first; unset or
    empty keeps the default pair. Each name goes into the rater's command line, so each must be a plain model name,
    and the two must differ: one model rating twice is not two raters. A value that is not that gives the default
    pair and an error text, and the command line refuses to run while there is one."""
    default = (("A", DEFAULT_RATER_MODELS[0]), ("B", DEFAULT_RATER_MODELS[1]))
    value = env.get("RATER_MODELS")
    if not value:
        return default, None
    found = [MODEL_RE.fullmatch(part.strip()) for part in value.split(",")]
    if len(found) != 2 or None in found or found[0].group(0) == found[1].group(0):
        return default, f"setting RATER_MODELS={value!r} is not two different plain model names with one comma between them"
    return (("A", found[0].group(0)), ("B", found[1].group(0))), None   # the matched text is what reaches the command


RATERS, RATERS_ERROR = raters_setting(os.environ)


def pair_note():
    """'' for the default pair. For another pair, one line for the Coordinator to log with the run: it names the two
    models and says that ratings made with another pair are not comparable with these. It never holds a class."""
    pair = tuple(model for _, model in RATERS)
    if pair == DEFAULT_RATER_MODELS:
        return ""
    return (f"NOTE: the raters are {pair[0]} and {pair[1]} (setting RATER_MODELS), not the default pair "
            f"{DEFAULT_RATER_MODELS[0]} and {DEFAULT_RATER_MODELS[1]}. Log this pair with the run. Ratings made with "
            "another pair are not comparable with these.")
RANK = {"U": -1, "H0": 0, "H1": 1, "H2": 2, "H3": 3}
STALE_DAYS = 14
TEST_FILE = re.compile(r"\.test\.[tj]sx?$|Tests?\.swift$")


def now():
    return dt.datetime.now(dt.timezone.utc)


def when(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00"))


def read_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def write_text(path, text):
    """Write a whole file through path + '.tmp' and a rename, as scripts/coordinator/session.py save() does: a write
    that stops part way leaves the file as it was, never cut short (self-run R20261205-4 D-20)."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, path)


def write_jsonl(path, rows):
    write_text(path, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


def gh_lines(path, jq):
    out = subprocess.run(["gh", "api", "--paginate", path, "-q", jq], capture_output=True, text=True, check=True)
    return [json.loads(line) for line in out.stdout.splitlines() if line.strip()]


def fetch():
    """Issues and PRs by the author. PRs come back from the issues endpoint with a pull_request key."""
    jq = (f'.[] | select((.user.login | ascii_downcase) == "{AUTHOR.lower()}") | {{id: .number, title, body, state, '
          'created: .created_at, '
          'closed: .closed_at, kind: (if .pull_request then "pr" else "issue" end), '
          'merged: (.pull_request.merged_at // null), comments}')
    return gh_lines(f"repos/{REPO}/issues?state=all&creator={AUTHOR}&per_page=100", jq)


def others_events(number):
    """Timeline events from anyone but the author, over every page; None when the read failed or printed
    anything but one count per page (unknown is not 0)."""
    jq = (f'[.[] | select((.actor.login // .user.login // "") as $a | $a != "" and ($a | ascii_downcase) != '
          f'"{AUTHOR.lower()}")] | length')
    out = subprocess.run(["gh", "api", "--paginate", f"repos/{REPO}/issues/{number}/timeline?per_page=100", "-q", jq],
                         capture_output=True, text=True)
    counts = out.stdout.split()
    if out.returncode != 0 or not counts or not all(c.isdigit() for c in counts):
        return None
    return sum(int(c) for c in counts)


# ---------------------------------------------------------------- rating

def run_rater(model, items):
    """One fresh rater over a list of {id, kind, title, body}. Returns {id: rating}."""
    work = tempfile.mkdtemp(prefix="harm-rater-")
    try:
        shutil.copy(os.path.join(HERE, "HARM-RUBRIC.md"), os.path.join(work, "RUBRIC.md"))
        write_jsonl(os.path.join(work, "items.jsonl"), items)
        with open(os.path.join(HERE, "RATER-PROMPT.md")) as prompt:
            subprocess.run(
                ["claude", "-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--model", model,
                 "--permission-mode", "bypassPermissions", "--tools", "Read,Write", "--output-format", "json"],
                stdin=prompt, cwd=work, capture_output=True, text=True, timeout=1800, check=True)
        rated = {r["id"]: r for r in read_jsonl(os.path.join(work, "ratings.jsonl"))}
    finally:
        shutil.rmtree(work, ignore_errors=True)
    missing = [i["id"] for i in items if i["id"] not in rated or rated[i["id"]].get("class") not in RANK]
    if missing:
        raise SystemExit(f"rater {model} left out or mis-classed ids {missing}; nothing was written")
    return rated


def combine(first, second):
    """Two ratings for one item -> the ledger's harm fields. The higher class wins a split."""
    top = first if RANK[first["class"]] >= RANK[second["class"]] else second
    return {"harm": top["class"], "split": first["class"] != second["class"],
            "raters": {RATERS[0][1]: first["class"], RATERS[1][1]: second["class"]},
            "axis": top.get("axis", "none"), "reach": top.get("reach", "unusual"), "why": top.get("why", "")}


def other_model_rows(rows, seat, model):
    """How many cached ratings of one seat were made by another model than the one it has now. A row with no `model`
    was written before the pair became a setting, by that seat's default model."""
    was = dict(zip(("A", "B"), DEFAULT_RATER_MODELS))[seat]
    return sum(1 for row in rows if (row.get("model") or was) != model)


def rate_new(items):
    """Rate items with no cached rating; the cache is one file per rater."""
    for name, model in RATERS:
        path = os.path.join(STATE, "ratings", f"{name}.jsonl")
        cache = {r["id"]: r for r in read_jsonl(path)}
        todo = [{"id": i["id"], "kind": i["kind"], "title": i["title"], "body": (i.get("body") or "")[:1800]}
                for i in items if i["id"] not in cache]
        if todo:
            new = run_rater(model, todo)
            for row in new.values():
                row["model"] = model               # so a later change of pair can be seen in the cache
            cache.update(new)
            write_jsonl(path, [cache[k] for k in sorted(cache)])
        other = other_model_rows(cache.values(), name, model)
        if other:
            print(f"NOTE: {other} cached rating(s) of rater {name} were made by another model than {model}. They are "
                  "kept, and they are not comparable with ratings by this pair.")
    return [{r["id"]: r for r in read_jsonl(os.path.join(STATE, "ratings", f"{n}.jsonl"))} for n, _ in RATERS]


# ---------------------------------------------------------------- ledger and outcomes

def in_scope(item, known):
    """All issues; PRs that are open, recent, or already in the ledger."""
    if item["kind"] == "issue" or item["state"] == "open" or item["id"] in known:
        return True
    return (now() - when(item["created"])).days <= 45


def outcome_events(old_rows, new_rows):
    """State changes between two ledgers, as outcome events: merged, closed, reopened, and gone for a row of the old
    ledger that the new one does not hold (an issue deleted or transferred, or a read that returned fewer rows)."""
    old = {r["id"]: r for r in old_rows}
    new_ids = {r["id"] for r in new_rows}
    events = []
    for row in new_rows:
        before = old.get(row["id"])
        if before is None or before["state"] == row["state"]:
            continue
        if row["state"] == "open":
            event = "reopened"
        else:
            event = "merged" if row.get("merged") else "closed"
        events.append({"id": row["id"], "kind": row["kind"], "harm": row["harm"], "event": event,
                       "at": row.get("merged") or row.get("closed") or now().date().isoformat()})
    for key in sorted(old.keys() - new_ids, key=str):
        before = old[key]
        events.append({"id": key, "kind": before.get("kind"), "harm": before.get("harm"), "event": "gone",
                       "at": now().date().isoformat()})
    return events


def build_rows(items, ratings):
    first, second = ratings
    rows = []
    for item in sorted(items, key=lambda i: i["id"]):
        row = {"id": item["id"], "kind": item["kind"], "title": item["title"], "state": item["state"],
               "created": item["created"][:10], "closed": (item.get("closed") or "")[:10] or None}
        row.update(combine(first[item["id"]], second[item["id"]]))
        if item["kind"] == "pr":
            row["merged"] = (item.get("merged") or "")[:10] or None
        if item["state"] == "open":
            row["age_days"] = (now() - when(item["created"])).days
            if item["kind"] == "issue":
                row["events_by_others"] = others_events(item["id"])
        rows.append(row)
    return rows


def digest(rows):
    open_rows = sorted((r for r in rows if r["state"] == "open"),
                       key=lambda r: (-RANK[r["harm"]], -r.get("age_days", 0)))
    out = ["# Open items by harm class, then age", "",
           f"Built {now().date()}. Harm class = the loop's estimate (HARM-RUBRIC.md), two raters; `split` means they",
           "differed and the higher class is shown. Not a clinical judgment. `others` = timeline events from",
           "anyone but the author (0 = no visible response; empty = the timeline could not be read).", "",
           "| Class | # | Kind | Age (d) | Axis | Reach | Others | Title |", "|---|---|---|---|---|---|---|---|"]
    for r in open_rows:
        cls = r["harm"] + (" split" if r["split"] else "")
        others = r.get("events_by_others")
        title = r["title"].replace("|", "/")[:110]
        out.append(f"| {cls} | {r['id']} | {r['kind']} | {r.get('age_days', '')} | {r['axis']} | {r['reach']} "
                   f"| {'' if others is None else others} | {title} |")
    write_text(os.path.join(STATE, "OPEN-ANOMALIES.md"), "\n".join(out) + "\n")


def refresh():
    os.makedirs(STATE, exist_ok=True)
    ledger_path = os.path.join(STATE, "PROBLEMS.jsonl")
    old_rows = read_jsonl(ledger_path)
    known = {r["id"] for r in old_rows}
    items = [i for i in fetch() if in_scope(i, known)]
    rows = build_rows(items, rate_new(items))
    if pair_note():
        print(pair_note())
    events = outcome_events(old_rows, rows)
    with open(os.path.join(STATE, "outcomes.jsonl"), "a") as f:
        for event in events:
            f.write(json.dumps(event) + "\n")
    write_jsonl(ledger_path, rows)
    digest(rows)
    write_text(os.path.join(STATE, "status.json"),
               json.dumps({"ended": now().isoformat(), "rows": len(rows), "events": len(events)}))
    print(f"ledger: {len(rows)} rows, {len(rows) - len(known & {r['id'] for r in rows})} new, {len(events)} outcome events")


# ---------------------------------------------------------------- weekly report

def report_lines(rows, seen):
    """What changed in the open H3/H2 set. `seen` maps id -> {"stale": bool, "unknown": bool, "harm": class} from the
    last report. Only a count of 0 is "no visible response". A count that could not be read is said once as unknown,
    and it keeps what the last report knew.
    A class change of a listed open row is said once, from what to what. A row lowered below H2 while open gets one
    "lowered" line and stays in `seen` as not listed (`"listed": false`), so if it is raised to H2 or H3 again it is
    said to be raised, not new (2026-12-05, self-run R20261204-3 D-25). A listed row that is no longer in the ledger at
    all (refresh did not return it) gets one "no longer in the ledger" line and stays in `seen` as not listed and gone
    (`"gone": true`), so if it comes back it is said to be back, not new (self-run R20261205-4 D-14). An entry
    written before 2026-12-05 has no "harm" and no "listed": it was listed, at a class the report did not keep."""
    high = {str(r["id"]): r for r in rows if r["state"] == "open" and r["harm"] in ("H3", "H2")}
    lines = []
    for key, row in sorted(high.items(), key=lambda kv: (-RANK[kv[1]["harm"]], -kv[1].get("age_days", 0))):
        old = row.get("age_days", 0) >= STALE_DAYS and row["kind"] == "issue"
        unknown = old and row.get("events_by_others") is None
        before = seen.get(key, {})
        stale = before.get("stale", False) if unknown else old and row.get("events_by_others") == 0
        label = f"{row['harm']} #{row['id']} ({row['kind']}, {row.get('age_days', 0)} d): {row['title'][:90]}"
        if key not in seen:
            lines.append("- new: " + label)
        else:
            was = before.get("harm")
            if before.get("gone"):
                lines.append("- back in the ledger: " + label)
            elif was is not None and was != row["harm"]:
                lines.append(f"- {class_change(was, row['harm'])}: " + label)
            if unknown and not before.get("unknown"):
                lines.append(f"- {STALE_DAYS} days or older, response count unknown (timeline not read): " + label)
            elif stale and not before.get("stale"):
                lines.append(f"- {STALE_DAYS} days with no visible response: " + label)
        high[key] = {"stale": stale, "unknown": unknown, "harm": row["harm"]}
    closed = {str(r["id"]): r for r in rows if r["state"] != "open"}
    still_open = {str(r["id"]): r for r in rows if r["state"] == "open"}
    for key, before in seen.items():
        if key in high:
            continue
        if key in closed:
            row = closed[key]
            lines.append(f"- {'merged' if row.get('merged') else 'closed'}: {row['harm']} #{row['id']}: {row['title'][:90]}")
        elif key in still_open:   # open, now below H2
            row = still_open[key]
            if before.get("listed", True) is not False:
                lines.append(f"- {class_change(before.get('harm'), row['harm'])}, so it leaves this list: "
                             f"#{row['id']} ({row['kind']}, {row.get('age_days', 0)} d): {row['title'][:90]}")
            high[key] = {"listed": False, "harm": row["harm"]}
        elif before.get("listed", True) is not False:   # listed, and no longer in the ledger at all
            lines.append(f"- no longer in the ledger (the last refresh did not return it): "
                         f"{before.get('harm') or 'H3 or H2'} #{key}")
            high[key] = {"listed": False, "harm": before.get("harm"), "gone": True}
        else:                                            # not listed, and no longer in the ledger: still remembered
            high[key] = dict(before)
    return lines, high


def class_change(was, now_):
    """'lowered from H3 to H1', 'raised from H1 to H2'; 'lowered from H3 or H2 to H1' when the old class was not kept."""
    word = "lowered" if RANK[now_] < RANK.get(was, RANK["H2"]) else "raised"
    return f"{word} from {was or 'H3 or H2'} to {now_}"


def report():
    rows = read_jsonl(os.path.join(STATE, "PROBLEMS.jsonl"))
    seen_path = os.path.join(STATE, "reported.json")
    seen = {}
    if os.path.exists(seen_path):
        try:
            with open(seen_path) as f:
                seen = json.load(f)
        except (OSError, ValueError) as error:
            sys.exit(f"ledger: {seen_path} cannot be read as JSON ({error}); nothing was printed or written. Move it "
                     "aside to start the list again (every open H3/H2 row is then said new)")
        if not isinstance(seen, dict) or not all(isinstance(entry, dict) for entry in seen.values()):
            sys.exit(f"ledger: {seen_path} is not an object of entries; nothing was printed or written. Move it aside "
                     "to start the list again (every open H3/H2 row is then said new)")
    lines, high = report_lines(rows, seen)
    if lines:
        counts = {c: sum(1 for r in rows if r["state"] == "open" and r["harm"] == c) for c in ("H3", "H2")}
        print(f"Roadmap high-harm list: {counts['H3']} open H3, {counts['H2']} open H2 (the loop's estimate, not a clinical judgment).")
        print("\n".join(lines))
        print("Nothing is sent to Brad's agent without Austin's go. Full list: local-audits/problem-ledger/OPEN-ANOMALIES.md")
    write_text(seen_path, json.dumps(high, indent=1))


# ---------------------------------------------------------------- intake

def harm_header(rating):
    split = " split" if rating["split"] else ""
    raters = "/".join(rating["raters"].values())
    return (f"Harm: {rating['harm']}{split} (raters {raters}) | axis {rating['axis']} | reach {rating['reach']}\n"
            f"Why: {rating['why']}\n\n")


def safe_folder(folder, roots=None):
    """The real path of a fix folder named on the command line; refused unless it lies inside the
    contributions folder (an agent chooses this argument, and rate-source writes into it)."""
    real = os.path.realpath(folder)
    for root in roots or (CONTRIB,):
        base = os.path.realpath(root)
        if real == base or real.startswith(base + os.sep):
            return real
    raise SystemExit(f"rate-source: {folder!r} is outside {roots or (CONTRIB,)}")


PRIVATE_FILE = "SECURITY-ROUTE.md"   # an item folder that holds it is on the private security route
PRIVATE_DONE = "rated: private item; the Harm and Why lines are at the top of " + PRIVATE_FILE + " in the item folder"


def rater_text(source, private):
    """The text the raters get, 6,000 characters at most. For a private item SOURCE.md only points at the private
    file, so the private file's text comes first and SOURCE.md fills what is left."""
    if private is None:
        return source[:6000]
    head = private[:5000]
    return head + "\n\n" + source[:6000 - len(head) - 2]


def rate_source(folder):
    """Class one item. A private item (its folder holds SECURITY-ROUTE.md) is rated from that file, and its two
    lines go to the top of that file: SOURCE.md is left as it was, and neither the class nor the reason is printed."""
    folder = safe_folder(folder)
    path = os.path.join(folder, "SOURCE.md")
    with open(path) as f:
        text = f.read()
    private_path = os.path.join(folder, PRIVATE_FILE)
    private = None
    if os.path.exists(private_path):
        with open(private_path) as f:
            private = f.read()
    for where, body in ((path, text), (private_path, private)):
        if body is not None and body.startswith("Harm: "):
            raise SystemExit(f"{where} already has a Harm line; remove it to rate again")
    item = [{"id": 1, "kind": "finding", "title": os.path.basename(os.path.abspath(folder)), "body": rater_text(text, private)}]
    first, second = (run_rater(model, item)[1] for _, model in RATERS)
    header = harm_header(combine(first, second))
    note = pair_note()                       # names the two models only, never a class
    if private is None:
        write_text(path, header + text)
        print(header.strip())
    else:
        with open(private_path, "r+") as f:      # written in place, so the file keeps its mode
            f.seek(0)
            f.write(header + private)
            f.truncate()
        print(PRIVATE_DONE)
    if note:
        print(note)


# ---------------------------------------------------------------- held

def git(*args):
    """git in the clone. A call that fails stops the script before anything is written: a ref the clone cannot
    read is not an empty tree, and a log that did not run is not "no delete commit"."""
    out = subprocess.run(["git", "-C", CLONE, *args], capture_output=True, text=True)
    if out.returncode != 0:
        why = (out.stderr.strip().splitlines() or [""])[0]
        sys.exit(f"ledger: git {args[0]} failed in LEDGER_CLONE (exit {out.returncode}): {why}; nothing written")
    return out.stdout


def held(ref="upstream/main"):
    """Test files added by PRs merged 30+ days ago that are not at `ref` under the same path.
    File level only: it does not yet check single test titles or run anything."""
    tree = set(git("ls-tree", "-r", "--name-only", ref).splitlines())
    known_path = os.path.join(STATE, "held-known.json")
    known = json.load(open(known_path)) if os.path.exists(known_path) else {}
    jq = (f'.[] | select((.user.login | ascii_downcase) == "{AUTHOR.lower()}" and .merged_at != null) | '
          '{id: .number, merged: .merged_at}')
    merged = [p for p in gh_lines(f"repos/{REPO}/pulls?state=closed&per_page=100", jq)
              if (now() - when(p["merged"])).days >= 30]
    lines = []
    for pr in merged:
        files = gh_lines(f"repos/{REPO}/pulls/{pr['id']}/files?per_page=100", ".[] | {f: .filename, a: .additions}")
        for entry in files:
            path = entry["f"]
            if not TEST_FILE.search(path) or not entry["a"] or path in tree or path in known:
                continue
            gone = git("log", ref, "-1", "--diff-filter=D", "--format=%h %cs %s", "--", path).strip()
            lines.append(f"- #{pr['id']} `{path}`: {('deleted in ' + gone) if gone else 'no delete commit found'}")
    write_text(os.path.join(STATE, "HELD.md"),
               f"# Test files from merged PRs that are gone from {ref} ({now().date()})\n\n"
               f"{len(merged)} PRs merged 30 or more days ago. Each line is a lead to read, not a finding:\n"
               "files move and features are removed. Add a path to held-known.json once it is explained.\n\n"
               + ("\n".join(lines) or "none") + "\n")
    print(f"held: {len(merged)} PRs checked, {len(lines)} unexplained test files")


# ---------------------------------------------------------------- trend

def escape_lines(notes):
    """The lines under the `## Escape` heading, up to the next `## ` heading."""
    lines, inside = [], False
    for line in notes.splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## Escape"
        elif inside:
            lines.append(line)
    return lines


def parse_escape(notes):
    """The three lines of a NOTES.md `## Escape` section, or None."""
    fields = {}
    for line in escape_lines(notes):
        match = re.match(r"\W*(Born|Missed by|Class)\W*:\s*(.+)", line.strip(), re.I)
        if match:
            fields[match.group(1).lower().replace(" ", "_")] = match.group(2).strip()
    return fields or None


def component_of(state_file):
    try:
        with open(state_file) as f:
            changed = json.load(f).get("changed_files") or []
    except (OSError, ValueError):
        return "unknown"
    prod = [p for p in changed if not TEST_FILE.search(p) and not p.startswith("docs/")]
    return "/".join((prod or changed or ["unknown"])[0].split("/")[:2])


def trend(days=30):
    cutoff = now().timestamp() - days * 86400
    counts = {}
    for notes_path in glob.glob(os.path.join(CONTRIB, "code-standard", "fixes-*", "*", "NOTES.md")):
        if os.path.getmtime(notes_path) < cutoff:
            continue
        with open(notes_path) as f:
            escape = parse_escape(f.read())
        if not escape or "class" not in escape:
            continue
        folder = os.path.dirname(notes_path)
        key = (component_of(os.path.join(folder, "STATE.json")), escape["class"].lower())
        counts.setdefault(key, []).append(os.path.basename(folder))
    clusters = {k: v for k, v in counts.items() if len(v) >= 3}
    out = [f"# Escape notes by component and class, last {days} days ({now().date()})", "",
           "| Component | Class | Fixes |", "|---|---|---|"]
    out += [f"| {c} | {k} | {len(v)}: {', '.join(sorted(v))} |" for (c, k), v in sorted(counts.items(), key=lambda kv: -len(kv[1]))]
    write_text(os.path.join(STATE, "TREND.md"), "\n".join(out) + "\n")
    for (component, klass), slugs in clusters.items():
        print(f"Cluster: {len(slugs)} fixes in {component} of class \"{klass}\" in {days} days: {', '.join(sorted(slugs))}. "
              "Consider one guard or one hunt on that component in place of more single fixes.")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if REPO_ERROR or RATERS_ERROR or AUTHOR_ERROR:
        raise SystemExit(f"ledger: {REPO_ERROR or RATERS_ERROR or AUTHOR_ERROR}; nothing was read or written")
    if command == "rate-source":
        rate_source(sys.argv[2])
    elif command in ("refresh", "report", "held", "trend"):
        {"refresh": refresh, "report": report, "held": held, "trend": trend}[command]()
    else:
        raise SystemExit(__doc__)
