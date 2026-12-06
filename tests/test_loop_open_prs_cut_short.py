"""loop.py reconcile reads the open pull requests by GH_FORK_OWNER with one list read of at most 1000. A read that
returns that many may be cut short, so it is a problem, not a list to compare (the twin of scripts/data/pr_outcomes.py,
self-run R20261205-4 D-36; scripts/save_reads.py refuses such a read the same way). Harness: tests/test_loop.py.
Run from the repo root: python3 -I -m unittest discover -s tests -p test_loop_open_prs_cut_short.py"""
import no_agents  # noqa: F401  (first: no agent command from the environment reaches a test)
import json
import os
import unittest

import test_loop as T


class OpenPrsCutShort(T.Base):
    def open_prs(self, n):
        with open(os.path.join(self.tmp, 'open.json'), 'w') as f:
            json.dump([{'number': i} for i in range(1, n + 1)], f)

    def test_a_list_that_fills_the_limit_is_a_problem(self):
        self.open_prs(1000)
        r = self.run_('reconcile')
        self.assertEqual(r.returncode, 1)
        self.assertIn('1000 open PRs, the number one read asks for, so the list may be cut short', r.stdout)
        self.assertNotIn('#1, #2', r.stdout)

    def test_control_a_list_one_short_of_the_limit_is_compared(self):
        self.open_prs(999)
        r = self.run_('reconcile')
        self.assertEqual(r.returncode, 1)
        self.assertIn('999 open PR(s) opened by GH_FORK_OWNER', r.stdout)


if __name__ == '__main__':
    unittest.main()
