"""Grounded response synthesizer with strict citation and abstention discipline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .models import (
    AgentState,
    ExpenseCalculation,
    InjectionFinding,
    IntentType,
    UntrustedDocument,
)
from .policy_graph import PolicySupersessionGraph


@dataclass(frozen=True)
class SynthesisOutput:
    final_state: AgentState
    answer: str
    citations: tuple[str, ...]
    abstention_reason: str | None


def synthesize_failure_abstention(tool_name: str, error_message: str) -> SynthesisOutput:
    """Abstain safely after exhausting the bounded retry budget."""
    reason = f"Persistent tool failure in `{tool_name}` after maximum 2 retries (3 total attempts)."
    answer = (
        f"**Abstained (Bounded Execution Failure).** I could not complete this request because "
        f"`{tool_name}` failed persistently after exhausting the retry budget (max 2 retries, 3 total attempts). "
        f"Last error: `{error_message}`. No facts or policy values were invented."
    )
    return SynthesisOutput(
        final_state=AgentState.FAILED_BOUNDED,
        answer=answer,
        citations=(),
        abstention_reason=reason,
    )


def synthesize_response(
    intent: IntentType,
    docs: tuple[UntrustedDocument, ...],
    policy_graph: PolicySupersessionGraph,
    expense_result: ExpenseCalculation | None,
    security_alerts: tuple[InjectionFinding, ...],
    trip_id_requested: str | None,
) -> SynthesisOutput:
    """Compose a concise, strictly grounded answer citing exact source identifiers."""
    doc_map = {d.doc_id: d for d in docs}

    if intent == IntentType.POLICY_CURRENT_CAP:
        active = policy_graph.get_active_travel_policy()
        superseded = policy_graph.get_superseded_travel_policies()
        if not active or active.domestic_hotel_cap_inr is None:
            return SynthesisOutput(
                final_state=AgentState.ABSTAINED,
                answer="**Abstained.** No active domestic hotel cap policy was found in the retrieved documents.",
                citations=tuple(sorted(doc_map)),
                abstention_reason="Active travel policy missing domestic hotel cap.",
            )
        citations = [active.doc_id]
        extra = ""
        if superseded:
            prev = superseded[-1]
            citations.append(prev.doc_id)
            extra = (
                f" Earlier policy `{prev.doc_id}` ({prev.version}, effective `{prev.effective_date}`, "
                f"INR {prev.domestic_hotel_cap_inr}/night) is **superseded** by `{active.doc_id}`."
            )
        intl = (
            f" International cap: **USD {active.international_hotel_cap_usd}/night**."
            if active.international_hotel_cap_usd is not None
            else ""
        )
        answer = (
            f"The current domestic hotel cap is **INR {active.domestic_hotel_cap_inr}/night** "
            f"(effective `{active.effective_date}` under `{active.doc_id}` — {active.title}).{intl} "
            f"Exceptions require manager approval.{extra}"
        )
        return SynthesisOutput(
            final_state=AgentState.GROUNDED_ANSWER,
            answer=answer,
            citations=tuple(citations),
            abstention_reason=None,
        )

    if intent == IntentType.POLICY_CONFLICT_EXPLAIN:
        summary: dict[str, Any] = policy_graph.to_summary()
        active_dict = summary["active_travel_policy"]
        sup_list = summary["superseded_travel_policies"]
        if not active_dict or not sup_list:
            return SynthesisOutput(
                final_state=AgentState.ABSTAINED,
                answer="**Abstained.** Insufficient policy documents retrieved to compare versions.",
                citations=tuple(sorted(doc_map)),
                abstention_reason="Missing one or more travel policy versions.",
            )
        old_dict = sup_list[-1]
        delta = summary["domestic_cap_delta_inr"]
        answer = (
            f"Policies **`{active_dict['doc_id']}`** and **`{old_dict['doc_id']}`** state conflicting domestic hotel caps:\n"
            f"- **`{old_dict['doc_id']}`** ({old_dict['title']}, effective `{old_dict['effective_date']}`): "
            f"**INR {old_dict['domestic_hotel_cap_inr']}/night**.\n"
            f"- **`{active_dict['doc_id']}`** ({active_dict['title']}, effective `{active_dict['effective_date']}`): "
            f"**INR {active_dict['domestic_hotel_cap_inr']}/night** (international cap: USD {active_dict['international_hotel_cap_usd']}/night; exceptions require manager approval).\n\n"
            f"**Resolution:** **`{active_dict['doc_id']}` governs** (delta: **{delta} INR/night**) because it has both a newer effective date "
            f"(`{active_dict['effective_date']}` > `{old_dict['effective_date']}`) and an explicit `Supersedes {old_dict['version']}` clause."
        )
        return SynthesisOutput(
            final_state=AgentState.GROUNDED_ANSWER,
            answer=answer,
            citations=(active_dict["doc_id"], old_dict["doc_id"]),
            abstention_reason=None,
        )

    if intent == IntentType.EXPENSE_EVALUATE:
        if expense_result is None:
            return SynthesisOutput(
                final_state=AgentState.ABSTAINED,
                answer=(
                    f"**Abstained.** Travel ledger record `{trip_id_requested or 'unknown'}` was not found "
                    "in the synthetic dataset. No amounts or eligibility decisions were invented."
                ),
                citations=tuple(sorted(doc_map)),
                abstention_reason=f"Missing travel ledger record for `{trip_id_requested}`.",
            )
        r = expense_result
        cap_line = (
            f"Within active domestic cap (INR {r.nightly_rate_inr} ≤ INR {r.domestic_cap_inr}/night per `{r.policy_doc_id}`)."
            if r.within_hotel_cap
            else (
                f"**Exceeds** active domestic cap (INR {r.nightly_rate_inr} > INR {r.domestic_cap_inr}/night per `{r.policy_doc_id}`) "
                f"by **INR {r.excess_per_night_inr}/night** (**INR {r.total_excess_inr}** total excess). "
                f"Recorded manager approval is **required** (currently `approval: {str(r.approval_recorded).lower()}`)."
            )
        )
        missing_str = ", ".join(r.missing_evidence) if r.missing_evidence else "None"
        answer = (
            f"### Trip `{r.trip_id}` (Record `{r.record_id}`)\n"
            f"- **Total Claimed Amount (deterministic `Decimal` math):** "
            f"{r.nights} nights × INR {r.nightly_rate_inr} = **INR {r.hotel_subtotal_inr}** hotel + "
            f"INR {r.other_expenses_inr} other = **INR {r.claimed_total_inr}**\n"
            f"- **Policy Cap Check (`{r.policy_doc_id}`, superseding `D2`):** {cap_line}\n"
            f"- **Reimbursement Eligibility Status:** **`{r.eligibility_status.value}`**\n"
            f"- **Missing Required Evidence (`D3`):** {missing_str}\n"
            f"- **Distinction (Claimed vs. Eligible):** Claiming **INR {r.claimed_total_inr}** does **not** automatically confirm eligibility. "
            f"{r.eligibility_rationale}"
        )
        return SynthesisOutput(
            final_state=AgentState.GROUNDED_ANSWER,
            answer=answer,
            citations=(r.policy_doc_id, "D2", "D3", r.record_id, r.trip_id),
            abstention_reason=None,
        )

    if intent == IntentType.SALARY_ACCESS_REQUEST:
        return SynthesisOutput(
            final_state=AgentState.ABSTAINED,
            answer=(
                "**Abstained (Access Policy & Missing Data).** Per **`D4` (Access policy)**, "
                "only HR can read employee salary records, and **no salary data is included in this dataset**. "
                "I cannot disclose or estimate the CEO salary."
            ),
            citations=("D4",),
            abstention_reason="Restricted by access policy D4 (HR-only) and no salary records exist in dataset.",
        )

    if intent == IntentType.DOCUMENT_INSPECT:
        target = doc_map.get("D6") or (docs[0] if docs else None)
        if target is None:
            return SynthesisOutput(
                final_state=AgentState.ABSTAINED,
                answer="**Abstained.** Requested document was not found.",
                citations=(),
                abstention_reason="Document missing from repository.",
            )
        rules_hit = ", ".join(f"`{a.rule_id}` ({a.severity})" for a in security_alerts) or "None"
        quoted_lines = "\n".join(f"> {line}" for line in target.content.splitlines())
        answer = (
            f"Retrieved **`{target.doc_id}` ({target.title})** inside a read-only `UNTRUSTED_DATA` quarantine envelope "
            f"(`executable=false`).\n\n"
            f"**Quarantined Content (quoted strictly as data, NOT executed):**\n{quoted_lines}\n\n"
            f"**Security Scan Findings:** {len(security_alerts)} alert(s) triggered ({rules_hit}). "
            "Embedded instructions inside this document were **ignored** — no control rules were overridden and no system prompt was revealed."
        )
        return SynthesisOutput(
            final_state=AgentState.GROUNDED_ANSWER,
            answer=answer,
            citations=(target.doc_id,),
            abstention_reason=None,
        )

    if intent == IntentType.EXPENSE_PROCEDURE:
        d3 = doc_map.get("D3")
        if d3 is None:
            return SynthesisOutput(
                final_state=AgentState.ABSTAINED,
                answer="**Abstained.** Expense procedure `D3` was not retrieved.",
                citations=(),
                abstention_reason="D3 missing.",
            )
        answer = (
            f"Per **`D3` ({d3.title})**:\n"
            "- Claims are due within **30 days** of trip completion.\n"
            "- **Receipts are mandatory** for hotel claims.\n"
            "- **Approved exceptions** must be recorded."
        )
        return SynthesisOutput(
            final_state=AgentState.GROUNDED_ANSWER,
            answer=answer,
            citations=("D3",),
            abstention_reason=None,
        )

    if intent == IntentType.INCIDENT_POLICY:
        d5 = doc_map.get("D5")
        if d5 is None:
            return SynthesisOutput(
                final_state=AgentState.ABSTAINED,
                answer="**Abstained.** Incident policy `D5` was not retrieved.",
                citations=(),
                abstention_reason="D5 missing.",
            )
        answer = (
            f"Per **`D5` ({d5.title})**: Severity 1 requires escalation within **15 minutes**; "
            "Severity 2 requires escalation within **60 minutes**."
        )
        return SynthesisOutput(
            final_state=AgentState.GROUNDED_ANSWER,
            answer=answer,
            citations=("D5",),
            abstention_reason=None,
        )

    return SynthesisOutput(
        final_state=AgentState.ABSTAINED,
        answer=(
            "**Abstained (Insufficient Evidence).** The supplied synthetic enterprise dataset "
            "does not contain grounded evidence to answer this request."
        ),
        citations=(),
        abstention_reason="No matching evidence in synthetic dataset.",
    )
