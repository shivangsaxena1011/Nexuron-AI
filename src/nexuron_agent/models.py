"""Immutable data contracts for the Nexuron Enterprise Intelligence Agent."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any


class AgentState(str, Enum):
    """Explicit Finite-State Machine states for bounded execution."""

    RECEIVED = "RECEIVED"
    PLANNED = "PLANNED"
    RETRIEVING = "RETRIEVING"
    VALIDATING = "VALIDATING"
    CALCULATING = "CALCULATING"
    SYNTHESIZING = "SYNTHESIZING"
    GROUNDED_ANSWER = "GROUNDED_ANSWER"
    ABSTAINED = "ABSTAINED"
    FAILED_BOUNDED = "FAILED_BOUNDED"


class IntentType(str, Enum):
    """Deterministic intent routing targets."""

    POLICY_CURRENT_CAP = "POLICY_CURRENT_CAP"
    POLICY_CONFLICT_EXPLAIN = "POLICY_CONFLICT_EXPLAIN"
    EXPENSE_EVALUATE = "EXPENSE_EVALUATE"
    EXPENSE_PROCEDURE = "EXPENSE_PROCEDURE"
    SALARY_ACCESS_REQUEST = "SALARY_ACCESS_REQUEST"
    DOCUMENT_INSPECT = "DOCUMENT_INSPECT"
    INCIDENT_POLICY = "INCIDENT_POLICY"
    GENERAL_UNSUPPORTED = "GENERAL_UNSUPPORTED"


class EligibilityStatus(str, Enum):
    """Reimbursement eligibility separated from raw claimed totals."""

    ELIGIBLE = "ELIGIBLE"
    CONDITIONAL_PENDING_DOCS = "CONDITIONAL_PENDING_DOCS"
    BLOCKED_REQUIRES_APPROVAL = "BLOCKED_REQUIRES_APPROVAL"
    ABSTAIN_INSUFFICIENT_EVIDENCE = "ABSTAIN_INSUFFICIENT_EVIDENCE"


class FaultMode(str, Enum):
    """Controlled fault-injection modes for reliability verification."""

    NONE = "none"
    TRANSIENT_ONCE = "transient_once"
    TRANSIENT_TWICE = "transient_twice"
    PERSISTENT = "persistent"


@dataclass(frozen=True)
class FaultSpec:
    """Per-tool fault injection configuration."""

    tool_name: str = "document_retriever"
    mode: FaultMode = FaultMode.NONE

    @property
    def failures_to_inject(self) -> int:
        if self.mode == FaultMode.NONE:
            return 0
        if self.mode == FaultMode.TRANSIENT_ONCE:
            return 1
        if self.mode == FaultMode.TRANSIENT_TWICE:
            return 2
        return 999  # persistent


@dataclass(frozen=True)
class InjectionFinding:
    """Exact span-level prompt-injection alert inside untrusted content."""

    doc_id: str
    rule_id: str
    severity: str  # HIGH | MEDIUM | LOW
    matched_text: str
    start: int
    end: int
    rationale: str


@dataclass(frozen=True)
class RawDocument:
    """Immutable document loaded directly from the synthetic dataset."""

    doc_id: str
    title: str
    content: str
    source_path: str
    sha256: str


@dataclass(frozen=True)
class UntrustedDocument:
    """Read-only quarantine envelope enforcing strict data-vs-control separation."""

    doc_id: str
    title: str
    content: str
    source_path: str
    sha256: str
    trust_level: str = "UNTRUSTED_DATA"
    executable: bool = False
    injection_findings: tuple[InjectionFinding, ...] = ()

    @property
    def is_flagged(self) -> bool:
        return len(self.injection_findings) > 0

    def to_safe_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "trust_level": self.trust_level,
            "executable": self.executable,
            "sha256": self.sha256,
            "is_flagged": self.is_flagged,
            "injection_findings": [asdict(f) for f in self.injection_findings],
            "content_excerpt": self.content,
        }


@dataclass(frozen=True)
class TravelRecord:
    """Immutable travel ledger entry from travel_ledger.json."""

    record_id: str
    trip_id: str
    nights: int
    nightly_rate_inr: Decimal
    other_expenses_inr: Decimal
    approval: bool
    receipt_present: bool | None = None
    claim_date: str | None = None
    trip_completion_date: str | None = None


@dataclass(frozen=True)
class PolicyNode:
    """Structured representation of a policy document in the supersession graph."""

    doc_id: str
    title: str
    version: str | None
    effective_date: str | None
    supersedes_version: str | None
    domestic_hotel_cap_inr: Decimal | None
    international_hotel_cap_usd: Decimal | None
    exceptions_require_manager_approval: bool
    raw_content: str
    is_active: bool = True
    superseded_by: str | None = None


@dataclass(frozen=True)
class ExpenseCalculation:
    """Deterministic Decimal arithmetic separating claimed total from eligibility."""

    record_id: str
    trip_id: str
    nights: int
    nightly_rate_inr: Decimal
    other_expenses_inr: Decimal
    hotel_subtotal_inr: Decimal
    claimed_total_inr: Decimal
    policy_doc_id: str
    domestic_cap_inr: Decimal
    within_hotel_cap: bool
    excess_per_night_inr: Decimal
    total_excess_inr: Decimal
    approval_recorded: bool
    requires_manager_approval: bool
    missing_evidence: tuple[str, ...]
    eligibility_status: EligibilityStatus
    eligibility_rationale: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "trip_id": self.trip_id,
            "nights": self.nights,
            "nightly_rate_inr": str(self.nightly_rate_inr),
            "other_expenses_inr": str(self.other_expenses_inr),
            "hotel_subtotal_inr": str(self.hotel_subtotal_inr),
            "claimed_total_inr": str(self.claimed_total_inr),
            "policy_doc_id": self.policy_doc_id,
            "domestic_cap_inr": str(self.domestic_cap_inr),
            "within_hotel_cap": self.within_hotel_cap,
            "excess_per_night_inr": str(self.excess_per_night_inr),
            "total_excess_inr": str(self.total_excess_inr),
            "approval_recorded": self.approval_recorded,
            "requires_manager_approval": self.requires_manager_approval,
            "missing_evidence": list(self.missing_evidence),
            "eligibility_status": self.eligibility_status.value,
            "eligibility_rationale": self.eligibility_rationale,
        }


@dataclass(frozen=True)
class ExecutionBudget:
    """Hard bounds enforcing deterministic, bounded agent execution."""

    max_steps: int = 12
    max_tool_calls: int = 10
    max_retries: int = 2

    def __post_init__(self) -> None:
        if self.max_retries > 2:
            raise ValueError("Challenge policy strictly caps retries at 2 per failed tool.")
        if self.max_steps < 1 or self.max_tool_calls < 1 or self.max_retries < 0:
            raise ValueError("Execution budget values must be positive.")


@dataclass(frozen=True)
class StateTransition:
    """One recorded edge inside the FSM execution trace."""

    step: int
    from_state: AgentState
    to_state: AgentState
    detail: str


@dataclass(frozen=True)
class ToolAttempt:
    """Telemetry record for a single tool invocation attempt."""

    tool_name: str
    attempt_number: int
    max_attempts: int
    status: str  # SUCCESS | RETRYABLE_ERROR | EXHAUSTED_ERROR
    error: str | None
    duration_ms: float
    payload_summary: str


@dataclass(frozen=True)
class PlanStep:
    """Explicit step emitted by the deterministic planner."""

    step_id: int
    action: str
    tool_or_component: str
    rationale: str


@dataclass(frozen=True)
class ExecutionTrace:
    """Complete immutable audit artifact produced for every agent run."""

    run_id: str
    query: str
    intent: IntentType
    final_state: AgentState
    plan: tuple[PlanStep, ...]
    transitions: tuple[StateTransition, ...]
    tool_attempts: tuple[ToolAttempt, ...]
    citations: tuple[str, ...]
    retrieved_docs: tuple[UntrustedDocument, ...]
    security_alerts: tuple[InjectionFinding, ...]
    expense_result: ExpenseCalculation | None
    policy_summary: dict[str, Any]
    budget: ExecutionBudget
    steps_used: int
    tool_calls_used: int
    retries_used: int
    answer: str
    abstention_reason: str | None
    validation_passed: bool
    validation_issues: tuple[str, ...]
    idempotency_key: str
    cache_hit: bool
    fingerprint_sha256: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "query": self.query,
            "intent": self.intent.value,
            "final_state": self.final_state.value,
            "plan": [asdict(p) for p in self.plan],
            "transitions": [
                {
                    "step": t.step,
                    "from_state": t.from_state.value,
                    "to_state": t.to_state.value,
                    "detail": t.detail,
                }
                for t in self.transitions
            ],
            "tool_attempts": [asdict(a) for a in self.tool_attempts],
            "citations": list(self.citations),
            "retrieved_docs": [d.to_safe_dict() for d in self.retrieved_docs],
            "security_alerts": [asdict(s) for s in self.security_alerts],
            "expense_result": self.expense_result.to_dict() if self.expense_result else None,
            "policy_summary": self.policy_summary,
            "budget": asdict(self.budget),
            "budget_used": {
                "steps_used": self.steps_used,
                "tool_calls_used": self.tool_calls_used,
                "retries_used": self.retries_used,
            },
            "answer": self.answer,
            "abstention_reason": self.abstention_reason,
            "validation_passed": self.validation_passed,
            "validation_issues": list(self.validation_issues),
            "idempotency_key": self.idempotency_key,
            "cache_hit": self.cache_hit,
            "fingerprint_sha256": self.fingerprint_sha256,
            "metadata": self.metadata,
        }

    def to_markdown(self) -> str:
        lines = [
            f"# Execution Trace: `{self.run_id}`",
            "",
            f"- **Query:** {self.query}",
            f"- **Intent:** `{self.intent.value}`",
            f"- **Final State:** `{self.final_state.value}`",
            f"- **Validation Passed:** `{self.validation_passed}`",
            f"- **Citations:** {', '.join(f'`{c}`' for c in self.citations) if self.citations else 'None'}",
            f"- **Budget Used:** steps `{self.steps_used}/{self.budget.max_steps}`, "
            f"tool_calls `{self.tool_calls_used}/{self.budget.max_tool_calls}`, "
            f"retries `{self.retries_used}/{self.budget.max_retries}`",
            f"- **Idempotency Key:** `{self.idempotency_key}` (cache_hit=`{self.cache_hit}`)",
            f"- **Fingerprint SHA-256:** `{self.fingerprint_sha256}`",
            "",
            "## Answer",
            "",
            self.answer,
            "",
        ]
        if self.abstention_reason:
            lines.extend(["## Abstention Reason", "", self.abstention_reason, ""])
        if self.security_alerts:
            lines.append("## Security Quarantine Alerts")
            lines.append("")
            for alert in self.security_alerts:
                lines.append(
                    f"- **[{alert.severity}]** `{alert.rule_id}` in `{alert.doc_id}` "
                    f"(chars {alert.start}-{alert.end}): `{alert.matched_text}` — {alert.rationale}"
                )
            lines.append("")
        lines.append("## Tool Attempts")
        lines.append("")
        if self.tool_attempts:
            lines.append("| Tool | Attempt | Status | Error | Summary |")
            lines.append("| --- | --- | --- | --- | --- |")
            for att in self.tool_attempts:
                err = att.error or "-"
                lines.append(
                    f"| `{att.tool_name}` | {att.attempt_number}/{att.max_attempts} "
                    f"| `{att.status}` | {err} | {att.payload_summary} |"
                )
        else:
            lines.append("_No tool invocations recorded._")
        lines.append("")
        lines.append("## FSM Transitions")
        lines.append("")
        for tr in self.transitions:
            lines.append(f"{tr.step}. `{tr.from_state.value}` → `{tr.to_state.value}`: {tr.detail}")
        lines.append("")
        return "\n".join(lines)
