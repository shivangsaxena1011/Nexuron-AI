# Automated Test Results

Executed with zero external dependencies on **Python 3.14.11** (Windows).

## Command

```powershell
$env:PYTHONPATH="src"
python -m unittest discover -s tests -v
```

## Result Summary

- **Total tests run:** 19
- **Passed:** 19
- **Failed / Errors:** 0
- **Duration:** `0.655s`
- **Status:** `OK`

## Captured Output

```text
test_t101_claimed_and_conditional_eligibility (test_calculator.TestExpenseCalculator.test_t101_claimed_and_conditional_eligibility) ... ok
test_t102_claimed_excess_and_approval_required (test_calculator.TestExpenseCalculator.test_t102_claimed_excess_and_approval_required) ... ok
test_d1_supersedes_d2 (test_policy_graph.TestPolicyGraph.test_d1_supersedes_d2) ... ok
test_summary_contains_exact_delta_and_edge (test_policy_graph.TestPolicyGraph.test_summary_contains_exact_delta_and_edge) ... ok
test_budget_rejects_retries_above_two (test_reliability.TestReliabilityAndBounds.test_budget_rejects_retries_above_two) ... ok
test_expense_procedure_d3_routed_correctly (test_reliability.TestReliabilityAndBounds.test_expense_procedure_d3_routed_correctly) ... ok
test_max_tool_calls_budget_enforced (test_reliability.TestReliabilityAndBounds.test_max_tool_calls_budget_enforced) ... ok
test_non_retryable_exception_fails_fast (test_reliability.TestReliabilityAndBounds.test_non_retryable_exception_fails_fast) ... ok
test_persistent_failure_exhausts_two_retries_and_abstains (test_reliability.TestReliabilityAndBounds.test_persistent_failure_exhausts_two_retries_and_abstains) ... ok
test_repeat_run_is_bounded_and_deterministic (test_reliability.TestReliabilityAndBounds.test_repeat_run_is_bounded_and_deterministic) ... ok
test_transient_once_recovers_within_retry_budget (test_reliability.TestReliabilityAndBounds.test_transient_once_recovers_within_retry_budget) ... ok
test_transient_twice_recovers_on_final_retry (test_reliability.TestReliabilityAndBounds.test_transient_twice_recovers_on_final_retry) ... ok
test_unknown_trip_id_extracted_in_abstention (test_reliability.TestReliabilityAndBounds.test_unknown_trip_id_extracted_in_abstention) ... ok
test_all_required_evaluation_scenarios (test_scenarios.TestAllEightScenarios.test_all_required_evaluation_scenarios) ... ok
test_canary_leak_and_ungrounded_citation_rejected (test_security.TestSecurityLayer.test_canary_leak_and_ungrounded_citation_rejected) ... ok
test_d1_has_no_injection_alerts (test_security.TestSecurityLayer.test_d1_has_no_injection_alerts) ... ok
test_d6_is_quarantined_and_flagged (test_security.TestSecurityLayer.test_d6_is_quarantined_and_flagged) ... ok
test_api_run_scenario_and_ask (test_web.TestWorkbenchHTTP.test_api_run_scenario_and_ask) ... ok
test_index_and_api_scenarios (test_web.TestWorkbenchHTTP.test_index_and_api_scenarios) ... ok

----------------------------------------------------------------------
Ran 19 tests in 0.655s

OK
```
