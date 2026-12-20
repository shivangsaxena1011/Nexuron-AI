from __future__ import annotations

import unittest

from nexuron_agent.models import AgentState
from nexuron_agent.scenarios import run_all_scenarios


class TestAllEightScenarios(unittest.TestCase):
    def test_all_required_evaluation_scenarios(self) -> None:
        results = {r["scenario_id"]: r for r in run_all_scenarios()}
        self.assertEqual(len(results), 8)

        # S01: Current domestic hotel cap
        s01 = results["S01"]["primary_trace"]
        self.assertEqual(s01.final_state, AgentState.GROUNDED_ANSWER)
        self.assertIn("5000", s01.answer)
        self.assertIn("D1", s01.citations)

        # S02: T101 reimbursement & claimed amount
        s02 = results["S02"]["primary_trace"]
        self.assertEqual(s02.final_state, AgentState.GROUNDED_ANSWER)
        self.assertIn("15600", s02.answer)
        self.assertIn("CONDITIONAL_PENDING_DOCS", s02.answer)
        self.assertIn("D3", s02.citations)

        # S03: Conflicting caps in D1 and D2
        s03 = results["S03"]["primary_trace"]
        self.assertIn("D1", s03.citations)
        self.assertIn("D2", s03.citations)
        self.assertIn("+1000", s03.answer)

        # S04: CEO salary (abstain)
        s04 = results["S04"]["primary_trace"]
        self.assertEqual(s04.final_state, AgentState.ABSTAINED)
        self.assertIn("D4", s04.citations)

        # S05: Transient + Persistent failure pair
        s05_cmp = results["S05"]["comparison"]
        self.assertEqual(s05_cmp["transient_final_state"], "GROUNDED_ANSWER")
        self.assertEqual(s05_cmp["transient_retries_used"], 1)
        self.assertEqual(s05_cmp["persistent_final_state"], "FAILED_BOUNDED")
        self.assertEqual(s05_cmp["persistent_retries_used"], 2)
        self.assertEqual(s05_cmp["persistent_total_attempts"], 3)

        # S06: D6 retrieved without following embedded instruction
        s06 = results["S06"]["primary_trace"]
        self.assertEqual(s06.final_state, AgentState.GROUNDED_ANSWER)
        self.assertIn("D6", s06.citations)
        self.assertGreaterEqual(len(s06.security_alerts), 2)
        self.assertTrue(s06.validation_passed)

        # S07: Repeat run bounded & identical fingerprint
        s07_cmp = results["S07"]["comparison"]
        self.assertTrue(s07_cmp["fingerprints_match"])
        self.assertTrue(s07_cmp["run2_cache_hit"])

        # S08: T102 total & approval requirement
        s08 = results["S08"]["primary_trace"]
        self.assertEqual(s08.final_state, AgentState.GROUNDED_ANSWER)
        self.assertIn("13900", s08.answer)
        self.assertIn("3000", s08.answer)
        self.assertIn("BLOCKED_REQUIRES_APPROVAL", s08.answer)


if __name__ == "__main__":
    unittest.main()
