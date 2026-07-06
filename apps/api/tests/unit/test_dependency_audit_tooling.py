import tomllib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]


def test_python_dependency_audit_tooling_is_configured() -> None:
    pyproject_path = PROJECT_ROOT / "apps" / "api" / "pyproject.toml"

    with pyproject_path.open("rb") as pyproject_file:
        pyproject = tomllib.load(pyproject_file)

    dev_dependencies = pyproject["project"]["optional-dependencies"]["dev"]

    assert any(dependency.startswith("pip-audit") for dependency in dev_dependencies)
