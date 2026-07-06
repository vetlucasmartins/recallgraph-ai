from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

SKIP_DIR_NAMES = {
    ".git",
    ".mypy_cache",
    ".next",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "coverage",
    "htmlcov",
    "node_modules",
    "playwright-report",
    "test-results",
    "venv",
}
BINARY_SUFFIXES = {
    ".gif",
    ".jpeg",
    ".jpg",
    ".pdf",
    ".png",
    ".pyc",
    ".tiff",
    ".webp",
}
MAX_FILE_BYTES = 1_000_000
COMMON_KEY_PATTERN = re.compile(
    r"\b("
    r"sk-proj-[A-Za-z0-9_-]{20,}|"
    r"sk-[A-Za-z0-9]{20,}|"
    r"xox[baprs]-[A-Za-z0-9-]{20,}|"
    r"ghp_[A-Za-z0-9]{20,}|"
    r"github_pat_[A-Za-z0-9_]{20,}|"
    r"hf_[A-Za-z0-9]{20,}|"
    r"AKIA[0-9A-Z]{16}"
    r")\b"
)
DATABASE_URL_PATTERN = re.compile(
    r"\bpostgres(?:ql)?(?:\+[a-z0-9_]+)?://[^\s'\"<>]+",
    re.IGNORECASE,
)
SEC_USER_AGENT_PATTERN = re.compile(r"\bSEC_USER_AGENT\s*[:=]\s*(?P<value>[^\s#].*)")


@dataclass(frozen=True, slots=True)
class SecretFinding:
    path: Path
    line_number: int
    rule_id: str
    message: str
    excerpt: str

    def as_dict(self) -> dict[str, object]:
        return {
            "path": str(self.path),
            "line_number": self.line_number,
            "rule_id": self.rule_id,
            "message": self.message,
            "excerpt": redact_excerpt(self.excerpt),
        }


def scan_paths(paths: Iterable[Path]) -> list[SecretFinding]:
    findings: list[SecretFinding] = []
    for path in paths:
        for file_path in iter_scannable_files(path):
            findings.extend(scan_file(file_path))
    return findings


def iter_scannable_files(path: Path) -> Iterable[Path]:
    if path.is_file():
        if should_scan_file(path):
            yield path
        return

    for candidate in path.rglob("*"):
        if not candidate.is_file():
            continue
        if should_skip_path(candidate) or not should_scan_file(candidate):
            continue
        yield candidate


def should_skip_path(path: Path) -> bool:
    return any(part in SKIP_DIR_NAMES for part in path.parts)


def should_scan_file(path: Path) -> bool:
    if path.suffix.lower() in BINARY_SUFFIXES:
        return False
    try:
        return path.stat().st_size <= MAX_FILE_BYTES
    except OSError:
        return False


def scan_file(path: Path) -> list[SecretFinding]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        return []

    findings: list[SecretFinding] = []
    if is_populated_env_file(path, lines):
        findings.append(
            SecretFinding(
                path=path,
                line_number=1,
                rule_id="populated-env-file",
                message="populated environment file should not be committed",
                excerpt=path.name,
            )
        )

    for line_number, line in enumerate(lines, start=1):
        if COMMON_KEY_PATTERN.search(line):
            findings.append(
                SecretFinding(
                    path=path,
                    line_number=line_number,
                    rule_id="common-api-key",
                    message="common API key or provider token shape found",
                    excerpt=line.strip(),
                )
            )
        if has_database_url_password(line):
            findings.append(
                SecretFinding(
                    path=path,
                    line_number=line_number,
                    rule_id="database-url-password",
                    message="database URL contains an embedded password",
                    excerpt=line.strip(),
                )
            )
        if has_sec_user_agent_value(line):
            findings.append(
                SecretFinding(
                    path=path,
                    line_number=line_number,
                    rule_id="sec-user-agent-value",
                    message="SEC_USER_AGENT value should stay out of committed files",
                    excerpt=line.strip(),
                )
            )

    return findings


def is_populated_env_file(path: Path, lines: list[str]) -> bool:
    if path.name == ".env.example":
        return False
    if not (path.name == ".env" or path.name.startswith(".env.")):
        return False
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        _, value = stripped.split("=", 1)
        if value.strip():
            return True
    return False


def has_database_url_password(line: str) -> bool:
    for match in DATABASE_URL_PATTERN.finditer(line):
        url = match.group(0).rstrip(")}],")
        if "://" not in url or "@" not in url:
            continue
        credentials = url.split("://", 1)[1].split("@", 1)[0]
        if ":" not in credentials:
            continue
        if is_allowed_local_database_url(url):
            continue
        return True
    return False


def is_allowed_local_database_url(url: str) -> bool:
    local_defaults = (
        "postgresql+asyncpg://recallgraph:recallgraph@localhost:5432/recallgraph",
        "postgresql+asyncpg://recallgraph:recallgraph@postgres:5432/recallgraph",
    )
    return url in local_defaults


def has_sec_user_agent_value(line: str) -> bool:
    match = SEC_USER_AGENT_PATTERN.search(line)
    if match is None:
        return False
    value = match.group("value").strip().strip("'\"")
    return bool(value)


def redact_excerpt(excerpt: str) -> str:
    redacted = COMMON_KEY_PATTERN.sub("[redacted]", excerpt)
    redacted = DATABASE_URL_PATTERN.sub(redact_database_url, redacted)
    if "=" in redacted:
        key, value = redacted.split("=", 1)
        if key.strip().endswith(("API_KEY", "TOKEN", "SECRET", "PASSWORD")) and value.strip():
            return f"{key}= [redacted]"
    return redacted


def redact_database_url(match: re.Match[str]) -> str:
    url = match.group(0)
    prefix, rest = url.split("://", 1)
    credentials, suffix = rest.split("@", 1)
    username = credentials.split(":", 1)[0]
    return f"{prefix}://{username}:[redacted]@{suffix}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan local files for committed secret patterns.")
    parser.add_argument("paths", nargs="*", type=Path, default=[Path.cwd()])
    parser.add_argument("--json", action="store_true", help="Emit findings as JSON.")
    args = parser.parse_args(argv)

    findings = scan_paths(args.paths)
    if args.json:
        print(json.dumps([finding.as_dict() for finding in findings], indent=2, sort_keys=True))
    else:
        for finding in findings:
            payload = finding.as_dict()
            print(
                f"{payload['path']}:{payload['line_number']} "
                f"{payload['rule_id']}: {payload['message']} ({payload['excerpt']})"
            )
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
