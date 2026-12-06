"""A flow reference: drafted from two planted engines, edited, agent-checked, accepted, scored."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.pilot_review import PilotAgentCheck
from book_ocr.recovery.evaluation.metrics.reference.transcription import (
    digest_pages,
    verify_reference_digest,
)
from book_ocr.recovery.evaluation.metrics.score import score_reference
from book_ocr.recovery.evaluation.pilot.prepare import DraftInput, prepare
from book_ocr.recovery.evaluation.pilot.session import Review
from book_ocr.recovery.evaluation.pilot.worksheet.server import WorksheetHandler
from book_ocr.recovery.pipeline.source import sha256_file
from book_ocr.testing.flow_pages import LAYOUT, flow_pdf
from book_ocr.testing.flow_pilot import (
    JOIN_ENGINE,
    LAYOUT_ENGINE,
    LINE_ENGINE,
    SPLIT_ENGINE,
    SWAP_ENGINE,
    TRUTH,
    planted_run,
    write_pilot,
    write_truth,
)
from tests.helpers.worksheet_http import worksheet_request
from tests.paths import REFERENCE_FIXTURE

_ENGINES = (LAYOUT_ENGINE, LINE_ENGINE, SPLIT_ENGINE, JOIN_ENGINE, SWAP_ENGINE)


@pytest.fixture(scope="module")
def pilot(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("flow-pilot")
    (root / "library").mkdir()
    pdf = flow_pdf(root / "library" / "planted.pdf")
    paths = {"pdf": pdf, "pilot": write_pilot(pdf, root / "pilot.json")}
    paths.update({engine: planted_run(pdf, root / "runs", engine) for engine in _ENGINES})
    paths["truth"] = write_truth(root / "truth")
    return paths


@pytest.fixture
def bundle(pilot: dict[str, Path], tmp_path: Path) -> Path:
    inputs = DraftInput(pilot["pdf"], pilot["pilot"], pilot[LAYOUT_ENGINE], pilot[LINE_ENGINE])
    prepare(inputs, tmp_path / "review")
    return tmp_path / "review"


def _texts(page: dict) -> list[tuple[str, list[str]]]:
    return [(item["kind"], [b["text"] for b in item["blocks"]]) for item in page["items"]]


def _truth_texts(number: int) -> list[tuple[str, list[str]]]:
    return [(kind, [LAYOUT[number][row][5] for row in rows]) for kind, rows in TRUTH[number]]


def test_the_predraft_holds_every_passage_the_builder_joins_as_one_item(bundle: Path) -> None:
    review = Review(bundle)
    for entry in review.manifest.pages:
        page = review.predraft(entry.id)
        assert page["reference_version"] == 2
        assert _texts(page) == _truth_texts(entry.number)
    assert "flow-" not in (bundle / "review.json").read_text(encoding="utf-8")


def _post(review: Review, page: str, body: dict) -> tuple[int, dict]:
    code, _, raw = worksheet_request(
        WorksheetHandler, {"review": review}, "POST", f"/api/page/{page}", body
    )
    return code, json.loads(raw)


def _get(review: Review, path: str) -> tuple[int, bytes]:
    code, _, raw = worksheet_request(WorksheetHandler, {"review": review}, "GET", path)
    return code, raw


def _check(review: Review, page: str, verdicts: list[dict], **change: object) -> PilotAgentCheck:
    checked = review.predraft(page)
    checked.update(change)
    return PilotAgentCheck.model_validate(
        {
            "schema_id": "book-ocr.pilot-agent-check",
            "schema_version": "1.0.0",
            "page_id": page,
            "predraft_sha256": sha256_file(review.predraft_path(page)),
            "checker": "agent",
            "checked_at": "2026-11-29T00:00:00+00:00",
            "page": checked,
            "verdicts": verdicts,
        }
    )


def _complete(page: dict) -> list[dict]:
    from book_ocr.recovery.evaluation.pilot.agent.check import required_verdicts

    return [
        {"item_id": item, "field": field, "verdict": "confirmed"}
        for item, field in required_verdicts(page)
    ]


def _first_check(review: Review) -> PilotAgentCheck:
    verdicts = _complete(review.predraft("p0001"))
    verdicts[0] = {"item_id": None, "field": "printed_page", "verdict": "unsure", "reason": "cut"}
    verdicts[1] = {
        "item_id": "i0001",
        "field": "flow",
        "verdict": "corrected",
        "evidence": {"x0": 40, "y0": 30, "x1": 860, "y1": 70},
    }
    return _check(review, "p0001", verdicts)


def _review_every_page(review: Review) -> dict:
    """Move p0001's heading down and back up, then accept every page as it starts."""
    sheet = json.loads(_get(review, "/api/page/p0001")[1])
    moved = json.loads(json.dumps(sheet["page"]))
    moved["items"][0], moved["items"][1] = moved["items"][1], moved["items"][0]
    saved = _post(review, "p0001", {"page": moved, "reviewer": "", "base": 0, "accept": False})
    body = {"page": sheet["page"], "reviewer": "Ada", "base": 1, "accept": True}
    accepted = _post(review, "p0001", body)
    others = [
        _post(
            review,
            page,
            {"page": review.worksheet(page)["page"], "reviewer": "Ada", "base": 0, "accept": True},
        )[0]
        for page in ("p0002", "p0003")
    ]
    assert (saved, accepted, others) == ((200, {"version": 1}), (200, {"version": 2}), [200, 200])
    return sheet


