"""Fast, structure-aware request routing for the JARVISs distribution.

The router deliberately does not depend on a hard-coded keyword list.  It
uses the shape of the request to keep simple replies fast while still sending
multi-step work to an agent with skills, tools, memory and task tracking.
"""

from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True, slots=True)
class RouteDecision:
    """The execution path selected for one user request."""

    mode: str  # ``fast`` or ``skill``
    skill: str | None
    confidence: float
    reason: str


_CODE_OR_LIST = re.compile(r"```|(^|\n)\s*(?:[-*•]|\d+[.)])\s+", re.MULTILINE)


def route_request(text: str) -> RouteDecision:
    """Choose a low-latency path without matching a keyword dictionary.

    Short, single-sentence turns are safe to answer directly.  Structure that
    indicates planning, multiple requests, code, or a long explanation is
    routed to the skill/agent layer.  This keeps the fast path predictable and
    avoids the brittle "contains word X" behavior of the old classifier.
    """

    value = " ".join(text.strip().split())
    if not value:
        return RouteDecision("fast", None, 1.0, "empty input")

    words = value.split()
    sentences = len(re.findall(r"[.!?]+", value))
    structural_signals = sum(
        (
            len(words) >= 18,
            sentences >= 2,
            "\n" in text,
            bool(_CODE_OR_LIST.search(text)),
            value.count("?") >= 2,
            ";" in value or ":" in value,
        )
    )

    if structural_signals == 0 and len(words) <= 12:
        return RouteDecision("fast", None, 0.94, "short single-turn request")

    # The skill layer can select research, coding, scheduling, memory, or a
    # channel-specific skill from the actual request and available tools.
    skill = "general_task" if structural_signals < 3 else "deep_task"
    confidence = min(0.98, 0.62 + (0.08 * structural_signals))
    return RouteDecision("skill", skill, confidence, "request structure needs tools or planning")


def classify_query(text: str) -> str:
    """Compatibility helper for channel integrations."""

    return "quick" if route_request(text).mode == "fast" else "deep"


__all__ = ["RouteDecision", "classify_query", "route_request"]
