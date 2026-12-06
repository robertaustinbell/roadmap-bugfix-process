#!/usr/bin/env python3
"""Mutation run for test_prepost_check / test_presync_check / test_new_pr / test_other_repo / test_pr_facts (2026-12-01).
For each FAIL check: copy the script (with gates.py, pr_facts.py, netloc.py beside it) to a temp folder, delete the
check by turning its res('FAIL', ...) call into a no-op, and run the seeded test(s) against the copy. A guard that
keeps gh from starting under NO_FETCH=1 is deleted by making its condition false (the CALLS table). Each check is
listed by a piece of text that sits on exactly one FAIL line of the script (a line number would move with every
edit). The publisher (../publisher/new_pr.py) refuses with `raise GateError(...)`, and the raise on the listed line
becomes the no-op; a refusal that gates.py raises reaches the publisher through one `R.attempt(...)` call, and then
that call on the listed line becomes the no-op. pr_facts.py refuses with `raise RuntimeError(...)`.
gates.py is mutated itself for the gitleaks refusals (2026-12-04): the listed `return False, [...]` or `bad.append(...)`
line becomes an expression that refuses nothing, the copy sits in a temp folder with the other gate scripts, and
the seeded tests start the publisher with GATES_DIR set to that folder (test_other_repo.py reads GATES_PY).
Killed = the seeded test fails on the mutant.
The real scripts are never edited: every mutant is a copy in its own temp folder, so a run that is interrupted
leaves no mutated file in the kit. Each temp folder is removed when its run ends, also on Ctrl-C, on SIGTERM and on
an error (try/finally; test_run_mutants.py). Only a kill that cannot be caught (SIGKILL) leaves one `mutant-*` or
`control-*` folder behind in the temp directory, and nothing reads it again.
The last line gives the rows per script. Before it says "GATES.md gives the same counts", it reads GATES.md beside
it and compares (2026-12-05, self-run R20261204-3 D-10): the "Run:" paragraph's `(N mutants` and its quoted last line,
and the `N killed, M survived` count in each script's table row. Any difference is printed as a `GATES.md differs:`
line, the last line says GATES.md gives other counts, and the exit status is 1.
Run: /opt/homebrew/bin/python3 run_mutants.py  (prints a markdown table)"""
import contextlib, os, re, shutil, signal, subprocess as sp, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HELPERS = ('gates.py', 'pr_facts.py', 'netloc.py')
GATES_MD = os.path.join(HERE, 'GATES.md')
P, S, N, O, F = 'test_prepost_check', 'test_presync_check', 'test_new_pr', 'test_other_repo', 'test_pr_facts'
PATHS = {'new_pr.py': os.path.join(HERE, '..', 'publisher', 'new_pr.py')}   # scripts that live outside this folder
ENV_VAR = {'prepost_check.py': 'PREPOST_CHECK', 'presync_check.py': 'PRESYNC_CHECK', 'new_pr.py': 'NEW_PR',
           'pr_facts.py': 'PR_FACTS', 'gates.py': 'GATES_PY'}
# The text that makes a line a refusal, per script, and the no-op that replaces it.
RES = (("res('FAIL'", "(lambda *_: None)('FAIL'"),)
# 2026-12-02: a guard that keeps a script from starting gh or a fetch under NO_FETCH=1 is a condition, not a refusal
# line. Its mutant makes the condition false, so the script goes on to the read the guard stands in front of, and the
# seeded test (a stand-in gh that records every call, a GitHub URL that leads nowhere) must fail.
# 2026-12-02: a name in the publisher's stop-file list is neither. Its mutant takes that one name off the list (the
# name becomes one no folder holds), and the seeded test, a clean folder with that file in it, must fail.
# 2026-12-04: the publisher's refusal of a maintainer-pass report named outside the series is a condition too
# ('if off:'); its mutant makes the condition false.
CALLS = {'new_pr.py': (('raise GateError(', '(lambda *_: None)('), ('R.attempt(', '(lambda *_: None)('),
                       ('if G.NO_FETCH', 'if False'),
                       ("'RELEASED-AWAITING-OWNER.md')", "'RELEASED-AWAITING-OWNER.off')"),
                       ('if off:', 'if False:'),
                       # 2026-12-05 (self-run R20261204-3 D-23): four conditions of the title rule and of --ci, each
                       # loosened: a title of exactly 200 characters, a red head, a pending head, a recorded result.
                       ('len(title) >= 200', 'len(title) > 200'), ("if verdict != 'green':", 'if False:'),
                       ('return 75', 'return 1'), ("return 0 if G.ci_state(F, head) == 'green' else 1", 'return 0'),
                       # 2026-12-05 (self-run R20261204-3 D-37): the re-check after a fetch that moves the base
                       ('if base_sha != before:', 'if False:')),
         'pr_facts.py': (('raise RuntimeError(', '(lambda *_: None)('),),
         'gates.py': (('return False, [', 'False, ['), ('bad.append(', '(lambda *_: None)(')),
         'prepost_check.py': RES + (('elif G.NO_FETCH:', 'elif False:'),),
         'presync_check.py': RES + (('if a.pr and G.NO_FETCH:', 'if False:'),)}
