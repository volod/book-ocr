"""The language guess: the script with the most letters decides."""

import pytest

from book_ocr.recovery.publication.projection.language import UNKNOWN_LANGUAGE, detect_language


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Orbit design and thrust", "en"),
        (
            "\u041e\u0441\u043d\u043e\u0432\u0438 \u0442\u0435\u0445\u043d\u0456\u043a\u0438 ISBN",
            "uk",
        ),
        # Before this regression case, any Latin letter made Han text English.
        ("Contents \u592a\u7a7a\u4e2d\u7ee7\u7ad9\u8bbe\u8ba1\u5b9e\u7528\u6307\u5357", "zh"),
        ("\u5b87\u5b99\u306e\u30ed\u30b1\u30c3\u30c8 rocket", "ja"),
        ("\uc6b0\uc8fc \uc815\uac70\uc7a5 \uc124\uacc4 design", "ko"),
        # And a single Cyrillic letter no longer makes an English text Ukrainian.
        ("Orbit design, see \u0456 for the index", "en"),
        ("1234 -- 5678", UNKNOWN_LANGUAGE),
    ],
)
def test_the_majority_script_decides(text: str, language: str) -> None:
    assert detect_language(text) == language


def test_a_declared_language_wins() -> None:
    assert detect_language("Orbit design", "de") == "de"
