"""Structure text helpers that must hold for every script, not only Latin."""

from book_ocr.recovery.document.structure.text import header_key


def test_a_running_header_in_any_script_keeps_its_letters() -> None:
    # Before this regression case, a Cyrillic or Han header became the empty key and was dropped.
    assert header_key(
        "\u041e\u0441\u043d\u043e\u0432\u0438 \u0442\u0435\u0445\u043d\u0456\u043a\u0438"
    ) == ("\u043e\u0441\u043d\u043e\u0432\u0438 \u0442\u0435\u0445\u043d\u0456\u043a\u0438")
    assert header_key("\u592a\u7a7a\u4e2d\u7ee7\u7ad9") == "\u592a\u7a7a\u4e2d\u7ee7\u7ad9"
    assert header_key("  R\u00c9SUM\u00c9 -- Chapter_2 ") == "r\u00e9sum\u00e9 chapter 2"
