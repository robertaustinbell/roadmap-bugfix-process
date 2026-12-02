# Method: break-it personas

Read with [hunter.md](../hunter.md). Standing: **member**.

## What it checks the code against

The running app, used the way different people really use it. Every other method reads code or runs tests. This
one opens the app in a browser and tries to break it, one lens at a time. The expected behaviour comes from the
story that owns the screen, and from the plain promise of the screen itself: what it says was saved is what is
stored.

## Shapes it fits

Seen (every lens) and Step-order (the chaos and timing lens). Your task names the lens or lenses for this run.
The Coordinator picks them from the shapes of the area's files.

| Lens | What it does |
|---|---|
| Chaos and timing | Double clicks, back in the middle of a save, many tabs, a stale tab that saves over a newer one, a value corrected while its save is in flight |
| Odd input | Emoji, 5,000 characters, wrong units, impossible dates, blank and whitespace values |
| Slow network and small device | Throttled and offline, phone size, in Chromium and in WebKit emulation |
| Keyboard and assistive tech | Focus order, labels, an accessibility scan, the written keyboard pattern for each widget (dialog, switch, tabs, menu, combobox) |
| Newcomer | No instructions, an older user, reading only what is on the screen |
| Sneaky | Another account's ids, edited requests, expired sessions. **Always private** ([hunter.md](../hunter.md#private-candidates)) |

## What your task names