def test_the_worksheet_starts_from_the_agent_check(bundle: Path) -> None:
    review = Review(bundle)
    assert _get(review, "/flow.js")[0] == 200
    check = _first_check(review)
    assert review.record_check(check) == 1
    status = {row["id"]: row for row in review.status()}
    assert (status["p0001"]["agent_check"], status["p0001"]["unchecked"]) == (1, 0)
    assert status["p0002"]["agent_check"] is None
    sheet = json.loads(_get(review, "/api/page/p0001")[1])
    assert (sheet["agent"]["revision"], sheet["agent"]["missing"]) == (1, [])
    assert sheet["page"] == check.page
    assert json.loads(_get(review, "/api/page/p0001?version=agent")[1]) == check.page


def test_finalization_binds_acceptances_and_keeps_every_layer(bundle: Path) -> None:
    review = Review(bundle)
    check = _first_check(review)
    review.record_check(check)
    sheet = _review_every_page(review)
    output = review.finalize()
    record = json.loads((output / "acceptance.json").read_bytes())
    assert (record["schema_version"], record["agent_check_sha256"] is not None) == ("1.1.0", True)
    assert [row["agent_check"] for row in record["pages"]] == [1, None, None]
    pages = sorted((output / "pages").glob("*.json"))
    assert [row["page_sha256"] for row in record["pages"]] == [sha256_file(p) for p in pages]
    verify_reference_digest(output, output / "acceptance.json", review.manifest.source_sha256)
    # Each layer is still readable on its own: pre-draft, agent check, and both revisions.
    assert digest_pages(bundle / "predraft" / "pages") == review.manifest.predraft_sha256
    assert review.agent_check("p0001", 1) == check
    assert review.earlier_page("p0001", 1)["items"][0] == sheet["page"]["items"][1]
    assert review.earlier_page("p0001", 2) == sheet["page"]
    assert review.earlier_page("p0001", 0) == review.predraft("p0001")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"item_id": "i0001", "field": "latex", "verdict": "confirmed"}, "no applicable field"),
        ({"item_id": "i9999", "field": "text", "verdict": "confirmed"}, "no applicable field"),
        (
            {
                "item_id": "i0001",
                "field": "text",
                "verdict": "corrected",
                "evidence": {"x0": 0, "y0": 0, "x1": 9999, "y1": 10},
            },
            "outside the scan",
        ),
    ],
)
def test_an_agent_check_names_applicable_fields_and_scan_evidence(
    bundle: Path, change: dict, message: str
) -> None:
    review = Review(bundle)
    with pytest.raises(ValueError, match=message):
        review.record_check(_check(review, "p0001", [change]))
    assert review.status()[0]["agent_check"] is None


