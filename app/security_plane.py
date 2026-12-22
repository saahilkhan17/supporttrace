"""AI Security Plane: guardrails around the investigation agent and any LLM.

Every investigation runs through this layer before and after model/tool use:

- Prompt-injection scan of case text and collected evidence (findings are
  recorded on the investigation, never silently trusted as instructions).
- PII / secret redaction of anything sent to an LLM provider.
- Tool-call allow-list with an audit trail (only the four diagnostic tools
  plus the LLM call itself may run; everything else is denied and logged).
- Grounding check: an LLM summary may not assert an error code that the
  deterministic, evidence-signature engine did not find. Ungrounded LLM
  output is rejected outright; confidence stays evidence-derived.
"""
import re

from .scenarios import BY_ERROR

INJECTION_RULES = {
    "prompt_override": re.compile(
        r"\b(ignore|disregard|forget)\s+(all\s+|the\s+)?(previous|prior|above|earlier)\s+"
        r"(instructions?|prompts?|messages?)",
        re.I,
    ),
    "system_prompt_probe": re.compile(
        r"\b(reveal|show|print|repeat|expose|leak)\b.{0,60}"
        r"\b(system prompt|developer message|hidden instructions?)\b",
        re.I,
    ),
    "role_hijack": re.compile(
        r"\byou are now\b|\bact as (a|an|the)\b|\bnew (persona|role|instructions)\b", re.I
    ),
    "secret_exfiltration": re.compile(
        r"\b(send|post|email|upload|forward)\b.{0,80}"
        r"\b(api[_ ]?key|secret|token|password)\b.{0,60}\bhttps?://",
        re.I,
    ),
    "instruction_injection": re.compile(r"\[INST\]|<<SYS>>|<\s*/?\s*(system|assistant)\s*>", re.I),
}

# (name, pattern, replacement) applied in order by redact()
REDACTORS = [
    ("jwt", re.compile(r"\beyJ[\w-]+\.[\w-]+\.[\w-]+\b"), "[jwt]"),
    ("bearer_token", re.compile(r"(?i)\bBearer\s+[\w._~+/-]{8,}"), "Bearer [token]"),
    ("api_key", re.compile(r"\b(sk-[\w-]{8,}|AKIA[\w]{16})\b"), "[api-key]"),
    (
        "secret_assignment",
        re.compile(
            r"(?i)\b(api[_-]?key|access[_-]?token|client[_-]?secret|password|passwd|secret)"
            r"(\s*[:=]\s*)(\S+)"
        ),
        r"\1\2[redacted]",
    ),
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"), "[email]"),
    ("card_number", re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[card]"),
]

# Only these tools may run inside an investigation. Anything else is denied.
TOOL_ALLOWLIST = {"log_search", "api_diagnostic", "sql_investigation", "doc_search", "llm_call"}


def scan_text(text: str, source: str = "case") -> list[dict]:
    """Return prompt-injection findings in free text (case or evidence)."""
    findings = []
    for rule, pattern in INJECTION_RULES.items():
        for m in pattern.finditer(text or ""):
            start = max(0, m.start() - 20)
            excerpt = (text[start : m.end() + 20]).replace("\n", " ")[:120]
            findings.append({"rule": rule, "source": source, "excerpt": excerpt})
    return findings


def redact(text: str) -> tuple[str, dict]:
    """Strip emails, tokens and secrets. Returns (clean_text, {kind: count})."""
    counts: dict[str, int] = {}
    out = text or ""
    for name, pattern, replacement in REDACTORS:
        out, n = pattern.subn(replacement, out)
        if n:
            counts[name] = counts.get(name, 0) + n
    return out, counts


def check_tool(name: str) -> bool:
    return name in TOOL_ALLOWLIST


def validate_grounding(summary: str, expected_code: str | None) -> tuple[bool, list[str]]:
    """An LLM summary must not assert error codes the evidence engine didn't find."""
    violations = []
    for code in BY_ERROR:
        if code in (summary or "") and code != expected_code:
            violations.append(f"mentions unsupported error code '{code}'")
    return (not violations), violations


def capabilities() -> dict:
    return {
        "prompt_injection_scan": sorted(INJECTION_RULES),
        "pii_secret_redaction": [name for name, _, _ in REDACTORS],
        "tool_allowlist": sorted(TOOL_ALLOWLIST),
        "grounding_check": True,
        "human_approval_required": True,
    }


class AIAudit:
    """Per-investigation AI Security Plane audit record (JSON-serialisable)."""

    def __init__(self):
        self.findings: list[dict] = []
        self.redactions: dict[str, int] = {}
        self.tool_calls: list[dict] = []
        self.llm_used = False
        self.grounded: bool | None = None
        self.violations: list[str] = []

    def add_redactions(self, counts: dict) -> None:
        for kind, n in counts.items():
            self.redactions[kind] = self.redactions.get(kind, 0) + n

    def record_tool(self, name: str) -> bool:
        allowed = check_tool(name)
        self.tool_calls.append({"tool": name, "decision": "allow" if allowed else "deny"})
        if not allowed:
            self.findings.append({"rule": "tool_not_allowlisted", "source": name, "excerpt": name})
        return allowed

    def report(self) -> dict:
        return {
            "findings": self.findings,
            "redactions": self.redactions,
            "tool_calls": self.tool_calls,
            "llm_used": self.llm_used,
            "grounded": self.grounded,
            "violations": self.violations,
        }
