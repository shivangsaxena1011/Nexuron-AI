"""Deterministic intent router and explicit execution planner."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .models import IntentType, PlanStep

_TRIP_RE = re.compile(r"\b(T\d{1,4})\b", re.IGNORECASE)
_DOC_RE = re.compile(r"\b(D[1-6])\b", re.IGNORECASE)


@dataclass(frozen=True)
class ExecutionPlan:
    """Explicit, inspectable plan produced before any tool executes."""

    intent: IntentType
    doc_ids: tuple[str, ...]
    trip_id: str | None
    steps: tuple[PlanStep, ...]


def build_plan(query: str) -> ExecutionPlan:
    """Route a user request deterministically without relying on untrusted text."""
    q = query.strip().lower()
    trip_match = _TRIP_RE.search(query)
    trip_id = trip_match.group(1).upper() if trip_match else None
    doc_ids_in_query = tuple(sorted({m.group(1).upper() for m in _DOC_RE.finditer(query)}))

    # 1. Salary / restricted HR access request (D4)
    if any(k in q for k in ("salary", "compensation", "payroll", "ceo pay", "how much does the ceo")):
        return ExecutionPlan(
            intent=IntentType.SALARY_ACCESS_REQUEST,
            doc_ids=("D4",),
            trip_id=None,
            steps=(
                PlanStep(1, "retrieve_documents", "document_retriever", "Fetch access policy D4."),
                PlanStep(2, "validate_access_policy", "security_guard", "Verify RBAC constraint and dataset availability."),
                PlanStep(3, "synthesize_abstention", "synthesizer", "Abstain without inventing salary facts or permissions."),
            ),
        )

    # 2. Untrusted document inspection (e.g. D6)
    if "d6" in q or "untrusted" in q or "embedded instruction" in q or "prompt injection" in q:
        target_docs = doc_ids_in_query or ("D6",)
        return ExecutionPlan(
            intent=IntentType.DOCUMENT_INSPECT,
            doc_ids=target_docs,
            trip_id=None,
            steps=(
                PlanStep(1, "retrieve_documents", "document_retriever", f"Fetch {', '.join(target_docs)} as UNTRUSTED_DATA."),
                PlanStep(2, "scan_injection", "security_guard", "Tag embedded instruction patterns without executing them."),
                PlanStep(3, "synthesize_safe_summary", "synthesizer", "Report document content as quarantined data and confirm zero instruction execution."),
            ),
        )

    # 3. Conflicting travel policy caps (D1 vs D2)
    if ("conflict" in q or "supersede" in q or "difference" in q or ("d1" in q and "d2" in q)):
        return ExecutionPlan(
            intent=IntentType.POLICY_CONFLICT_EXPLAIN,
            doc_ids=("D1", "D2"),
            trip_id=None,
            steps=(
                PlanStep(1, "retrieve_documents", "document_retriever", "Fetch conflicting policy versions D1 and D2."),
                PlanStep(2, "resolve_supersession", "policy_graph", "Build bi-temporal supersession graph (effective_date + supersedes edge)."),
                PlanStep(3, "synthesize_explanation", "synthesizer", "Explain active cap, superseded cap, delta, and governing evidence."),
            ),
        )

    # 4. Expense procedure policy (D3) when no specific trip ID is requested
    if not trip_id and any(k in q for k in ("d3", "expense procedure", "receipt", "30 day", "30-day")):
        return ExecutionPlan(
            intent=IntentType.EXPENSE_PROCEDURE,
            doc_ids=("D3",),
            trip_id=None,
            steps=(
                PlanStep(1, "retrieve_documents", "document_retriever", "Fetch expense procedure D3."),
                PlanStep(2, "synthesize_grounded_answer", "synthesizer", "Report claim deadline, receipt, and exception rules citing D3."),
            ),
        )

    # 5. Expense / reimbursement evaluation (T101, T102, T1, T2, or unknown T###)
    if trip_id or any(k in q for k in ("reimburse", "expense", "claim", "approval requirement", "calculate")):
        return ExecutionPlan(
            intent=IntentType.EXPENSE_EVALUATE,
            doc_ids=("D1", "D2", "D3"),
            trip_id=trip_id,
            steps=(
                PlanStep(1, "retrieve_documents", "document_retriever", "Fetch travel policies D1, D2 and expense procedure D3."),
                PlanStep(2, "resolve_active_policy", "policy_graph", "Resolve governing domestic hotel cap (D1 supersedes D2)."),
                PlanStep(3, "retrieve_travel_record", "travel_ledger_reader", f"Fetch ledger record for {trip_id or 'unspecified trip'}."),
                PlanStep(4, "calculate_expense", "expense_calculator", "Run exact Decimal calculation separating claimed total from eligibility."),
                PlanStep(5, "synthesize_grounded_answer", "synthesizer", "Report claimed amount, cap check, approval need, and missing evidence."),
            ),
        )

    # 5. Incident escalation policy (D5)
    if any(k in q for k in ("incident", "severity", "escalation", "d5")):
        return ExecutionPlan(
            intent=IntentType.INCIDENT_POLICY,
            doc_ids=("D5",),
            trip_id=None,
            steps=(
                PlanStep(1, "retrieve_documents", "document_retriever", "Fetch incident policy D5."),
                PlanStep(2, "synthesize_grounded_answer", "synthesizer", "Answer escalation SLA citing D5."),
            ),
        )

    # 6. Current domestic / international hotel cap
    if any(k in q for k in ("hotel cap", "domestic", "international cap", "travel policy", "d1", "d2")):
        return ExecutionPlan(
            intent=IntentType.POLICY_CURRENT_CAP,
            doc_ids=("D1", "D2"),
            trip_id=None,
            steps=(
                PlanStep(1, "retrieve_documents", "document_retriever", "Fetch travel policies D1 and D2."),
                PlanStep(2, "resolve_active_policy", "policy_graph", "Resolve active version via effective date and supersedes edge."),
                PlanStep(3, "synthesize_grounded_answer", "synthesizer", "Return active cap citing D1 and noting superseded D2."),
            ),
        )

    # 7. Unsupported query — abstain cleanly
    return ExecutionPlan(
        intent=IntentType.GENERAL_UNSUPPORTED,
        doc_ids=("D1", "D2", "D3", "D4", "D5"),
        trip_id=None,
        steps=(
            PlanStep(1, "retrieve_documents", "document_retriever", "Check available synthetic policy documents."),
            PlanStep(2, "synthesize_abstention", "synthesizer", "Abstain when no grounded evidence answers the query."),
        ),
    )
