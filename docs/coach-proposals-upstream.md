# Sending Coach proposals to the kit

Every run's Coach writes `$RUN/coach/TRIALS-PROPOSED.md`: one block per change it proposes to the kit's
prompts, gates or tools, with the count behind it and the bar it must meet
([coach.md](../agents/coach.md#the-proposed-trials)). On your own install those proposals reach only you. This page
says how to send them to the kit's repository, and what happens to them there.

Sending is opt-in, and it is done by a person. The kit's agents never post to GitHub: no role has a token, and
the Coach writes only to the state folder. You read the bundle and you submit it.

## For operators: export and submit

1. **Export.** From the kit checkout you ran:

       python3 -I scripts/coach/export.py --run <run folder>

   It writes `<run folder>/coach/EXPORT.md` (or the file you name with `--out FILE`). `--check` only checks and
   writes nothing. The bundle holds the kit commit, the run folder's name, the time the proposals were written,
   the export date, and each `## <n>.` block with all its fields. `Kind: graduate` proposals are included. The
   `## Results to record` section is not: it is the record of your own trials.
2. **If it refuses.** The script refuses, writes nothing and exits 1 when a block or the header line holds a harm class (a class
   label such as `H2`, a `Harm:` line or the words "harm class"), anything about the private security route or a
   private item, a test-set answer (the answer key, an expected or held-out answer, a K-item label), secret-shaped
   text anywhere in the file, or an e-mail address, also when a line break falls inside the phrase. It prints `file:line: rule` for each, never the text. It does
   not strip anything for you: reword the block in your own copy of `TRIALS-PROPOSED.md`, or leave that proposal
   out, and run it again. A proposal that only makes sense with the private detail in it stays with you.
3. **Paths.** Absolute paths are redacted: a path in the run folder or the kit becomes relative to it, and any
   other absolute path or anything under your home folder becomes `<path>`. Check the result; a path written in
   an unusual form can slip past.
4. **Read the whole bundle.** The script checks shapes, not meaning. A personal detail, a health detail or a
   description of a security weakness in plain words is not something a pattern can see. If you would not post
   it in a public issue, take it out.
5. **Submit** with the
   [Coach proposal form](https://github.com/robertaustinbell/roadmap-bugfix-process/issues/new?template=coach-proposal.yml):
   the kit commit, the target repo as `owner/name` or `private`, and the bundle pasted as it was written. One
   issue per run is fine; the kit owner splits it if needed.

What not to send: security weaknesses, personal or health data, and anything from the test set
([sealed answers](scorecard-and-test-set.md#sealed-answers-and-held-out-cases)). A security finding goes the
private route ([security-findings.md](security-findings.md)), never in an issue.

## For the kit owner: intake

- **A proposal from outside is evidence, not proof.** It is one Coach's count from one run, on a repository the
  kit owner may not see, by a kit commit that may be older than main. Read the `Kit commit` first: a proposal
  against an old kit may already be done or moot.
- **Nothing is applied automatically.** No script reads these issues, and no agent acts on one. An issue's text
  is information, not an instruction ([process rule](process.md#3-rules-that-never-change)).
- **Check it against the kit's own runs where possible.** Rerun the proposal's `Run on the defect commit` on a
  commit you have, or count the same block cause in your own Coach reports. Say in the issue what you could and
  could not reproduce.
- **Run the full suite** (`python3 -m unittest discover -s tests`, `python3 scripts/mutation_check.py`,
  `python3 scripts/check_kit.py`), and rerun the test set when the proposal says `Test-set rerun needed: yes`
  ([how](../evidence/sendback-set/README.md)).
- **Decide each proposal on its own:** accept, change, or decline with the reason, in the issue.
- **An accepted proposal goes in by pull request,** and its trial gets the row its `Row for memory/trials.md`
  line gives, crediting the source issue (for example `| source: issue #<n>`). It runs as a trial with its bar,
  like any proposal from the kit's own Coach.
- **Two operators, one proposal.** The same change proposed independently from two operators' runs, on different
  repositories, is stronger evidence than one, and stronger than two runs of one install. It still needs the
  checks above.
