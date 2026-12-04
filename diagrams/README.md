# Diagrams

## The v0.9 loop

The current loop: the eight stages of [docs/process.md, section 4](../docs/process.md#4-the-eight-stages). Where this
graph and that page differ, the page rules. GitHub renders the source below. For places that do not render Mermaid:
[loop-v0.9.png](loop-v0.9.png) and [loop-v0.9.svg](loop-v0.9.svg), made from the same source.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 260}}}%%
flowchart TB
  GO(["Owner: go, in their own words"]):::owner
  subgraph STAGES["Stages 1 to 7"]
    S1["1 Start<br/>Coordinator: checks, repo facts,<br/>roles proved signed out"]:::neutral
    S2["2 Map<br/>Mapper"]:::role
    S3["3 Hunt<br/>one Hunter per method and area"]:::role
    S4["4 Prove<br/>Decider keeps only what a test<br/>shows failing on current main"]:::role
    S5["5 Class and route<br/>two raters, then the Decider"]:::role
    S1 --> S2 --> S3 --> S4 --> S5
    S5 -- "fix" --> S6["6 Fix and check<br/>Fixer, then three checkers,<br/>all on the same commit"]:::role
    S6 -- "a block" --> RP["Repair"]:::role
    RP -- "new commit" --> S6
    S5 -- "question" --> Q["Issue draft, or for high harm<br/>options with a patch each"]:::outcome
    S5 -- "security-private" --> SP["Private<br/>security route"]:::outcome
    S5 -- "park, prevent, drop" --> PPD["Decision log"]:::outcome
    S6 -- "all three clear: Ready" --> S7["7 Publish and follow up<br/>a script that runs no model"]:::script
  end
  GO --> S1
  Q -- "high harm" --> WORD(["Owner's word<br/>private and clinical items"]):::owner
  SP --> WORD
  PUB(["Owner: publish go"]):::owner --> S7

  STAGES -. "reads every stage" .-> S8["8 Learn<br/>Coach proposes"]:::role
  S8 --> OK(["Owner approves changes"]):::owner

  TU[/"TOOL_UPDATE"/]:::setting -.-> S1
  HS[/"HUNT_SKILLS"/]:::setting -.-> S3
  RM[/"ROLE_MODELS: a launcher and<br/>model for every blue role"/]:::setting

  classDef owner fill:#f9c74f,stroke:#8a5a00,stroke-width:2px,color:#1a1a1a
  classDef role fill:#cfe2ff,stroke:#2f6fbf,stroke-width:1px,color:#0b1f3a
  classDef script fill:#dcdcdc,stroke:#555555,stroke-width:1px,color:#111111
  classDef neutral fill:#ffffff,stroke:#2f6fbf,stroke-width:1px,color:#111111
  classDef outcome fill:#ffffff,stroke:#777777,stroke-width:1px,color:#111111
  classDef setting fill:#eadcff,stroke:#6b4fbb,stroke-width:1px,stroke-dasharray:4 3,color:#1f1147
  style STAGES fill:#f7f9fc,stroke:#9aa7b8,stroke-width:1px