Every task file gives the method card, the area and its files, the leads for the area (or "none"), the tools and whether each exists here, and the budget ([the slots](../coordinator-hunt.md#the-hunters-task-file)). This card also needs:

- **The lens or lenses.** If your task names none, stop and say so in your final reply. Do not pick your own.
  Why: in the 2026-12-01 dry run on a static site two break-it Hunters chose their own lenses, so the plan no
  longer said what had been tried.
- **How the app is built and served here,** from the profile's field 11: the build command, the folder to
  serve, and the browser driver. On the roadmap repository that is the standalone build below. Where the
  profile gives another recipe (a static site built by a script), use it. The rules below still hold: a local
  build only, on 127.0.0.1, with the network blocked.

## Tools and pins

- **A local build only, served on 127.0.0.1.** Build the web app that runs without the server (the standalone
  build; find its script in the repo's `package.json` files at `$PIN`) in a scratch copy, and serve the built
  folder with a static file server bound to 127.0.0.1. Load the first screen once and confirm it before you
  start a lens. Never the production site, never a deployed preview.
  Serve it with a small Node static server (Node's own `http` module, a dozen lines in your scratch folder),
  not `python3 -m http.server`. Start the server, and any other process the lens keeps running, with a time
  limit that covers your whole budget, not the runtime's default for a background command: say the limit in
  `bounds`. Why: in dry run R20261202-1 `python3 -m http.server` hung twice (its connections timed out), and
  background servers died at the runtime's 10-minute limit in the middle of a 35-minute budget.
  Why: process rule 13, and the server app must not be started at all (hunter.md, "What you may not do").
- **Synthetic accounts and data.** No real sign-in, no real key, nothing sent outside the machine. The sneaky lens
  uses its own two synthetic test accounts and nothing else.
- **Block the network at the browser context.** Abort every request that does not go to 127.0.0.1, with a
  route set on the context, so it covers every page, tab and popup the run opens, and on every context where
  a lens opens a second one. A route set on one page does not cover a second tab. Before the first lens,
  prove the block on a plant: open two tabs, ask each for a host outside the machine, and see both aborted.
  Record how many requests were aborted and to where (host only). A request that got out is reported in your
  final reply at once, with the host and what kind of request it was.
  Why: in the second dry run a block set on the first page let a second tab load a live third-party script,
  one read and nothing posted. The block is asked of you, and no script enforces it.
- **The browser driver is the one the repo pins.** Use the Playwright copy in the repo's own `node_modules`
  (its version comes from the lockfile at `$PIN`). If its bundled browsers are missing, or the installed
  build is not the one that Playwright version names (a Chromium build number that differs from the
  lockfile's), use the installed system Chrome (`channel: 'chrome'`) and say in `bounds` which, and that
  WebKit was not run. Do not download browsers.
  Why: in dry run R20261202-1 the installed Chromium build was 1254 while the lockfile's Playwright wanted 1248,
  and the Hunter found that out by failing. An accessibility scanner, if the repo does
  not carry one, is pinned to an exact version and installed outside the roadmap repo with install scripts off.
- **One browser session per lens,** with a fresh context and empty storage for each case.
  Why: testers sharing one session overwrote each other's tabs and storage in the persona hunts.

## Procedure

1. **Orient.** For the newcomer lens, do not read the source before the first pass: use only the screen. Every
   other lens orients as hunter.md says.
2. **Probe the first screen once** and note the fields it really shows before you script anything.
   Why: the default unit system decides which inputs exist, and a hard-coded selector times out.
3. **List the flows the area's files serve** (from the map and your orient note): enter a value, edit it,
   correct it, import, export, erase, leave and return. Each lens works through the list.
4. **Drive the app with real input.** Real mouse and keyboard events at screen positions, never a click called
   from script. Pause about a third of a second between steps a person would separate (type, then Tab).
   Why: a real click blurs the focused field first, so a scripted click can reach a state no person can. Instant
   typing can outrun an automatic focus move and hide a real fault.
5. **After each action, read back what is stored** and compare it with what the screen shows. Keep the console
   log.
6. **Reproduce at least twice** before you write anything down, the second time from a fresh context. Record
   the count.
7. **Run the control.** For a refusal across tabs, run the same action in one tab first: the refusal may be the
   normal rule (one value per day). For a layout fault seen only under device emulation, rerun it in a mobile
   browser context (touch on, the same viewport and font size). If it does not come back, it is not reproduced.
8. **Trace it.** Find the file and line in your area. A fault whose root cause is outside your area is a lead.
9. **After the sessions, read each file in the area** and name the flow that exercised it in `run.json`. A file
   no flow reached is `not`, with the reason.
10. Save one self-contained replay script per candidate under `$OUT/probes/` (harness and setup in the one
    file), so the Decider can rerun it after your scratch copy is gone.

## What counts as a candidate, and what never does

Counts, when reproduced: a crash or a console error; lost data; saved data that does not match what is shown; a
false success (the screen says saved and it is not); an accessibility-scan violation or a keyboard trap; another
user's data (private).

Never counts:

- **Confusion alone is not a bug.** Newcomer notes about wording or layout that confused you go in `run.json`
  `surprises` as UX notes for a question. They are not candidates.
- A state only a scripted action can reach. Write it in `fine.md` as an artifact, with the real-input run that
  did not reproduce it.
- A clinical or product choice (a plausibility bound, a unit prompt, clinical wording). That is the
  maintainer's call: note it for a question, with the story line if there is one.
- Anything seen once.
- For the server side, the sneaky lens reads code only. Those candidates are `confidence: low`.

## Planting a violation

For each kind of check you rely on, plant one fault in a scratch copy of the source, rebuild, and show the lens
reports it. Then show the clean build passes the same check.

| Check | Plant |
|---|---|
| Console listener | A `throw` in one click handler |
| Stored-against-shown readback | Make the save path store a different value from the one shown |
| Accessibility scan | Remove the label from one input |
| Keyboard pattern | Remove one key handler the pattern requires (Escape on a dialog) |

A lens whose harness reports nothing on its plant has not run. Record it as `error`.

## Cost per file

Two parts. About 20 to 25 minutes per lens for the build, the server, the network-block plant and the lens's
flows, whatever the file count. Then about 1.2 to 1.6 minutes per file read whole after the sessions (step 9 of the
procedure). So a 35-minute break-it Hunter with one lens has room for about 5 to 8 files read whole: the
Coordinator gives it the files the lens's flows run through, not a whole large area
([the budget slot](../coordinator-hunt.md#the-hunters-task-file)).
Where the numbers come from: dry run R20261202-1, one Hunter on one lens (chaos and timing) on the roadmap
repository. Its flows took about 24 minutes over about 49 browser runs, it read 1 of the 160 files it was given,
and it judged the other files would need 3 to 4 hours (1.2 to 1.6 minutes a file). The per-file figure is that
Hunter's estimate, not a measured time.

## Bounds and coverage

Record in `run.json`: the lenses run; the flows tried per lens and the number of cases; the viewports; the
browser engines actually used (and any not run); the build command and its commit; requests aborted; the cap on
browser actions your task gave and how much was used. Emulation is not a device, and a local standalone build has
no server: say both in `not_assessed`.

## Evidence so far

6 of the 15 findings of the 2026-11-26 hunt on 83 settled files, 5 of them found by nothing else, the only
Medium among them. Source: [process.md, section 4.3](../../docs/process.md#43-hunt). The lenses and what counts
as broken come from the v0.8 design, [Appendix A2](../../docs/design/v0.8/PROCESS-v0.8.md#a2-break-it-lenses).
