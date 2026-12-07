#!/usr/bin/env python3
"""Quét bí mật trước khi commit/push. Không cần thư viện ngoài.

Cách dùng:
    python scripts/check_secrets.py            # quét file đã track + đang staged trong git
    python scripts/check_secrets.py a.py b.md  # quét các file chỉ định

Trả mã thoát 1 nếu phát hiện file cấm hoặc chuỗi giống bí mật.
Dòng nào chắc chắn an toàn có thể thêm comment `secret-scan: allow` để bỏ qua.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

FORBIDDEN_NAME_PATTERNS = [
    re.compile(r"(^|/)\.env(\.(?!example$)[^/]+)?$"),
    re.compile(r"(^|/)(credentials|client_secret|service[-_]account|token)[^/]*\.json$"),
    re.compile(r"\.(pem|key|p12)$"),
    re.compile(r"(^|/)config/(?!.*\.example\.yaml$)[^/]+\.ya?ml$"),
]

CONTENT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Google API key", re.compile(r"AIza[0-9A-Za-z_\-]{35}")),
    (
        "Discord bot token",
        re.compile(r"[MNO][A-Za-z\d_\-]{23,27}\.[A-Za-z\d_\-]{6}\.[A-Za-z\d_\-]{27,40}"),
    ),
    ("GitHub token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})\b")),
    ("Private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("Google service account", re.compile(r"\"type\"\s*:\s*\"service_account\"")),
    ("OAuth client secret", re.compile(r"GOCSPX-[A-Za-z0-9_\-]{20,}")),
    (
        "Gán bí mật trực tiếp",
        re.compile(
            r"(?i)\b(api[_-]?key|secret|token|password)\b\s*[:=]\s*['\"][A-Za-z0-9_\-./+=]{20,}['\"]"
        ),
    ),
]

ALLOW_MARKER = "secret-scan: allow"
TEXT_SUFFIX_SKIP = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip"}


def git_files() -> list[str]:
    def run(*args: str) -> list[str]:
        out = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
        return [line for line in out.stdout.splitlines() if line.strip()]

    files = set(run("ls-files")) | set(run("diff", "--cached", "--name-only", "--diff-filter=ACMR"))
    return sorted(files)


def check_name(path: str) -> str | None:
    normalized = path.replace("\\", "/")
    for pattern in FORBIDDEN_NAME_PATTERNS:
        if pattern.search(normalized):
            return f"{path}: tên file thuộc loại bí mật/cá nhân, không được commit"
    return None


def check_content(path: str, text: str) -> list[str]:
    findings: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if ALLOW_MARKER in line:
            continue
        for label, pattern in CONTENT_PATTERNS:
            if pattern.search(line):
                findings.append(f"{path}:{lineno}: nghi là {label}")
    return findings


def scan(paths: list[str]) -> list[str]:
    findings: list[str] = []
    for path in paths:
        name_issue = check_name(path)
        if name_issue:
            findings.append(name_issue)
            continue
        file = Path(path)
        if not file.is_file() or file.suffix.lower() in TEXT_SUFFIX_SKIP:
            continue
        try:
            text = file.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        findings.extend(check_content(path, text))
    return findings


def main(argv: list[str]) -> int:
    paths = argv or git_files()
    findings = scan(paths)
    if findings:
        print("❌ Phát hiện nguy cơ lộ bí mật:")
        for item in findings:
            print(f"  - {item}")
        print("Gỡ bí mật khỏi file (chuyển vào .env) rồi thử lại.")
        return 1
    print(f"✅ Không phát hiện bí mật trong {len(paths)} file.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
