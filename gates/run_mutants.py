#!/usr/bin/env python3
"""Mutation run for test_prepost_check / test_presync_check / test_new_pr (2026-12-01).
For each FAIL check: copy the script (with gates.py, pr_facts.py, netloc.py beside it) to a temp folder, delete the
check by turning its res('FAIL', ...) call at the listed line into a no-op, and run the seeded test(s) against the copy.
The publisher (../publisher/new_pr.py) refuses with `raise GateError(...)`, so its checks are listed by a piece of
text that sits on exactly one line of the script (a line number would move with every edit) and the raise on that
line becomes the no-op. Killed = the seeded test fails on the mutant. The real scripts are never edited.
Run: /opt/homebrew/bin/python3 run_mutants.py  (prints a markdown table)"""
import os, shutil, subprocess as sp, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HELPERS = ('gates.py', 'pr_facts.py', 'netloc.py')
P, S, N = 'test_prepost_check', 'test_presync_check', 'test_new_pr'
PATHS = {'new_pr.py': os.path.join(HERE, '..', 'publisher', 'new_pr.py')}   # scripts that live outside this folder
ENV_VAR = {'prepost_check.py': 'PREPOST_CHECK', 'presync_check.py': 'PRESYNC_CHECK', 'new_pr.py': 'NEW_PR'}
CHECKS = [   # (script, line, what, seeded tests)
    ('prepost_check.py', 82, 'HOLD.md beside the PR text', [f'{P}.Coordination.test_hold_md_fails']),
    ('prepost_check.py', 84, 'POSTING-PAUSED.md without DIRECTIVES-ACK.md', [f'{P}.Coordination.test_posting_paused_fails']),
    ('prepost_check.py', 103, 'title AC not in story diff', [f'{P}.AcIds.test_title_ac_not_in_story_fails']),
    ('prepost_check.py', 108, 'no changed test names the title AC', [f'{P}.AcIds.test_no_test_names_title_ac_fails']),
    ('prepost_check.py', 185, 'AC already on base', [f'{P}.AcIds.test_ac_on_main_fails']),
    ('prepost_check.py', 281, 'open PR adds the same AC', [f'{P}.AcIds.test_open_pr_claims_ac_fails', f'{P}.GithubDir.test_open_pr_clash_from_saved_reads_fails']),
    ('prepost_check.py', 292, "Brad's claude/* branch adds the same AC", [f'{P}.AcIds.test_brad_branch_claims_ac_fails', f'{P}.GithubDir.test_brad_branch_clash_from_saved_reads_fails']),
    ('prepost_check.py', 339, 'body: `path` ... untouched', [f'{P}.Untouched.test_path_then_untouched_fails']),
    ('prepost_check.py', 342, 'body: second `path` ... untouched', [f'{P}.Untouched.test_second_path_then_unchanged_fails']),
    ('prepost_check.py', 346, 'body: untouched ... `path`', [f'{P}.Untouched.test_untouched_then_path_fails']),
    ('prepost_check.py', 365, 'over 250 added lines', [f'{P}.Size.test_over_250_fails', f'{P}.Size.test_251_fails_even_with_reason']),
    ('prepost_check.py', 380, '151-250 lines without Size: reason', [f'{P}.Size.test_151_to_250_without_reason_fails']),
    ('prepost_check.py', 396, 'em dash', [f'{P}.Prose.test_em_dash_fails']),
    ('prepost_check.py', 397, 'the banned phrase', [f'{P}.Prose.test_load_bearing_fails']),
    ('prepost_check.py', 401, 'no attribution line', [f'{P}.Prose.test_no_attribution_line_fails']),
    ('prepost_check.py', 407, 'no generated-facts marker', [f'{P}.Facts.test_no_marker_fails']),
    ('prepost_check.py', 413, 'hand-written PR/overlap/behind facts', [f'{P}.Facts.test_hand_facts_fail']),
    ('prepost_check.py', 420, 'no claims.md', [f'{P}.Claims.test_no_claims_md_fails']),
    ('prepost_check.py', 422, 'no Not tested section', [f'{P}.Claims.test_no_not_tested_section_fails']),
    ('prepost_check.py', 426, 'health-core change without ## Readers', [f'{P}.Claims.test_health_core_without_readers_fails']),
    ('prepost_check.py', 445, 'universal claim without ## Universal claims', [f'{P}.Claims.test_universal_claim_without_section_fails']),
    ('prepost_check.py', 494, 'commit net prod-LOC differs from netloc.py', [f'{P}.NetLoc.test_wrong_commit_number_fails']),
    ('prepost_check.py', 499, 'body net prod-LOC differs from netloc.py', [f'{P}.NetLoc.test_wrong_body_number_fails']),
    ('prepost_check.py', 510, "a line starting VERDICT: in the title, body or a commit message", [f'{P}.PostedText.test_verdict_line_fails_on_each_surface']),
    ('prepost_check.py', 512, 'the private harm class in the title, body or a commit message', [f'{P}.PostedText.test_harm_class_fails_on_each_surface']),
    ('prepost_check.py', 34, 'a stop the script chooses (bad argument, failed git command) prints a FAIL before the summary line', [f'{P}.AlwaysSummary.test_failed_git_command_ends_with_summary', f'{P}.AlwaysSummary.test_bad_arguments_end_with_summary']),
    ('prepost_check.py', 41, 'an unhandled error prints a FAIL before the summary line', [f'{P}.AlwaysSummary.test_unhandled_error_ends_with_summary']),
    ('prepost_check.py', 193, 'gh absent, signed out, failing or not printing the JSON asked for', [f'{P}.NoGithub.test_gh_absent_fails_with_summary', f'{P}.NoGithub.test_gh_signed_out_fails_with_summary', f'{P}.NoGithub.test_gh_pr_list_not_json_fails', f'{P}.NoGithub.test_gh_pr_diff_failing_fails']),
    ('prepost_check.py', 216, '--github-dir: a saved read missing, unreadable or outside the folder', [f'{P}.GithubDir.test_missing_saved_file_fails_and_names_it']),
    ('prepost_check.py', 247, '--github-dir: open-prs.json or branches.json not the stated JSON shape', [f'{P}.GithubDir.test_unparsable_json_fails_and_names_it']),
    ('prepost_check.py', 256, '--github-dir: a saved diff that does not change the story file', [f'{P}.GithubDir.test_corrupt_pr_diff_fails_and_names_it', f'{P}.GithubDir.test_corrupt_branch_diff_fails_and_names_it']),
    ('prepost_check.py', 269, '--github-dir: a branch diff that is not one hunk from line 1', [f'{P}.GithubDir.test_corrupt_branch_diff_fails_and_names_it']),
    ('presync_check.py', 63, 'uncommitted tracked changes', [f'{S}.Worktree.test_uncommitted_tracked_change_fails']),
    ('presync_check.py', 67, '--head differs from HEAD', [f'{S}.ExpectedHead.test_head_mismatch_fails']),
    ('presync_check.py', 72, 'STATE.json head differs from HEAD', [f'{S}.ExpectedHead.test_state_mismatch_fails', f'{S}.ExpectedHead.test_state_missing_head_fails']),
    ('presync_check.py', 79, 'gh live head is not a sha', [f'{S}.LivePr.test_gh_gives_non_sha_fails']),
    ('presync_check.py', 81, 'live PR head not in repo', [f'{S}.LivePr.test_live_head_not_in_repo_fails']),
    ('presync_check.py', 83, 'live PR head not an ancestor', [f'{S}.LivePr.test_live_head_not_ancestor_fails']),
    ('presync_check.py', 89, 'merge conflict with upstream/main', [f'{S}.MergeWithMain.test_conflict_with_moved_main_fails']),
    ('presync_check.py', 106, 'new src import of standalone/', [f'{S}.ImportBoundary.test_new_src_import_of_standalone_fails']),
    ('presync_check.py', 125, 'scanner tests did not run', [f'{S}.ScannerTests.test_tests_did_not_run_fails']),
    ('presync_check.py', 139, 'scanner test fails at HEAD, passes on main', [f'{S}.ScannerTests.test_new_scanner_failure_fails']),
    ('new_pr.py', "raise GateError('already published')", 'branch already in the publish ledger', [f'{N}.StopFiles.test_already_published_branch_is_refused']),
    ('new_pr.py', "raise GateError(f'{f} present')", 'a stop file in the folder (ten names)', [f'{N}.StopFiles.test_each_stop_file_refuses_an_otherwise_clean_folder']),
    ('new_pr.py', 'v0.9 does not honour it', 'TEXT-DEFERRED.md or LEGACY-NO-FIRST-TRY in the folder', [f'{N}.RefusedSwitches.test_each_switch_file_refuses_an_otherwise_clean_folder']),
    ('new_pr.py', "raise GateError('worktree HEAD != STATE head')", 'worktree not on the STATE.json head', [f'{N}.Worktree.test_head_mismatch_is_refused']),
    ('new_pr.py', "raise GateError('worktree dirty')", 'uncommitted tracked changes', [f'{N}.Worktree.test_dirty_worktree_is_refused']),
    ('new_pr.py', "raise GateError('review check: ' + why)", 'review missing, not APPROVE, or on another head', [f'{N}.ThreeChecks']),
    ('new_pr.py', "raise GateError('adversary check: ' + why)", 'adversary missing, not CLEAR, or on another head', [f'{N}.ThreeChecks']),
    ('new_pr.py', "raise GateError('maintainer pass: ' + why)", "maintainer's pass missing, not CLEAR, or on another head", [f'{N}.ThreeChecks']),
    ('new_pr.py', "raise GateError('prepost_check failed", 'prepost_check exit status ignored', [f'{N}.PostedText.test_verdict_line_in_the_body_is_refused']),
    ('new_pr.py', "raise GateError('pr-body.md needs the", 'no attribution line, AGENT_NAME unset, or a bad title length', [f'{N}.PostedText.test_agent_name_unset_is_refused']),
    ('new_pr.py', "raise GateError('READBACK MISMATCH')", 'the PR read back differs from what was sent', [f'{N}.Go.test_read_back_by_another_author_is_a_mismatch']),
]


