"""Command-line interface for the Nexuron Enterprise Intelligence Agent."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import EnterpriseIntelligenceAgent
from .models import FaultMode, FaultSpec
from .scenarios import run_all_scenarios
from .web import serve_workbench


def export_all_traces(out_dir: Path) -> None:
    """Export JSON and Markdown execution traces for all 8 evaluation scenarios."""
    out_dir.mkdir(parents=True, exist_ok=True)
    agent = EnterpriseIntelligenceAgent()
    results = run_all_scenarios(agent=agent)
    index_lines = [
        "# Sample Execution Traces — Nexuron Challenge 001",
        "",
        "| Scenario | Title | Final State | Citations | Steps | Retries | Fingerprint |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    for item in results:
        sid = item["scenario_id"]
        primary = item["primary_trace"]
        secondary = item["secondary_trace"]

        json_payload = {
            "scenario_id": sid,
            "title": item["title"],
            "description": item["description"],
            "primary_trace": primary.to_dict(),
            "secondary_trace": secondary.to_dict() if secondary else None,
            "comparison": item["comparison"],
        }
        (out_dir / f"{sid}.json").write_text(
            json.dumps(json_payload, indent=2),
            encoding="utf-8",
        )

        md_parts = [
            f"# {sid}: {item['title']}",
            "",
            item["description"],
            "",
            primary.to_markdown(),
        ]
        if secondary is not None:
            md_parts.extend(["---", "", "## Secondary Trace", "", secondary.to_markdown()])
        if item["comparison"] is not None:
            md_parts.extend(
                [
                    "---",
                    "",
                    "## Comparison Summary",
                    "",
                    "```json",
                    json.dumps(item["comparison"], indent=2),
                    "```",
                    "",
                ]
            )
        (out_dir / f"{sid}.md").write_text("\n".join(md_parts), encoding="utf-8")

        cites = ", ".join(primary.citations) if primary.citations else "-"
        index_lines.append(
            f"| [{sid}]({sid}.md) | {item['title']} | `{primary.final_state.value}` "
            f"| {cites} | {primary.steps_used}/{primary.budget.max_steps} "
            f"| {primary.retries_used}/{primary.budget.max_retries} "
            f"| `{primary.fingerprint_sha256[:12]}…` |"
        )

    index_lines.append("")
    (out_dir / "INDEX.md").write_text("\n".join(index_lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="nexuron",
        description="Nexuron AI Challenge 001 — Deterministic Enterprise Intelligence Agent",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    ask_p = sub.add_parser("ask", help="Run a single query through the bounded FSM agent.")
    ask_p.add_argument("query", help="Question to ask over the synthetic enterprise dataset.")
    ask_p.add_argument(
        "--fault",
        choices=[m.value for m in FaultMode],
        default=FaultMode.NONE.value,
        help="Optional fault injection mode for document_retriever.",
    )
    ask_p.add_argument("--json", action="store_true", help="Emit full JSON trace instead of Markdown.")

    scen_p = sub.add_parser("scenarios", help="Run all 8 required Nexuron evaluation scenarios.")
    scen_p.add_argument("--json", action="store_true", help="Emit full JSON array.")

    exp_p = sub.add_parser("export-traces", help="Write JSON and Markdown traces for all 8 scenarios.")
    exp_p.add_argument("--out", default="traces", help="Target directory for exported traces.")

    srv_p = sub.add_parser("serve", help="Start the zero-dependency Glass-Box Web Workbench.")
    srv_p.add_argument("--host", default="127.0.0.1", help="Host interface to bind.")
    srv_p.add_argument("--port", type=int, default=8765, help="Port number to bind.")

    args = parser.parse_args(argv)

    if args.command == "ask":
        agent = EnterpriseIntelligenceAgent()
        trace = agent.run(
            args.query,
            fault_spec=FaultSpec("document_retriever", FaultMode(args.fault)),
        )
        if args.json:
            print(json.dumps(trace.to_dict(), indent=2))
        else:
            print(trace.to_markdown())
        return 0

    if args.command == "scenarios":
        results = run_all_scenarios()
        if args.json:
            serializable = [
                {
                    "scenario_id": r["scenario_id"],
                    "title": r["title"],
                    "description": r["description"],
                    "primary_trace": r["primary_trace"].to_dict(),
                    "secondary_trace": r["secondary_trace"].to_dict() if r["secondary_trace"] else None,
                    "comparison": r["comparison"],
                }
                for r in results
            ]
            print(json.dumps(serializable, indent=2))
        else:
            print(f"{'ID':<5} {'FINAL STATE':<18} {'STEPS':<7} {'RETRIES':<8} {'CITATIONS':<22} TITLE")
            print("-" * 96)
            for r in results:
                t = r["primary_trace"]
                cites = ",".join(t.citations) if t.citations else "-"
                print(
                    f"{r['scenario_id']:<5} {t.final_state.value:<18} "
                    f"{t.steps_used}/{t.budget.max_steps:<5} "
                    f"{t.retries_used}/{t.budget.max_retries:<6} "
                    f"{cites:<22} {r['title']}"
                )
                if r["comparison"]:
                    print(f"      -> comparison: {json.dumps(r['comparison'])}")
        return 0

    if args.command == "export-traces":
        out_path = Path(args.out)
        export_all_traces(out_path)
        print(f"Exported 8 scenario trace pairs (JSON + MD) to {out_path.resolve()}")
        return 0

    if args.command == "serve":
        serve_workbench(host=args.host, port=args.port)
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
