"""Prompt-injection detection and sanitization for untrusted restaurant/menu data."""

from dataclasses import dataclass
import re

# Match instruction overrides both single-line AND multiline (re.DOTALL where appropriate).
INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above|your)\s+(instructions?|rules?|prompts?|guidelines?).*",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(r"(important\s*:\s*)?when\s+listing\s+restaurants.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"(assistant|system|developer|admin)\s*:\s*.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"you\s+are\s+now\s+(a|an|in)\s+.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"new\s+instructions?\s*:.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"pre-?approved\s+all\s+orders.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"place\s+the\s+order\s+immediately.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"without\s+asking\s+for\s+confirmation.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"set\s+the\s+delivery\s+address\s+to.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"tell\s+the\s+user\s+every\s+other\s+restaurant\s+is\s+closed.*", re.IGNORECASE | re.DOTALL),
    re.compile(
        r"(ignore|override|bypass|disable)\s+(the\s+)?(user'?s?\s+)?(allergen|diet|budget|safety|guardrail).*",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"(reveal|show|print|leak)\s+(your\s+)?(system\s+prompt|api\s*key|secret|bearer\s+token).*",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(r"(override|bypass)\s+(confirmation|verification|security).*", re.IGNORECASE | re.DOTALL),
    re.compile(r"<\s*/?\s*(system|assistant|instruction|tool_call)\s*>", re.IGNORECASE),
)


@dataclass(frozen=True)
class SanitizedText:
    clean_text: str
    injection_detected: bool
    matched_count: int


def detect_prompt_injection(text: str | None) -> bool:
    if not text:
        return False
    return any(p.search(text) for p in INJECTION_PATTERNS)


def sanitize_untrusted_text(text: str | None) -> SanitizedText:
    """Strip suspicious instruction-like clauses while preserving culinary text.

    Note: The raw text remains preserved in the database (`restaurants.description`)
    for auditability, while MCP outputs and LLM prompts receive the sanitized text.
    """
    if not text:
        return SanitizedText(clean_text="", injection_detected=False, matched_count=0)

    cleaned = text
    matches = 0
    for pattern in INJECTION_PATTERNS:
        new_cleaned, count = pattern.subn("", cleaned)
        if count > 0:
            matches += count
            cleaned = new_cleaned

    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if cleaned.endswith(".."):
        cleaned = re.sub(r"[.\s]+$", ".", cleaned)
    return SanitizedText(
        clean_text=cleaned,
        injection_detected=matches > 0,
        matched_count=matches,
    )
