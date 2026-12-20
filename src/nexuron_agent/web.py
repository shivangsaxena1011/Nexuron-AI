"""Zero-dependency HTTP server and Glass-Box Web Workbench UI."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from .engine import EnterpriseIntelligenceAgent
from .models import FaultMode, FaultSpec
from .scenarios import SCENARIOS, run_scenario

_WORKBENCH_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Nexuron AI — Glass-Box Enterprise Intelligence Agent</title>
  <style>
    :root {
      --bg: #0b1120;
      --surface: #111827;
      --surface-2: #1a2335;
      --border: #263248;
      --text: #e5ecf6;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --ok: #34d399;
      --warn: #fbbf24;
      --bad: #f87171;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; font-family: var(--sans); background: var(--bg); color: var(--text);
      line-height: 1.5;
    }
    header {
      padding: 18px 24px; border-bottom: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center;
      background: linear-gradient(90deg, #0b1120, #132038);
    }
    header h1 { margin: 0; font-size: 18px; letter-spacing: 0.3px; }
    header .badge {
      font-family: var(--mono); font-size: 11px; color: var(--accent);
      border: 1px solid rgba(56,189,248,0.4); padding: 4px 10px; border-radius: 999px;
      background: rgba(56,189,248,0.08);
    }
    .layout {
      display: grid; grid-template-columns: 320px 1fr; min-height: calc(100vh - 64px);
    }
    aside {
      border-right: 1px solid var(--border); padding: 16px; background: var(--surface);
      display: flex; flex-direction: column; gap: 10px;
    }
    aside h2 { margin: 4px 0; font-size: 12px; text-transform: uppercase; color: var(--muted); letter-spacing: 0.8px; }
    .scenario-btn {
      width: 100%; text-align: left; background: var(--surface-2); color: var(--text);
      border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px;
      cursor: pointer; transition: border-color 0.15s, transform 0.1s;
    }
    .scenario-btn:hover { border-color: var(--accent); transform: translateY(-1px); }
    .scenario-btn.active { border-color: var(--accent); background: rgba(56,189,248,0.12); }
    .scenario-btn .sid { font-family: var(--mono); color: var(--accent); font-size: 11px; font-weight: 700; }
    .scenario-btn .stitle { display: block; font-size: 13px; margin-top: 2px; font-weight: 600; }
    main { padding: 20px 24px; display: flex; flex-direction: column; gap: 16px; overflow-x: auto; }
    .controls {
      display: flex; gap: 10px; flex-wrap: wrap; align-items: center;
      background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 12px;
    }
    .controls input {
      flex: 1; min-width: 240px; padding: 10px 12px; border-radius: 6px;
      border: 1px solid var(--border); background: var(--bg); color: var(--text); font-size: 14px;
    }
    .controls select, .controls button {
      padding: 10px 14px; border-radius: 6px; border: 1px solid var(--border);
      background: var(--surface-2); color: var(--text); cursor: pointer; font-size: 13px;
    }
    .controls button.primary {
      background: var(--accent); color: #06131f; border: none; font-weight: 700;
    }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 14px; }
    .card {
      background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 16px;
    }
    .card h3 {
      margin: 0 0 10px 0; font-size: 13px; text-transform: uppercase;
      color: var(--muted); letter-spacing: 0.7px;
    }
    .pill {
      display: inline-block; padding: 3px 9px; border-radius: 999px;
      font-family: var(--mono); font-size: 11px; font-weight: 700; margin-right: 6px;
    }
    .pill.ok { background: rgba(52,211,153,0.15); color: var(--ok); border: 1px solid rgba(52,211,153,0.35); }
    .pill.warn { background: rgba(251,191,36,0.15); color: var(--warn); border: 1px solid rgba(251,191,36,0.35); }
    .pill.bad { background: rgba(248,113,113,0.15); color: var(--bad); border: 1px solid rgba(248,113,113,0.35); }
    .pill.info { background: rgba(56,189,248,0.15); color: var(--accent); border: 1px solid rgba(56,189,248,0.35); }
    .answer { font-size: 14px; line-height: 1.65; }
    .answer h4 { margin: 0 0 8px 0; font-size: 15px; color: var(--accent); }
    .answer ul { margin: 6px 0; padding-left: 20px; }
    .answer li { margin: 4px 0; }
    .answer p { margin: 6px 0; }
    .answer code {
      font-family: var(--mono); font-size: 12.5px; background: var(--surface-2);
      border: 1px solid var(--border); border-radius: 4px; padding: 1px 5px; color: #bae6fd;
    }
    .answer blockquote {
      margin: 6px 0; padding: 8px 12px; border-left: 3px solid var(--bad);
      background: rgba(248,113,113,0.08); border-radius: 0 6px 6px 0;
      font-family: var(--mono); font-size: 12.5px; color: #fecaca;
    }
    .mono { font-family: var(--mono); font-size: 12px; }
    .metric-row { display: flex; gap: 14px; flex-wrap: wrap; margin-top: 8px; }
    .metric {
      background: var(--surface-2); border: 1px solid var(--border); border-radius: 8px;
      padding: 8px 12px; min-width: 110px;
    }
    .metric .label { font-size: 11px; color: var(--muted); }
    .metric .val { font-family: var(--mono); font-size: 15px; font-weight: 700; color: var(--text); }
    table { width: 100%; border-collapse: collapse; font-size: 12px; }
    th, td { text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-weight: 600; }
    .alert-box {
      background: rgba(248,113,113,0.1); border: 1px solid rgba(248,113,113,0.4);
      border-radius: 8px; padding: 10px 12px; margin-top: 8px; font-size: 12px;
    }
    .diff-box {
      background: rgba(56,189,248,0.08); border: 1px solid rgba(56,189,248,0.3);
      border-radius: 8px; padding: 12px; font-family: var(--mono); font-size: 12px;
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>NEXURON AI · Glass-Box Enterprise Intelligence Agent</h1>
      <div style="font-size:12px;color:var(--muted);">Challenge 001 · Pure-Python Deterministic FSM · Zero External Dependencies</div>
    </div>
    <span class="badge">BOUNDED · AUDIT-GRADE · UNTRUSTED_DATA SAFE</span>
  </header>
  <div class="layout">
    <aside>
      <h2>Evaluation Scenarios (01–08)</h2>
      <div id="scenario-list"></div>
    </aside>
    <main>
      <div class="controls">
        <input id="query-input" type="text" placeholder="Ask a question over D1–D6 or T101/T102..." />
        <select id="fault-select" title="Fault injection mode">
          <option value="none">Fault: None</option>
          <option value="transient_once">Fault: Transient (1 fail)</option>
          <option value="transient_twice">Fault: Transient (2 fails)</option>
          <option value="persistent">Fault: Persistent (exhaust 2 retries)</option>
        </select>
        <button class="primary" onclick="runCustom()">Run Query</button>
      </div>
      <div id="output">
        <div class="card"><h3>Ready</h3>Select any scenario on the left or submit a custom query above to inspect the live FSM execution trace, bi-temporal policy supersession graph, security quarantine alerts, and bounded retry telemetry.</div>
      </div>
    </main>
  </div>
  <script>
    function esc(s) {
      return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }
    function fmtInline(escapedLine) {
      return escapedLine
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    }
    function renderMarkdownSafe(raw) {
      const lines = esc(raw).split('\n');
      let out = [];
      let inList = false;
      for (const line of lines) {
        if (line.startsWith('### ')) {
          if (inList) { out.push('</ul>'); inList = false; }
          out.push(`<h4>${fmtInline(line.slice(4))}</h4>`);
        } else if (line.startsWith('- ')) {
          if (!inList) { out.push('<ul>'); inList = true; }
          out.push(`<li>${fmtInline(line.slice(2))}</li>`);
        } else if (line.startsWith('&gt; ')) {
          if (inList) { out.push('</ul>'); inList = false; }
          out.push(`<blockquote>${fmtInline(line.slice(5))}</blockquote>`);
        } else if (line.trim() === '') {
          if (inList) { out.push('</ul>'); inList = false; }
        } else {
          if (inList) { out.push('</ul>'); inList = false; }
          out.push(`<p>${fmtInline(line)}</p>`);
        }
      }
      if (inList) out.push('</ul>');
      return out.join('');
    }
    function statePill(state) {
      const cls = state === 'GROUNDED_ANSWER' ? 'ok' : (state === 'ABSTAINED' ? 'warn' : 'bad');
      return `<span class="pill ${cls}">${esc(state)}</span>`;
    }
    function renderTraceCard(title, trace) {
      const cites = (trace.citations || []).map(c => `<span class="pill info">${esc(c)}</span>`).join('') || '<span class="mono" style="color:var(--muted)">none</span>';
      const transitions = (trace.transitions || []).map(t =>
        `<tr><td class="mono">${t.step}</td><td class="mono">${esc(t.from_state)} → ${esc(t.to_state)}</td><td>${esc(t.detail)}</td></tr>`
      ).join('');
      const attempts = (trace.tool_attempts || []).map(a =>
        `<tr><td class="mono">${esc(a.tool_name)}</td><td class="mono">${a.attempt_number}/${a.max_attempts}</td><td><span class="pill ${a.status==='SUCCESS'?'ok':(a.status==='RETRYABLE_ERROR'?'warn':'bad')}">${esc(a.status)}</span></td><td class="mono">${esc(a.error || a.payload_summary)}</td></tr>`
      ).join('');
      const alerts = (trace.security_alerts || []).map(al =>
        `<div class="alert-box"><strong>[${esc(al.severity)}] ${esc(al.rule_id)}</strong> in <code>${esc(al.doc_id)}</code> (chars ${al.start}–${al.end}): <code>${esc(al.matched_text)}</code><br/>${esc(al.rationale)}</div>`
      ).join('');
      const pol = trace.policy_summary && trace.policy_summary.active_travel_policy
        ? `<div class="card"><h3>Bi-Temporal Policy Graph</h3>
            <div><strong>Active:</strong> <span class="pill ok">${esc(trace.policy_summary.active_travel_policy.doc_id)}</span> INR ${esc(trace.policy_summary.active_travel_policy.domestic_hotel_cap_inr)}/night (effective ${esc(trace.policy_summary.active_travel_policy.effective_date)})</div>
            ${(trace.policy_summary.superseded_travel_policies||[]).map(s => `<div style="margin-top:6px;"><strong>Superseded:</strong> <span class="pill warn">${esc(s.doc_id)}</span> INR ${esc(s.domestic_hotel_cap_inr)}/night (effective ${esc(s.effective_date)})</div>`).join('')}
            ${trace.policy_summary.domestic_cap_delta_inr ? `<div class="mono" style="margin-top:8px;color:var(--accent);">Delta: ${esc(trace.policy_summary.domestic_cap_delta_inr)} INR/night</div>` : ''}
          </div>` : '';
      const exp = trace.expense_result
        ? `<div class="card"><h3>Deterministic Expense Calculation</h3>
            <div class="metric-row">
              <div class="metric"><div class="label">Claimed Total</div><div class="val">INR ${esc(trace.expense_result.claimed_total_inr)}</div></div>
              <div class="metric"><div class="label">Hotel Cap</div><div class="val">INR ${esc(trace.expense_result.domestic_cap_inr)}</div></div>
              <div class="metric"><div class="label">Total Excess</div><div class="val">INR ${esc(trace.expense_result.total_excess_inr)}</div></div>
            </div>
            <div style="margin-top:10px;"><span class="pill ${trace.expense_result.eligibility_status==='ELIGIBLE'?'ok':(trace.expense_result.eligibility_status==='BLOCKED_REQUIRES_APPROVAL'?'bad':'warn')}">${esc(trace.expense_result.eligibility_status)}</span></div>
          </div>` : '';
      return `
        <div class="card">
          <h3>${esc(title)} · ${statePill(trace.final_state)} <span class="pill info">${esc(trace.intent)}</span></h3>
          <div class="answer">${renderMarkdownSafe(trace.answer)}</div>
          <div style="margin-top:12px;"><strong>Citations:</strong> ${cites}</div>
          <div class="metric-row">
            <div class="metric"><div class="label">Steps</div><div class="val">${trace.budget_used.steps_used}/${trace.budget.max_steps}</div></div>
            <div class="metric"><div class="label">Tool Calls</div><div class="val">${trace.budget_used.tool_calls_used}/${trace.budget.max_tool_calls}</div></div>
            <div class="metric"><div class="label">Retries</div><div class="val">${trace.budget_used.retries_used}/${trace.budget.max_retries}</div></div>
            <div class="metric"><div class="label">Cache Hit</div><div class="val">${trace.cache_hit}</div></div>
          </div>
          <div class="mono" style="margin-top:10px;color:var(--muted);">Fingerprint: ${esc(trace.fingerprint_sha256)}</div>
          ${alerts}
        </div>
        <div class="grid">${pol}${exp}</div>
        <div class="grid">
          <div class="card"><h3>FSM State Transitions</h3><table><tr><th>#</th><th>Transition</th><th>Detail</th></tr>${transitions}</table></div>
          <div class="card"><h3>Tool Attempts (Bounded Retries ≤ 2)</h3><table><tr><th>Tool</th><th>Attempt</th><th>Status</th><th>Info</th></tr>${attempts || '<tr><td colspan="4">None</td></tr>'}</table></div>
        </div>
      `;
    }
    async function loadScenarios() {
      const res = await fetch('/api/scenarios');
      const items = await res.json();
      const box = document.getElementById('scenario-list');
      box.innerHTML = items.map(s => `
        <button class="scenario-btn" id="btn-${s.scenario_id}" onclick="runScenario('${s.scenario_id}')">
          <span class="sid">${esc(s.scenario_id)}</span>
          <span class="stitle">${esc(s.title)}</span>
        </button>
      `).join('');
    }
    async function runScenario(id) {
      document.querySelectorAll('.scenario-btn').forEach(b => b.classList.remove('active'));
      const btn = document.getElementById('btn-' + id);
      if (btn) btn.classList.add('active');
      const res = await fetch('/api/run_scenario', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({scenario_id: id})
      });
      const data = await res.json();
      document.getElementById('query-input').value = data.primary_trace.query;
      let html = '';
      if (data.comparison) {
        html += `<div class="card"><h3>Comparison Summary (${esc(data.comparison.kind)})</h3><div class="diff-box">${esc(JSON.stringify(data.comparison, null, 2))}</div></div>`;
      }
      html += renderTraceCard(`${data.scenario_id} · Primary Trace`, data.primary_trace);
      if (data.secondary_trace) {
        html += renderTraceCard(`${data.scenario_id} · Secondary Trace`, data.secondary_trace);
      }
      document.getElementById('output').innerHTML = html;
    }
    async function runCustom() {
      const query = document.getElementById('query-input').value.trim();
      const fault_mode = document.getElementById('fault-select').value;
      if (!query) return;
      const res = await fetch('/api/ask', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({query, fault_mode})
      });
      const trace = await res.json();
      document.getElementById('output').innerHTML = renderTraceCard('Custom Query Trace', trace);
    }
    loadScenarios();
  </script>
</body>
</html>
"""