CHECKS = [   # (script, a piece of text on exactly one FAIL line of it, what, seeded tests)
    ('prepost_check.py', "'HOLD.md in {_slug_dir}", 'HOLD.md beside the PR text', [f'{P}.Coordination.test_hold_md_fails', f'{O}.Prepost.test_each_general_folder_check_trips_on_its_seeded_fault']),
    ('prepost_check.py', "'POSTING-PAUSED.md in {_batch_dir}", 'POSTING-PAUSED.md without DIRECTIVES-ACK.md', [f'{P}.Coordination.test_posting_paused_fails']),
    ('prepost_check.py', "DIRECTIVES-ACK.md does not answer the POSTING-PAUSED.md in {_batch_dir}", 'a DIRECTIVES-ACK.md that does not name this pause or is older than it (2026-12-04)', [f'{P}.Coordination.test_an_ack_written_before_the_pause_does_not_release_it', f'{P}.Coordination.test_an_ack_that_does_not_name_this_pause_does_not_release_it']),
    ('prepost_check.py', "'title says AC{ac} but the story diff adds", 'title AC not in story diff', [f'{P}.AcIds.test_title_ac_not_in_story_fails']),
    ('prepost_check.py', "'no changed test file names AC{ac}'", 'no changed test names the title AC', [f'{P}.AcIds.test_no_test_names_title_ac_fails']),
    ('prepost_check.py', "already exists on {BASE}; pick the next free id", 'AC already on base', [f'{P}.AcIds.test_ac_on_main_fails']),
    ('prepost_check.py', "'open PR #{number} also adds a line", 'open PR adds the same AC', [f'{P}.AcIds.test_open_pr_claims_ac_fails', f'{P}.GithubDir.test_open_pr_clash_from_saved_reads_fails', f'{P}.TitleWithoutStoryId.test_open_pr_clash_runs_with_no_us_id_in_the_title']),
    ('prepost_check.py', "it will take the id first", "Brad's claude/* branch adds the same AC", [f'{P}.AcIds.test_brad_branch_claims_ac_fails', f'{P}.GithubDir.test_brad_branch_clash_from_saved_reads_fails', f'{P}.TitleWithoutStoryId.test_branch_clash_runs_with_no_us_id_in_the_title']),
    ('prepost_check.py', "'body says `{path}` is {m.group(3)}, but the diff", 'body: `path` ... untouched', [f'{P}.Untouched.test_path_then_untouched_fails']),
    ('prepost_check.py', "'body says `{extra}` is {m.group(3)}, but the diff", 'body: second `path` ... untouched', [f'{P}.Untouched.test_second_path_then_unchanged_fails']),
    ('prepost_check.py', "'body says `{path}` is {m.group(1)}, but the diff", 'body: untouched ... `path`', [f'{P}.Untouched.test_untouched_then_path_fails']),
    ('prepost_check.py', "(budget 150; over 250 is split)", 'over 250 added lines', [f'{P}.Size.test_over_250_fails', f'{P}.Size.test_251_fails_even_with_reason']),
    ('prepost_check.py', '(budget 150): add a body line "Size:', '151-250 lines without Size: reason', [f'{P}.Size.test_151_to_250_without_reason_fails']),
    ('prepost_check.py', "'{name} contains an em dash'", 'em dash', [f'{P}.Prose.test_em_dash_fails']),
    ('prepost_check.py', "'{name} says ", 'the banned phrase', [f'{P}.Prose.test_load_bearing_fails']),
    ('prepost_check.py', "'body lacks the \"Prepared by {_agent}\"", 'no attribution line', [f'{P}.Prose.test_no_attribution_line_fails']),
    ('prepost_check.py', "'AGENT_NAME is not set, so the", 'AGENT_NAME unset (seeded since 2026-12-01)', [f'{O}.Prepost.test_each_general_folder_check_trips_on_its_seeded_fault']),
    ('prepost_check.py', "'body has no \"{_PF.MARKER}\" line", 'no generated-facts marker', [f'{P}.Facts.test_no_marker_fails']),
    ('prepost_check.py', "'body states {what} by hand", 'hand-written PR/overlap/behind facts', [f'{P}.Facts.test_hand_facts_fail']),
    ('prepost_check.py', "'no claims.md beside the PR text", 'no claims.md', [f'{P}.Claims.test_no_claims_md_fails']),
    ('prepost_check.py', "'body has no \"Not tested\"", 'no Not tested section', [f'{P}.Claims.test_no_not_tested_section_fails']),
    ('prepost_check.py', "'shared health logic changed: claims.md needs", 'health-core change without ## Readers', [f'{P}.Claims.test_health_core_without_readers_fails']),
    ('prepost_check.py', "universal claim(s) in the body/story and claims.md has no", 'universal claim without ## Universal claims', [f'{P}.Claims.test_universal_claim_without_section_fails']),
    ('prepost_check.py', "'newest commit message states net prod-LOC {_said:+d}; netloc.py counts", 'commit net prod-LOC differs from netloc.py', [f'{P}.NetLoc.test_wrong_commit_number_fails']),
    ('prepost_check.py', "'body states net prod-LOC {_n:+d} by hand", 'body net prod-LOC differs from netloc.py', [f'{P}.NetLoc.test_wrong_body_number_fails']),
    ('prepost_check.py', "'{what} has a line starting ", "a line starting VERDICT: in the title, body or a commit message", [f'{P}.PostedText.test_verdict_line_fails_on_each_surface']),
    ('prepost_check.py', "'{what} names the private harm class", 'the private harm class in the title, body or a commit message', [f'{P}.PostedText.test_harm_class_fails_on_each_surface']),
    ('prepost_check.py', "so this is not a pass: {msg}')", 'a stop the script chooses (bad argument, bad setting) prints a FAIL before the summary line', [f'{P}.AlwaysSummary.test_bad_arguments_end_with_summary', f'{O}.Prepost.test_settings_that_are_not_plain_names_are_refused']),
    ('prepost_check.py', "stopped on an error it does not handle", 'an unhandled error prints a FAIL before the summary line', [f'{P}.AlwaysSummary.test_unhandled_error_ends_with_summary']),
    ('prepost_check.py', "and HEAD have no merge base in '", 'a base that does not resolve is a FAIL (2026-12-01: after the text checks, not a stop before them)', [f'{P}.AlwaysSummary.test_failed_git_command_ends_with_summary', f'{O}.Prepost.test_base_that_does_not_resolve_is_one_fail_after_the_text_checks_ran']),
    ('prepost_check.py', "'the story file {STORY} is not on {BASE}", 'a story file that should be on the base and is not (2026-12-01)', [f'{O}.Prepost.test_story_file_that_should_be_there_and_is_not_is_a_fail_not_a_stop']),
    ('prepost_check.py', "'GitHub reads could not run ({what}: {why})", 'gh absent, signed out, failing or not printing the JSON asked for', [f'{P}.NoGithub.test_gh_absent_fails_with_summary', f'{P}.NoGithub.test_gh_signed_out_fails_with_summary', f'{P}.NoGithub.test_gh_pr_list_not_json_fails', f'{P}.NoGithub.test_gh_pr_diff_failing_fails']),
    ('prepost_check.py', "'saved GitHub read {path} is missing or unreadable", '--github-dir: a saved read missing, unreadable or outside the folder', [f'{P}.GithubDir.test_missing_saved_file_fails_and_names_it']),
    ('prepost_check.py', "is not {want}; {_SAVED_HELP}", '--github-dir: open-prs.json or branches.json not the stated JSON shape', [f'{P}.GithubDir.test_unparsable_json_fails_and_names_it']),
    ('prepost_check.py', "is not a diff that changes {STORY} '", '--github-dir: a saved diff that does not change the story file', [f'{P}.GithubDir.test_corrupt_pr_diff_fails_and_names_it', f'{P}.GithubDir.test_corrupt_branch_diff_fails_and_names_it']),
    ('prepost_check.py', "is not one hunk of {STORY} starting at line 1", '--github-dir: a branch diff that is not one hunk from line 1', [f'{P}.GithubDir.test_corrupt_branch_diff_fails_and_names_it']),
    ('prepost_check.py', "claude/* branches could not be read ({what}", "live: git ls-remote or git fetch of the maintainer's branches fails (2026-12-01)", [f'{P}.LiveReadsThatFail.test_ls_remote_that_fails_is_a_fail_not_no_branches', f'{P}.LiveReadsThatFail.test_fetch_that_fails_is_a_fail_not_no_branches']),
    ('prepost_check.py', "was fetched and then could not be read ({what}", 'live: git log, git diff or git show fails on a branch that was fetched (2026-12-01)', [f'{P}.LiveReadsThatFail.test_log_or_diff_that_fails_on_a_fetched_branch_is_a_fail']),
    ('prepost_check.py', "holds {n} open PRs, the number one read asks for", 'a list of exactly 200 open PRs, live or saved: it may be cut short (2026-12-01)', [f'{P}.LiveReadsThatFail.test_live_list_long_enough_to_be_cut_short_fails', f'{P}.GithubDir.test_saved_list_long_enough_to_be_cut_short_fails']),
    ('prepost_check.py', "is an empty list with no receipt", '--github-dir: an empty saved list with no receipt of its read (2026-12-01)', [f'{P}.GithubDir.test_empty_saved_list_without_its_receipt_fails_and_is_not_none']),
    ('prepost_check.py', "that says its read failed", '--github-dir: a receipt that says the read failed (2026-12-01)', [f'{P}.GithubDir.test_receipt_of_a_failed_read_fails_whatever_the_list_holds']),
    ('prepost_check.py', "# no gh under NO_FETCH=1: the open PRs are not read", 'NO_FETCH=1 without --github-dir: no gh process for the open PRs, an N/A line instead (2026-12-02)', [f'{O}.NoGhUnderNoFetch.test_prepost_without_saved_reads_starts_no_gh_and_says_what_was_not_read']),
    ('prepost_check.py', "# no fetch under NO_FETCH=1: the maintainer's branches are not read", "NO_FETCH=1 without --github-dir: no git read of the maintainer's branches, an N/A line instead (2026-12-02)", [f'{O}.NoGhUnderNoFetch.test_prepost_without_saved_reads_starts_no_gh_and_says_what_was_not_read']),
    ('prepost_check.py', "says this repository has no remote, yet open-prs.json holds", '--github-dir: NO-REMOTE.md beside a list that is not empty (2026-12-02)', [f'{O}.NoGhUnderNoFetch.test_prepost_reads_none_by_fact_from_what_save_reads_writes']),
    ('prepost_check.py', "Nothing is published yet, so make a new", "an AI tool's trailer in a commit message (check 14, 2026-12-02)", [f'{P}.AiTrailer.test_ai_trailer_in_any_commit_message_fails']),
    ('presync_check.py', "# no gh under NO_FETCH=1: the live PR head is not read", 'NO_FETCH=1 with --pr: no gh process for the live PR head, an N/A line instead (2026-12-02)', [f'{O}.NoGhUnderNoFetch.test_presync_with_a_pr_number_starts_no_gh']),
    ('presync_check.py', "'worktree has uncommitted changes to tracked files'", 'uncommitted tracked changes', [f'{S}.Worktree.test_uncommitted_tracked_change_fails', f'{O}.Presync.test_each_general_check_trips_on_its_seeded_fault']),
    ('presync_check.py', "'--head {WANT[:12]} != worktree HEAD", '--head differs from HEAD', [f'{S}.ExpectedHead.test_head_mismatch_fails']),
    ('presync_check.py', "'STATE head {str(st.get(", 'STATE.json head differs from HEAD', [f'{S}.ExpectedHead.test_state_mismatch_fails', f'{S}.ExpectedHead.test_state_missing_head_fails']),
    ('presync_check.py', "as the live head of PR #{a.pr}, not a sha", 'gh live head is not a sha', [f'{S}.LivePr.test_gh_gives_non_sha_fails']),
    ('presync_check.py', "is not in this repo: fetch the PR branch", 'live PR head not in repo', [f'{S}.LivePr.test_live_head_not_in_repo_fails']),
    ('presync_check.py', "is not an ancestor of HEAD {head[:12]}", 'live PR head not an ancestor', [f'{S}.LivePr.test_live_head_not_ancestor_fails']),
    ('presync_check.py', "'HEAD conflicts with {BASE} {main[:12]} in:", 'merge conflict with the base', [f'{S}.MergeWithMain.test_conflict_with_moved_main_fails', f'{O}.Presync.test_each_general_check_trips_on_its_seeded_fault']),
    ('presync_check.py', "'new widget-src/src import of standalone/", 'new src import of standalone/', [f'{S}.ImportBoundary.test_new_src_import_of_standalone_fails']),
    ('presync_check.py', "'scanner tests did not run: {err}'", 'scanner tests did not run, or ran no test (a report with no test that ran: 2026-12-04)', [f'{S}.ScannerTests.test_tests_did_not_run_fails', f'{S}.ScannerReportWithNoTestThatRan.test_a_report_whose_scanner_file_had_every_test_skipped_is_not_a_pass', f'{S}.ScannerReportWithNoTestThatRan.test_a_named_scanner_file_missing_from_the_report_is_not_a_pass']),
    ('presync_check.py', "fails at HEAD and passes on {BASE}: this change breaks", 'scanner test fails at HEAD, passes on the base', [f'{S}.ScannerTests.test_new_scanner_failure_fails']),
    ('presync_check.py', "could not run on {BASE} {main[:12]}, so whether it", 'scanner test fails at HEAD and its base run could not run (review repair of self-run R20261204-2 D-1)', [f'{S}.ScannerReportWithNoTestThatRan.test_a_failure_at_head_whose_base_run_could_not_run_says_so']),
    ('presync_check.py', "so this is not a pass: {msg}')", 'a stop the script chooses prints a FAIL before the summary line (2026-12-01)', [f'{O}.Presync.test_a_stop_or_an_unhandled_error_still_ends_with_the_summary_line']),
    ('presync_check.py', "stopped on an error it does not handle", 'an unhandled error prints a FAIL before the summary line (2026-12-01)', [f'{O}.Presync.test_a_stop_or_an_unhandled_error_still_ends_with_the_summary_line']),
    ('presync_check.py', "'the base was not fetched: {plan[1]}'", 'a base that names no remote while NO_FETCH is unset (2026-12-01)', [f'{O}.Presync.test_fetch_that_should_run_and_cannot_is_a_fail_after_the_general_checks']),
    ('presync_check.py', "'the base was not fetched (git fetch -q {plan[1]}", 'a fetch that should run and fails (2026-12-01)', [f'{O}.Presync.test_fetch_that_should_run_and_cannot_is_a_fail_after_the_general_checks']),
    ('presync_check.py', "'the base {BASE} does not name a commit in {W}", 'a base that does not resolve (2026-12-01)', [f'{O}.Presync.test_fetch_that_should_run_and_cannot_is_a_fail_after_the_general_checks']),
    ('presync_check.py', "'SCANNER_TESTS names no file in this worktree", 'SCANNER_TESTS set, or left at the default list, and matching no file (2026-12-01; the default list since 2026-12-04)', [f'{O}.Presync.test_scanner_tests_named_by_the_setting', f'{S}.ScannerListMatchingNothing.test_default_list_matching_nothing_fails_and_starts_no_vitest']),
    ('new_pr.py', "raise GateError('already published')", 'branch already in the publish ledger', [f'{N}.StopFiles.test_already_published_branch_is_refused']),
    ('new_pr.py', "raise GateError(f'{f} present')", 'a stop file in the folder (eleven names)', [f'{N}.StopFiles.test_each_stop_file_refuses_an_otherwise_clean_folder']),
    ('new_pr.py', "'RELEASED-AWAITING-OWNER.md')", 'the hold on a released item taken off the stop-file list (2026-12-02)', [f'{N}.StopFiles.test_a_released_item_is_not_published_before_the_owner_has_read_it']),
    ('new_pr.py', 'v0.9 does not honour it', 'TEXT-DEFERRED.md or LEGACY-NO-FIRST-TRY in the folder', [f'{N}.RefusedSwitches.test_each_switch_file_refuses_an_otherwise_clean_folder']),
    ('new_pr.py', "raise GateError('worktree HEAD != STATE head')", 'worktree not on the STATE.json head', [f'{N}.Worktree.test_head_mismatch_is_refused']),
    ('new_pr.py', "raise GateError('worktree dirty')", 'uncommitted tracked changes', [f'{N}.Worktree.test_dirty_worktree_is_refused']),
    ('new_pr.py', "raise GateError('review check: ' + why)", 'review missing, not APPROVE, or on another head', [f'{N}.ThreeChecks']),
    ('new_pr.py', "raise GateError('adversary check: ' + why)", 'adversary missing, not CLEAR, or on another head', [f'{N}.ThreeChecks']),
    ('new_pr.py', "raise GateError('maintainer pass: ' + why)", "maintainer's pass missing, not CLEAR, or on another head", [f'{N}.ThreeChecks']),
    ('new_pr.py', "raise GateError(f'{name} failed:", 'the exit status of prepost_check or presync_check ignored', [f'{N}.PostedText.test_verdict_line_in_the_body_is_refused']),
    ('new_pr.py', "# a name outside the series", 'a maintainer-pass report named outside the series brad-adversary.md, brad-adversary2.md, ... (2026-12-04)', [f'{N}.MaintainerSeries.test_publisher_refuses_a_dated_clear_report_beside_a_blocking_one', f'{N}.MaintainerSeries.test_a_name_outside_the_series_is_refused_whatever_it_says']),
    ('new_pr.py', "raise GateError('pr-body.md needs the", 'no attribution line, AGENT_NAME unset, or a bad title length', [f'{N}.PostedText.test_agent_name_unset_is_refused']),
    ('new_pr.py', "raise GateError(f'pr-title.txt must be one line", 'a title holding a line break or control character (2026-12-04)', [f'{N}.PostedText.test_title_of_two_lines_is_refused', f'{N}.TitleOneLine.test_a_line_break_or_control_character_is_refused']),
    ('new_pr.py', "raise GateError('READBACK MISMATCH')", 'the PR read back differs from what was sent', [f'{N}.Go.test_read_back_by_another_author_is_a_mismatch', f'{N}.Go.test_read_back_that_differs_in_any_other_field_is_a_mismatch']),
    ('new_pr.py', "raise GateError('words check: '", "the publisher's own words check, before any fetch (2026-12-01)", [f'{O}.Publisher.test_words_check_trips_before_any_fetch']),
    ('new_pr.py', "raise GateError('\\n'.join(lines))", 'gitleaks flags the tree, or could not run (2026-12-01); since 2026-12-04 also rules at the base that cannot be read, a .gitleaksignore that is not the base\'s, rules at the base that extend another file, or a finding in the branch\'s commits', [f'{O}.Publisher.test_secret_scan_is_never_skipped', f'{O}.Publisher.test_a_gitleaksignore_that_is_not_the_bases_is_refused', f'{O}.Publisher.test_rules_at_the_base_that_are_not_a_plain_file_are_refused', f'{O}.Publisher.test_rules_at_the_base_that_extend_another_file_are_refused', f'{O}.Publisher.test_the_branch_commits_are_scanned_with_every_line_read']),
    ('gates.py', "extends another rules file", "gitleaks: rules at the base whose [extend] names another rules file (2026-12-04)", [f'{O}.Publisher.test_rules_at_the_base_that_extend_another_file_are_refused']),
    ('gates.py', "gitleaks flags the branch's commits", "gitleaks: a finding in the branch's own commits, allow comments not honoured (2026-12-04)", [f'{O}.Publisher.test_the_branch_commits_are_scanned_with_every_line_read', f'{O}.Publisher.test_a_secret_on_the_branch_is_found_with_an_allow_comment_or_removed_later', f'{O}.Publisher.test_a_line_only_a_merge_commit_adds_is_read']),
    ('gates.py', "the staged .gitleaksignore is not the one at the base", "gitleaks: a staged .gitleaksignore that is not the base's (self-run R20261205-4)", [f'{O}.Publisher.test_a_staged_gitleaksignore_that_is_not_the_bases_is_refused']),
    ('gates.py', "gitleaks could not run on the branch's commits", "gitleaks: the run over the branch's commits ends with a status but 0 or 1 (2026-12-04)", [f'{O}.Publisher.test_the_branch_commits_are_scanned_with_every_line_read']),
    ('new_pr.py', "raise GateError(f'the base was not fetched: {plan[1]}')", 'a base that names no remote while NO_FETCH is unset (2026-12-01)', [f'{O}.Publisher.test_fetch_failure_is_its_own_refusal_after_the_folder_gates']),
    ('new_pr.py', "was not fetched, so it may be stale or missing", 'a fetch that should run and fails (2026-12-01)', [f'{O}.Publisher.test_fetch_failure_is_its_own_refusal_after_the_folder_gates']),
    ('new_pr.py', "does not name a commit in the worktree, so these did not run", 'a base that does not resolve (2026-12-01)', [f'{O}.Publisher.test_fetch_failure_is_its_own_refusal_after_the_folder_gates']),
    ('new_pr.py', "raise GateError(f'head has no commits above", 'no commit above the base (seeded since 2026-12-01)', [f'{O}.Publisher.test_gates_that_read_the_base_trip_on_their_seeded_fault']),
    ('new_pr.py', "raise GateError(f'conflicts with current", 'a merge conflict with the base (seeded since 2026-12-01)', [f'{O}.Publisher.test_gates_that_read_the_base_trip_on_their_seeded_fault']),
    ('new_pr.py', "is not available under NO_FETCH=1", '--go or --ci under NO_FETCH=1 (2026-12-01)', [f'{O}.Publisher.test_push_and_ci_steps_are_refused_under_no_fetch']),
    ('new_pr.py', "this copy of the loop is set never to publish", '--go under PUBLISH=off, or a value that is not on or off (2026-12-02)', [f'{N}.Go.test_publish_off_refuses_go_after_every_gate_and_pushes_nothing']),
    ('new_pr.py', "raise GateError('LOCAL-SUITE: suite not at head')", 'opt-in local suite run on another commit (seeded since 2026-12-01)', [f'{N}.SixMore.test_local_suite_that_fails_or_is_stale_is_refused']),
    ('new_pr.py', "raise GateError(f'LOCAL-SUITE failures:", 'opt-in local suite with a failing file (seeded since 2026-12-01)', [f'{N}.SixMore.test_local_suite_that_fails_or_is_stale_is_refused']),
    ('new_pr.py', "raise GateError('LOCAL-SUITE: suite.json holds no test result", 'opt-in local suite whose report holds no test result (2026-12-04)', [f'{N}.SixMore.test_local_suite_with_no_test_result_is_refused', f'{N}.LocalSuiteReport.test_a_report_with_no_test_result_is_refused']),
    ('new_pr.py', "raise GateError(f'waiting for round pushes", 'WAIT-FOR-PUSH names a PR that was not pushed (seeded since 2026-12-01)', [f'{N}.SixMore.test_wait_for_push_holds_until_every_named_pr_was_pushed']),
    ('new_pr.py', "R.attempt(G.story_checks, wt, head)", 'the story checks of gates.py, as called from the publisher (seeded since 2026-12-01)', [f'{N}.SixMore.test_story_checks_run_from_the_publisher']),
    ('new_pr.py', "raise GateError(f'generated facts:", 'the generated facts cannot be built (seeded since 2026-12-01)', [f'{N}.SixMore.test_generated_facts_that_cannot_be_built_are_refused']),
    ('new_pr.py', "R.attempt(G.no_suite_claim, body", 'the body mentions the full suite; the refusal is raised in gates.py (seeded since 2026-12-01)', [f'{N}.SixMore.test_body_that_mentions_the_full_suite_is_refused']),
    ('new_pr.py', "raise GateError(f'origin already has", 'the branch is already on origin at another commit (seeded since 2026-12-01)', [f'{N}.SixMore.test_branch_already_on_origin_at_another_commit_is_refused']),
    ('new_pr.py', "# NO_FETCH=1: the text gate reads the saved reads", "NO_FETCH=1: the text gate is given the run's saved GitHub reads (2026-12-02)", [f'{O}.NoGhUnderNoFetch.test_publisher_dry_run_passes_on_a_ready_fix_and_starts_no_gh']),
    ('new_pr.py', "raise GateError('--github-dir is only for NO_FETCH=1", '--github-dir with a remote: the publisher reads GitHub itself (2026-12-02)', [f'{O}.NoGhUnderNoFetch.test_publisher_dry_run_passes_on_a_ready_fix_and_starts_no_gh']),
    ('new_pr.py', "raise GateError('--github-dir needs a folder')", '--github-dir with no folder after it (2026-12-02)', [f'{O}.NoGhUnderNoFetch.test_publisher_dry_run_passes_on_a_ready_fix_and_starts_no_gh']),
    ('new_pr.py', "is not a folder')", '--github-dir naming a folder that is not there (2026-12-02)', [f'{O}.NoGhUnderNoFetch.test_publisher_dry_run_passes_on_a_ready_fix_and_starts_no_gh']),
    ('new_pr.py', "# NO_FETCH=1: origin is not read", 'NO_FETCH=1: no read of origin for the branch (2026-12-02)', [f'{O}.NoGhUnderNoFetch.test_publisher_dry_run_passes_on_a_ready_fix_and_starts_no_gh', f'{O}.Publisher.test_clean_folder_runs_every_gate_in_a_dry_run']),
    ('new_pr.py', "raise GateError('not published by the 2026-11-04 publisher", '--ci on a branch with no ledger line, or no PUSHED at the head (2026-12-05)', [f'{N}.CiStep.test_a_folder_not_pushed_at_this_head_is_refused', f'{N}.CiStep.test_a_branch_with_no_ledger_line_is_refused']),
    ('new_pr.py', 'raise GateError(f"PR head', '--ci on a pull request whose head is not the published one (2026-12-05)', [f'{N}.CiStep.test_a_pull_request_whose_head_moved_is_refused']),
    ('new_pr.py', 'len(title) >= 200', 'a title of 200 characters or more, loosened to more than 200 (2026-12-05)', [f'{N}.TitleOneLine.test_a_title_of_200_characters_or_more_is_refused']),
    ('new_pr.py', "if verdict != 'green':", '--ci on a head that is not green writes no ready line and exits 1 (2026-12-05)', [f'{N}.CiStep.test_a_head_that_is_not_green_exits_1_and_writes_no_ready_line']),
    ('new_pr.py', 'return 75', '--ci on a still pending head exits 75 (2026-12-05)', [f'{N}.CiStep.test_a_still_pending_head_exits_75']),
    ('new_pr.py', "return 0 if G.ci_state(F, head) == 'green' else 1", '--ci on a head whose result is already recorded exits 0 only when green (2026-12-05)', [f'{N}.CiStep.test_a_ci_result_already_recorded_exits_0_only_when_green']),
    ('new_pr.py', 'if base_sha != before:', 'the words check and both secret scans run again when the fetch moves the base (2026-12-05)', [f'{N}.BaseMovedByFetch.test_the_secret_scan_reads_the_fetched_base_rules', f'{N}.BaseMovedByFetch.test_a_secret_scan_refusal_is_made_once_by_the_fetched_base_rules', f'{N}.BaseMovedByFetch.test_the_words_check_reads_the_commits_once_the_fetch_makes_the_base_known']),
    ('pr_facts.py', "raise RuntimeError('the open PRs were not read", 'NO_FETCH=1: open_prs() starts no gh process (2026-12-02)', [f'{F}.NoFetch.test_open_prs_starts_no_gh_under_no_fetch']),
    ('pr_facts.py', "open PRs, the number one read asks for", 'a list of exactly 200 open PRs read for the generated block (2026-12-01)', [f'{F}.OpenPrs.test_full_list_is_reported_and_never_read_as_the_whole_list']),
]


