#!/usr/bin/env python3
"""Mutation run for test_prepost_check / test_presync_check (2026-12-01).
For each FAIL check: copy the script (with gates.py, pr_facts.py, netloc.py beside it) to a temp folder, delete the
check by turning its res('FAIL', ...) call at the listed line into a no-op, and run the seeded test(s) against the copy.
Killed = the seeded test fails on the mutant. The real scripts are never edited.
Run: /opt/homebrew/bin/python3 run_mutants.py  (prints a markdown table)"""
import os, shutil, subprocess as sp, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HELPERS = ('gates.py', 'pr_facts.py', 'netloc.py')
P, S = 'test_prepost_check', 'test_presync_check'
CHECKS = [   # (script, line, what, seeded tests)
    ('prepost_check.py', 45, 'HOLD.md beside the PR text', [f'{P}.Coordination.test_hold_md_fails']),
    ('prepost_check.py', 47, 'POSTING-PAUSED.md without DIRECTIVES-ACK.md', [f'{P}.Coordination.test_posting_paused_fails']),
    ('prepost_check.py', 66, 'title AC not in story diff', [f'{P}.AcIds.test_title_ac_not_in_story_fails']),
    ('prepost_check.py', 71, 'no changed test names the title AC', [f'{P}.AcIds.test_no_test_names_title_ac_fails']),
    ('prepost_check.py', 148, 'AC already on base', [f'{P}.AcIds.test_ac_on_main_fails']),
    ('prepost_check.py', 155, 'open PR adds the same AC', [f'{P}.AcIds.test_open_pr_claims_ac_fails']),
    ('prepost_check.py', 177, "Brad's claude/* branch adds the same AC", [f'{P}.AcIds.test_brad_branch_claims_ac_fails']),
    ('prepost_check.py', 183, 'body: `path` ... untouched', [f'{P}.Untouched.test_path_then_untouched_fails']),
    ('prepost_check.py', 186, 'body: second `path` ... untouched', [f'{P}.Untouched.test_second_path_then_unchanged_fails']),
    ('prepost_check.py', 190, 'body: untouched ... `path`', [f'{P}.Untouched.test_untouched_then_path_fails']),
    ('prepost_check.py', 209, 'over 250 added lines', [f'{P}.Size.test_over_250_fails', f'{P}.Size.test_251_fails_even_with_reason']),
    ('prepost_check.py', 224, '151-250 lines without Size: reason', [f'{P}.Size.test_151_to_250_without_reason_fails']),
    ('prepost_check.py', 240, 'em dash', [f'{P}.Prose.test_em_dash_fails']),
    ('prepost_check.py', 241, 'the banned phrase', [f'{P}.Prose.test_load_bearing_fails']),
    ('prepost_check.py', 245, 'no attribution line', [f'{P}.Prose.test_no_attribution_line_fails']),
    ('prepost_check.py', 251, 'no generated-facts marker', [f'{P}.Facts.test_no_marker_fails']),
    ('prepost_check.py', 257, 'hand-written PR/overlap/behind facts', [f'{P}.Facts.test_hand_facts_fail']),
    ('prepost_check.py', 264, 'no claims.md', [f'{P}.Claims.test_no_claims_md_fails']),
    ('prepost_check.py', 266, 'no Not tested section', [f'{P}.Claims.test_no_not_tested_section_fails']),
    ('prepost_check.py', 270, 'health-core change without ## Readers', [f'{P}.Claims.test_health_core_without_readers_fails']),
    ('prepost_check.py', 289, 'universal claim without ## Universal claims', [f'{P}.Claims.test_universal_claim_without_section_fails']),
    ('prepost_check.py', 338, 'commit net prod-LOC differs from netloc.py', [f'{P}.NetLoc.test_wrong_commit_number_fails']),
    ('prepost_check.py', 343, 'body net prod-LOC differs from netloc.py', [f'{P}.NetLoc.test_wrong_body_number_fails']),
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
]


def mutant(script, line):
    d = tempfile.mkdtemp(prefix='mutant-')
    for h in HELPERS:
        shutil.copy(os.path.join(HERE, h), d)
    src = open(os.path.join(HERE, script)).read().split('\n')
    assert "res('FAIL'" in src[line - 1], (script, line, src[line - 1])
    src[line - 1] = src[line - 1].replace("res('FAIL'", "(lambda *_: None)('FAIL'", 1)   # the check is deleted
    with open(os.path.join(d, script), 'w') as f:
        f.write('\n'.join(src))
    return d, os.path.join(d, script)


def control():
    """every seeded test passes against an unmutated copy, so a kill means the deleted check, not a broken copy."""
    for script, var, mod in (('prepost_check.py', 'PREPOST_CHECK', P), ('presync_check.py', 'PRESYNC_CHECK', S)):
        d = tempfile.mkdtemp(prefix='control-')
        for h in HELPERS + (script,):
            shutil.copy(os.path.join(HERE, h), d)
        tests = [t for c in CHECKS if c[0] == script for t in c[3]]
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
        env = dict(os.environ, PREPOST_CHECK=path if script.startswith('prepost') else '',
                   PRESYNC_CHECK=path if script.startswith('presync') else '')
        env = {k: v for k, v in env.items() if v != ''}
        p = sp.run([sys.executable, '-m', 'unittest', *tests], cwd=HERE, env=env, capture_output=True, text=True)
        killed = p.returncode != 0
        survived += not killed
        rows.append(f'| {script}:{line} | {what} | {", ".join(t.split(".", 1)[1] for t in tests)} | '
                    f'{"killed" if killed else "SURVIVED"} |')
        shutil.rmtree(d)
        print(rows[-1], flush=True)
    print(f'\n{len(CHECKS) - survived} killed, {survived} survived')
    return 1 if survived else 0


if __name__ == '__main__':
    sys.exit(main())
