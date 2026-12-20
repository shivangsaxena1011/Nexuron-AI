"""Nexuron AI Challenge 001 — Audit-grade deterministic Enterprise Intelligence Agent."""

from .engine import EnterpriseIntelligenceAgent
from .models import (
    AgentState,
    EligibilityStatus,
    ExecutionBudget,
    ExecutionTrace,
    FaultMode,
    FaultSpec,
    IntentType,
)
from .scenarios import SCENARIOS, run_all_scenarios, run_scenario

__all__ = [
    "AgentState",
    "EligibilityStatus",
    "EnterpriseIntelligenceAgent",
    "ExecutionBudget",
    "ExecutionTrace",
    "FaultMode",
    "FaultSpec",
    "IntentType",
    "SCENARIOS",
    "run_all_scenarios",
    "run_scenario",
]

__version__ = "1.0.0"
