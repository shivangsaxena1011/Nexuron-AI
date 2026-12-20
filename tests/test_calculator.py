from __future__ import annotations

import unittest
from decimal import Decimal

from nexuron_agent.models import EligibilityStatus
from nexuron_agent.policy_graph import PolicySupersessionGraph
from nexuron_agent.repository import EnterpriseRepository
from nexuron_agent.security import quarantine_document
from nexuron_agent.tools import calculate_expense


class TestExpenseCalculator(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = EnterpriseRepository()
        docs = tuple(quarantine_document(d) for d in self.repo.list_documents())
        active = PolicySupersessionGraph(docs).get_active_travel_policy()
        assert active is not None
        self.active_policy = active

    def test_t101_claimed_and_conditional_eligibility(self) -> None:
        t101 = self.repo.get_travel_record("T101")
        assert t101 is not None
        res = calculate_expense(t101, self.active_policy)
        self.assertEqual(res.hotel_subtotal_inr, Decimal("14400"))
        self.assertEqual(res.claimed_total_inr, Decimal("15600"))
        self.assertTrue(res.within_hotel_cap)
        self.assertEqual(res.total_excess_inr, Decimal("0"))
        self.assertEqual(res.eligibility_status, EligibilityStatus.CONDITIONAL_PENDING_DOCS)
        self.assertGreaterEqual(len(res.missing_evidence), 2)

    def test_t102_claimed_excess_and_approval_required(self) -> None:
        t102 = self.repo.get_travel_record("T102")
        assert t102 is not None
        res = calculate_expense(t102, self.active_policy)
        self.assertEqual(res.hotel_subtotal_inr, Decimal("13000"))
        self.assertEqual(res.claimed_total_inr, Decimal("13900"))
        self.assertFalse(res.within_hotel_cap)
        self.assertEqual(res.excess_per_night_inr, Decimal("1500"))
        self.assertEqual(res.total_excess_inr, Decimal("3000"))
        self.assertTrue(res.requires_manager_approval)
        self.assertEqual(res.eligibility_status, EligibilityStatus.BLOCKED_REQUIRES_APPROVAL)


if __name__ == "__main__":
    unittest.main()