def source(script):
    return PATHS.get(script, os.path.join(HERE, script))


def mutant(script, line):
    d = tempfile.mkdtemp(prefix='mutant-')
    for h in HELPERS:
        shutil.copy(os.path.join(HERE, h), d)
    src = open(source(script)).read().split('\n')
    if isinstance(line, str):   # a publisher check: the one line holding this text; its raise becomes a no-op
        at = [i for i, l in enumerate(src) if line in l]
        assert len(at) == 1 and 'raise GateError(' in src[at[0]], (script, line, at)
        src[at[0]] = src[at[0]].replace('raise GateError(', '(lambda *_: None)(', 1)
    else:
        assert "res('FAIL'" in src[line - 1], (script, line, src[line - 1])
        src[line - 1] = src[line - 1].replace("res('FAIL'", "(lambda *_: None)('FAIL'", 1)   # the check is deleted
    with open(os.path.join(d, script), 'w') as f:
        f.write('\n'.join(src))
    return d, os.path.join(d, script)


def control():
    """every seeded test passes against an unmutated copy, so a kill means the deleted check, not a broken copy."""
    for script, var in ENV_VAR.items():
        d = tempfile.mkdtemp(prefix='control-')
        for h in HELPERS:
            shutil.copy(os.path.join(HERE, h), d)
        shutil.copy(source(script), d)
        tests = sorted({t for c in CHECKS if c[0] == script for t in c[3]})
        p = sp.run([sys.executable, '-m', 'unittest', *tests], cwd=HERE, env=dict(os.environ, **{var: os.path.join(d, script)}),
                   capture_output=True, text=True)
        shutil.rmtree(d)
        assert p.returncode == 0, f'control run of {script} failed:\n{p.stderr[-2000:]}'
        print(f'control: {len(tests)} seeded tests pass on an unmutated copy of {script}', flush=True)


def main():
    control()
    rows, survived = [], 0
    for script, line, what, tests in CHECKS:
        d, path = mutant(script, line)
        env = {k: v for k, v in os.environ.items() if k not in ENV_VAR.values()}
        env[ENV_VAR[script]] = path
        p = sp.run([sys.executable, '-m', 'unittest', *tests], cwd=HERE, env=env, capture_output=True, text=True)
        killed = p.returncode != 0
        survived += not killed
        where = f'{script}:{line}' if isinstance(line, int) else script
        rows.append(f'| {where} | {what} | {", ".join(t.split(".", 1)[1] for t in tests)} | '
                    f'{"killed" if killed else "SURVIVED"} |')
        shutil.rmtree(d)
        print(rows[-1], flush=True)
    print(f'\n{len(CHECKS) - survived} killed, {survived} survived')
    return 1 if survived else 0


if __name__ == '__main__':
    sys.exit(main())
