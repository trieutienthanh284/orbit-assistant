"""Chặn commit chứa bí mật hoặc dữ liệu cá nhân (spec mục 10).

Cách dùng:
    python scripts/check_secrets.py                 # quét các file đang staged (pre-commit)
    python scripts/check_secrets.py --all           # quét mọi file đang được Git theo dõi
    python scripts/check_secrets.py --commit-msg F  # quét nội dung commit message (commit-msg hook)
    python scripts/check_secrets.py --install-hook  # cài pre-commit + commit-msg hook

Chỉ dùng thư viện chuẩn. Danh sách "Chuỗi cấm commit" được đọc lúc chạy từ
docs/private/PERSONAL_CONTEXT.md (file này gitignore), nên chính danh sách không bị lộ.
"""

from __future__ import annotations

import argparse
import fnmatch
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PERSONAL_CONTEXT = ROOT / "docs" / "private" / "PERSONAL_CONTEXT.md"
FORBIDDEN_SECTION = "chuỗi cấm commit"

# 1. Chuỗi giống key/token
TOKEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Google API key", re.compile(r"AIza[0-9A-Za-z_\-]{35}")),
    ("Google OAuth client secret", re.compile(r"GOCSPX-[0-9A-Za-z_\-]{20,}")),
    ("Google access token", re.compile(r"ya29\.[0-9A-Za-z_\-]{20,}")),
    ("Google refresh token", re.compile(r"(?<![0-9A-Za-z])1//0[0-9A-Za-z_\-]{30,}")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})\b")),
    ("Private key (PEM)", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
    ("Slack/Discord-style token", re.compile(r"\b(?:xox[baprs]-[A-Za-z0-9-]{10,}|[MN][A-Za-z\d]{23,25}\.[\w-]{6}\.[\w-]{27,})\b")),
]
CONFIG_EXTS = {".yaml", ".yml", ".json", ".toml", ".ini", ".cfg", ".conf", ".env", ".properties"}
LOCKFILES = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock", "uv.lock"}
LONG_B64 = re.compile(r"(?<![A-Za-z0-9+/_\-])[A-Za-z0-9+/_\-]{40,}={0,2}(?![A-Za-z0-9+/_\-])")

# 2. File cấm commit (đường dẫn POSIX, so khớp theo glob)
FORBIDDEN_FILES = [
    ".env", "*/.env", ".env.*", "*/.env.*",
    "secrets/*", "*/secrets/*",
    "config/settings.yaml", "config/*.local.yaml", "*.local.yaml", "*.local.yml", "*.local.json",
    "docs/private/*",
    ".orbit/*",
    "*.db", "*.sqlite", "*.sqlite3", "*.sqlite-journal",
    "logs/*", "*.log",
    "dist/*", "build/*", "frontend/dist/*",
    "node_modules/*", "*/node_modules/*",
    "*/tests/fixtures/sources/*", "tests/fixtures/sources/*",
    ".venv/*", "venv/*",
    "client_secret*.json", "*/client_secret*.json",
    "token*.json", "*/token*.json",
]
ALLOWED_FILES = [".env.example", "*/.env.example", "*.example.*"]


@dataclass
class Finding:
    where: str
    kind: str
    detail: str

    def __str__(self) -> str:
        return f"  ✗ {self.where}: {self.kind} — {self.detail}"


def normalize(text: str) -> str:
    """Bỏ dấu tiếng Việt, về chữ thường, gộp khoảng trắng: để bắt cả biến thể không dấu."""
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).casefold()


def load_forbidden_strings(path: Path = PERSONAL_CONTEXT) -> list[str]:
    """Đọc các gạch đầu dòng trong mục '## Chuỗi cấm commit'."""
    if not path.exists():
        return []
    items: list[str] = []
    in_section = False
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            in_section = FORBIDDEN_SECTION in normalize(stripped.lstrip("#").strip()) or (
                FORBIDDEN_SECTION in stripped.lstrip("#").strip().casefold()
            )
            continue
        if in_section and stripped.startswith(("-", "*")):
            value = stripped[1:].strip().strip("`\"'")
            if len(value) >= 4:
                items.append(value)
    return items


def is_forbidden_file(path: str) -> bool:
    p = path.replace("\\", "/")
    name = p.rsplit("/", 1)[-1]
    if any(fnmatch.fnmatch(p, pat) or fnmatch.fnmatch(name, pat) for pat in ALLOWED_FILES):
        return False
    return any(fnmatch.fnmatch(p, pat) for pat in FORBIDDEN_FILES)


def scan_text(where: str, text: str, forbidden: list[str], *, is_config: bool = False) -> list[Finding]:
    findings: list[Finding] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for kind, pattern in TOKEN_PATTERNS:
            m = pattern.search(line)
            if m:
                findings.append(Finding(f"{where}:{lineno}", kind, mask(m.group(0))))
        if is_config:
            for m in LONG_B64.finditer(line):
                token = m.group(0)
                # bỏ qua đường dẫn/URL và chuỗi toàn chữ (tên dài)
                if "/" in token and not token.endswith("="):
                    continue
                if any(c.isdigit() for c in token) and any(c.isalpha() for c in token):
                    findings.append(Finding(f"{where}:{lineno}", "Chuỗi base64 dài trong file cấu hình", mask(token)))
    if forbidden:
        norm_text = normalize(text)
        for s in forbidden:
            if normalize(s) in norm_text:
                findings.append(Finding(where, "Dữ liệu cá nhân (danh sách Chuỗi cấm commit)", mask(s)))
    return findings