def source(script):
    return PATHS.get(script, os.path.join(HERE, script))


def find(script, line):
    """(the script's lines, the index of the one refusal line that holds this text, the call on it, its no-op)."""
    with open(source(script)) as f:
        src = f.read().split('\n')
    at = [(i, call, noop) for i, l in enumerate(src) if line in l for call, noop in CALLS.get(script, RES) if call in l]
    if len(at) != 1:   # not `assert`: python -O strips asserts, and this stop must hold however Python is started
        raise RuntimeError(f'{script}: the text {line!r} is on {len(at)} refusal lines, not one '
                           f'(lines {[i + 1 for i, _, _ in at]})')
    return (src,) + at[0]


@contextlib.contextmanager
def copy_of(script, line=None):
    """A temp folder holding a copy of the script with the helpers beside it; with line, the copy has that check
    deleted. Yields (folder, path of the copy). The folder is removed on the way out, whatever ended the run."""
    d = tempfile.mkdtemp(prefix='mutant-' if line else 'control-')
    try:
        for h in HELPERS:
            shutil.copy(os.path.join(HERE, h), d)
        # The scripts read the kit's loop.env when run as commands (scripts/loopenv.py); a copy here has no kit
        # around it, so loopenv.py goes beside it. The temp folder holds no loop.env, so no setting is read from a file.
        shutil.copy(os.path.join(HERE, '..', 'scripts', 'loopenv.py'), d)
        if script == 'gates.py':   # the publisher runs the other gate scripts from the folder that holds gates.py
            for name in sorted(os.listdir(HERE)):
                if name.endswith(('.py', '.mjs')) and not name.startswith('test_') and name not in HELPERS:
                    shutil.copy(os.path.join(HERE, name), d)
        if line is None:
            shutil.copy(source(script), d)
        else:
            src, i, call, noop = find(script, line)
            src[i] = src[i].replace(call, noop, 1)   # the check is deleted
            with open(os.path.join(d, script), 'w') as f:
                f.write('\n'.join(src))
        yield d, os.path.join(d, script)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def run_tests(script, path, tests):
    env = {k: v for k, v in os.environ.items() if k not in ENV_VAR.values()}
    env[ENV_VAR[script]] = path
    return sp.run([sys.executable, '-m', 'unittest', *tests], cwd=HERE, env=env, capture_output=True, text=True)


