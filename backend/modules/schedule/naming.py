"""Quy tắc đặt tên và màu (spec mục 7): luật chung (naming_rules.yaml) + luật local gộp đè."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from orbit.core.text import contains_phrase, fold

HERE = Path(__file__).resolve().parent
# emoji ở đầu tiêu đề (gồm biến thể/ZWJ): dùng để tách "emoji + tiêu đề"
EMOJI_PREFIX_RE = re.compile(r"^((?:[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍])+)\s*")
COLOR_NAMES = {
    "1": "Lavender",
    "2": "Sage",
    "3": "Grape",
    "4": "Flamingo",
    "5": "Banana",
    "6": "Tangerine",
    "7": "Peacock",
    "8": "Graphite",
    "9": "Blueberry",
    "10": "Basil",
    "11": "Tomato",
}
# màu hiển thị trên UI (gần màu Google)
COLOR_HEX = {
    "1": "#7986CB",
    "2": "#33B679",
    "3": "#8E24AA",
    "4": "#E67C73",
    "5": "#F6BF26",
    "6": "#F4511E",
    "7": "#039BE5",
    "8": "#616161",
    "9": "#3F51B5",
    "10": "#0B8043",
    "11": "#D50000",
}
DEFAULT_HEX = "#4285F4"


def _merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_rules(config_dir: Path | None) -> dict[str, Any]:
    rules = yaml.safe_load((HERE / "naming_rules.yaml").read_text(encoding="utf-8-sig")) or {}
    if config_dir is not None:
        local = config_dir / "naming_rules.local.yaml"
        if local.exists():
            over = yaml.safe_load(local.read_text(encoding="utf-8-sig")) or {}
            if "groups" in over:  # tên cũ của "categories" trong file local
                over["categories"] = _merge(over.get("categories") or {}, over.pop("groups") or {})
            rules = _merge(rules, over)
    rules.setdefault("subjects", {})
    return rules


def split_emoji(title: str) -> tuple[str, str]:
    m = EMOJI_PREFIX_RE.match(title or "")
    if not m:
        return "", (title or "").strip()
    return m.group(1), title[m.end() :].strip()


def color_hex(color_id: str | None) -> str:
    return COLOR_HEX.get(str(color_id), DEFAULT_HEX) if color_id else DEFAULT_HEX


class Naming:
    def __init__(self, rules: dict[str, Any]):
        self.rules = rules
        self.categories: dict[str, dict[str, Any]] = rules.get("categories", {})

    def options(self) -> list[dict[str, str]]:
        return [{"id": k, "label": v.get("label", k)} for k, v in self.categories.items() if k != "travel"]

    def guess_category(self, text: str) -> str | None:
        """Nhóm theo từ khoá (khớp cụm dài nhất). None nếu không khớp."""
        t = fold(text)
        best: tuple[int, str] | None = None
        for cid, c in self.categories.items():
            for kw in c.get("keywords", []):
                if contains_phrase(t, fold(kw)) and (best is None or len(kw) > best[0]):
                    best = (len(kw), cid)
        if best is None:
            for subject in self.rules.get("subjects", {}):
                if contains_phrase(t, fold(subject)):
                    return "class"
        return best[1] if best else None

    def subject_emoji(self, title: str) -> str:
        t = fold(title)
        best = ""
        best_len = 0
        for subject, emoji in self.rules.get("subjects", {}).items():
            if contains_phrase(t, fold(subject)) and len(subject) > best_len:
                best, best_len = str(emoji), len(subject)
        return best

    def strip_keywords(self, category: str, title: str) -> str:
        """Bỏ từ khoá nhóm ở đầu tiêu đề thô: "tự học Môn Giả" → "Môn Giả" (template đã có "Tự học:")."""
        c = self.categories.get(category, {})
        out = title.strip()
        if category in ("personal",):
            return out[:1].upper() + out[1:] if out else out
        for kw in sorted(c.get("keywords", []), key=len, reverse=True):
            if fold(out).startswith(fold(kw) + " ") or fold(out) == fold(kw):
                out = out[len(kw) :].strip(" :-–")
                break
        return out

    def apply(self, category: str, title_raw: str) -> dict[str, Any]:
        """→ {title, color_id, color_name, color, category, label}."""
        emoji_in, plain = split_emoji(title_raw)
        c = self.categories.get(category)
        if c is None:
            return {
                "title": title_raw.strip(),
                "color_id": None,
                "color_name": "Mặc định",
                "color": DEFAULT_HEX,
                "category": "other",
                "label": "Chưa xác định",
            }
        core = self.strip_keywords(category, plain) or plain
        if category == "vehicle" and not core:
            core = "Bảo dưỡng xe"
        emoji = emoji_in
        if category == "personal" and not emoji:
            t = fold(plain)
            for kw, e in sorted(c.get("emoji_by_keyword", {}).items(), key=lambda kv: -len(kv[0])):
                if contains_phrase(t, fold(kw)):
                    emoji = e
                    break
        title = (
            c.get("template", "{title}")
            .replace("{subject_emoji}", self.subject_emoji(core))
            .replace("{emoji}", emoji)
            .replace("{title}", core)
        )
        if emoji_in and category not in ("personal",):
            title = f"{emoji_in} {core}"  # người dùng tự ghi emoji → giữ nguyên
        title = re.sub(r"\s{2,}", " ", title).strip()
        cid = c.get("color_id")
        return {
            "title": title,
            "color_id": str(cid) if cid else None,
            "color_name": c.get("color_name") or COLOR_NAMES.get(str(cid), "Mặc định"),
            "color": color_hex(cid),
            "category": category,
            "label": c.get("label", category),
            "location": c.get("location"),
        }
