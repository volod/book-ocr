"""Exercise both Docling entry points without installing a recognition engine."""

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from book_ocr.recovery.evaluation.compare.baseline import docling as docling_lane
from book_ocr.recovery.evaluation.compare.baseline import lane as baseline
from book_ocr.recovery.evaluation.survey.envs import InstalledEnv
from book_ocr.recovery.recognition.engines.protocol import EngineUnavailable
from book_ocr.recovery.recognition.engines.runners import baseline_docling


@pytest.fixture
def docling_stub(monkeypatch):
    seen = []

    class Document:
        def num_pages(self):
            return 2

        def export_to_markdown(self, *, page_no):
            return "  Planted text  \n\n\n" if page_no == 1 else " "

    class Converter:
        def __init__(self, *, format_options):
            self.options = format_options["PDF"].pipeline_options
            seen.append(self.options)

        def convert(self, path):
            if self.options.do_ocr and self.options.ocr_options.lang == ["eng"]:
                raise RuntimeError("Tesseract unavailable")
            with pymupdf.open(path) as pdf:
                assert pdf.page_count > 0
            return SimpleNamespace(document=Document())

    def rapid_options(*, force_full_page_ocr):
        return SimpleNamespace(force_full_page_ocr=force_full_page_ocr, lang=[])

    options = SimpleNamespace(
        PdfPipelineOptions=SimpleNamespace,
        TableStructureOptions=SimpleNamespace,
        TesseractCliOcrOptions=SimpleNamespace,
        RapidOcrOptions=rapid_options,
    )
    for name, module in {
        "docling": SimpleNamespace(),
        "docling.datamodel": SimpleNamespace(pipeline_options=options),
        "docling.datamodel.base_models": SimpleNamespace(InputFormat=SimpleNamespace(PDF="PDF")),
        "docling.datamodel.pipeline_options": options,
        "docling.datamodel.accelerator_options": SimpleNamespace(
            AcceleratorDevice=SimpleNamespace(CUDA="cuda", AUTO="auto"),
            AcceleratorOptions=SimpleNamespace,
        ),
        "docling.document_converter": SimpleNamespace(
            DocumentConverter=Converter, PdfFormatOption=SimpleNamespace
        ),
        "torch": SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: True)),
    }.items():
        monkeypatch.setitem(sys.modules, name, module)
    return seen


def test_in_process_and_isolated_entry_use_the_same_docling_fallback(
    scan_pdf: Path, tmp_path: Path, docling_stub
) -> None:
    out = tmp_path / "baseline"
    sidecar = baseline.extract_baseline(scan_pdf, [4, 2], "eng", out)
    assert baseline.recorded_language(sidecar) == "eng"
    assert (out / "baseline.md").read_text() == "Planted text"
    assert [p["page"] for p in json.loads(sidecar.read_bytes())["pages"]] == [4, 2]
    with pymupdf.open(out / "subset.pdf") as subset, pymupdf.open(scan_pdf) as scan:
        assert subset[0].get_pixmap().samples == scan[3].get_pixmap().samples
    assert len(docling_stub) == 2
    assert docling_stub[0].ocr_options.lang == ["eng"]
    assert docling_stub[1].ocr_options.force_full_page_ocr
    assert docling_stub[1].accelerator_options.device == "cuda"
    raw = tmp_path / "raw.json"
    baseline_docling.main(str(scan_pdf), "eng", "1", str(raw))
    assert json.loads(raw.read_bytes())[0]["text"].strip() == "Planted text"
    assert docling_lane.extract_pages(scan_pdf, force_ocr=False) == {1: "Planted text"}


def test_docling_import_does_not_require_the_extra(scan_pdf, monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "docling", None)
    assert not baseline.docling_available()
    with pytest.raises(RuntimeError, match="missing docling dependency"):
        docling_lane.extract_pages(scan_pdf)


@pytest.mark.parametrize(
    ("mode", "message"),
    [
        ("timeout", "timed out"),
        ("exit", "synthetic failure"),
        ("bad-json", "not readable"),
        ("not-list", "not a list"),
        ("no-output", "exit 0"),
    ],
)
def test_isolated_baseline_reports_process_and_protocol_failures(
    scan_pdf, tmp_path, monkeypatch, mode, message
) -> None:
    _install_stub(tmp_path, monkeypatch, mode)
    with pytest.raises(EngineUnavailable, match=message):
        baseline.extract_baseline(scan_pdf, [1], "eng", tmp_path / "baseline")


def test_isolated_baseline_reads_page_rows(scan_pdf, tmp_path, monkeypatch) -> None:
    _install_stub(tmp_path, monkeypatch, "success")
    out = tmp_path / "baseline"
    sidecar = baseline.extract_baseline(scan_pdf, [2, 6], "eng", out)
    assert (out / "baseline.md").read_text() == "Only text"
    assert [p["n_chars"] for p in json.loads(sidecar.read_bytes())["pages"]] == [9, 0]


def _install_stub(tmp_path, monkeypatch, mode) -> None:
    interpreter = tmp_path / "book-docling" / "bin" / "python"
    env = InstalledEnv("docling", interpreter.parent.parent, interpreter, tmp_path / "freeze.txt")
    monkeypatch.setattr(baseline, "docling_available", lambda: False)
    monkeypatch.setattr(baseline, "installed_env", lambda *_: env)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))

    def run(argv, **kwargs):
        assert argv[:2] == [str(interpreter), "-I"]
        assert Path(argv[2]).is_file()
        assert argv[4:6] == ["eng", "1"]
        if mode == "timeout":
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        if mode == "exit":
            kwargs["stdout"].write("synthetic failure")
            return SimpleNamespace(returncode=1)
        payloads = {
            "bad-json": "{",
            "not-list": "{}",
            "success": '[null, {"page":"x"}, {"page":1,"text":"Only text"}, {"page":2,"text":null}]',
        }
        if mode in payloads:
            Path(argv[-1]).write_text(payloads[mode])
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(baseline.subprocess, "run", run)


def test_pdf_diagnostics_report_protected_and_missing_sources(tmp_path: Path) -> None:
    from book_ocr.support.pdf import inspect_pdf, is_image_only_pdf

    source = tmp_path / "protected.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(source, encryption=pymupdf.PDF_ENCRYPT_AES_128, user_pw="fixture")
    diagnostics = inspect_pdf(source)
    assert diagnostics.page_count == 1
    assert diagnostics.encrypted and diagnostics.needs_password
    assert diagnostics.embedded_text_chars is None and not is_image_only_pdf(diagnostics)
    missing = inspect_pdf(tmp_path / "missing.pdf")
    assert missing.error is not None and "could not open" in missing.error
