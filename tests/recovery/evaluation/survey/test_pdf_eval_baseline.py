"""Baseline diagnostics preserve page identity even when Docling uses internal batches."""

from pathlib import Path

from book_ocr.recovery.evaluation.survey.pdf_eval.inputs import EvalPage, write_json
from book_ocr.recovery.evaluation.survey.pdf_eval.run import _baseline_rows


def test_baseline_image_placeholder_and_batch_ordinal(tmp_path: Path) -> None:
    source = tmp_path / "sample.pdf"
    pages = [
        EvalPage("p0004", source, 4, 512, 750, 150, 0),
        EvalPage("p0018", source, 18, 512, 750, 150, 0),
    ]
    write_json(
        tmp_path / "subset.json",
        {
            "status": "success",
            "pages": {"1": "<!-- image -->", "2": "Sample text"},
            "fallbacks": [
                {"page": 1, "kind": "ocr_without_osd"},
                {"page": 2, "kind": "single_cell_table_decode_limit"},
            ],
            "errors": [{"page_no": 2, "error_message": "Example warning"}],
        },
    )

    diagnostics = _baseline_rows(tmp_path, pages, source)
    first, second = diagnostics["pages"]
    assert first["status"] == "empty" and first["fallbacks"] == []
    assert diagnostics["ocr_batch_fallbacks"] == [{"batch_page": 1, "kind": "ocr_without_osd"}]
    assert second["pdf_page"] == 18 and second["status"] == "success"
    assert second["fallbacks"] == [{"page": 2, "kind": "single_cell_table_decode_limit"}]
    assert second["errors"] == [{"page_no": 2, "error_message": "Example warning"}]
