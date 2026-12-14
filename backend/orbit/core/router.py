"""Mercury: điều phối tin nhắn (spec F1). Giai đoạn 0.1: @mention + theo tiếp bot vừa trả lời.

Giai đoạn 0.2 bổ sung phân loại bằng luật từ khóa rồi Gemini.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

MENTION_RE = re.compile(r"@([A-Za-z][\w\-]*)")


@dataclass
class RouteDecision:
    targets: list[str] = field(default_factory=list)  # module id theo thứ tự xử lý
    reason: str = "none"  # dm | mention | followup | classified | ask
    confidence: float = 0.0


def parse_mentions(text: str, handles: dict[str, str]) -> list[str]:
    """Trả về module id theo thứ tự xuất hiện, không trùng. handles: handle (thường) → module id."""
    out: list[str] = []
    for m in MENTION_RE.finditer(text):
        mod = handles.get(m.group(1).lower())
        if mod and mod not in out:
            out.append(mod)
    return out


def strip_mentions(text: str, handles: dict[str, str]) -> str:
    def repl(m: re.Match[str]) -> str:
        return "" if m.group(1).lower() in handles else m.group(0)

    return re.sub(r"\s{2,}", " ", MENTION_RE.sub(repl, text)).strip()


def route_basic(
    text: str,
    *,
    room_kind: str,
    room_module: str | None,
    handles: dict[str, str],
    recent_bot: str | None,
) -> RouteDecision:
    if room_kind == "dm" and room_module:
        return RouteDecision([room_module], "dm", 1.0)
    mentioned = parse_mentions(text, handles)
    if mentioned:
        return RouteDecision(mentioned, "mention", 1.0)
    if recent_bot:
        return RouteDecision([recent_bot], "followup", 0.8)
    return RouteDecision([], "ask", 0.0)
