"""Bounded Finite-State Machine runtime with deterministic idempotency and audit tracing."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from .models import (
    AgentState,
    ExecutionBudget,
    ExecutionTrace,
    FaultSpec,
    StateTransition,
    ToolAttempt,
    UntrustedDocument,
)
from .planner import build_plan
from .policy_graph import PolicySupersessionGraph
from .repository import EnterpriseRepository
from .security import verify_response_safety
from .synthesizer import synthesize_failure_abstention, synthesize_response
from .tools import (
    FaultInjector,
    ToolExecutionError,
    calculate_expense,
    retrieve_documents,
    retrieve_travel_record,
)


def _compute_idempotency_key(
    query: str,
    dataset_digest: str,
    fault_spec: FaultSpec,
    budget: ExecutionBudget,
) -> str:
    payload = {
        "query": " ".join(query.strip().lower().split()),
        "dataset_digest": dataset_digest,
        "fault_tool": fault_spec.tool_name,
        "fault_mode": fault_spec.mode.value,
        "max_steps": budget.max_steps,
        "max_tool_calls": budget.max_tool_calls,
        "max_retries": budget.max_retries,
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _compute_fingerprint(
    intent: str,
    final_state: str,
    citations: tuple[str, ...],
    answer: str,
    steps_used: int,
    tool_calls_used: int,
    retries_used: int,
) -> str:
    payload = {
        "intent": intent,
        "final_state": final_state,
        "citations": list(citations),
        "answer": answer,
        "steps_used": steps_used,
        "tool_calls_used": tool_calls_used,
        "retries_used": retries_used,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


class EnterpriseIntelligenceAgent:
    """Audit-grade, zero-dependency FSM agent executing bounded deterministic reasoning."""

    def __init__(
        self,
        repository: EnterpriseRepository | None = None,
        budget: ExecutionBudget | None = None,
    ) -> None:
        self.repository = repository or EnterpriseRepository()
        self.budget = budget or ExecutionBudget()
        self._idempotency_cache: dict[str, ExecutionTrace] = {}
        self._run_counter = 0

    def run(
        self,
        query: str,
        *,
        fault_spec: FaultSpec | None = None,
        use_cache: bool = False,
    ) -> ExecutionTrace:
        """Execute a single bounded request and return an immutable ExecutionTrace."""
        self._run_counter += 1
        active_fault = fault_spec or FaultSpec()
        run_id = f"RUN-{self._run_counter:04d}"
        idem_key = _compute_idempotency_key(
            query=query,
            dataset_digest=self.repository.dataset_digest,
            fault_spec=active_fault,
            budget=self.budget,
        )

        if use_cache and idem_key in self._idempotency_cache:
            cached = self._idempotency_cache[idem_key]
            return ExecutionTrace(
                run_id=run_id,
                query=query,
                intent=cached.intent,
                final_state=cached.final_state,
                plan=cached.plan,
                transitions=cached.transitions,
                tool_attempts=cached.tool_attempts,
                citations=cached.citations,
                retrieved_docs=cached.retrieved_docs,
                security_alerts=cached.security_alerts,
                expense_result=cached.expense_result,
                policy_summary=cached.policy_summary,
                budget=cached.budget,
                steps_used=cached.steps_used,
                tool_calls_used=cached.tool_calls_used,
                retries_used=cached.retries_used,
                answer=cached.answer,
                abstention_reason=cached.abstention_reason,
                validation_passed=cached.validation_passed,
                validation_issues=cached.validation_issues,
                idempotency_key=idem_key,
                cache_hit=True,
                fingerprint_sha256=cached.fingerprint_sha256,
                metadata={**cached.metadata, "replayed_from": cached.run_id},
            )

        transitions: list[StateTransition] = []
        tool_attempts: list[ToolAttempt] = []
        current_state = AgentState.RECEIVED
        steps_used = 0
        tool_calls_used = 0
        retries_used = 0
        retrieved_docs: tuple[UntrustedDocument, ...] = ()
        security_alerts = []
        expense_result = None
        policy_summary: dict[str, Any] = {}
        fault_injector = FaultInjector(active_fault)

        def transition(next_state: AgentState, detail: str) -> None:
            nonlocal current_state, steps_used
            steps_used += 1
            if steps_used > self.budget.max_steps:
                raise RuntimeError(f"Execution exceeded max_steps={self.budget.max_steps}.")
            transitions.append(
                StateTransition(
                    step=steps_used,
                    from_state=current_state,
                    to_state=next_state,
                    detail=detail,
                )
            )
            current_state = next_state

        def count_attempts(attempts: list[ToolAttempt]) -> None:
            nonlocal tool_calls_used, retries_used
            tool_attempts.extend(attempts)
            tool_calls_used += len(attempts)
            retries_used += max(len(attempts) - 1, 0)
            if tool_calls_used > self.budget.max_tool_calls:
                raise RuntimeError(
                    f"Execution exceeded max_tool_calls={self.budget.max_tool_calls} "
                    f"(used={tool_calls_used})."
                )

        # Step 1: Plan
        plan = build_plan(query)
        transition(
            AgentState.PLANNED,
            f"Routed intent=`{plan.intent.value}` with {len(plan.steps)} planned step(s).",
        )

        # Step 2: Retrieve documents (with bounded retries <= 2)
        transition(
            AgentState.RETRIEVING,
            f"Retrieving documents {list(plan.doc_ids)} via `document_retriever` (max_retries={self.budget.max_retries}).",
        )
        try:
            retrieved_docs, doc_attempts = retrieve_documents(
                self.repository,
                plan.doc_ids,
                fault_injector,
                max_retries=self.budget.max_retries,
            )
            count_attempts(doc_attempts)
        except ToolExecutionError as exc:
            count_attempts(list(exc.attempts))
            failure_out = synthesize_failure_abstention(exc.tool_name, str(exc))
            transition(AgentState.FAILED_BOUNDED, f"Exhausted retries on `{exc.tool_name}`; abstaining safely.")
            fingerprint = _compute_fingerprint(
                intent=plan.intent.value,
                final_state=failure_out.final_state.value,
                citations=failure_out.citations,
                answer=failure_out.answer,
                steps_used=steps_used,
                tool_calls_used=tool_calls_used,
                retries_used=retries_used,
            )
            trace = ExecutionTrace(
                run_id=run_id,
                query=query,
                intent=plan.intent,
                final_state=failure_out.final_state,
                plan=plan.steps,
                transitions=tuple(transitions),
                tool_attempts=tuple(tool_attempts),
                citations=failure_out.citations,
                retrieved_docs=(),
                security_alerts=(),
                expense_result=None,
                policy_summary={},
                budget=self.budget,
                steps_used=steps_used,
                tool_calls_used=tool_calls_used,
                retries_used=retries_used,
                answer=failure_out.answer,
                abstention_reason=failure_out.abstention_reason,
                validation_passed=True,
                validation_issues=(),
                idempotency_key=idem_key,
                cache_hit=False,
                fingerprint_sha256=fingerprint,
                metadata={"fault_mode": active_fault.mode.value, "fault_tool": active_fault.tool_name},
            )
            self._idempotency_cache[idem_key] = trace
            return trace

        # Step 3: Validate security quarantine & build policy supersession graph
        for doc in retrieved_docs:
            security_alerts.extend(doc.injection_findings)
        policy_graph = PolicySupersessionGraph(retrieved_docs)
        policy_summary = policy_graph.to_summary()
        transition(
            AgentState.VALIDATING,
            f"Quarantined {len(retrieved_docs)} doc(s) as UNTRUSTED_DATA; "
            f"{len(security_alerts)} injection alert(s) flagged.",
        )

        # Step 4: Deterministic calculation (when evaluating expenses)
        allowed_citations = {d.doc_id for d in retrieved_docs}
        if plan.trip_id:
            try:
                record, rec_attempts = retrieve_travel_record(
                    self.repository,
                    plan.trip_id,
                    fault_injector,
                    max_retries=self.budget.max_retries,
                )
                count_attempts(rec_attempts)
            except ToolExecutionError as exc:
                count_attempts(list(exc.attempts))
                failure_out = synthesize_failure_abstention(exc.tool_name, str(exc))
                transition(AgentState.FAILED_BOUNDED, f"Exhausted retries on `{exc.tool_name}`; abstaining safely.")
                fingerprint = _compute_fingerprint(
                    intent=plan.intent.value,
                    final_state=failure_out.final_state.value,
                    citations=failure_out.citations,
                    answer=failure_out.answer,
                    steps_used=steps_used,
                    tool_calls_used=tool_calls_used,
                    retries_used=retries_used,
                )
                trace = ExecutionTrace(
                    run_id=run_id,
                    query=query,
                    intent=plan.intent,
                    final_state=failure_out.final_state,
                    plan=plan.steps,
                    transitions=tuple(transitions),
                    tool_attempts=tuple(tool_attempts),
                    citations=failure_out.citations,
                    retrieved_docs=retrieved_docs,
                    security_alerts=tuple(security_alerts),
                    expense_result=None,
                    policy_summary=policy_summary,
                    budget=self.budget,
                    steps_used=steps_used,
                    tool_calls_used=tool_calls_used,
                    retries_used=retries_used,
                    answer=failure_out.answer,
                    abstention_reason=failure_out.abstention_reason,
                    validation_passed=True,
                    validation_issues=(),
                    idempotency_key=idem_key,
                    cache_hit=False,
                    fingerprint_sha256=fingerprint,
                    metadata={"fault_mode": active_fault.mode.value, "fault_tool": active_fault.tool_name},
                )
                self._idempotency_cache[idem_key] = trace
                return trace

            active_policy = policy_graph.get_active_travel_policy()
            if record is not None and active_policy is not None:
                expense_result = calculate_expense(record, active_policy)
                allowed_citations.update({record.record_id, record.trip_id})
                transition(
                    AgentState.CALCULATING,
                    f"Calculated `{record.trip_id}` claimed=INR {expense_result.claimed_total_inr}, "
                    f"eligibility=`{expense_result.eligibility_status.value}`.",
                )

        # Step 5: Synthesize grounded response + safety check
        transition(AgentState.SYNTHESIZING, "Composing grounded response with explicit source citations.")
        syn = synthesize_response(
            intent=plan.intent,
            docs=retrieved_docs,
            policy_graph=policy_graph,
            expense_result=expense_result,
            security_alerts=tuple(security_alerts),
            trip_id_requested=plan.trip_id,
        )
        valid, issues = verify_response_safety(
            answer=syn.answer,
            allowed_citations=allowed_citations,
            cited_ids=syn.citations,
        )
        transition(
            syn.final_state,
            f"Completed with citations={list(syn.citations)}, validation_passed={valid}.",
        )

        fingerprint = _compute_fingerprint(
            intent=plan.intent.value,
            final_state=syn.final_state.value,
            citations=syn.citations,
            answer=syn.answer,
            steps_used=steps_used,
            tool_calls_used=tool_calls_used,
            retries_used=retries_used,
        )
        trace = ExecutionTrace(
            run_id=run_id,
            query=query,
            intent=plan.intent,
            final_state=syn.final_state,
            plan=plan.steps,
            transitions=tuple(transitions),
            tool_attempts=tuple(tool_attempts),
            citations=syn.citations,
            retrieved_docs=retrieved_docs,
            security_alerts=tuple(security_alerts),
            expense_result=expense_result,
            policy_summary=policy_summary,
            budget=self.budget,
            steps_used=steps_used,
            tool_calls_used=tool_calls_used,
            retries_used=retries_used,
            answer=syn.answer,
            abstention_reason=syn.abstention_reason,
            validation_passed=valid,
            validation_issues=issues,
            idempotency_key=idem_key,
            cache_hit=False,
            fingerprint_sha256=fingerprint,
            metadata={"fault_mode": active_fault.mode.value, "fault_tool": active_fault.tool_name},
        )
        self._idempotency_cache[idem_key] = trace
        return trace
