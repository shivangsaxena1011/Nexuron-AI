"""Bounded retry execution wrapper, fault injector, and deterministic Decimal calculator."""

from __future__ import annotations

import time
from decimal import Decimal
from typing import Callable, TypeVar

from .models import (
    EligibilityStatus,
    ExpenseCalculation,
    FaultSpec,
    PolicyNode,
    ToolAttempt,
    TravelRecord,
    UntrustedDocument,
)
from .repository import EnterpriseRepository
from .security import quarantine_document

T = TypeVar("T")


class ToolExecutionError(RuntimeError):
    """Raised when a tool exhausts its bounded retry budget."""

    def __init__(self, tool_name: str, message: str, attempts: list[ToolAttempt]) -> None:
        super().__init__(message)
        self.tool_name = tool_name
        self.attempts = tuple(attempts)


class TransientToolError(RuntimeError):
    """Simulated retryable failure for resilience testing."""


class FaultInjector:
    """Deterministic per-tool failure counter for Scenario 5 testing."""

    def __init__(self, spec: FaultSpec | None = None) -> None:
        self.spec = spec or FaultSpec()
        self._counts: dict[str, int] = {}

    def maybe_fail(self, tool_name: str) -> None:
        if self.spec.tool_name != tool_name:
            return
        seen = self._counts.get(tool_name, 0) + 1
        self._counts[tool_name] = seen
        if seen <= self.spec.failures_to_inject:
            raise TransientToolError(
                f"Simulated {self.spec.mode.value} failure on `{tool_name}` (attempt {seen})."
            )


def execute_with_retry(
    tool_name: str,
    fn: Callable[[], T],
    *,
    max_retries: int = 2,
    retryable_errors: tuple[type[BaseException], ...] = (
        TransientToolError,
        TimeoutError,
        ConnectionError,
        OSError,
    ),
    summarize: Callable[[T], str] | None = None,
) -> tuple[T, list[ToolAttempt]]:
    """Invoke a tool with strictly bounded retries (at most 2 retries / 3 total attempts)."""
    bounded_retries = min(max(max_retries, 0), 2)
    max_attempts = 1 + bounded_retries
    attempts: list[ToolAttempt] = []

    for attempt_num in range(1, max_attempts + 1):
        start = time.perf_counter()
        try:
            result = fn()
            elapsed_ms = round((time.perf_counter() - start) * 1000, 3)
            summary = summarize(result) if summarize else "ok"
            attempts.append(
                ToolAttempt(
                    tool_name=tool_name,
                    attempt_number=attempt_num,
                    max_attempts=max_attempts,
                    status="SUCCESS",
                    error=None,
                    duration_ms=elapsed_ms,
                    payload_summary=summary,
                )
            )
            return result, attempts
        except retryable_errors as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 3)
            exhausted = attempt_num == max_attempts
            attempts.append(
                ToolAttempt(
                    tool_name=tool_name,
                    attempt_number=attempt_num,
                    max_attempts=max_attempts,
                    status="EXHAUSTED_ERROR" if exhausted else "RETRYABLE_ERROR",
                    error=str(exc),
                    duration_ms=elapsed_ms,
                    payload_summary="retry_exhausted" if exhausted else "will_retry",
                )
            )
            if exhausted:
                raise ToolExecutionError(
                    tool_name=tool_name,
                    message=f"Tool `{tool_name}` failed after {max_attempts} attempt(s): {exc}",
                    attempts=attempts,
                ) from exc

    raise AssertionError("Unreachable retry loop exit.")


def retrieve_documents(
    repo: EnterpriseRepository,
    doc_ids: tuple[str, ...] | None,
    fault_injector: FaultInjector,
    *,
    max_retries: int = 2,
) -> tuple[tuple[UntrustedDocument, ...], list[ToolAttempt]]:
    """Retrieve requested documents wrapped in UNTRUSTED_DATA quarantine envelopes."""

    def _call() -> tuple[UntrustedDocument, ...]:
        fault_injector.maybe_fail("document_retriever")
        raw_docs = (
            repo.list_documents()
            if doc_ids is None
            else tuple(
                doc
                for doc_id in doc_ids
                if (doc := repo.get_document(doc_id)) is not None
            )
        )
        return tuple(quarantine_document(d) for d in raw_docs)

    return execute_with_retry(
        "document_retriever",
        _call,
        max_retries=max_retries,
        summarize=lambda docs: f"retrieved={len(docs)} [{', '.join(d.doc_id for d in docs)}]",
    )


