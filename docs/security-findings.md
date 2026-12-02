# Security findings

> Read in v0.9 by the Coordinator, who sends the report, and by every role that can find one: the Decider, the Fixer, the Repair and the Question writer, who stop and write the stop file, and the three checkers, who only report. This is the private route (`security-private`).

Security findings never go into a public PR, issue, commit message, branch name, test name or
comment. A public write-up is a working recipe for an attacker. This repo is meant to hold no
security findings, only the procedure. A lead of this kind that an older page named has been
cut to a neutral line and moved out of the public kit.

## What counts

An item is private if it touches sign-in, sessions, tokens or keys; if it shows one person's data
reaching anyone else, a log, an analytics service or a third party; if it could bypass a guard,
leak a secret, allow injection or weaken a security control; or if any role flagged it as
security. When unsure, it is private. Why: treating a public bug as private costs one slower
route. The other mistake discloses a weakness.

A lead a checker notices in code a PR did not change is private from the first step if it is
about a link, an escape, a guard, sign-in, a token or one person's data.

**The harm class of a private item is private too.** `ledger.py rate-source` rates a private item from
`SECURITY-ROUTE.md` and writes the `Harm:` and `Why:` lines at the top of that file only. It prints neither.
The raters run on the machine, in a folder the script deletes. Nobody copies either line into `SOURCE.md`, a
manifest, a log or a report.

**An item that is private only because of its file.** The prompts make every candidate in a file the map
shapes `Boundary` private, a test gap among them. That default is not narrowed by any role. Where nobody is
named to receive private items ("held for the owner"), such an item stays in its folder with its stop file,
the Coordinator counts it, and the report to the owner lists it by id with the rule that made it private and
the folder's path, and nothing of the finding. The owner reads the folder and says, per item, whether it is
released to the fix route or who receives it.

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
   maintainer named for security reports. A shared or group chat is not that channel. If no such
   channel is named, or `SECURITY.md` at current `main` says otherwise, use GitHub private
   vulnerability reporting on
   [DrBradStanfield/roadmap](https://github.com/DrBradStanfield/roadmap/security).
   Where the maintainer runs the loop himself, the profile's field 12 reads "held for the owner": nothing
   is sent or posted, the item stays in its folder with its stop file, and he is given a count and the
   folder's path and reads it there.
4. **One channel per item, never both.**
5. **No owner approval is needed to send.** The owner gets one line per report: that it went,
   where, and the report id, with no detail.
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

A script refuses to publish a folder that holds `SECURITY-ROUTE.md`. The private check itself,
which decides whether an item is private, is asked of the Decider and is not a script
([enforced.md](enforced.md)). Writing the file is asked too: of the finder, and of the
Coordinator when a checker is the finder. No script reads a checker's report for the words
"security route".