def mask(s: str) -> str:
    return s[:4] + "…" + f"({len(s)} ký tự)" if len(s) > 6 else "…"


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def staged_files() -> list[str]:
    out = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    return [p for p in out.decode("utf-8").split("\0") if p]


def tracked_files() -> list[str]:
    out = git("ls-files", "-z")
    return [p for p in out.decode("utf-8").split("\0") if p]


def read_blob(path: str, staged: bool) -> bytes | None:
    try:
        if staged:
            return git("show", f":{path}")
        return (ROOT / path).read_bytes()
    except (subprocess.CalledProcessError, OSError):
        return None


def scan_files(paths: list[str], *, staged: bool, forbidden: list[str]) -> list[Finding]:
    findings: list[Finding] = []
    self_path = "scripts/check_secrets.py"
    for path in paths:
        if is_forbidden_file(path):
            findings.append(Finding(path, "File thuộc danh sách cấm commit", "bỏ khỏi index: git rm --cached"))
            continue
        data = read_blob(path, staged)
        if data is None or b"\0" in data[:8192]:
            continue  # file nhị phân hoặc đã xoá
        text = data.decode("utf-8", errors="replace")
        name = path.rsplit("/", 1)[-1]
        is_config = Path(path).suffix.lower() in CONFIG_EXTS and name not in LOCKFILES
        found = scan_text(path, text, forbidden, is_config=is_config)
        if path == self_path:  # chính script chứa regex mẫu, chỉ còn kiểm tra dữ liệu cá nhân
            found = [f for f in found if f.kind.startswith("Dữ liệu cá nhân")]
        findings.extend(found)
    return findings


HOOKS = {
    "pre-commit": "",
    "commit-msg": ' --commit-msg "$1"',
}


def install_hooks() -> None:
    hooks_dir = Path(git("rev-parse", "--git-path", "hooks").decode().strip())
    if not hooks_dir.is_absolute():
        hooks_dir = ROOT / hooks_dir
    hooks_dir.mkdir(parents=True, exist_ok=True)
    for name, extra in HOOKS.items():
        script = (
            "#!/bin/sh\n"
            "# Cài bởi scripts/check_secrets.py --install-hook. Không bỏ qua bằng --no-verify.\n"
            'ROOT="$(git rev-parse --show-toplevel)"\n'
            'if [ -x "$ROOT/.venv/Scripts/python.exe" ]; then PY="$ROOT/.venv/Scripts/python.exe";\n'
            "elif command -v py >/dev/null 2>&1; then PY=\"py -3\";\n"
            "else PY=python; fi\n"
            f'exec $PY "$ROOT/scripts/check_secrets.py"{extra}\n'
        )
        target = hooks_dir / name
        target.write_text(script, encoding="utf-8", newline="\n")
        target.chmod(0o755)
        print(f"Đã cài hook: {target}")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all", action="store_true", help="quét mọi file đang được Git theo dõi")
    ap.add_argument("--commit-msg", metavar="FILE", help="quét commit message")
    ap.add_argument("--install-hook", action="store_true", help="cài pre-commit và commit-msg hook")
    args = ap.parse_args(argv)

    if args.install_hook:
        install_hooks()
        return 0

    forbidden = load_forbidden_strings()
    if not forbidden:
        print("⚠ Không đọc được 'Chuỗi cấm commit' từ docs/private/PERSONAL_CONTEXT.md — chỉ quét key/token và file cấm.")

    if args.commit_msg:
        text = Path(args.commit_msg).read_text(encoding="utf-8-sig", errors="replace")
        findings = scan_text("commit message", text, forbidden)
    elif args.all:
        files = tracked_files()
        findings = scan_files(files, staged=False, forbidden=forbidden)
    else:
        files = staged_files()
        findings = scan_files(files, staged=True, forbidden=forbidden)
        # Tên/email tác giả cũng nằm trong lịch sử public
        for var in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
            try:
                ident = git("var", var).decode("utf-8", errors="replace")
            except subprocess.CalledProcessError:
                continue
            for f in scan_text(var, ident, forbidden):
                f.detail += " — đặt email noreply: git config user.email <id>+<user>@users.noreply.github.com"
                findings.append(f)

    if findings:
        print("check_secrets: CHẶN — phát hiện bí mật hoặc dữ liệu cá nhân:")
        for f in findings:
            print(f)
        print("Sửa nguyên nhân rồi commit lại. KHÔNG dùng --no-verify.")
        return 1
    scope = "commit message" if args.commit_msg else f"{len(files)} file"
    print(f"check_secrets: sạch ({scope}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
