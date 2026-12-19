"""Page comparisons match the visible words of recovered tables."""

from dataclasses import replace
from pathlib import Path

from book_ocr.recovery.multiscan.profile import profile_scan
from book_ocr.recovery.publication.vault.load import load_book


def test_table_markup_and_embedded_image_bytes_are_not_content_words(
    worn_and_clean: tuple[Path, Path],
) -> None:
    run, _ = worn_and_clean
    loaded = load_book(run)
    original = loaded.blocks[0]
    html = (
        '<table><tr><td rowspan="2">Heating &amp; cooling</td>'
        '<td><img src="data:image/png;base64,fake0123/4567+890" /></td>'
        "<td>18 kelvin</td></tr></table>"
    )
    table = replace(original, kind="table", text=html)

    profile = profile_scan(run, "edition", replace(loaded, blocks=[table]))
    page = next(page for page in profile.pages if page.pdf_page == table.pdf_page)

    assert page.tokens == ("heating", "cooling", "18", "kelvin")
    assert page.text == html


def test_approval_shows_the_published_table_caption_without_changing_ranking(worn_and_clean):
    run, _ = worn_and_clean
    loaded = load_book(run)
    table = replace(
        loaded.blocks[0], kind="table", text="46 kelvin", caption="Table 3. Test values"
    )
    profile = profile_scan(run, "edition", replace(loaded, blocks=[table]))
    page = next(p for p in profile.pages if p.pdf_page == table.pdf_page)
    assert page.text == "Table 3. Test values\n\n46 kelvin"
    assert page.tokens == ("46", "kelvin")
