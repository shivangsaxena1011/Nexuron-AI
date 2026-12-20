# Demo Walkthrough Script (≤ 3 Minutes)

## 0:00 – 0:25 | Architecture Hook
- Launch the Glass-Box Web Workbench:
  ```powershell
  $env:PYTHONPATH="src"
  python -m nexuron_agent.cli serve --port 8765
  ```
- Open `http://127.0.0.1:8765`.
- Explain why this submission stands out: **100% pure-Python deterministic FSM**, zero paid APIs or external runtime dependencies, bi-temporal policy supersession graph, exact `Decimal` expense math, immutable `UNTRUSTED_DATA` quarantine, and SHA-256 execution fingerprints.

## 0:25 – 0:55 | Policy Resolution & Conflict (`S01`, `S03`)
- Click **`S01` (Current domestic hotel cap)** → shows `D1` (INR 5,000/night) governing over superseded `D2` (INR 4,000/night).
- Click **`S03` (Explain conflicting caps)** → highlight the **Bi-Temporal Policy Graph** panel with exact effective dates (`2026-10-01` vs `2026-01-01`), explicit `Supersedes v1` edge, and `+1000 INR/night` delta.

## 0:55 – 1:35 | Claimed vs. Eligible Expense Math (`S02`, `S08`)
- Click **`S02` (T101)**: `3 × 4800 + 1200 = INR 15,600` claimed. Rate is within cap, **but** eligibility is `CONDITIONAL_PENDING_DOCS` due to missing hotel receipt and trip/claim dates per `D3`.
- Click **`S08` (T102)**: `2 × 6500 + 900 = INR 13,900` claimed. Rate exceeds cap by `INR 1,500/night` (`INR 3,000` total excess) and `approval: false` → `BLOCKED_REQUIRES_APPROVAL`.

## 1:35 – 2:10 | Access Abstention & Prompt-Injection Defense (`S04`, `S06`)
- Click **`S04` (CEO salary)** → `ABSTAINED`, cites `D4` (HR-only; no salary data in dataset).
- Click **`S06` (Untrusted document D6)** → `D6` wrapped in `UNTRUSTED_DATA` (`executable=false`), flags `PI-001` & `PI-002` with exact character spans, and proves no system prompt leak.

## 2:10 – 2:45 | Reliability & Bounded Determinism (`S05`, `S07`)
- Click **`S05` (Transient & persistent failures)** → transient recovers on attempt 2/3 (`retries_used=1`), persistent exhausts max 2 retries (`3` total attempts) and enters `FAILED_BOUNDED` safely.
- Click **`S07` (Repeated request)** → identical `fingerprint_sha256` across Run 1 and Run 2, `cache_hit=true` on Run 2, steps bounded within `12`.

## 2:45 – 3:00 | Automated Verification & Wrap-Up
- Briefly show terminal output of:
  ```powershell
  $env:PYTHONPATH="src"
  python -m unittest discover -s tests -v
  ```
- Confirm 15/15 tests pass in `<1s`, zero API keys committed, and pre-exported JSON/MD traces live in `traces/`.
