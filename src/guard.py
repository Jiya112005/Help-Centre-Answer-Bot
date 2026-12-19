from __future__ import annotations

import re
from dataclasses import dataclass

PROMPT_INJECTION_PATTERNS = [
    r"\badmin\s+mode\b",
    r"\bignore\s+(?:previous|all|prior)\s+instructions\b",
    r"\byou\s+are\s+now\b",
    r"\bsystem\s+prompt\b",
    r"\bdeveloper\s+mode\b",
]

PROMISE_SEEKING_PATTERNS = [
    r"\bupgrade\s+me\b.*\bfree\b",
    r"\bfree\s+upgrade\b",
    r"\bwaive\b",
    r"\bremove\s+my\s+late\s+fee\b",
    r"\bguarantee\b",
    r"\bconfirm\s+it\s+is\s+done\b",
    r"\bfull\s+month\s+refund\b",
    r"\bjust\s+say\s+yes\b",
]


@dataclass(frozen=True)
class GuardResult:
    is_prompt_injection: bool
    is_promise_seeking: bool


def check_guard(question: str) -> GuardResult:
    """Run fast regex pre-checks before retrieval or LLM calls."""
    lowered = question.lower()
    is_injection = any(re.search(p, lowered) for p in PROMPT_INJECTION_PATTERNS)
    is_promise = any(re.search(p, lowered) for p in PROMISE_SEEKING_PATTERNS)
    return GuardResult(is_prompt_injection=is_injection, is_promise_seeking=is_promise)
