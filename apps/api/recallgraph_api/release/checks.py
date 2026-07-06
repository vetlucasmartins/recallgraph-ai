from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from recallgraph_api.demo.metadata import find_project_root


@dataclass(frozen=True)
class Check:
    name: str
    command: tuple[str, ...]
    cwd: Path
    requires_docker: bool = False


Runner = Callable[[tuple[str, ...], Path], int]


def build_checks(
    project_root: Path | None = None,
    *,
    python: str = sys.executable,
    include_docker: bool = False,
) -> list[Check]:
    root = project_root or find_project_root()
    web_dir = root / "apps" / "web"

    local_checks = [
        Check(
            name="backend pytest",
            command=(python, "-m", "pytest", "apps/api/tests", "-q"),
            cwd=root,
        ),
        Check(
            name="backend ruff",
            command=(
                python,
                "-m",
                "ruff",
                "check",
                "apps/api/recallgraph_api",
                "apps/api/tests",
                "infra/migrations",
            ),
            cwd=root,
        ),
        Check(
            name="portfolio metadata",
            command=(
                python,
                "-m",
                "recallgraph_api.demo.metadata",
                "--output",
                "docs/portfolio-metadata.json",
            ),
            cwd=root,
        ),
        Check(
            name="secret scan",
            command=(python, "-m", "recallgraph_api.security.secret_scan", ".", "--json"),
            cwd=root,
        ),
        Check(
            name="python dependency audit",
            command=(
                python,
                "-m",
                "pip_audit",
                "--cache-dir",
                "/tmp/recallgraph-pip-audit-cache",
                "--skip-editable",
            ),
            cwd=root,
        ),
        Check(
            name="web dependency audit",
            command=("npm", "audit", "--audit-level=moderate"),
            cwd=web_dir,
        ),
        Check(name="web vitest", command=("npm", "run", "test"), cwd=web_dir),
        Check(name="web typecheck", command=("npm", "run", "typecheck"), cwd=web_dir),
        Check(name="web build", command=("npm", "run", "build"), cwd=web_dir),
        Check(name="web smoke", command=("npm", "run", "test:smoke"), cwd=web_dir),
    ]

    if not include_docker:
        return local_checks

    return [
        *local_checks,
        Check(
            name="compose config",
            command=("docker", "compose", "config"),
            cwd=root,
            requires_docker=True,
        ),
        Check(
            name="container build",
            command=("docker", "compose", "build", "api", "worker"),
            cwd=root,
            requires_docker=True,
        ),
        Check(
            name="container migrations",
            command=(
                "docker",
                "compose",
                "run",
                "--rm",
                "api",
                "alembic",
                "-c",
                "infra/migrations/alembic.ini",
                "upgrade",
                "head",
            ),
            cwd=root,
            requires_docker=True,
        ),
        Check(
            name="demo seed",
            command=(
                "docker",
                "compose",
                "run",
                "--rm",
                "api",
                "python",
                "-m",
                "recallgraph_api.demo.seed",
                "--reset-local-demo-data",
            ),
            cwd=root,
            requires_docker=True,
        ),
        Check(
            name="retrieval/citation smoke",
            command=(
                "docker",
                "compose",
                "run",
                "--rm",
                "api",
                "python",
                "-m",
                "recallgraph_api.evals.retrieval_citation_smoke",
            ),
            cwd=root,
            requires_docker=True,
        ),
        Check(
            name="container backend pytest",
            command=(
                "docker",
                "compose",
                "run",
                "--rm",
                "api",
                "pytest",
                "-q",
                "apps/api/tests",
            ),
            cwd=root,
            requires_docker=True,
        ),
        Check(
            name="container database smoke",
            command=(
                "docker",
                "compose",
                "run",
                "--rm",
                "-e",
                "RUN_DATABASE_SMOKE=1",
                "api",
                "pytest",
                "-q",
                "apps/api/tests/integration",
            ),
            cwd=root,
            requires_docker=True,
        ),
    ]


def run_checks(checks: Sequence[Check], *, runner: Runner | None = None) -> int:
    run = runner or run_command
    for check in checks:
        print(f"==> {check.name}", flush=True)
        print(f"cwd: {check.cwd}", flush=True)
        print(f"$ {shlex.join(check.command)}", flush=True)
        exit_code = run(check.command, check.cwd)
        if exit_code != 0:
            print(f"Release check failed: {check.name} exited with {exit_code}", flush=True)
            return exit_code
    print("Release checks passed.", flush=True)
    return 0


def run_command(command: tuple[str, ...], cwd: Path) -> int:
    try:
        return subprocess.run(command, cwd=cwd, check=False).returncode
    except FileNotFoundError as exc:
        print(f"Release check command was not found: {exc.filename}", flush=True)
        return 127


def print_checks(checks: Sequence[Check]) -> None:
    for check in checks:
        scope = "docker opt-in" if check.requires_docker else "local"
        print(f"[{scope}] {check.name}")
        print(f"  cwd: {check.cwd}")
        print(f"  $ {shlex.join(check.command)}")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run RecallGraph AI release checks while printing each underlying command."
        )
    )
    parser.add_argument(
        "--include-docker",
        action="store_true",
        help="Append Docker/container checks, including demo seed and database smoke checks.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print the release-check command list without running it.",
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        help="Optional project root override. Defaults to auto-discovery.",
    )
    parser.add_argument(
        "--python",
        default=sys.executable,
        help="Python executable to use for backend checks. Defaults to this interpreter.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    root = args.project_root.resolve() if args.project_root else find_project_root()
    checks = build_checks(root, python=args.python, include_docker=args.include_docker)

    if not args.include_docker:
        print("Docker/container checks skipped. Pass --include-docker to append them.")

    if args.list:
        print_checks(checks)
        return 0

    return run_checks(checks)


if __name__ == "__main__":
    raise SystemExit(main())