```

**Key.** Amber: the owner acts. Blue: an agent role, each started fresh. White with a blue edge: the Coordinator's
own steps. Grey: a script that runs no model. White with a grey edge: where a route leads. Purple, dashed: a
setting in `loop.env`. The pale frame holds stages 1 to 7.

**Words in the graph.** *A test shows failing on current main*: the Decider keeps an item only when a test (the
witness) fails on fresh `main` for the claimed reason, and the same test with a harmless input (the control)
passes. *The same commit*: the three checkers each check the exact commit the Fixer handed over, and any new
commit sends it back through all three. *High harm*: harm class H2 or H3 of the
[harm rubric](../ledger/HARM-RUBRIC.md), the loop's private estimate of the worst credible outcome for a person.
*Options with a patch each*: what the pages call a decision packet, built for a question at high harm. The full
list of words is [process.md, section 2](../docs/process.md#2-words).

- **Start.** The owner starts a session in their own words. `scripts/tools.py start` brings the outside tools up to
  date by `TOOL_UPDATE` before preflight, the repo profile and the isolation probe.
- **Hunt.** `HUNT_SKILLS` chooses which checklist-audit skills the Hunters may use.
- **Every blue role.** `ROLE_MODELS` gives each role its own launcher and model, so it is drawn as a note with no
  arrow. It matters most at Fix and check: the three checks should run on different models where the owner has them.
- **Class and route.** Each item gets one route. `prevent` is one more record next to the bug's own route.
  A question at high harm is posted only with the owner's word for that item, and a private item with no receiver
  is held for the owner.
- **Fix and check.** A block from any of the three checks starts a Repair, and the new head goes through all three
  again.
- **Publish and follow up.** The publisher runs only on the owner's go.
- **Learn.** The Coach reads every stage, so Learn is drawn beside the frame, not after Publish.

To change the graph, edit the source above and render it again with the Mermaid command line, `mmdc`:

```sh
mmdc -i loop.mmd -o diagrams/loop-v0.9.svg -b white -c cfg.json
mmdc -i loop.mmd -o diagrams/loop-v0.9.png -b white -c cfg.json -s 1.5
```

where `loop.mmd` holds the source above and `cfg.json` is `{"flowchart":{"useMaxWidth":false,"diagramPadding":24}}`.

## History: the v0.3.1 loop

These diagrams show the v0.3.1 loop: rounds, four finders, a start gate and a human review list. They are kept as
history.

| File | What |
|---|---|
| [bug-fix-loop.png](bug-fix-loop.png) | Still of the whole loop |
| [bug-fix-loop-animated.mp4](bug-fix-loop-animated.mp4) | 14-second animation of one round |
| [stageshow-src/](stageshow-src/) | Source for the animation ([Stageshow](https://github.com/benjitaylor/skills) example; drop into its `examples/` folder) |
| Mermaid below | Editable text version; GitHub renders it |

The numbers in the still and animation (7 findings, PRs #41 to #43) are illustrative, not real.
Real numbers are in [../data/](../data/).

Austin's working copy of the graph is an Apple Freeform board. If you change the process, update
the Mermaid diagram below first; it is the version anyone can edit and the most complete one. The
still and the animation are simplified: they show the round, not the Coach's feedback arrows or
the publish driver.

```mermaid
flowchart LR
  subgraph WATCHED["Coach watch: the Coach runs while anything in here runs, and for 30 minutes after"]
    C["Coordinator<br/>never starts unless the owner started it<br/>opens a round only when every<br/>PR from the last round is addressed"]
    PL["Round plan<br/>owner's scope and requests first<br/>then impact, recent change, staleness<br/>manual pass: only the agreed scope"]
    subgraph F[Finders on one pinned commit]
      F1[Trail of Bits skills]
      F2[fuck-my-shit-mountain]
      F3[tech-debt-audit]
      F4["Open Code Review<br/>next part each round<br/>until usage runs out"]
    end
    D["Decider<br/>merges duplicates, ALWAYS confirms:<br/>failing test / repro, or 2 independent checks<br/>records its prediction before any fix"]
    H["Human review list<br/>suspected, policy, clinical,<br/>schema, product decisions"]
    S[Private security report]
    B["Bug fixer<br/>one fix per PR, code standard<br/>gates: strict tsc, CRAP,<br/>mutation, incremental review"]
    R[Fresh reviewer<br/>approves one commit<br/>plus the PR text]
    PUB["Publish driver<br/>refuses unless approval, gates,<br/>suite and scrub all match<br/>never merges"]
    P["PRs<br/>Testing / Risk / How to revert<br/>no PR limit"]
    M["Brad<br/>merge / close / ask for a fix"]
  end
  O(["Owner: Austin<br/>Brad through Austin"])
  CO[Coach<br/>changes nothing<br/>writes numbered feedback items]
  SC[(Scorecard)]
  TS[("Test set<br/>held-out cases, sealed answers")]
  O -- "start: automated or manual pass<br/>scope, requests anytime, stop" --> C
  C -- "proposed plan, plan notices,<br/>pass results" --> O
  C --> PL --> F1 & F2 & F3 & F4
  F1 & F2 & F3 & F4 -- "run status + coverage<br/>partial is never clean" --> D
  D -- confirmed --> B
  D -- "below bar / needs decision" --> H
  D -- security --> S
  H -- "Austin or Brad decides" --> B
  B -- gates pass --> R -- approve --> PUB --> P --> M
  R -- changes --> B
  M -- "fix requested: repair, max 2-3 rounds, new changes only" --> B
  M -- "outcomes + reasons" --> D
  M -- all addressed --> C
  B -. "pre-existing bug found" .-> F
  M --> SC & TS
  WATCHED -. observed .-> CO
  O -. "owner talk observed" .-> CO
  SC -. read .-> CO
  CO -- "feedback items, one role each" --> C & D & B
  C & D & B -- "reply: applied / not applied / disputed" --> CO
  CO -. "rule and process proposals" .-> H
  TS -. "rerun on any prompt/model/tool change" .-> D
```

The Coach's arrows to and from the Coordinator, Decider and Bug fixer stand for every role:
finders, the reviewer, repair and the OCR agent read and answer their items the same way
([roles.md](../docs/v0.3.1/roles.md#how-coach-feedback-reaches-a-role)).