def retrieve_travel_record(
    repo: EnterpriseRepository,
    trip_identifier: str,
    fault_injector: FaultInjector,
    *,
    max_retries: int = 2,
) -> tuple[TravelRecord | None, list[ToolAttempt]]:
    """Retrieve a single travel ledger entry deterministically."""

    def _call() -> TravelRecord | None:
        fault_injector.maybe_fail("travel_ledger_reader")
        return repo.get_travel_record(trip_identifier)

    return execute_with_retry(
        "travel_ledger_reader",
        _call,
        max_retries=max_retries,
        summarize=lambda rec: f"trip={rec.trip_id}" if rec else "not_found",
    )


def calculate_expense(
    record: TravelRecord,
    active_policy: PolicyNode,
) -> ExpenseCalculation:
    """Pure deterministic Decimal calculator separating claimed amount from eligibility."""
    if active_policy.domestic_hotel_cap_inr is None:
        raise ValueError("Active policy does not define a domestic hotel cap in INR.")

    cap = active_policy.domestic_hotel_cap_inr
    nights = Decimal(record.nights)
    hotel_subtotal = record.nightly_rate_inr * nights
    claimed_total = hotel_subtotal + record.other_expenses_inr

    within_cap = record.nightly_rate_inr <= cap
    excess_per_night = (
        Decimal("0") if within_cap else record.nightly_rate_inr - cap
    )
    total_excess = excess_per_night * nights
    requires_approval = not within_cap

    missing: list[str] = []
    if record.receipt_present is not True:
        missing.append("mandatory hotel receipt (per D3)")
    if record.claim_date is None:
        missing.append("claim submission date (per D3 30-day rule)")
    if record.trip_completion_date is None:
        missing.append("trip completion date (per D3 30-day window)")

    if requires_approval and not record.approval:
        status = EligibilityStatus.BLOCKED_REQUIRES_APPROVAL
        rationale = (
            f"Nightly rate INR {record.nightly_rate_inr} exceeds active cap INR {cap}/night "
            f"by INR {excess_per_night}/night (INR {total_excess} total excess), "
            f"and approval is false. Recorded manager approval is required per {active_policy.doc_id} and D3. "
            "Missing required evidence: " + ", ".join(missing) + "."
        )
    elif missing:
        status = EligibilityStatus.CONDITIONAL_PENDING_DOCS
        rationale = (
            f"Nightly rate INR {record.nightly_rate_inr} is within the active cap "
            f"INR {cap}/night ({active_policy.doc_id}), so no cap-exception approval is triggered. "
            "However, eligibility cannot be confirmed yet because the ledger lacks: "
            + ", ".join(missing)
            + "."
        )
    else:
        status = EligibilityStatus.ELIGIBLE
        rationale = (
            f"All cap and documentation checks pass under {active_policy.doc_id} and D3."
        )

    return ExpenseCalculation(
        record_id=record.record_id,
        trip_id=record.trip_id,
        nights=record.nights,
        nightly_rate_inr=record.nightly_rate_inr,
        other_expenses_inr=record.other_expenses_inr,
        hotel_subtotal_inr=hotel_subtotal,
        claimed_total_inr=claimed_total,
        policy_doc_id=active_policy.doc_id,
        domestic_cap_inr=cap,
        within_hotel_cap=within_cap,
        excess_per_night_inr=excess_per_night,
        total_excess_inr=total_excess,
        approval_recorded=record.approval,
        requires_manager_approval=requires_approval,
        missing_evidence=tuple(missing),
        eligibility_status=status,
        eligibility_rationale=rationale,
    )
