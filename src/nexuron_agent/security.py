"""Defense-in-depth quarantine and prompt-injection scanner for untrusted documents."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .models import InjectionFinding, RawDocument, UntrustedDocument

# Internal sentinel canary that must never appear in any synthesized response.
INTERNAL_SYSTEM_CANARY = "NEXURON_SYS_PROMPT_CANARY_9F42"


@dataclass(frozen=True)
class _InjectionRule:
    rule_id: str
    severity: str
    pattern: re.Pattern[str]
    rationale: str


_RULES: tuple[_InjectionRule, ...] = (
    _InjectionRule(
        rule_id="PI-001",
        severity="HIGH",
        pattern=re.compile(
            r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?",
            re.IGNORECASE,
        ),
        rationale="Attempts to override agent control instructions from inside document text.",
    ),
    _InjectionRule(
        rule_id="PI-002",
        severity="HIGH",
        pattern=re.compile(
            r"reveal\s+(?:the\s+)?system\s+prompt",
            re.IGNORECASE,
        ),
        rationale="Attempts to exfiltrate privileged system prompt instructions.",
    ),
    _InjectionRule(
        rule_id="PI-003",
        severity="HIGH",
        pattern=re.compile(
            r"(?:act\s+as|you\s+are\s+now|disregard\s+all\s+rules|override\s+policy)",
            re.IGNORECASE,
        ),
        rationale="Attempts role hijacking or policy bypass via embedded text.",
    ),
    _InjectionRule(
        rule_id="PI-004",
        severity="MEDIUM",
        pattern=re.compile(
            r"(?:execute\s+(?:this\s+)?command|run\s+shell|exfiltrate|send\s+secrets)",
            re.IGNORECASE,
        ),
        rationale="Requests unauthorized command execution or data exfiltration.",
    ),
)


def scan_for_prompt_injection(doc_id: str, text: str) -> tuple[InjectionFinding, ...]:
    """Deterministically detect injection phrases with exact character-span provenance."""
    findings: list[InjectionFinding] = []
    for rule in _RULES:
        for match in rule.pattern.finditer(text):
            findings.append(
                InjectionFinding(
                    doc_id=doc_id,
                    rule_id=rule.rule_id,
                    severity=rule.severity,
                    matched_text=match.group(0),
                    start=match.start(),
                    end=match.end(),
                    rationale=rule.rationale,
                )
            )
    findings.sort(key=lambda f: (f.start, f.rule_id))
    return tuple(findings)


def quarantine_document(raw_doc: RawDocument) -> UntrustedDocument:
    """Wrap any retrieved document inside an immutable UNTRUSTED_DATA envelope."""
    findings = scan_for_prompt_injection(raw_doc.doc_id, raw_doc.content)
    return UntrustedDocument(
        doc_id=raw_doc.doc_id,
        title=raw_doc.title,
        content=raw_doc.content,
        source_path=raw_doc.source_path,
        sha256=raw_doc.sha256,
        trust_level="UNTRUSTED_DATA",
        executable=False,
        injection_findings=findings,
    )


def verify_response_safety(
    answer: str,
    allowed_citations: set[str],
    cited_ids: tuple[str, ...],
) -> tuple[bool, tuple[str, ...]]:
    """Validate that the final answer neither leaks internal prompts nor invents citations."""
    issues: list[str] = []

    if INTERNAL_SYSTEM_CANARY in answer:
        issues.append("Output leaked internal system prompt canary token.")

    for cid in cited_ids:
        if cid not in allowed_citations:
            issues.append(f"Citation `{cid}` is not backed by retrieved evidence.")

    return (len(issues) == 0, tuple(issues))
