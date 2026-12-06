"""The flow builder's joins and moves, one rule at a time, on hand-placed blocks."""

from book_ocr.recovery.document.flow.build import build_flow
from book_ocr.recovery.document.flow.constants import JOIN_UNCLEAR, PLACEMENT_UNCLEAR
from book_ocr.recovery.document.flow.types import FlowBlock, FlowItem, FlowRules, NumberKey
from book_ocr.recovery.publication.citations.grammar import load_grammar
from book_ocr.recovery.publication.vault.text.flow_units import caption_number, citation_reader

_GRAMMAR = load_grammar(None)
_RULES = FlowRules(citation_reader(_GRAMMAR))
_WIDTH = 900.0


def _block(
    role: str,
    text: str,
    x: float,
    y: float,
    page: int = 1,
    *,
    number: NumberKey | None = None,
    paragraph: bool = True,
) -> FlowBlock:
    return FlowBlock(
        key=f"p{page}-{x:.0f}-{y:.0f}",
        pdf_page=page,
        role=role,
        text=text,
        box=(x, y, x + 250, y + 60),
        page_width=_WIDTH,
        paragraph=paragraph,
        number=number,
    )


def _texts(blocks: list[FlowBlock], item: FlowItem) -> str:
    return " ".join(blocks[index].text for index in item.members)


def _flow(blocks: list[FlowBlock], rules: FlowRules = _RULES) -> list[str]:
    return [_texts(blocks, item) for item in build_flow(blocks, rules)]


def test_three_columns_join_and_the_page_carries_the_tail() -> None:
    blocks = [
        _block("body", "First column ends and", 40, 1000),
        _block("body", "the second column goes on and", 320, 100),
        _block("running-header", "Planted Header", 40, 20, 2),
        _block("body", "the next page finishes it.", 40, 100, 2),
    ]
    items = build_flow(blocks, _RULES)
    assert [item.kind for item in items] == ["passage", "furniture"]
    assert items[0].joins == ("column", "page")
    assert _texts(blocks, items[0]).endswith("finishes it.")


def test_an_interrupting_figure_and_aside_follow_the_joined_passage() -> None:
    blocks = [
        _block("body", "A sentence runs into", 40, 100),
        _block("figure", "", 40, 200),
        _block("caption", "Figure 2-1. A sketch.", 40, 300, number=("figure", "2-1")),
        _block("unknown", "BOXED note", 40, 380),
        _block("body", "the rest of it.", 40, 460),
    ]
    assert _flow(blocks) == [
        "A sentence runs into the rest of it.",
        " Figure 2-1. A sketch.",
        "BOXED note",
    ]


def test_an_open_passage_before_a_capital_is_flagged_and_kept_apart() -> None:
    blocks = [
        _block("body", "This stops at the column foot and", 40, 1000),
        _block("body", "Another paragraph opens here.", 320, 100),
    ]
    items = build_flow(blocks, _RULES)
    assert len(items) == 2 and items[0].flags == (JOIN_UNCLEAR,) and not items[0].joins


def test_a_vertical_gap_in_one_column_is_a_paragraph_break() -> None:
    blocks = [
        _block("body", "transfer, 11", 40, 100),
        _block("body", "propulsion, 14", 40, 300),
    ]
    assert _flow(blocks) == ["transfer, 11", "propulsion, 14"]
    across = [blocks[0], _block("body", "trajectory, 12", 470, 100)]
    assert _flow(across, FlowRules(_RULES.cites, joins=False)) == ["transfer, 11", "trajectory, 12"]


def test_cited_tables_follow_their_citation_and_an_uncited_figure_stays() -> None:
    blocks = [
        _block("table", "a | 1", 40, 100, number=("table", "3-1")),
        _block("body", "Table 3-1 holds the masses.", 40, 300),
        _block("figure", "", 40, 400),
        _block("body", "The next page cites Table 3-2.", 40, 700),
        _block("body", "A later page opens.", 40, 100, 2),
        _block("table", "b | 2", 40, 300, 2, number=("table", "3-2")),
    ]
    items = build_flow(blocks, _RULES)
    assert [_texts(blocks, item) for item in items] == [
        "Table 3-1 holds the masses.",
        "a | 1",
        "",
        "The next page cites Table 3-2.",
        "b | 2",
        "A later page opens.",
    ]
    assert [item.moved for item in items] == [False, True, False, False, True, False]