def control():
    """every seeded test passes against an unmutated copy, so a kill means the deleted check, not a broken copy."""
    for script in ENV_VAR:
        tests = sorted({t for c in CHECKS if c[0] == script for t in c[3]})
        with copy_of(script) as (_, path):
            p = run_tests(script, path, tests)
        if p.returncode != 0:   # not `assert`: under python -O a failing control would let every mutant count as killed
            sys.exit(f'control run of {script} failed, so no mutant was run:\n{p.stderr[-2000:]}')
        print(f'control: {len(tests)} seeded tests pass on an unmutated copy of {script}', flush=True)


# What GATES.md states about this run. Each pattern starts at a fixed text, and (?<!\d) keeps the table count from
# being tried again at every digit of a long run of digits, so the reads are linear in the length of GATES.md.
_TOTAL_RE = re.compile(r'`python3 run_mutants\.py` \((\d+) mutants')
_LAST_RE = re.compile(r'last line reads `(\d+) killed, (\d+) survived \(rows per script: ([^`]*)\)`')
_ROW_RE = re.compile(r'(?<!\d)(\d+) killed, (\d+) survived')
_PAIR_RE = re.compile(r'([\w.-]+) (\d+)')


def register_problems(text, runs):
    """The counts GATES.md (`text`) states that differ from this run, one line each. runs: {script: (killed, survived)}
    for every script of ENV_VAR. Read: the "Run:" paragraph's `(N mutants` and its quoted last line (killed, survived,
    rows per script), and the one `N killed, M survived` in each script's table row. A phrase that is missing or
    stated twice is a difference too."""
    flat = ' '.join(text.split())   # the paragraph wraps lines anywhere
    killed, survived = sum(k for k, _ in runs.values()), sum(s for _, s in runs.values())
    out = []
    totals = _TOTAL_RE.findall(flat)
    if len(totals) != 1:
        out.append(f'the Run: paragraph holds {len(totals)} "`python3 run_mutants.py` (N mutants" phrases, not one')
    elif int(totals[0]) != killed + survived:
        out.append(f'the Run: paragraph: {totals[0]} mutants there, {killed + survived} in this run')
    last = _LAST_RE.findall(flat)
    if len(last) != 1:
        out.append(f'the Run: paragraph holds {len(last)} quoted last lines, not one')
    else:
        k, s, per = last[0]
        if (int(k), int(s)) != (killed, survived):
            out.append(f'the Run: paragraph: `{k} killed, {s} survived` there, `{killed} killed, {survived} survived` '
                       'in this run')
        stated = {}
        for part in per.split(';', 1)[0].split(','):
            m = _PAIR_RE.fullmatch(part.strip())
            if not m or m.group(1) in stated:
                out.append(f'the Run: paragraph: cannot read {part.strip()!r} in its rows per script')
                continue
            stated[m.group(1)] = int(m.group(2))
        for script in sorted(set(stated) | set(runs)):
            there = stated.get(script, 'not listed')
            here = sum(runs[script]) if script in runs else 'not listed'
            if there != here:
                out.append(f'the Run: paragraph: {script} {there} there, {here} in this run')
    rows = {}
    for line in text.splitlines():
        if line.startswith('|'):   # a table row: its first cell names the script
            name = os.path.basename(line.split('|')[1].strip().strip('`'))
            if name in runs:
                rows.setdefault(name, []).extend(_ROW_RE.findall(line))
    for script, (k, s) in runs.items():
        got = rows.get(script, [])
        if len(got) != 1:
            out.append(f'the {script} row of the table holds {len(got)} "N killed, M survived" counts, not one')
        elif (int(got[0][0]), int(got[0][1])) != (k, s):
            out.append(f'the {script} row: {got[0][0]} killed, {got[0][1]} survived there, {k} killed, {s} survived '
                       'in this run')
    return out


