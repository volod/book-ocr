from typer.testing import CliRunner

from book_ocr.cli import book_app, main

RUNNER = CliRunner()


def test_info_command_reports_the_project_identity() -> None:
    result = RUNNER.invoke(book_app, ["info"])

    assert result.exit_code == 0, result.output
    assert "book-ocr" in result.output
    assert "book_ocr" in result.output


def test_main_returns_the_command_status() -> None:
    assert main(["info"]) == 0
    assert main(["no-such-command"]) == 2


def test_help_lists_the_recovery_commands() -> None:
    result = RUNNER.invoke(book_app, ["--help"])

    assert result.exit_code == 0
    for command in ("run", "status", "render", "ontology", "project", "validate", "review-queue"):
        assert command in result.output


def test_installed_commands_report_scan_progress_and_refusals(tmp_path, monkeypatch) -> None:
    from book_ocr.testing.scan import make_scan

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    (tmp_path / "source").mkdir()
    scan = make_scan(tmp_path / "source" / "scan.pdf")

    def invoke(*args):
        return RUNNER.invoke(book_app, [str(arg) for arg in args])

    result = invoke("run", scan, "--pages", "1-2", "--stages", "render", "--dry-run")
    assert result.exit_code == 0, result.output
    assert "2 page(s) selected" in result.output
    assert not (tmp_path / "data").exists()
    for args, message in (
        (("run",), "a source PDF is required"),
        (("run", scan, "--stage-model", "render"), "must be <stage>"),
        (("run", scan, "--stages", "render", "--stage-model", "other=x"), "not configured"),
        (("run", scan, "--pages", "999", "--dry-run"), "refused"),
        (("status", tmp_path / "missing"), "config.json"),
    ):
        refused = invoke(*args)
        assert refused.exit_code == 2 and message in refused.output, refused.output
    started = invoke("run", scan, "--pages", "1-2")
    assert started.exit_code == 0, started.output
    (run,) = (tmp_path / "data" / "book-ocr").iterdir()
    status = invoke("status", run)
    assert status.exit_code == 0 and "p0001 pdf-page=1" in status.output
    assert "p0001 pdf-page=1" not in invoke("status", run, "--show", "open").output
    assert '"n_pages": 2' in invoke("status", run, "--json").output
    dry_resume = invoke("run", "--resume", run, "--dry-run")
    assert dry_resume.exit_code == 0 and "resume" in dry_resume.output
    assert "drop" in invoke("run", "--resume", run, "--pages", "1").output
    resumed = invoke("run", "--resume", run)
    assert resumed.exit_code == 0 and "cached 2" in resumed.output


def test_run_revalidates_a_published_vault(tmp_path, monkeypatch) -> None:
    from types import SimpleNamespace

    from book_ocr.recovery.publication import validate
    from book_ocr.recovery.publication.vault.constants import (
        RENDER_MANIFEST_FILENAME,
        VAULT_DIRNAME,
    )
    from book_ocr.testing.scan import make_scan

    source = tmp_path / "source"
    source.mkdir()
    scan = make_scan(source / "scan.pdf")
    runs = tmp_path / "runs"
    started = RUNNER.invoke(book_app, ["run", str(scan), "--pages", "1", "--out-dir", str(runs)])
    assert started.exit_code == 0, started.output
    (run,) = runs.iterdir()
    vault = run / VAULT_DIRNAME / "published"
    (vault / "metadata").mkdir(parents=True)
    (vault / "metadata" / RENDER_MANIFEST_FILENAME).touch()
    (vault.parent / "unpublished").mkdir()
    (vault.parent / ".partial").mkdir()

    def audit(path, run_dir):
        assert path == vault and run_dir == run
        finding = SimpleNamespace(file="chapter.md", check="link", detail="link absent")
        return SimpleNamespace(ok=False, findings=[finding])

    monkeypatch.setattr(validate, "validate_book", audit)
    args = ["run", "--resume", str(run)]
    failed = RUNNER.invoke(book_app, args)
    assert failed.exit_code == 1 and "link absent" in failed.output

    def unreadable(_path, _run_dir):
        raise ValueError("unreadable vault")

    monkeypatch.setattr(validate, "validate_book", unreadable)
    refused = RUNNER.invoke(book_app, args)
    assert refused.exit_code == 1 and "unreadable vault" in refused.output


def test_mounted_registry_is_used_for_dry_run_resume_and_status(tmp_path) -> None:
    import typer

    from book_ocr.cli.context import set_stage_registry
    from book_ocr.recovery.stages import StageRegistry
    from book_ocr.recovery.stages.fake import FakeOcrStage
    from book_ocr.recovery.stages.render import RenderStage
    from book_ocr.testing.scan import make_scan

    class MountedOcr(FakeOcrStage):
        name = "mounted-fixture"

    mounted = typer.Typer()

    @mounted.callback()
    def setup(ctx: typer.Context) -> None:
        set_stage_registry(ctx, StageRegistry((RenderStage(), MountedOcr())))

    mounted.add_typer(book_app, name="book")
    source = tmp_path / "source"
    source.mkdir()
    scan = make_scan(source / "scan.pdf")
    out = tmp_path / "runs"
    start = [
        "run",
        str(scan),
        "--pages",
        "1",
        "--stages",
        "render,mounted-fixture",
        "--out-dir",
        str(out),
    ]
    dry_run = RUNNER.invoke(mounted, ["book", *start, "--dry-run"])
    assert dry_run.exit_code == 0 and not out.exists(), dry_run.output
    result = RUNNER.invoke(mounted, ["book", *start])
    assert result.exit_code == 0, result.output
    (run,) = out.iterdir()
    resume = ["run", "--resume", str(run)]
    assert RUNNER.invoke(mounted, ["book", *resume, "--dry-run"]).exit_code == 0
    assert "cached 2" in RUNNER.invoke(mounted, ["book", *resume]).output
    assert "mounted-fixture=done" in RUNNER.invoke(mounted, ["book", "status", str(run)]).output
    refused = RUNNER.invoke(book_app, [*start, "--dry-run"])
    assert refused.exit_code == 2 and "mounted-fixture" in refused.output
