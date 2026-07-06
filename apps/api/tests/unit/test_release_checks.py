from pathlib import Path

from recallgraph_api.release.checks import Check, build_checks, run_checks

PROJECT_ROOT = Path(__file__).resolve().parents[4]


def command_texts(checks: list[Check]) -> str:
    return "\n".join(" ".join(check.command) for check in checks)


def test_default_release_checks_are_local_and_visible() -> None:
    checks = build_checks(PROJECT_ROOT, python="python")

    assert all(not check.requires_docker for check in checks)
    commands = command_texts(checks)

    assert "python -m pytest apps/api/tests -q" in commands
    assert (
        "python -m ruff check apps/api/recallgraph_api apps/api/tests infra/migrations"
        in commands
    )
    assert (
        "python -m recallgraph_api.demo.metadata --output docs/portfolio-metadata.json"
        in commands
    )
    assert "python -m recallgraph_api.security.secret_scan . --json" in commands
    assert (
        "python -m pip_audit --cache-dir /tmp/recallgraph-pip-audit-cache --skip-editable"
        in commands
    )
    assert "npm audit --audit-level=moderate" in commands
    assert "npm run test:smoke" in commands
    assert "docker compose" not in commands


def test_docker_release_checks_are_explicitly_opt_in() -> None:
    checks = build_checks(PROJECT_ROOT, python="python", include_docker=True)

    docker_checks = [check for check in checks if check.requires_docker]
    commands = command_texts(docker_checks)

    assert docker_checks
    assert "docker compose config" in commands
    assert (
        "docker compose run --rm api python -m recallgraph_api.demo.seed "
        "--reset-local-demo-data"
    ) in commands
    assert (
        "docker compose run --rm api python -m recallgraph_api.evals.retrieval_citation_smoke"
        in commands
    )
    assert "docker compose run --rm api pytest -q apps/api/tests" in commands
    assert (
        "docker compose run --rm -e RUN_DATABASE_SMOKE=1 api pytest -q "
        "apps/api/tests/integration"
    ) in commands


def test_release_check_runner_stops_at_first_failure(capsys) -> None:
    checks = [
        Check(name="first", command=("python", "--version"), cwd=PROJECT_ROOT),
        Check(name="second", command=("python", "-m", "missing"), cwd=PROJECT_ROOT),
        Check(name="third", command=("python", "-m", "skipped"), cwd=PROJECT_ROOT),
    ]
    calls: list[tuple[str, ...]] = []

    def fake_runner(command: tuple[str, ...], cwd: Path) -> int:
        calls.append(command)
        return 7 if len(calls) == 2 else 0

    exit_code = run_checks(checks, runner=fake_runner)

    assert exit_code == 7
    assert calls == [("python", "--version"), ("python", "-m", "missing")]
    output = capsys.readouterr().out
    assert "==> first" in output
    assert "==> second" in output
    assert "Release check failed: second exited with 7" in output
