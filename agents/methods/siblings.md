# Method: siblings of a fixed bug

Read with [hunter.md](../hunter.md). Standing: **member**.

## What it checks the code against

A bug that has already been fixed. A fix shows one place where the code broke a rule. The same mechanism often
sits elsewhere: the same text copied, different code leaning on the same rule, another path that writes the
state the fix now guards, or a twin file that got no fix. You take one fixed bug and look for its siblings.

The v0.8 design had two methods for this, Variant (the same mechanism elsewhere) and Sibling (a twin fixed on
one side only). This card is both.

## Shapes it fits

Twin first. It also runs on any shape after a fix, because the trigger is the fix, not the file.

**When it runs:** after a fix is merged, or after a fix reaches Ready when the plan says so. Your task names the
fixed item. One run per fixed item.

## What the Fixer already did, and what is left for you

The Fixer swept inside its own fix ([fixer.md](../fixer.md#edges) and [The broken rule](../fixer.md#the-broken-rule)):

| The Fixer's record | What it holds | What you do with it |
|---|---|---|
| `NOTES.md`, `## Broken rule` | One sentence: the rule the code relied on and never checked | This is the mechanism you search for |
| `edges.md`, `## Other copies` | The search commands and every hit of the old rule's text | Rerun them at `$PIN`. Take every hit marked as a lead |
| `edges.md`, `## Other writers` | Every path that writes the state the fix guards | Take every path marked as a lead or a Limit |
| `NOTES.md`, `## Other reliers` | Other lines leaning on the same rule, in the files the fix touched and their callers | Take every line marked as a lead |

The Fixer looked in the files it touched and the files that call them, and fixed only what belonged to its one
fix. You look across the whole of `$AREA`, and you follow up what it logged and left.

Your task gives you copies of those four sections and the fix's diff. You do not read the item folder yourself.

## What your task names

Every task file gives the method card, the area and its files, the leads for the area (or "none"), the tools and whether each exists here, and the budget ([the slots](../coordinator-hunt.md#the-hunters-task-file)). This card also needs **the fixed item**: its id, copies of the four sections
in the table above, and the fix's diff. That is this method's trigger. With no fixed item there is nothing to
look for siblings of, so this card cannot be one of the methods of a first run. If your task names no fixed
item, stop and say so in your final reply.

## Tools and pins

`git grep` and ripgrep on the reading worktree. Optionally a pattern matcher such as semgrep with a rule you
write for this mechanism: pinned to an exact version, installed outside the roadmap repo, run with no network and
no downloaded rule packs. Record each search command exactly as run.

## Procedure

1. **State the mechanism in one sentence,** in the code's words, from the broken rule and the diff. If you
   cannot, stop and say so: a sweep for a bug that is not understood finds look-alikes.
2. **Same text.** Search for the old rule's text: the regex, the parser, the guard, the helper name. Run the
   search first at the commit before the fix (see Planting, below).
3. **Same rule, different code.** List what consumes the same value or state (other parsers of the same file
   format, other readers of the same field, other callers of the same helper) and read each for the same
   assumption.
4. **Other writers.** Every path that can put a value into the state the fix guards: other routes, import,
   sync, migration, the iPhone engine, chat edits.
5. **Twins.** For each fixed file with a twin in the map's twin map, read the twin for the same mechanism.
6. **Mark every hit** in `$OUT/sweep.md`, one row each: holds (name the line that makes it hold); same
   mechanism, broken (a candidate); outside `$AREA` or off the safe list (a lead in `run.json`
   `leads_outside_area`, with the reason from the map); already known (the known id).

## What counts as a candidate, and what never does

Counts: a site in `$AREA` where the same mechanism is broken and a real person or caller can reach it. One
candidate per mechanism, every site in `locations`. Tag the source `[source: fixed bug <item or PR>]` and add
the story line the original fix cited.

Never counts:

- A site that only looks alike. If a guard makes the rule hold there, it goes in `fine.md` with the guard's line.
- A site in the file the fix already changed, unless the fix missed it. That one is a lead for the fix's own
  repair, and you say so in `claim`.
- A site in a file off the safe list. It is a lead.
- A twin that differs on purpose. Check the story and the twin's own comments first.

## Planting a violation

The fixed bug is your planted violation, and you do not need to plant anything.

- Run each search at the commit before the fix. **The first search must hit the line that was fixed.** If it
  does not, the search is wrong: fix the search, not the conclusion.
- Run the same search at the fix's head. It must no longer hit that line.

A search that passes both is an instrument that can fail. Record both runs in `run.json` `instruments`. A
search that cannot find the original bug has found nothing by returning no hits elsewhere.

## Bounds and coverage

Record in `run.json`: the fixed item and its two commits; the mechanism sentence; every search command with
its hit count; the files searched (the search scope, as paths) and the files read for step 3; twins read; what
you did not search and why. A text search finds text: say that sites written differently were reached only by
the reading in steps 3 to 5, and name the files that reading covered.

## Evidence so far

One fix led to the same own-key mistake in three more places; a second and third reader of one file format.
Source: [process.md, section 4.3](../../docs/process.md#43-hunt). The Fixer's sweep rules are on trial, on bars
set in [fixer.md](../fixer.md#edges). The method's two halves are in the v0.8 design,
[section 4](../../docs/design/v0.8/PROCESS-v0.8.md#4-the-oracles-in-the-core).