def test_an_agent_check_refuses_another_draft_and_unsupported_verdicts(bundle: Path) -> None:
    review = Review(bundle)
    check = _check(review, "p0001", [])
    stale = check.model_copy(update={"predraft_sha256": "0" * 64})
    with pytest.raises(ValueError, match="another pre-draft"):
        review.record_check(stale)
    with pytest.raises(ValueError, match="names its evidence"):
        _check(review, "p0001", [{"item_id": "i0001", "field": "text", "verdict": "corrected"}])
    with pytest.raises(ValueError, match="gives its reason"):
        _check(review, "p0001", [{"item_id": "i0001", "field": "text", "verdict": "unsure"}])
    figure = {**review.predraft("p0001")["items"][2], "kind": "passage"}
    with pytest.raises(ValueError, match="passage item holds a figure block"):
        review.record_check(_check(review, "p0001", [], items=[figure]))


def test_the_agent_check_command_and_status(bundle: Path, tmp_path: Path) -> None:
    review = Review(bundle)
    check = _check(review, "p0003", _complete(review.predraft("p0003"))[1:])
    path = tmp_path / "check.json"
    path.write_text(check.model_dump_json(), encoding="utf-8")
    runner = CliRunner()
    recorded = runner.invoke(book_app, ["pilot-review", "agent-check", str(bundle), str(path)])
    assert recorded.exit_code == 0, recorded.output
    status = runner.invoke(book_app, ["pilot-review", "status", str(bundle)])
    assert "agent check 1 with 1 field(s) unchecked" in status.output
    assert "0/3 pilot pages fully agent-checked" in status.output
    path.write_text("{}", encoding="utf-8")
    refused = runner.invoke(book_app, ["pilot-review", "agent-check", str(bundle), str(path)])
    assert refused.exit_code == 2


def _flow(pilot: dict[str, Path], engine: str) -> dict[int, tuple[float | None, int, int]]:
    report = score_reference(pilot["truth"], pilot[engine])
    (lane,) = report.lanes
    return {
        page.pdf_page: (
            page.flow_order_agreement.value,
            page.wrongly_split_passages,
            page.wrongly_joined_passages,
        )
        for page in lane.pages
    }


def test_each_planted_fault_lands_in_its_own_count(pilot: dict[str, Path]) -> None:
    assert _flow(pilot, LAYOUT_ENGINE) == {1: (1.0, 0, 0), 2: (1.0, 0, 0), 3: (1.0, 0, 0)}
    assert _flow(pilot, SPLIT_ENGINE) == {1: (1.0, 1, 0), 2: (1.0, 0, 0), 3: (1.0, 0, 0)}
    assert _flow(pilot, JOIN_ENGINE) == {1: (1.0, 0, 0), 2: (1.0, 0, 1), 3: (1.0, 0, 0)}
    assert _flow(pilot, SWAP_ENGINE) == {1: (1.0, 0, 0), 2: (1.0, 0, 0), 3: (0.0, 0, 0)}
    report = score_reference(pilot["truth"], pilot[SPLIT_ENGINE])
    rolled = report.lanes[0].by_page_class["multi_column"]
    assert (rolled.wrongly_split_passages, rolled.wrongly_joined_passages) == (1, 0)


_FIXTURE = REFERENCE_FIXTURE / "pages" / "p0001.json"
_ITEM = {"body": "passage", "page-number": "furniture"}


