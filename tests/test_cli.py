"""Tests for CLI module."""

import json
import re
import tempfile
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

from saassim import __version__
from saassim.cli import main


def strip_ansi(text: str) -> str:
    """Remove ANSI escape codes from text."""
    ansi_escape = re.compile(r"\x1b\[[0-9;]*m")
    return ansi_escape.sub("", text)


@pytest.fixture
def runner() -> CliRunner:
    """Create a CLI runner."""
    return CliRunner()


@pytest.fixture
def temp_dir() -> Path:
    """Create a temporary directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def config_file(temp_dir: Path) -> Path:
    """Create a test configuration file."""
    config = {
        "project": "test-project",
        "flags": {
            "test-bool": {
                "key": "test-bool",
                "name": "Test Boolean",
                "enabled": True,
                "default_variation": True,
            },
            "test-string": {
                "key": "test-string",
                "name": "Test String",
                "enabled": True,
                "variations": [
                    {"value": "blue", "weight": 50},
                    {"value": "green", "weight": 50},
                ],
                "default_variation": "blue",
            },
            "disabled-flag": {
                "key": "disabled-flag",
                "name": "Disabled Flag",
                "enabled": False,
                "default_variation": False,
            },
        },
        "segments": {
            "beta-users": {
                "key": "beta-users",
                "name": "Beta Users",
                "rules": [
                    {"attribute": "beta", "operator": "is_true"}
                ],
            },
        },
    }
    config_path = temp_dir / "config.json"
    config_path.write_text(json.dumps(config))
    return config_path


@pytest.fixture
def yaml_config_file(temp_dir: Path) -> Path:
    """Create a YAML configuration file."""
    config = {
        "project": "test-project",
        "flags": {
            "test-bool": {
                "key": "test-bool",
                "name": "Test Boolean",
                "enabled": True,
                "default_variation": True,
            },
        },
    }
    config_path = temp_dir / "config.yaml"
    config_path.write_text(yaml.dump(config))
    return config_path


@pytest.fixture
def config_with_logs(temp_dir: Path) -> tuple[Path, Path]:
    """Create a test configuration with logs directory."""
    config = {
        "project": "test-project",
        "flags": {
            "test-bool": {
                "key": "test-bool",
                "name": "Test Boolean",
                "enabled": True,
                "default_variation": True,
            },
        },
    }
    config_path = temp_dir / "config.json"
    config_path.write_text(json.dumps(config))
    logs_dir = temp_dir / "logs"
    logs_dir.mkdir(exist_ok=True)
    return config_path, logs_dir


class TestVersion:
    """Tests for version."""

    def test_version(self) -> None:
        """Test version is defined."""
        assert __version__ == "0.1.0"

    def test_cli_version(self, runner: CliRunner) -> None:
        """Test CLI version option."""
        result = runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "saassim, version 0.1.0" in result.output


class TestHelp:
    """Tests for help."""

    def test_cli_help(self, runner: CliRunner) -> None:
        """Test CLI help option."""
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "SaasSim - Offline SaaS simulator" in result.output

    def test_config_help(self, runner: CliRunner) -> None:
        """Test config group help."""
        result = runner.invoke(main, ["config", "--help"])
        assert result.exit_code == 0
        assert "Manage configuration" in result.output

    def test_flag_help(self, runner: CliRunner) -> None:
        """Test flag group help."""
        result = runner.invoke(main, ["flag", "--help"])
        assert result.exit_code == 0
        assert "Manage feature flags" in result.output

    def test_audit_help(self, runner: CliRunner) -> None:
        """Test audit group help."""
        result = runner.invoke(main, ["audit", "--help"])
        assert result.exit_code == 0
        assert "audit logs" in result.output.lower()


class TestInit:
    """Tests for init command."""

    def test_init_default(self, runner: CliRunner, temp_dir: Path) -> None:
        """Test init command with defaults."""
        with runner.isolated_filesystem(temp_dir=str(temp_dir)):
            result = runner.invoke(main, ["init"])
            assert result.exit_code == 0
            assert Path("saassim.json").exists()
            assert Path("logs").exists()

    def test_init_with_name(self, runner: CliRunner, temp_dir: Path) -> None:
        """Test init command with custom name."""
        with runner.isolated_filesystem(temp_dir=str(temp_dir)):
            result = runner.invoke(main, ["init", "--name", "my-project"])
            assert result.exit_code == 0
            # Check that the config file contains the project name
            config_content = Path("saassim.json").read_text()
            config_data = json.loads(config_content)
            assert config_data["project"] == "my-project"

    def test_init_yaml_format(self, runner: CliRunner, temp_dir: Path) -> None:
        """Test init command with YAML format."""
        with runner.isolated_filesystem(temp_dir=str(temp_dir)):
            result = runner.invoke(main, ["init", "--format", "yaml"])
            assert result.exit_code == 0
            assert Path("saassim.yaml").exists()


class TestConfig:
    """Tests for config commands."""

    def test_config_load_json(self, runner: CliRunner, config_file: Path) -> None:
        """Test loading JSON config."""
        result = runner.invoke(main, ["config", "load", str(config_file)])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "Loaded configuration" in output
        assert "test-project" in output

    def test_config_load_yaml(self, runner: CliRunner, yaml_config_file: Path) -> None:
        """Test loading YAML config."""
        result = runner.invoke(main, ["config", "load", str(yaml_config_file)])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "Loaded configuration" in output

    def test_config_show(self, runner: CliRunner, config_file: Path) -> None:
        """Test showing config."""
        result = runner.invoke(main, ["-c", str(config_file), "config", "show"])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "test-project" in output
        assert "test-bool" in output

    def test_config_show_json(self, runner: CliRunner, config_file: Path) -> None:
        """Test showing config as JSON."""
        result = runner.invoke(main, ["-c", str(config_file), "config", "show", "--format", "json"])
        assert result.exit_code == 0
        # Should be valid JSON
        assert "project" in result.output

    def test_config_validate(self, runner: CliRunner, config_file: Path) -> None:
        """Test validating config."""
        result = runner.invoke(main, ["config", "validate", str(config_file)])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "valid" in output.lower()

    def test_config_validate_invalid(self, runner: CliRunner, temp_dir: Path) -> None:
        """Test validating invalid config."""
        invalid_config = temp_dir / "invalid.json"
        invalid_config.write_text('{"project": 123}')  # Invalid type

        result = runner.invoke(main, ["config", "validate", str(invalid_config)])
        assert result.exit_code != 0


class TestFlag:
    """Tests for flag commands."""

    def test_flag_list(self, runner: CliRunner, config_file: Path) -> None:
        """Test listing flags."""
        result = runner.invoke(main, ["-c", str(config_file), "flag", "list"])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "test-bool" in output
        assert "test-string" in output

    def test_flag_list_filter_enabled(self, runner: CliRunner, config_file: Path) -> None:
        """Test listing enabled flags."""
        result = runner.invoke(main, ["-c", str(config_file), "flag", "list", "--enabled"])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "test-bool" in output
        assert "disabled-flag" not in output

    def test_flag_get(self, runner: CliRunner, config_file: Path) -> None:
        """Test getting flag details."""
        result = runner.invoke(main, ["-c", str(config_file), "flag", "get", "test-bool"])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "test-bool" in output
        assert "Test Boolean" in output

    def test_flag_get_not_found(self, runner: CliRunner, config_file: Path) -> None:
        """Test getting non-existent flag."""
        result = runner.invoke(main, ["-c", str(config_file), "flag", "get", "nonexistent"])
        assert result.exit_code != 0
        output = strip_ansi(result.output)
        assert "not found" in output.lower()

    def test_flag_enable(self, runner: CliRunner, config_file: Path) -> None:
        """Test enabling a flag."""
        # Use the config file directly
        result = runner.invoke(main, ["-c", str(config_file), "flag", "enable", "disabled-flag"])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "Enabled flag" in output

    def test_flag_disable(self, runner: CliRunner, config_file: Path) -> None:
        """Test disabling a flag."""
        result = runner.invoke(main, ["-c", str(config_file), "flag", "disable", "test-bool"])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "Disabled flag" in output

    def test_flag_create(self, runner: CliRunner, config_file: Path) -> None:
        """Test creating a flag."""
        result = runner.invoke(main, [
            "-c", str(config_file),
            "flag", "create", "new-flag",
            "--name", "New Flag",
            "--description", "A new flag",
        ])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "Created flag" in output

    def test_flag_delete(self, runner: CliRunner, config_file: Path) -> None:
        """Test deleting a flag."""
        result = runner.invoke(main, ["-c", str(config_file), "flag", "delete", "test-bool", "--force"])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "Deleted flag" in output


class TestEval:
    """Tests for eval command."""

    def test_eval_boolean_flag(self, runner: CliRunner, config_file: Path) -> None:
        """Test evaluating a boolean flag."""
        result = runner.invoke(main, [
            "-c", str(config_file),
            "eval", "test-bool",
            "--user-id", "user123",
        ])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "True" in output or "true" in output.lower()

    def test_eval_with_attributes(self, runner: CliRunner, config_file: Path) -> None:
        """Test evaluating with user attributes."""
        result = runner.invoke(main, [
            "-c", str(config_file),
            "eval", "test-bool",
            "--user-id", "user123",
            "--attr", "country:US",
            "--attr", "beta:true",
        ])
        assert result.exit_code == 0

    def test_eval_json_output(self, runner: CliRunner, config_file: Path) -> None:
        """Test evaluating with JSON output."""
        result = runner.invoke(main, [
            "-c", str(config_file),
            "eval", "test-bool",
            "--user-id", "user123",
            "--json",
        ])
        assert result.exit_code == 0
        # Should be valid JSON - strip any ANSI codes first
        clean_output = strip_ansi(result.output)
        data = json.loads(clean_output)
        assert data["flag_key"] == "test-bool"

    def test_eval_nonexistent_flag(self, runner: CliRunner, config_file: Path) -> None:
        """Test evaluating non-existent flag."""
        result = runner.invoke(main, [
            "-c", str(config_file),
            "eval", "nonexistent",
            "--user-id", "user123",
        ])
        assert result.exit_code == 0  # Returns default
        output = strip_ansi(result.output)
        assert "flag_not_found" in output.lower()


class TestSegment:
    """Tests for segment commands."""

    def test_segment_list(self, runner: CliRunner, config_file: Path) -> None:
        """Test listing segments."""
        result = runner.invoke(main, ["-c", str(config_file), "segment", "list"])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "beta-users" in output

    def test_segment_get(self, runner: CliRunner, config_file: Path) -> None:
        """Test getting segment details."""
        result = runner.invoke(main, ["-c", str(config_file), "segment", "get", "beta-users"])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "beta-users" in output
        assert "Beta Users" in output

    def test_segment_check_in_segment(self, runner: CliRunner, config_file: Path) -> None:
        """Test checking if user is in segment."""
        result = runner.invoke(main, [
            "-c", str(config_file),
            "segment", "check", "beta-users",
            "--user-id", "user123",
            "--attr", "beta:true",
        ])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "is in segment" in output.lower()

    def test_segment_check_not_in_segment(self, runner: CliRunner, config_file: Path) -> None:
        """Test checking if user is not in segment."""
        result = runner.invoke(main, [
            "-c", str(config_file),
            "segment", "check", "beta-users",
            "--user-id", "user123",
            "--attr", "beta:false",
        ])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "NOT in segment" in output


class TestAudit:
    """Tests for audit commands."""

    def test_audit_log_empty(self, runner: CliRunner, config_with_logs: tuple[Path, Path]) -> None:
        """Test audit log when empty."""
        config_path, logs_dir = config_with_logs
        result = runner.invoke(main, [
            "-c", str(config_path),
            "audit", "log",
        ])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "No audit logs" in output

    def test_audit_summary_empty(self, runner: CliRunner, config_with_logs: tuple[Path, Path]) -> None:
        """Test audit summary when empty."""
        config_path, logs_dir = config_with_logs
        result = runner.invoke(main, [
            "-c", str(config_path),
            "audit", "summary",
        ])
        assert result.exit_code == 0


class TestReplay:
    """Tests for replay command."""

    def test_replay_empty(self, runner: CliRunner, config_with_logs: tuple[Path, Path]) -> None:
        """Test replay when no logs."""
        config_path, logs_dir = config_with_logs
        result = runner.invoke(main, [
            "-c", str(config_path),
            "replay",
        ])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "No audit logs" in output


class TestEnv:
    """Tests for env commands."""

    def test_env_list_empty(self, runner: CliRunner, config_file: Path) -> None:
        """Test listing environments when none exist."""
        result = runner.invoke(main, ["-c", str(config_file), "env", "list"])
        assert result.exit_code == 0
        output = strip_ansi(result.output)
        assert "No environments" in output