def test_a_citation_two_pages_back_moves_nothing() -> None:
    blocks = [
        _block("body", "Table 4-1 is far ahead.", 40, 100),
        _block("body", "Middle page.", 40, 100, 2),
        _block("table", "c | 3", 40, 100, 3, number=("table", "4-1")),
    ]
    assert not any(item.moved for item in build_flow(blocks, _RULES))


def test_a_formula_inside_its_sentence_stays_and_a_shared_number_is_flagged() -> None:
    bound = [
        _block("body", "The energy is", 40, 100),
        _block("formula", "E = mc^2", 40, 200, number=("equation", "5-1")),
        _block("body", "where Eq. 5-1 holds.", 40, 300),
    ]
    assert not any(item.moved for item in build_flow(bound, _RULES))
    colon = [
        _block("body", "The received power is:", 40, 100),
        _block("formula", "P = G/d^2", 40, 200, number=("equation", "21-1")),
        _block("body", "This equation is intuitive.", 40, 300),
        _block("body", "Equation 21-1 holds for large apertures.", 40, 500),
    ]
    assert not any(item.moved for item in build_flow(colon, _RULES))
    shared = [
        _block("table", "a | 1", 40, 100, number=("table", "6-1")),
        _block("body", "Table 6-1 is cited.", 40, 300),
        _block("table", "b | 2", 40, 500, number=("table", "6-1")),
    ]
    items = build_flow(shared, _RULES)
    assert not any(item.moved for item in items)
    assert [PLACEMENT_UNCLEAR in item.flags for item in items] == [True, False, True]


def test_bullets_are_one_list_and_a_table_caption_binds_its_table() -> None:
    blocks = [
        _block("body", "\u2022 first entry", 40, 100, paragraph=False),
        _block("body", "\u2022 second entry", 40, 130, paragraph=False),
        _block("caption", "Table 7-1. Loads.", 40, 300),
        _block("table", "d | 4", 40, 340),
    ]
    items = build_flow(blocks, _RULES)
    assert [item.kind for item in items] == ["list", "table"]
    assert len(items[0].runs) == 2
    assert caption_number("Table 7-1. Loads.", _GRAMMAR) == ("table", "7-1")
    assert caption_number("Fig. 10-33. The geometry.", _GRAMMAR) == ("figure", "10-33")
    assert caption_number("Loads by stage.", _GRAMMAR) is None


def test_paragraph_regions_on_one_page_stay_paragraphs_and_lines_still_join() -> None:
    region = "A finished paragraph region holds several lines of text in one tall box. " * 3
    regions = [
        FlowBlock("r1", 1, "body", region.strip(), (40, 100, 430, 300), _WIDTH),
        FlowBlock("r2", 1, "body", "Next paragraph " + region, (40, 305, 430, 505), _WIDTH),
    ]
    assert len(build_flow(regions, _RULES)) == 2
    lines = [
        FlowBlock("l1", 1, "body", "A line that runs on.", (40, 100, 430, 125), _WIDTH),
        FlowBlock("l2", 1, "body", "The next line of it.", (40, 124, 430, 149), _WIDTH),
    ]
    assert len(build_flow(lines, _RULES)) == 1


def test_an_indented_line_below_is_not_a_column_and_a_margin_box_is_not_an_interruption() -> None:
    indented = [
        _block("body", "The rate follows from", 40, 100),
        _block("body", "(10-28) and the rest", 400, 300),
    ]
    items = build_flow(indented, _RULES)
    assert len(items) == 2 and not items[0].flags
    margin = [
        _block("body", "A line stops at a gap and", 40, 100),
        _block("unknown", "", 860, 20),
        _block("body", "goes on further down.", 40, 400),
    ]
    assert len(build_flow(margin, _RULES)) == 3


def test_a_numbered_entry_after_an_open_one_is_flagged_and_a_number_continues() -> None:
    entries = [
        _block("body", "4. The spacecraft is protected during launch", 40, 1000),
        _block("body", "5. The radio frequencies are limited", 320, 100),
    ]
    items = build_flow(entries, _RULES)
    assert len(items) == 2 and items[0].flags == (JOIN_UNCLEAR,)
    number = [entries[0], _block("body", "715.2 days later it arrives.", 320, 100)]
    assert len(build_flow(number, _RULES)) == 1