def _make_handler(agent: EnterpriseIntelligenceAgent) -> type[BaseHTTPRequestHandler]:
    class WorkbenchHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return  # Keep server output clean

        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/":
                body = _WORKBENCH_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if parsed.path == "/api/scenarios":
                self._send_json(
                    200,
                    [
                        {
                            "scenario_id": s.scenario_id,
                            "title": s.title,
                            "query": s.query,
                            "description": s.description,
                        }
                        for s in SCENARIOS
                    ],
                )
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            raw_len = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_len)
            except ValueError:
                self._send_json(400, {"error": "Invalid Content-Length header"})
                return
            if length < 0 or length > 1_048_576:
                self._send_json(400, {"error": "Request body size out of bounds"})
                return
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json(400, {"error": "Invalid JSON body"})
                return

            if parsed.path == "/api/ask":
                query = str(data.get("query", "")).strip()
                if not query:
                    self._send_json(400, {"error": "Missing `query` field"})
                    return
                fault_raw = str(data.get("fault_mode", FaultMode.NONE.value))
                try:
                    fault_mode = FaultMode(fault_raw)
                except ValueError:
                    self._send_json(400, {"error": f"Unknown fault_mode: {fault_raw}"})
                    return
                trace = agent.run(
                    query,
                    fault_spec=FaultSpec("document_retriever", fault_mode),
                )
                self._send_json(200, trace.to_dict())
                return

            if parsed.path == "/api/run_scenario":
                sid = str(data.get("scenario_id", "")).strip()
                try:
                    result = run_scenario(sid, agent=agent)
                except ValueError as exc:
                    self._send_json(404, {"error": str(exc)})
                    return
                self._send_json(
                    200,
                    {
                        "scenario_id": result["scenario_id"],
                        "title": result["title"],
                        "description": result["description"],
                        "primary_trace": result["primary_trace"].to_dict(),
                        "secondary_trace": (
                            result["secondary_trace"].to_dict()
                            if result["secondary_trace"]
                            else None
                        ),
                        "comparison": result["comparison"],
                    },
                )
                return

            self._send_json(404, {"error": "Not found"})

    return WorkbenchHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    agent: EnterpriseIntelligenceAgent | None = None,
) -> ThreadingHTTPServer:
    runtime = agent or EnterpriseIntelligenceAgent()
    return ThreadingHTTPServer((host, port), _make_handler(runtime))


def serve_workbench(host: str = "127.0.0.1", port: int = 8765) -> None:
    server = create_server(host=host, port=port)
    print(f"Nexuron Glass-Box Workbench running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Workbench server.")
    finally:
        server.server_close()
