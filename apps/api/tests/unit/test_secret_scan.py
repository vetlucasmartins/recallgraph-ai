from pathlib import Path

from recallgraph_api.security.secret_scan import SecretFinding, scan_paths


def test_secret_scan_flags_common_key_shapes_and_populated_env_files(tmp_path: Path) -> None:
    sec_user_agent_name = "SEC" + "_USER_AGENT"
    database_url_name = "DATABASE" + "_URL"
    database_url_value = (
        "postgresql://recallgraph:" + "prod-secret" + "@db.example.com/recallgraph"
    )
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "OPENFDA_API_KEY=abc123",
                f"{sec_user_agent_name}=Analyst analyst@example.com",
                f"{database_url_name}={database_url_value}",
            ]
        ),
        encoding="utf-8",
    )
    source_file = tmp_path / "client.py"
    source_file.write_text(
        'OPENAI_API_KEY = "sk-proj-' + ("a" * 48) + '"\n',
        encoding="utf-8",
    )

    findings = scan_paths([tmp_path])
    finding_ids = {finding.rule_id for finding in findings}

    assert "populated-env-file" in finding_ids
    assert "sec-user-agent-value" in finding_ids
    assert "database-url-password" in finding_ids
    assert "common-api-key" in finding_ids


def test_secret_scan_ignores_examples_dependency_folders_and_local_defaults(
    tmp_path: Path,
) -> None:
    env_example = tmp_path / ".env.example"
    env_example.write_text("OPENFDA_API_KEY=\nSEC_USER_AGENT=\n", encoding="utf-8")
    node_modules = tmp_path / "node_modules"
    node_modules.mkdir()
    (node_modules / "fixture.js").write_text('token = "sk-proj-' + ("b" * 48) + '"\n')
    compose = tmp_path / "docker-compose.yml"
    compose.write_text(
        "DATABASE_URL: ${DATABASE_URL:-postgresql+asyncpg://recallgraph:"
        "recallgraph@postgres:5432/recallgraph}\n",
        encoding="utf-8",
    )

    assert scan_paths([tmp_path]) == []


def test_secret_finding_redacts_secret_values() -> None:
    finding = SecretFinding(
        path=Path("example.py"),
        line_number=1,
        rule_id="common-api-key",
        message="common API key shape",
        excerpt='api_key = "sk-proj-' + ("c" * 48) + '"',
    )

    assert "sk-proj-" not in finding.as_dict()["excerpt"]
    assert "[redacted]" in finding.as_dict()["excerpt"]