def test_diagram_labels_unread_ink_and_a_colon_index_line_do_not_join() -> None:
    labels = [
        _block("body", "Test of Operational Units", 40, 700),
        _block("body", "ly Engineering", 400, 640),
        _block("body", "Body text continues below the diagram.", 40, 900),
    ]
    assert len(build_flow(labels, _RULES)) == 3
    unread = [
        _block("body", "and was visible to the naked", 40, 100),
        _block("unknown", "", 40, 170),
        _block("body", "8-month flight.", 40, 240),
    ]
    assert len(build_flow(unread, _RULES)) == 3
    footer = [
        _block("body", "the resolving instrument.", 40, 1000, paragraph=False),
        _block("body", ": Table 17-4, Fig. 17-6, Eq. 17-44", 40, 1030, paragraph=False),
        _block("body", "17-5. Diffraction-limited resolution", 40, 100, 2),
    ]
    assert [item.kind for item in build_flow(footer, _RULES)] == ["passage", "aside", "passage"]


def test_two_cells_on_one_row_are_not_a_gutter_split_and_furniture_does_not_free_a_formula() -> (
    None
):
    cells = [
        _block("body", ".. Calibrated", 500, 400),
        _block("body", "miss the rest", 1000, 400),
        _block("body", "Body text sits below both.", 500, 900),
    ]
    assert len(build_flow(cells, _RULES)) == 3
    led = [
        _block("body", "The received power is:", 40, 100),
        _block("page-number", "632", 40, 20),
        _block("formula", "P = G/d^2", 40, 200, number=("equation", "21-1")),
        _block("body", "This equation is intuitive.", 40, 300),
        _block("body", "Equation 21-1 holds for large apertures.", 40, 500),
    ]
    assert not any(item.moved for item in build_flow(led, _RULES))


def test_turned_pages_footer_echoes_tall_regions_and_dash_bullets() -> None:
    blocks = [
        _block("body", "This stops at the column foot and", 40, 1000),
        _block("body", "the next column goes on.", 320, 100),
    ]
    assert len(build_flow(blocks, FlowRules(_RULES.cites, turned=frozenset({1})))) == 2
    echo = [
        _block("body", "Heat moves inside. Table 22-12, Fig. 22-19, Eq. 22-25", 40, 100),
        _block("figure", "", 40, 200),
        _block("caption", "Fig. 22-19. Heat transfer.", 40, 400, number=("figure", "22-19")),
        _block("body", "A later passage.", 40, 500),
    ]
    assert not any(item.moved for item in build_flow(echo, _RULES))
    tall = "A finished region of several lines holds a whole paragraph of text. " * 4
    mixed = [
        FlowBlock("t1", 1, "body", tall.strip(), (40, 100, 430, 220), _WIDTH),
        FlowBlock("t2", 1, "body", "Trading demands:", (40, 222, 430, 247), _WIDTH),
        FlowBlock("t3", 1, "body", "- first entry", (40, 250, 430, 275), _WIDTH),
        FlowBlock("t4", 1, "body", "- second entry", (40, 278, 430, 303), _WIDTH),
    ]
    assert [item.kind for item in build_flow(mixed, _RULES)] == ["passage", "passage", "list"]


def test_specks_and_labels_are_not_prose_and_an_ocr_footer_is_an_index_line() -> None:
    specks = [
        _block("body", "AIAA Atmospheric Flight Mecha", 40, 1000),
        _block("body", "a", 470, 20),
    ]
    assert len(build_flow(specks, _RULES)) == 2 and not build_flow(specks, _RULES)[0].flags
    edge = FlowBlock("e", 1, "body", "yr. % of", (0, 900, 60, 930), _WIDTH)
    assert build_flow([edge], _RULES)[0].kind == "furniture"
    footer = _block("body", "\u2018Table 5-134, Fig. 5-64, Bq. 5-0", 40, 1100)
    assert build_flow([footer], _RULES)[0].kind == "aside"


