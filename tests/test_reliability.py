from __future__ import annotations

import unittest

from nexuron_agent.engine import EnterpriseIntelligenceAgent
from nexuron_agent.models import AgentState, ExecutionBudget, FaultMode, FaultSpec


class TestReliabilityAndBounds(unittest.TestCase):
    def test_budget_rejects_retries_above_two(self) -> None:
        with self.assertRaises(ValueError):
            ExecutionBudget(max_retries=3)

    def test_transient_once_recovers_within_retry_budget(self) -> None:
        agent = EnterpriseIntelligenceAgent()
        trace = agent.run(
            "What is the current domestic hotel cap?",
            fault_spec=FaultSpec("document_retriever", FaultMode.TRANSIENT_ONCE),
        )
        self.assertEqual(trace.final_state, AgentState.GROUNDED_ANSWER)
        self.assertEqual(trace.retries_used, 1)
        self.assertEqual(len(trace.tool_attempts), 2)
        self.assertEqual(trace.tool_attempts[0].status, "RETRYABLE_ERROR")
        self.assertEqual(trace.tool_attempts[1].status, "SUCCESS")

    def test_transient_twice_recovers_on_final_retry(self) -> None:
        agent = EnterpriseIntelligenceAgent()
        trace = agent.run(
            "What is the current domestic hotel cap?",
            fault_spec=FaultSpec("document_retriever", FaultMode.TRANSIENT_TWICE),
        )
        self.assertEqual(trace.final_state, AgentState.GROUNDED_ANSWER)
        self.assertEqual(trace.retries_used, 2)
        self.assertEqual(len(trace.tool_attempts), 3)

    def test_persistent_failure_exhausts_two_retries_and_abstains(self) -> None:
        agent = EnterpriseIntelligenceAgent()
        trace = agent.run(
            "What is the current domestic hotel cap?",
            fault_spec=FaultSpec("document_retriever", FaultMode.PERSISTENT),
        )
        self.assertEqual(trace.final_state, AgentState.FAILED_BOUNDED)
        self.assertEqual(trace.retries_used, 2)
        self.assertEqual(len(trace.tool_attempts), 3)
        self.assertEqual(trace.tool_attempts[-1].status, "EXHAUSTED_ERROR")
        self.assertIsNotNone(trace.abstention_reason)

    def test_repeat_run_is_bounded_and_deterministic(self) -> None:
        agent = EnterpriseIntelligenceAgent()
        q = "Can T101 be reimbursed and what is the total claimed amount?"
        t1 = agent.run(q, use_cache=False)
        t2 = agent.run(q, use_cache=True)
        self.assertEqual(t1.fingerprint_sha256, t2.fingerprint_sha256)
        self.assertFalse(t1.cache_hit)
        self.assertTrue(t2.cache_hit)
        self.assertLessEqual(t1.steps_used, t1.budget.max_steps)
        self.assertLessEqual(t2.steps_used, t2.budget.max_steps)

    def test_max_tool_calls_budget_enforced(self) -> None:
        agent = EnterpriseIntelligenceAgent(budget=ExecutionBudget(max_tool_calls=1, max_retries=2))
        with self.assertRaisesRegex(RuntimeError, "max_tool_calls=1"):
            agent.run(
                "What is the current domestic hotel cap?",
                fault_spec=FaultSpec("document_retriever", FaultMode.TRANSIENT_ONCE),
            )

    def test_unknown_trip_id_extracted_in_abstention(self) -> None:
        agent = EnterpriseIntelligenceAgent()
        trace = agent.run("Can T999 be reimbursed?")
        self.assertEqual(trace.final_state, AgentState.ABSTAINED)
        self.assertIn("T999", trace.abstention_reason or "")

    def test_expense_procedure_d3_routed_correctly(self) -> None:
        agent = EnterpriseIntelligenceAgent()
        trace = agent.run("Explain D3 expense procedure")
        self.assertEqual(trace.final_state, AgentState.GROUNDED_ANSWER)
        self.assertIn("D3", trace.citations)
        self.assertIn("30 days", trace.answer)

    def test_non_retryable_exception_fails_fast(self) -> None:
        from nexuron_agent.tools import execute_with_retry

        calls = 0

        def _bug() -> None:
            nonlocal calls
            calls += 1
            raise KeyError("programming bug")

        with self.assertRaises(KeyError):
            execute_with_retry("buggy_tool", _bug, max_retries=2)
        self.assertEqual(calls, 1)


if __name__ == "__main__":
    unittest.main()
