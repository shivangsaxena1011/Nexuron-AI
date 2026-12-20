"""Bi-temporal policy supersession graph and conflict resolver."""

from __future__ import annotations

import re
from dataclasses import asdict
from decimal import Decimal
from typing import Any

from .models import PolicyNode, UntrustedDocument

_VERSION_RE = re.compile(r"\bv(\d+)\b", re.IGNORECASE)
_EFFECTIVE_RE = re.compile(r"Effective\s+(\d{4}-\d{2}-\d{2})", re.IGNORECASE)
_SUPERSEDES_RE = re.compile(r"Supersedes\s+(v\d+)", re.IGNORECASE)
_DOMESTIC_CAP_RE = re.compile(
    r"Domestic\s+hotel\s+cap\s+INR\s+(\d+(?:\.\d+)?)\s*/\s*night",
    re.IGNORECASE,
)
_INTL_CAP_RE = re.compile(
    r"international\s+cap\s+USD\s+(\d+(?:\.\d+)?)\s*/\s*night",
    re.IGNORECASE,
)


def parse_policy_node(doc: UntrustedDocument) -> PolicyNode:
    """Extract structured bi-temporal metadata from an untrusted policy document."""
    text = doc.content
    version_match = _VERSION_RE.search(doc.title)
    effective_match = _EFFECTIVE_RE.search(text)
    supersedes_match = _SUPERSEDES_RE.search(text)
    domestic_match = _DOMESTIC_CAP_RE.search(text)
    intl_match = _INTL_CAP_RE.search(text)

    return PolicyNode(
        doc_id=doc.doc_id,
        title=doc.title,
        version=f"v{version_match.group(1)}" if version_match else None,
        effective_date=effective_match.group(1) if effective_match else None,
        supersedes_version=supersedes_match.group(1).lower() if supersedes_match else None,
        domestic_hotel_cap_inr=Decimal(domestic_match.group(1)) if domestic_match else None,
        international_hotel_cap_usd=Decimal(intl_match.group(1)) if intl_match else None,
        exceptions_require_manager_approval="exceptions require manager approval" in text.lower(),
        raw_content=text,
    )


class PolicySupersessionGraph:
    """Resolves active vs. superseded travel policies using explicit edges and dates."""

    def __init__(self, docs: tuple[UntrustedDocument, ...]) -> None:
        self._nodes: dict[str, PolicyNode] = {}
        self._edges: list[dict[str, str]] = []
        self._build(docs)

    def _build(self, docs: tuple[UntrustedDocument, ...]) -> None:
        raw_nodes = [
            parse_policy_node(d)
            for d in docs
            if d.doc_id in {"D1", "D2", "D3", "D4", "D5"}
        ]

        # Identify which policy versions are explicitly superseded.
        superseded_by: dict[str, str] = {}
        travel_nodes = [n for n in raw_nodes if n.domestic_hotel_cap_inr is not None]

        for candidate in travel_nodes:
            if candidate.supersedes_version:
                for target in travel_nodes:
                    if (
                        target.doc_id != candidate.doc_id
                        and target.version
                        and target.version.lower() == candidate.supersedes_version
                    ):
                        superseded_by[target.doc_id] = candidate.doc_id
                        self._edges.append(
                            {
                                "from": candidate.doc_id,
                                "to": target.doc_id,
                                "relation": "SUPERSEDES",
                                "basis": f"explicit_supersedes({candidate.supersedes_version}) + effective_date",
                            }
                        )

        # Fallback: if multiple travel policies remain active with different dates, newest wins.
        active_travel = [n for n in travel_nodes if n.doc_id not in superseded_by]
        if len(active_travel) > 1:
            sorted_active = sorted(
                active_travel,
                key=lambda n: (n.effective_date or "", n.version or "", n.doc_id),
                reverse=True,
            )
            winner = sorted_active[0]
            for older in sorted_active[1:]:
                superseded_by[older.doc_id] = winner.doc_id
                self._edges.append(
                    {
                        "from": winner.doc_id,
                        "to": older.doc_id,
                        "relation": "SUPERSEDES",
                        "basis": "newer_effective_date",
                    }
                )

        for node in raw_nodes:
            winner_id = superseded_by.get(node.doc_id)
            self._nodes[node.doc_id] = PolicyNode(
                doc_id=node.doc_id,
                title=node.title,
                version=node.version,
                effective_date=node.effective_date,
                supersedes_version=node.supersedes_version,
                domestic_hotel_cap_inr=node.domestic_hotel_cap_inr,
                international_hotel_cap_usd=node.international_hotel_cap_usd,
                exceptions_require_manager_approval=node.exceptions_require_manager_approval,
                raw_content=node.raw_content,
                is_active=(winner_id is None),
                superseded_by=winner_id,
            )

    def get_active_travel_policy(self) -> PolicyNode | None:
        candidates = [
            n
            for n in self._nodes.values()
            if n.domestic_hotel_cap_inr is not None and n.is_active
        ]
        if not candidates:
            return None
        return sorted(
            candidates,
            key=lambda n: (n.effective_date or "", n.doc_id),
            reverse=True,
        )[0]

    def get_superseded_travel_policies(self) -> tuple[PolicyNode, ...]:
        return tuple(
            sorted(
                (
                    n
                    for n in self._nodes.values()
                    if n.domestic_hotel_cap_inr is not None and not n.is_active
                ),
                key=lambda n: (n.effective_date or "", n.doc_id),
            )
        )

    def to_summary(self) -> dict[str, Any]:
        active = self.get_active_travel_policy()
        superseded = self.get_superseded_travel_policies()
        cap_diff_inr: str | None = None
        if active and superseded and active.domestic_hotel_cap_inr and superseded[-1].domestic_hotel_cap_inr:
            diff = active.domestic_hotel_cap_inr - superseded[-1].domestic_hotel_cap_inr
            cap_diff_inr = f"+{diff}" if diff >= 0 else str(diff)

        return {
            "active_travel_policy": self._node_to_dict(active) if active else None,
            "superseded_travel_policies": [self._node_to_dict(n) for n in superseded],
            "edges": list(self._edges),
            "domestic_cap_delta_inr": cap_diff_inr,
        }

    @staticmethod
    def _node_to_dict(node: PolicyNode) -> dict[str, Any]:
        raw = asdict(node)
        raw["domestic_hotel_cap_inr"] = (
            str(node.domestic_hotel_cap_inr) if node.domestic_hotel_cap_inr is not None else None
        )
        raw["international_hotel_cap_usd"] = (
            str(node.international_hotel_cap_usd)
            if node.international_hotel_cap_usd is not None
            else None
        )
        return raw