def _as_flow(page: dict) -> dict:
    blocks = sorted(page["blocks"], key=lambda block: block["reading_order"])
    items = [
        {
            "item_id": f"i{index}",
            "kind": _ITEM.get(block["kind"], block["kind"]),
            "blocks": [{key: value for key, value in block.items() if key != "reading_order"}],
        }
        for index, block in enumerate(blocks)
    ]
    rest = {key: value for key, value in page.items() if key != "blocks"}
    return {"reference_version": 2, **rest, "items": items}


def _submission(page, text_only: bool = False):
    from book_ocr.recovery.evaluation.metrics.layout.geometry import Box
    from book_ocr.recovery.evaluation.metrics.submission import HypBlock, PageSubmission

    blocks = tuple(
        HypBlock(
            block.block_id,
            block.kind,
            Box(block.region.x0, block.region.y0, block.region.x1, block.region.y1),
            block.reading_order,
            block.text,
            block.latex,
            None,
            block.caption_id,
            block.equation_number,
        )
        for block in page.blocks
    )
    return PageSubmission("book-ocr/plant", page.pdf_page, blocks, text_only)


def test_a_current_format_reference_scores_unchanged() -> None:
    from book_ocr.recovery.evaluation.metrics.page_score import score_page
    from book_ocr.recovery.evaluation.metrics.reference.transcription import parse_reference_page

    raw = json.loads(_FIXTURE.read_bytes())
    current = parse_reference_page(raw)
    flowed = parse_reference_page(_as_flow(raw))
    assert current.flow is None and flowed.flow is not None
    assert [b.model_dump() for b in flowed.blocks] == [
        b.model_dump() for b in sorted(current.blocks, key=lambda b: b.reading_order)
    ]
    flow_fields = {"flow_order_agreement", "wrongly_split_passages", "wrongly_joined_passages"}
    for text_only in (False, True):
        before = score_page(current, _submission(current, text_only)).model_dump()
        after = score_page(flowed, _submission(current, text_only)).model_dump()
        assert {k: v for k, v in before.items() if k not in flow_fields} == {
            k: v for k, v in after.items() if k not in flow_fields
        }
        assert before["flow_order_agreement"]["status"] == "not_applicable"
        assert before["wrongly_split_passages"] is None
    structured = score_page(flowed, _submission(current))
    assert structured.flow_order_agreement.value == 1.0
    assert (structured.wrongly_split_passages, structured.wrongly_joined_passages) == (0, 0)
    text_only = score_page(flowed, _submission(current, text_only=True))
    assert text_only.flow_order_agreement.status == "absent"
    assert text_only.wrongly_split_passages is None


def test_a_block_list_page_cannot_carry_a_flow() -> None:
    from book_ocr.recovery.evaluation.metrics.reference.transcription import parse_reference_page

    raw = json.loads(_FIXTURE.read_bytes())
    with pytest.raises(ValueError, match="reference_version 2"):
        parse_reference_page(
            {**raw, "flow": [{"item_id": "i", "kind": "passage", "block_ids": ["x"]}]}
        )
    flowed = _as_flow(raw)
    flowed["items"].append({**flowed["items"][0]})
    with pytest.raises(ValueError, match="item ids repeat"):
        parse_reference_page(flowed)


_HEAD = "The planted passage reaches the foot of the left column and"
_TAIL = "carries on at the head of the right column."


def _two_columns(stray: bool):
    from book_ocr.recovery.evaluation.metrics.layout.geometry import Box
    from book_ocr.recovery.evaluation.metrics.submission import HypBlock, PageSubmission

    def block(name: str, box: Box, order: int, text: str) -> HypBlock:
        return HypBlock(name, "body", box, order, text, None, None, None, None)

    regions = (
        block("head", Box(50, 1100, 480, 1300), 0, _HEAD),
        block("tail", Box(520, 200, 950, 260), 1, _TAIL),
    )
    lines = [
        block("head-line", Box(52, 1102, 478, 1298), 0, _HEAD),
        block("tail-line", Box(522, 202, 948, 258), 1, _TAIL),
    ]
    if stray:
        lines.append(block("stray", Box(600, 20, 900, 60), 2, "a stray mark at the edge"))
    return PageSubmission("layout", 1, regions, False), PageSubmission(
        "lines", 1, tuple(lines), False
    )


