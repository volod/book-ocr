"""MinerU index and list lines nested without a box are text, and the parser change is keyed."""

from book_ocr.recovery.recognition.engines.parse.middle import parse_middle
from book_ocr.recovery.recognition.engines.registry import default_adapter_registry
from book_ocr.recovery.stages.recognize import LAYOUT_STAGE, EngineStage

_LINES = ("Coriolis force ....138", "Coronal holes ....128", "Cosmic Background Explorer ....409")


def _nested(kind: str) -> dict[str, object]:
    """The shape MinerU 4.2 writes for an index column: boxless `text` items holding spans."""
    return {
        "type": kind,
        "bbox": [0.1, 0.1, 0.4, 0.9],
        "content": [
            {"type": "text", "content": [{"type": "text", "content": line}]} for line in _LINES
        ],
    }


def test_a_boxless_index_column_is_one_block_of_its_lines() -> None:
    payload = {"schema": "docvortex.middle", "pages": [{"blocks": [_nested("index")]}]}
    proposed = parse_middle(payload, 1000, 2000)
    assert len(proposed) == 1
    assert proposed[0].kind == "body"
    assert proposed[0].text == "\n".join(_LINES)
    assert "{'type'" not in proposed[0].text


def test_a_boxless_list_keeps_inline_math_in_its_lines() -> None:
    block = {
        "type": "list",
        "bbox": [0.1, 0.1, 0.9, 0.3],
        "content": [
            {
                "type": "text",
                "content": [
                    {"type": "text", "content": "mass "},
                    {"type": "equation_inline", "content": "m"},
                ],
            },
            {"type": "text", "content": [{"type": "text", "content": "thrust"}]},
        ],
    }
    payload = {"schema": "docvortex.middle", "pages": [{"blocks": [block]}]}
    proposed = parse_middle(payload, 1000, 2000)
    assert [item.text for item in proposed] == ["mass $m$\nthrust"]


def test_the_middle_parser_revision_is_in_the_mineru_cache_key_only() -> None:
    stage = EngineStage(LAYOUT_STAGE, default_adapter_registry())
    mineru = stage.effective_params({"engine": "mineru-standard"}, None, None, 1)
    rapid = stage.effective_params({"engine": "rapidocr"}, None, None, 1)
    assert mineru["parser_revision"] == "2"
    assert "parser_revision" not in rapid
    assert "parser_revision" not in stage.effective_params({"engine": "fake"}, None, None, 1)
