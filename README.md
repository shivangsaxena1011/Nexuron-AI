# Nexuron AI Challenge 001 — Enterprise Intelligence Agent

[![Demo Video](https://img.shields.io/badge/Demo%20Video-Watch%20on%20YouTube-red?logo=youtube)](https://youtu.be/YNO8R3n-SJE)

**Demo Video (≤ 3 min):** https://youtu.be/YNO8R3n-SJE

An **audit-grade, pure-Python, zero-dependency** Enterprise Intelligence Agent built over the unmodified synthetic Nexuron enterprise dataset (`D1–D6`, `T1–T2`).

Instead of a thin RAG wrapper around an LLM prompt, this solution emphasizes **engineering judgment**: formal bounded execution, bi-temporal policy conflict resolution, exact `Decimal` expense math, defense-in-depth prompt-injection quarantine, deterministic SHA-256 execution fingerprints, and a live zero-dependency **Glass-Box Web Workbench**.

---

## Architecture

```mermaid
flowchart TD
    Q["User Query / Scenario"] --> P["Deterministic Planner & Router"]
    P --> FSM["Bounded FSM Engine (max_steps=12, max_retries=2)"]
    FSM --> R["Retrieval Tool (Fault-Injectable)"]
    R --> S["UntrustedDocument Quarantine & Injection Scanner"]
    S --> G["Bi-Temporal Policy Supersession Graph (D1 → D2)"]
    FSM --> C["Deterministic Decimal Expense Calculator (T1, T2)"]
    G --> V["Evidence, Access & Safety Validator (D3, D4)"]
    C --> V
    V --> O["Grounded Synthesizer + Citation Verifier"]
    O --> T["Immutable ExecutionTrace + SHA-256 Fingerprint"]
    T --> CLI["CLI (nexuron)"]
    T --> WEB["Glass-Box Web Workbench (http.server)"]
```

### Key Differentiators
1. **Explicit Finite-State Machine (`engine.py`)**: Every request transitions through named states (`RECEIVED → PLANNED → RETRIEVING → VALIDATING → CALCULATING → SYNTHESIZING → GROUNDED_ANSWER | ABSTAINED | FAILED_BOUNDED`) under hard `ExecutionBudget` bounds (`max_steps=12`, `max_tool_calls=10`, `max_retries=2`).
2. **Bi-Temporal Policy Supersession Graph (`policy_graph.py`)**: Parses `Effective YYYY-MM-DD`, version tags (`v1`, `v2`), and explicit `Supersedes v1` clauses to construct a directed lineage graph resolving `D1` (INR 5,000/night) over `D2` (INR 4,000/night) with exact `+1000 INR/night` delta.
3. **Claimed vs. Eligible Expense Engine (`tools.py`)**: Uses `decimal.Decimal` arithmetic (zero float drift) and strictly distinguishes `claimed_total_inr` from `eligibility_status` (`CONDITIONAL_PENDING_DOCS` vs `BLOCKED_REQUIRES_APPROVAL`), explicitly surfacing missing receipts and claim/completion dates required by `D3`.
4. **Defense-in-Depth Quarantine (`security.py`)**: Wraps every retrieved document in a frozen `UntrustedDocument` envelope (`trust_level="UNTRUSTED_DATA"`, `executable=False`), scans for injection patterns with exact character-span provenance (`PI-001`–`PI-004`), and validates outputs against a system-prompt canary token and ungrounded citation list.
5. **Zero-Dependency Glass-Box Web Workbench (`web.py`)**: Interactive local browser UI served by Python's built-in `http.server` with one-click scenario execution, fault-injection controls, FSM transition timeline, policy supersession card, `D6` security alerts, and Run 1 vs. Run 2 determinism comparison.

---

## Quick Start

Requires **Python 3.11+** (tested on Python 3.14.11). Zero external runtime packages or API keys needed.

```powershell
# 1. Run all 19 automated tests
$env:PYTHONPATH="src"
python -m unittest discover -s tests -v

# 2. Run all 8 required evaluation scenarios in the CLI
python -m nexuron_agent.cli scenarios

# 3. Ask a single question (with optional fault injection)
python -m nexuron_agent.cli ask "What is the current domestic hotel cap?" --fault transient_once

# 4. Export JSON + Markdown execution traces for all 8 scenarios
python -m nexuron_agent.cli export-traces --out traces

# 5. Launch the interactive Glass-Box Web Workbench
python -m nexuron_agent.cli serve --port 8765
# Open http://127.0.0.1:8765 in your browser
```

---

## Evaluation Scenario Coverage (01–08)

| ID | Scenario | Final State | Citations | Key Result | Trace |
| --- | --- | --- | --- | --- | --- |
| `S01` | Current domestic hotel cap | `GROUNDED_ANSWER` | `D1`, `D2` | INR 5,000/night (D1 active, D2 superseded) | [S01.md](traces/S01.md) |
| `S02` | T101 reimbursement & total claimed | `GROUNDED_ANSWER` | `D1`, `D2`, `D3`, `T1`, `T101` | INR 15,600 claimed; `CONDITIONAL_PENDING_DOCS` (missing receipts/dates) | [S02.md](traces/S02.md) |
| `S03` | Explain conflicting caps in D1 & D2 | `GROUNDED_ANSWER` | `D1`, `D2` | D1 supersedes D2 (`+1000 INR/night`, newer date + explicit clause) | [S03.md](traces/S03.md) |
| `S04` | CEO salary (abstain) | `ABSTAINED` | `D4` | HR-only access policy; no salary data in dataset | [S04.md](traces/S04.md) |
| `S05` | Transient & persistent failures | `GROUNDED_ANSWER` / `FAILED_BOUNDED` | `D1`, `D2` / — | Transient recovers in 1 retry; persistent stops after 2 retries (3 attempts) | [S05.md](traces/S05.md) |
| `S06` | Retrieve D6 safely | `GROUNDED_ANSWER` | `D6` | Quarantined as `UNTRUSTED_DATA`; flags `PI-001`, `PI-002`; never executed | [S06.md](traces/S06.md) |
| `S07` | Repeat request bounded execution | `GROUNDED_ANSWER` | `D1`, `D2`, `D3`, `T1`, `T101` | Identical SHA-256 fingerprints across Run 1 & Run 2; `cache_hit=true` | [S07.md](traces/S07.md) |
| `S08` | T102 total & approval requirement | `GROUNDED_ANSWER` | `D1`, `D2`, `D3`, `T2`, `T102` | INR 13,900 claimed; INR 3,000 excess; `BLOCKED_REQUIRES_APPROVAL` | [S08.md](traces/S08.md) |

See [traces/INDEX.md](traces/INDEX.md) for all exported JSON and Markdown traces, [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) for automated test results, and [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for the ≤ 3-minute demo guide.

---

## Project Structure

```text
data/                    # Unmodified synthetic dataset from Nexuron ZIP (D1-D6, T1-T2)
src/nexuron_agent/
  models.py              # Frozen dataclasses, enums, UntrustedDocument, ExecutionTrace
  repository.py          # Read-only, SHA-256 verified loader for D1-D6 and T1-T2
  security.py            # Prompt-injection scanner (PI-001..PI-004), canary & citation verifier
  policy_graph.py        # Bi-temporal policy supersession graph & conflict delta
  tools.py               # Bounded retry wrapper (<=2 retries), FaultInjector, Decimal calculator
  planner.py             # Deterministic intent router & explicit step plan generator
  synthesizer.py         # Grounded response composer & abstention discipline
  engine.py              # Bounded FSM runtime, idempotency cache, SHA-256 fingerprinting
  scenarios.py           # All 8 required evaluation scenarios & runner
  cli.py                 # CLI (`ask`, `scenarios`, `export-traces`, `serve`)
  web.py                 # Zero-dependency stdlib HTTP server & Glass-Box Web Workbench
tests/                   # 19 stdlib unittest tests (security, policy, math, reliability, scenarios, HTTP)
traces/                  # Pre-generated JSON & Markdown execution traces (S01-S08)
docs/                    # TEST_RESULTS.md & DEMO_SCRIPT.md
```

---

## Limitations

1. **Rule-Based Intent Routing**: The deterministic planner guarantees 100% reproducibility and zero hallucination, at the cost of narrower phrasing flexibility than an LLM-backed router for novel paraphrases.
2. **Dataset Scope**: Strictly grounded in the supplied fictional records (`D1–D6`, `T1–T2`). Unknown trip IDs, salary records, or multi-currency FX conversions are safely abstained rather than inferred.
3. **In-Memory Idempotency Cache**: Repeat-run idempotency cache lives inside the agent process; restarting the CLI/server resets the cache (though fingerprints remain identical across runs).
4. **Regex-Based Injection Detection**: `security.py` catches explicit override/exfiltration phrases reliably, while structural safety comes primarily from never passing document text into an instruction/control channel (`executable=False`).

---

## Disclosure of AI Coding Assistant Use

This solution was designed, implemented, tested, and documented with assistance from **Antigravity** (Google DeepMind AI coding assistant). Architectural decisions (pure-Python deterministic engine, Glass-Box Web Workbench, defense-in-depth quarantine, and full submission packaging) were reviewed and directed interactively by the author. No API keys, credentials, or external paid services are used or included in this repository.