def _passages(turned: bool, stray: bool = True) -> list[list[str]]:
    from book_ocr.recovery.evaluation.pilot.merge import merge_readings

    blocks, _notes, items = merge_readings(*_two_columns(stray), 1000.0, turned=turned)
    text = {block["block_id"]: block["text"] for block in blocks}
    return [[text[block_id] for block_id in item["block_ids"]] for item in items]


def test_a_line_no_region_owns_does_not_break_a_column_turn() -> None:
    # The stray line sits at the top of the page, so the merge places it first.
    assert _passages(turned=False) == [["a stray mark at the edge"], [_HEAD, _TAIL]]
    assert _passages(turned=False, stray=False) == [[_HEAD, _TAIL]]


def test_the_old_flow_over_every_block_split_the_turn() -> None:
    from book_ocr.recovery.document.flow.page import PageBlock, page_flow

    boxes = ((50, 1100, 480, 1300, _HEAD), (520, 200, 950, 260, _TAIL))
    page = [
        PageBlock(f"r{i}", "body", t, (a, b, c, d), None, True)
        for i, (a, b, c, d, t) in enumerate(boxes)
    ]
    stray = PageBlock("s", "body", "a stray mark at the edge", (600, 20, 900, 60))
    assert [item.members for item in page_flow(page, 1000.0)] == [(0, 1)]
    assert page_flow([*page, stray], 1000.0)[0].members == (0,)


def test_a_turned_page_takes_no_join_in_the_draft_or_the_score() -> None:
    from dataclasses import replace

    from book_ocr.recovery.evaluation.metrics.layout.flow import flow_counts
    from book_ocr.recovery.evaluation.metrics.reference.transcription import parse_reference_page

    assert _passages(turned=True) == [["a stray mark at the edge"], [_HEAD], [_TAIL]]
    layout, _lines = _two_columns(stray=False)
    region = {"x0": 50, "y0": 1100, "x1": 480, "y1": 1300}
    reference = parse_reference_page(
        {
            "reference_version": 2,
            "pdf_page": 1,
            "page_class": "multi_column",
            "printed_page": None,
            "width": 1000,
            "height": 1400,
            "items": [
                {
                    "item_id": "i1",
                    "kind": "passage",
                    "blocks": [
                        {"block_id": "h", "kind": "body", "region": region, "text": _HEAD},
                        {
                            "block_id": "t",
                            "kind": "body",
                            "region": {"x0": 520, "y0": 200, "x1": 950, "y1": 260},
                            "text": _TAIL,
                        },
                    ],
                }
            ],
        }
    )
    upright = flow_counts(reference, layout)
    turned = flow_counts(reference, replace(layout, turned=True))
    assert upright is not None and turned is not None
    assert (upright.wrong_splits, turned.wrong_splits) == (0, 1)


def test_a_lone_caption_line_beside_a_table_stays_a_caption() -> None:
    from book_ocr.recovery.document.flow.page import PageBlock, lone_kind

    table = PageBlock("t", "table", "mass | 12", (100, 300, 900, 600), None, True)
    figure = PageBlock("f", "figure", "", (100, 700, 900, 1000), None, True)
    caption = PageBlock("c", "body", "Table 5-1. Planted masses.", (100, 250, 900, 290))
    label = PageBlock("l", "body", "thrust axis label", (300, 800, 500, 830))
    assert lone_kind(caption, [table, figure], 1000.0) == "caption"
    assert lone_kind(label, [table, figure], 1000.0) == "aside"