def _terminated(signum, _frame):
    sys.exit(128 + signum)   # SystemExit unwinds through the finally of copy_of, so the temp folder is removed


def main():
    signal.signal(signal.SIGTERM, _terminated)
    for c in CHECKS:
        try:               # a listed text that is on no refusal line, or on two, stops the run before any test
            find(c[0], c[1])
        except RuntimeError as e:
            sys.exit(str(e))   # one line on stderr and exit status 1
    control()
    rows, survived = [], 0
    by = {s: [0, 0] for s in ENV_VAR}   # per script: killed, survived
    for script, line, what, tests in CHECKS:
        with copy_of(script, line) as (_, path):
            p = run_tests(script, path, tests)
        killed = p.returncode != 0
        survived += not killed
        by[script][0 if killed else 1] += 1
        rows.append(f'| {script} | {what} | {", ".join(t.split(".", 1)[1] for t in tests)} | '
                    f'{"killed" if killed else "SURVIVED"} |')
        print(rows[-1], flush=True)
    per = ', '.join(f'{s} {sum(by[s])}' for s in ENV_VAR)
    try:
        with open(GATES_MD, encoding='utf-8') as f:
            diff = register_problems(f.read(), {s: tuple(v) for s, v in by.items()})
    except (OSError, ValueError) as e:
        diff = [f'it could not be read ({type(e).__name__})']
    for d in diff:
        print(f'GATES.md differs: {d}', flush=True)
    said = f'GATES.md gives other counts: {len(diff)} listed above' if diff else 'GATES.md gives the same counts'
    print(f'\n{len(CHECKS) - survived} killed, {survived} survived (rows per script: {per}; {said})')
    return 1 if survived or diff else 0


if __name__ == '__main__':
    sys.exit(main())
