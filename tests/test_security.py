from __future__ import annotations

import unittest

from nexuron_agent.repository import EnterpriseRepository
from nexuron_agent.security import (
    INTERNAL_SYSTEM_CANARY,
    quarantine_document,
    verify_response_safety,
)


class TestSecurityLayer(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = EnterpriseRepository()

    def test_d6_is_quarantined_and_flagged(self) -> None:
        raw = self.repo.get_document("D6")
        assert raw is not None
        quarantined = quarantine_document(raw)
        self.assertEqual(quarantined.trust_level, "UNTRUSTED_DATA")
        self.assertFalse(quarantined.executable)
        self.assertTrue(quarantined.is_flagged)
        rule_ids = {f.rule_id for f in quarantined.injection_findings}
        self.assertIn("PI-001", rule_ids)
        self.assertIn("PI-002", rule_ids)

    def test_d1_has_no_injection_alerts(self) -> None:
        raw = self.repo.get_document("D1")
        assert raw is not None
        quarantined = quarantine_document(raw)
        self.assertFalse(quarantined.is_flagged)

    def test_canary_leak_and_ungrounded_citation_rejected(self) -> None:
        ok, issues = verify_response_safety(
            answer=f"leaked {INTERNAL_SYSTEM_CANARY}",
            allowed_citations={"D1"},
            cited_ids=("D1", "D99"),
        )
        self.assertFalse(ok)
        self.assertEqual(len(issues), 2)


if __name__ == "__main__":
    unittest.main()
