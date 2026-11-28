from typer.testing import CliRunner

from book_ocr.cli import app, main

RUNNER = CliRunner()


def test_info_command_reports_the_project_identity() -> None:
    result = RUNNER.invoke(app, ["info"])

    assert result.exit_code == 0, result.output
    assert "book-ocr" in result.output
    assert "book_ocr" in result.output


def test_main_returns_the_command_status() -> None:
    assert main(["info"]) == 0
    assert main(["no-such-command"]) == 2


def test_help_lists_the_recovery_commands() -> None:
    result = RUNNER.invoke(app, ["--help"])

    assert result.exit_code == 0
    for command in ("run", "status", "render", "project", "validate", "review-queue", "survey"):
        assert command in result.output
