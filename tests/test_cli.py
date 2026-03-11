"""Tests for CLI module."""

import re

from click.testing import CliRunner

from saassim import __version__
from saassim.cli import main


def strip_ansi(text: str) -> str:
    """Remove ANSI escape codes from text."""
    ansi_escape = re.compile(r"\x1b\[[0-9;]*m")
    return ansi_escape.sub("", text)


def test_version():
    """Test version is defined."""
    assert __version__ == "0.1.0"


def test_cli_version():
    """Test CLI version option."""
    runner = CliRunner()
    result = runner.invoke(main, ["--version"])
    assert result.exit_code == 0
    assert "saassim, version 0.1.0" in result.output


def test_cli_help():
    """Test CLI help option."""
    runner = CliRunner()
    result = runner.invoke(main, ["--help"])
    assert result.exit_code == 0
    assert "SaasSim - Offline SaaS simulator" in result.output


def test_init_command():
    """Test init command."""
    runner = CliRunner()
    result = runner.invoke(main, ["init"])
    assert result.exit_code == 0
    output = strip_ansi(result.output)
    assert "Initializing SaasSim project" in output


def test_start_command():
    """Test start command."""
    runner = CliRunner()
    result = runner.invoke(main, ["start"])
    assert result.exit_code == 0
    output = strip_ansi(result.output)
    assert "Starting SaasSim on port 8080" in output


def test_start_command_custom_port():
    """Test start command with custom port."""
    runner = CliRunner()
    result = runner.invoke(main, ["start", "--port", "3000"])
    assert result.exit_code == 0
    output = strip_ansi(result.output)
    assert "Starting SaasSim on port 3000" in output


def test_flag_command_enabled():
    """Test flag command with enabled state."""
    runner = CliRunner()
    result = runner.invoke(main, ["flag", "test-feature", "--enabled"])
    assert result.exit_code == 0
    output = strip_ansi(result.output)
    assert "Feature flag 'test-feature' is now enabled" in output


def test_flag_command_disabled():
    """Test flag command with disabled state."""
    runner = CliRunner()
    result = runner.invoke(main, ["flag", "test-feature", "--disabled"])
    assert result.exit_code == 0
    output = strip_ansi(result.output)
    assert "Feature flag 'test-feature' is now disabled" in output

