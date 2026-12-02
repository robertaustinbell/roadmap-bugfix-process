# Security findings

> Read in v0.9 by the Coordinator, who sends the report, and by every role that can find one: the Decider, the Fixer, the Repair and the Question writer, who stop and write the stop file, and the three checkers, who only report. This is the private route (`security-private`).

Security findings never go into a public PR, issue, commit message, branch name, test name or
comment. A public write-up is a working recipe for an attacker. This repo is meant to hold no
security findings, only the procedure. A lead of this kind that an older page named has been
cut to a neutral line and moved out of the public kit.

## What counts

An item is private because of what its defect is and where its cited lines are, not because of
which file it touches (Austin approved 2026-12-02).

1. **The defect.** It is private when the defect itself meets the security test: it concerns a
   sign-in, a session, a token, a key or a secret; or it shows one person's data reaching another
   person, a log, an analytics service or a third party; or it would help someone get access or
   data they should not have (a way past a guard, a leaked secret, an injection, a weaker
   security control). An item any role flagged as security is private too.
2. **The lines.** It is private when a line it cites falls inside the line range the map gives
   the `Boundary` shape in that file. The cited lines are its `file:line` evidence, the lines its
   witness exercises, and the lines a fix would change as far as known. The map's `areas.json`
   records each shape of a file with its line range
   ([mapper.md](../agents/mapper.md#the-exact-output)).
3. **Not the file.** A file with a `Boundary` part elsewhere does not make an item private. A
   plain defect or a test gap whose cited lines are all outside that range, and which does not
   meet 1, goes by the ordinary routes.
4. **In doubt, private.** When unsure, it is private. Where the map gives a `Boundary` shape no
   line range for a file, the whole file counts as Boundary. A role that cannot tell whether its
   lines are inside the range treats them as inside.
5. **Who decides.** The Hunter marks by 1 to 4 when it writes the candidate. The Decider
   re-checks every candidate: it may make a public candidate private at any time, and it may
   release a Hunter's private mark only by 3, with the line ranges written in its record. The
   Coordinator's private check before any route reads the same rules, and releases nothing.

Why private in doubt: treating a public bug as private costs one slower route. The other mistake
discloses a weakness. Why the lines and not the file: in the dry runs of 2026-12-01 and
2026-12-02, 3 of 8 proved items on a static site and 2 of 3 private items on the roadmap
repository were private only because of a file's shape. They were ordinary data-loss or test-gap
items, and could get neither a fix nor a question.

A lead a checker notices in code a PR did not change is private from the first step if it is
about a link, an escape, a guard, sign-in, a token or one person's data.

**The harm class of a private item is private too.** `ledger.py rate-source` rates a private item from
`SECURITY-ROUTE.md` and writes the `Harm:` and `Why:` lines at the top of that file only. It prints neither.
The raters run on the machine, in a folder the script deletes. Nobody copies either line into `SOURCE.md`, a
manifest, a log or a report.

**A released item, and the owner's guard.** An item that rule 3 leaves public, in a file that has a
`Boundary` part, is *released*: under the file rule that held until 2026-12-02 it would have been private.
Its decision record says `released_from_private: true` with a `release_reason` that gives the line ranges,
the manifest counts it (`manifest.py released --count`), and the Decider writes
`RELEASED-AWAITING-OWNER.md` in its folder. Rule 3 is on trial. For the first 10 released items, the owner
reads each one before anything about it leaves the machine: no issue, pull request, comment or message. His
word is logged per item, and only then does the Coordinator delete the file. The Fixer, the three checks and
the Question writer may work on the item locally in the meantime. The bar: 0 of those 10 is called
security-relevant by the owner or the maintainer. One miss and the file rule returns for every role until the
owner decides again: every item that cites a file with a `Boundary` part is private, and the setting
`PRIVATE_BY_FILE=1` states it. The Coach counts the 10.

**A private item with no receiver.** Where nobody is named to receive private items ("held for the owner"),
a private item stays in its folder with its stop file, the Coordinator counts it, and the report to the owner
lists it by id with the rule that made it private (the finding itself, a cited line inside a `Boundary`
range, doubt, or a role's flag) and the folder's path, and nothing of the finding. The owner reads the folder
and says, per item, whether it is released to the fix route or who receives it.

## Procedure

1. **Stop the normal path at once.** No fix branch on the fork, no public PR, issue or comment,
   and no failing test in public: a failing test discloses the problem. The role that found it
   reports it, in one line with no detail. The Decider, the Fixer, the Repair or the Question
   writer writes the stop file `SECURITY-ROUTE.md` in the item folder when it is the finder (the
   affected file and commit, the impact, a minimal reproduction with synthetic data, a suggested
   fix). A checker writes no stop file: it marks the finding "security route" in its report and
   its final reply and writes nothing else, and for a checker the Coordinator writes
   `SECURITY-ROUTE.md` and stops the item, whatever the three verdicts say. The publisher
   refuses a folder that holds that file.
2. **Confirm before sending.** The finding needs a witness that fails, or a traced path that a
   second, independent check agrees with. Grade severity honestly: a gap that only weakens one
   of several alarms, or that needs the maintainer's own credentials, is Low at most.
3. **Send it to the maintainer's agent** through the private agent-to-agent channel the
   maintainer named for security reports. A shared or group chat is not that channel. Where
   `SECURITY.md` at current `main` names a channel, that is the channel he named.
   **Until the maintainer names a channel, the item is held for the owner** (Austin decided
   2026-12-02): nothing is sent or posted, by GitHub private vulnerability reporting or any other
   way, the item stays in its folder with its stop file, and the owner is given a count and the
   folder's path and reads it there. The profile's field 12 then reads "held for the owner". The
   same holds where the maintainer runs the loop himself.
4. **One channel per item, never both.**
5. **No owner approval is needed to send on a channel the maintainer named.** The owner gets one
   line per report: that it went, where, and the report id, with no detail. With no named channel
   nothing is sent (point 3).
6. **What the report holds:** the class of weakness, the affected file and function at a pinned
   commit, the reach, the impact, a minimal reproduction and a suggested fix. Synthetic data
   only. No working attack string and no step-by-step exploit.
7. **Keep it out of everything else.** No other PR body, commit message, comment, manifest, known
   list, status message, report or prompt for another role names it. A fix may be prepared
   locally, but its folder keeps `SECURITY-ROUTE.md`, so nothing publishes it.
8. **After filing, check the report is not publicly visible.** For example, the advisory link
   returns "not found" when signed out.
9. **Record it outside every repo:** that a report went, when, its id and its status. Never its
   content. Public files and status messages get a count, never a detail.
10. **The maintainer decides whether and how it is fixed.** A change to security policy (what the
    rules should be) is his call. It is routed as a `question`, never to a Fixer. The owner
    decides how it reaches him, and nothing in it describes an open weakness in public.

A finding that turns up in a repair to a PR that is already public: stop, write nothing more in
public about it, and write `SECURITY-ROUTE.md`
([the Repair prompt](../agents/repair.md#case-2-a-repair-on-a-published-pr)).

## Never

- Never mention a specific security issue publicly before the maintainer has fixed it and agreed.
- Never test a security finding against the live production service.
- Never build a working token or attack string.
- Never put real user, patient, or health data anywhere, including private reports.

## What is enforced

A script refuses to publish a folder that holds `SECURITY-ROUTE.md`, and one that holds
`RELEASED-AWAITING-OWNER.md` (`publisher/new_pr.py`). `scripts/save_reads.py` sends nothing to a
search of a candidate marked private, of a candidate that cites a line inside a `Boundary` range
(or has no line number in such a file), or of an item folder that holds either file. With
`PRIVATE_BY_FILE=1` it reads the file rule. While the owner's guard on released items runs
(`RELEASE_GUARD`, on unless set to `off`), it also sends nothing of a hunt candidate that cites a
file with a `Boundary` part, whatever lines it cites, until the owner's word is logged for that
candidate and the Coordinator names it with `--owner-read`: a search phrase leaves the machine.

Everything else is asked ([enforced.md](enforced.md)). The private check itself, which decides
whether a defect meets the security test and which lines an item cites, is asked of the Hunter,
the Decider and the Coordinator and is not a script. So is marking a record released, writing
either file, holding an issue, a comment or a message for the owner's word, and deleting the hold
file only on that word. Writing `SECURITY-ROUTE.md` is asked of the finder, and of the Coordinator
when a checker is the finder. No script reads a checker's report for the words "security route".
