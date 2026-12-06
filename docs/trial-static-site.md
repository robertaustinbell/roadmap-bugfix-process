# Trial: running the loop on a different repo

> Read in v0.9 by the Coach and the Coordinator, as the record of one dry run. It ran the v0.3.1 loop, so its counts are by finder. A dry run of v0.9 on a static site is planned and has not been run.

In November 2026 the full v0.3.1 loop was run once, by hand, against a small static business
website (HTML, CSS, a little JavaScript, Python build and tests, a shell deploy script).
It is not the repo this kit was written for, which made it a good test of what in the kit
is general and what is roadmap-specific. Everything stayed local: no pushes, PRs or
deploys during the trial.

## Funnel

| Stage | Count |
|---|---|
| Finder candidates | 68, plus 5 structural notes |
| Decision records after dedupe | 50 |
| Routed to fix by the Decider | 11 |
| Questions for the owner | 7 (the owner's answers added 9 fixes and 5 clean-ups) |
| Fix branches committed | 22 |
| Branches that conflicted when combined | 3 pairs, all resolved |
| Cross-fix breakage found only by the combined run | 1 |

## Finder precision on this repo

| Finder | Candidates | Real | Worth a fix |
|---|---:|---:|---:|
| Trail of Bits skills | 6 | 100% | 83% |
| fuck-my-shit-mountain | 14 | 93% | 93% |
| tech-debt-audit | 12 | 92% | 75% |
| Open Code Review | 36 | 47% | 36% |

Open Code Review's hit rate matched its rate on the roadmap repo (about half). Its value
is breadth; the Decider's confirm step is what makes it usable.

## What changed in the kit because of it

The changes went into the v0.3.1 pages at the time. Where each one lives in v0.9:

- **An integration check before a batch publishes.** Fixes that touch the same files are merged
  in a scratch copy and their tests run on the merged tree
  ([process.md, section 4.6](process.md#46-fix-and-check)). A clean merge is not enough. The
  trial also gave a sequencing rule for structural clean-ups.
- **Two named schemas.** What a Hunter writes and what the Decider writes are
  [candidate.schema.json](../templates/candidate.schema.json) and
  [finding.schema.json](../templates/finding.schema.json). They used to read as one.
- **Expect agents to die mid-task.** Each role writes its state file early and commits as soon
  as the witness and the fix pass. A killed role is rerun fresh
  ([process.md, section 5](process.md#5-running-parts-of-the-loop)).
- **Write a repo profile first** when the loop runs on a repo the prompts were not written for.
  This rule is from the trial and is still right. Since the 2026-12-01 dry run of v0.9 on a
  static site the profile is written for every repository, the roadmap included, from the
  template in [repo-profile.md](repo-profile.md). The step is in
  [first-run.md](first-run.md#write-the-repo-profile), and it is step 2 of the Coordinator
  prompt.
- **The Open Code Review pipeline** lost its dependency on the GNU `timeout` command and gained
  a rule for a usage-limit stop. Its page was `docs/v0.3.1/open-code-review-pipeline.md`, now only in the tag `v0.3.1`.

## Smaller lessons

- Owner answers are part of the Decider's calibration. Record them where the next round's
  Decider reads them, so a platform limitation (for example a listing site's fixed category
  URL) is not flagged again.
- A test that found its module by package name (`tests.<module>`) failed when another
  `tests` package was on `PYTHONPATH`. Load tests by path.
- A witness test copied into the repo kept its old relative paths. Check copied tests from
  their new location.
- Before shipping, diff the live pages against the deployed commit. The host injected an
  analytics script at the edge that was not in the repo; a new script policy would have
  blocked it, and both review rounds missed it because they only read the repo.
- The two independent review rounds found real problems the per-branch gates missed (a
  layout jump on slow phones, and menu tests that only searched source text). Repairs
  closed in two rounds, inside the cap.
- Automated screenshots are evidence, not truth: full-page captures can show sticky headers
  and off-screen skip links in the wrong place. Confirm odd results with a normal viewport.