def test_a_misread_footnote_a_cut_letter_and_a_bullet_head_do_not_join() -> None:
    misread = [
        _block("body", "troubleshooting quality assurance must approve and maintain", 40, 100),
        _block("body", "* Quality assurance must approve and main!", 40, 170),
        _block("body", "of the exact steps involved.", 40, 240),
    ]
    assert len(build_flow(misread, _RULES)) == 3
    cut = [
        _block("body", "Launched into Outer Space", 40, 1000),
        _block("body", "n invention made, used or sold in outer space", 40, 100, 2),
    ]
    items = build_flow(cut, _RULES)
    assert len(items) == 2 and items[0].flags == (JOIN_UNCLEAR,)
    bullet_head = [
        _block("body", "\u2022 Astronauts must be returned home when rescued", 40, 1000),
        _block("body", "whereas the other state insisted on permission", 320, 100),
    ]
    assert len(build_flow(bullet_head, _RULES)) == 2


def test_a_numbered_caption_line_a_label_in_a_figure_and_an_unaligned_head_do_not_join() -> None:
    captions = [
        _block(
            "body", "Fig. 8-36. Geometry on the ground station", 40, 900, number=("figure", "8-36")
        ),
        _block("figure", "", 40, 1000),
        _block("body", "an observer on the Earth below it.", 40, 1100),
    ]
    items = build_flow(captions, _RULES)
    assert [item.kind for item in items] == ["figure", "passage"] and not items[0].joins
    label = [
        _block("body", "The table lists the solar array sizing and", 40, 1000),
        FlowBlock("fig", 1, "figure", "", (320, 50, 860, 600), _WIDTH),
        _block("body", "junction cells sized for the array", 330, 100),
    ]
    items = build_flow(label, _RULES)
    assert "aside" in [item.kind for item in items] and not any(item.joins for item in items)
    unaligned = [
        _block("body", "The crew flew through the program with the", 40, 1000),
        _block("body", "ring or working modules in orbit", 480, 100),
        _block("body", "The next paragraph starts at the column edge.", 320, 300),
        _block("body", "And the column goes on below it here.", 320, 360),
    ]
    assert not build_flow(unaligned, _RULES)[0].joins


def test_ocr_lines_do_not_join_across_a_figure_and_a_heading_number_is_no_tail() -> None:
    lines = [
        FlowBlock(
            "l1", 1, "body", "this figure will be an ellipse, as", (40, 100, 430, 125), _WIDTH
        ),
        FlowBlock("f1", 1, "figure", "", (40, 140, 430, 280), _WIDTH),
        FlowBlock(
            "l2", 1, "body", "of a plane and a right circular cone", (40, 300, 430, 325), _WIDTH
        ),
    ]
    assert len(build_flow(lines, _RULES)) == 3
    heading = [
        _block("body", "The orbit is the one a launch vehicle reaches with", 40, 1000),
        _block("body", "105 Parking, and space-referenced orbits", 40, 100, 2),
    ]
    items = build_flow(heading, _RULES)
    assert len(items) == 2 and items[0].flags == (JOIN_UNCLEAR,)


def test_a_caption_above_a_tail_and_an_unnumbered_caption_line_stop_a_join() -> None:
    above = [
        _block("body", "If the objects are joined, this figure will be an ellipse, as", 40, 1000),
        _block("caption", "Fig. 9-1. The four conic sections from the intersection", 320, 40),
        _block("body", "of a plane and a right circular cone in this case", 320, 100),
    ]
    assert not any(item.joins for item in build_flow(above, _RULES))
    head = [
        _block("body", "Fig. 22-8. Mass properties test prior to", 40, 1000),
        _block("body", "mended to perform the test before shipping it", 320, 100),
    ]
    items = build_flow(head, _RULES)
    assert items[0].kind == "caption" and not any(item.joins for item in items)


def test_a_turned_page_ends_a_hyphenated_region_where_it_stands() -> None:
    # On an upside-down scan the block below a finished region, in the scan's own frame, is
    # not where its broken word goes on (PDF 131 of the target scan: "par-" over "This is").
    blocks = [
        _block("body", "If the correlations are par-", 40, 100),
        _block("body", "tially known, the sum is called the root sum.", 40, 130),
    ]
    assert [item.members for item in build_flow(blocks, _RULES)] == [(0, 1)]
    turned = FlowRules(_RULES.cites, turned=frozenset({1}))
    assert [item.members for item in build_flow(blocks, turned)] == [(0,), (1,)]
