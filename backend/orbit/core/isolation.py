"""Kiểm tra quy tắc kiến trúc: module KHÔNG import module khác (chỉ qua bus / capability).

Vi phạm: `orbit_modules.<khác>`, `modules.<khác>`, import tương đối vượt ra ngoài package của module
(`from .. import x`, `from ..cinema import y`).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

FORBIDDEN_ROOTS = ("orbit_modules", "modules", "backend.modules")


@dataclass
class Violation:
    module: str
    file: str
    line: int
    target: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: module '{self.module}' import '{self.target}'"


def _package_depth(module_dir: Path, file: Path) -> int:
    """Số cấp từ file tới gốc package của module (file ngay trong module → 1)."""
    return len(file.relative_to(module_dir).parts)


def check_module(module_dir: Path) -> list[Violation]:
    mod_id = module_dir.name
    out: list[Violation] = []
    for file in sorted(module_dir.rglob("*.py")):
        if "__pycache__" in file.parts:
            continue
        rel = str(file.relative_to(module_dir.parent)).replace("\\", "/")
        try:
            tree = ast.parse(file.read_text(encoding="utf-8-sig"), filename=str(file))
        except SyntaxError as exc:
            out.append(Violation(mod_id, rel, exc.lineno or 0, "<syntax error>"))
            continue
        depth = _package_depth(module_dir, file)
        for node in ast.walk(tree):
            targets: list[str] = []
            if isinstance(node, ast.Import):
                targets = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    if node.level > depth:  # đi ra ngoài package của module
                        targets = ["." * node.level + (node.module or "")]
                else:
                    targets = [node.module or ""]
            for t in targets:
                if t.startswith("."):
                    out.append(Violation(mod_id, rel, node.lineno, t))
                    continue
                for root in FORBIDDEN_ROOTS:
                    if t == root or t.startswith(root + "."):
                        rest = t[len(root) + 1 :].split(".")[0] if t != root else ""
                        if rest != mod_id:
                            out.append(Violation(mod_id, rel, node.lineno, t))
    return out


def find_cross_imports(modules_dir: Path) -> list[Violation]:
    out: list[Violation] = []
    for d in sorted(p for p in modules_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
        out.extend(check_module(d))
    return out
