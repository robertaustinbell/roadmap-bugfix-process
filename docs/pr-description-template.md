# PR description

> Read in v0.9 by the Fixer and the Repair role, for the rules every PR body keeps. The source for the body's sections is the Fixer prompt.

Every loop PR uses one description shape, written to save the maintainer's time.

**The Fixer prompt is the source:**
[agents/fixer.md, "The PR title and body"](../agents/fixer.md#the-pr-title-and-body). This page
repeats its section list and says what each part holds. If the two differ, the Fixer prompt
rules and this page is the one to fix.

The v0.3.1 body was different. It required three headings, Testing, Risk and How to revert, which the
v0.3.1 publish driver checked (it and its fill-in file are in the tag `v0.3.1`, not on `main`). The v0.9 body
has none of the three, and the v0.9 publisher (`publisher/new_pr.py`) does not ask for them.

## The title

`pr-title.txt` is one line with the AC id first, for example `US-52 AC12c: ...`.

## The body, in this order

`pr-body.md` has these parts, in this order:

1. **The violated AC.**
2. **One synthetic case.**
3. **The change.**
4. **Net prod-LOC.** The number `gates/netloc.py` prints. Never a hand count.
5. **How to reproduce.**
6. **How it was tested.** Input and result pairs that a test pins. Nothing else goes here.
7. **Behaviour change.**
8. **Needs your decision.**
9. **Further testing needed.**
10. **`## Not tested`.** Everything the tests do not reach: a real browser, a screen reader, the
    iPhone, a live service, other paths that were traced and not tested.
11. **Limits.**
12. **The gate line.** One short line for all gates.
13. **The line `<!-- generated-facts -->`.** The publisher fills it at posting time.
14. **The last line, exactly:** `Prepared by $AGENT_NAME, <the owner's first name>'s AI agent.` With today's
    owner it reads `Prepared by $AGENT_NAME, Austin's AI agent.` The Fixer's task gives the name.

The publisher refuses a body without the `Prepared by $AGENT_NAME` attribution line.

A gate line looks like this:

> Gates at `a1b2c3d`: tsc clean (3 configs, no new errors); incremental review: no new Medium+;
> CRAP `applyEdit` 14 to 9, new `isStale` 3; 12/12 changed-line mutants killed.

## Rules for the whole body

- **One fix per PR.**
- **Short.** Long logs stay in the item folder.
- **Every factual sentence needs a test or a labelled probe.**
- **Generated facts are never typed.** Overlap with open PRs, open-PR counts, commits behind
  `main`, the changed-file list and suite totals come from `gates/pr_facts.py`, which fills the
  `<!-- generated-facts -->` line. `gates/prepost_check.py` fails a hand-written count. A merge
  instruction that names a PR by number ("merge after #1898, keep both lines") is fine.
- **Every other number matches a log at the current head.** When the head moves, every SHA and
  count in the body is updated in the same step.
- **No claim of a local full suite.** CI on the pushed head is the full-suite check, and the
  publisher refuses a body that mentions a local one.
- **Size.** Over 250 added lines outside the story fails. From 151 to 250 the body needs the line
  `Size: <count> added lines outside the story, over the 150 aim, because <why it is not split>`.
- **No line starting `VERDICT:`** in the title, the body or a commit message. The maintainer's
  auto-ship workflow reacts to one, and the publish gate refuses it.
- **Nothing from the harm line.** The harm class is the loop's private estimate. It never goes
  into a title, a body, a commit or the story.
- **Synthetic examples only.** No real health data, no personal data, no local paths, no tokens,
  no account identifiers.
- **Nothing about a security weakness.** Those go by the private route
  ([security-findings.md](security-findings.md)).
- **House prose.** Plain short sentences, no em dashes, and none of the words the house prose
  check in `gates/prepost_check.py` refuses.
- **Only what the code does now, when the maintainer asks for that.** Test-result sentences count
  too: "failed before the change", "passes before and after" and "it is now kept" all describe old
  behaviour. Write "each fails with the new condition switched off", in plain present tense, and
  state controls as "(pass)". A comparison section the maintainer asked for is the one place that
  compares with the old rule.

If the change needs an owner or maintainer decision (clinical, schema, merge, security policy,
product behaviour), it is not a loop PR. It goes to the maintainer as a question first.

## Repairs

A repair updates `pr-title.txt` and `pr-body.md` in place, so the body always describes the
current head. The answer to the maintainer is a separate draft, `comment.md`: per ask, what
changed and the test that pins it ([agents/repair.md](../agents/repair.md)). The v0.3.1 body
kept one `## Round N` section per repair round. The v0.9 body does not.
