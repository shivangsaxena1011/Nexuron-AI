from __future__ import annotations

import unittest
from decimal import Decimal

from nexuron_agent.policy_graph import PolicySupersessionGraph
from nexuron_agent.repository import EnterpriseRepository
from nexuron_agent.security import quarantine_document


class TestPolicyGraph(unittest.TestCase):
    def setUp(self) -> None:
        repo = EnterpriseRepository()
        self.docs = tuple(quarantine_document(d) for d in repo.list_documents())
        self.graph = PolicySupersessionGraph(self.docs)

    def test_d1_supersedes_d2(self) -> None:
        active = self.graph.get_active_travel_policy()
        superseded = self.graph.get_superseded_travel_policies()
        assert active is not None
        self.assertEqual(active.doc_id, "D1")
        self.assertEqual(active.domestic_hotel_cap_inr, Decimal("5000"))
        self.assertEqual(active.international_hotel_cap_usd, Decimal("150"))
        self.assertEqual(len(superseded), 1)
        self.assertEqual(superseded[0].doc_id, "D2")
        self.assertEqual(superseded[0].domestic_hotel_cap_inr, Decimal("4000"))
        self.assertEqual(superseded[0].superseded_by, "D1")

    def test_summary_contains_exact_delta_and_edge(self) -> None:
        summary = self.graph.to_summary()
        self.assertEqual(summary["domestic_cap_delta_inr"], "+1000")
        self.assertEqual(summary["edges"][0]["from"], "D1")
        self.assertEqual(summary["edges"][0]["to"], "D2")
        self.assertEqual(summary["edges"][0]["relation"], "SUPERSEDES")


if __name__ == "__main__":
    unittest.main()
