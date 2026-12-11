"""Declared, cleared, and adopted values in `identity/declared.json`."""

from book_ocr.contracts.identity import Creator, FieldValue, IdentityDeclarations
from book_ocr.recovery.identity.fields.declared import (
    clear,
    declare,
    declares,
    no_declarations,
    with_adoption,
)


def _value(text: str, provenance: str) -> FieldValue:
    return FieldValue.model_validate(
        {"value": text, "normalized": text.lower(), "provenance": provenance}
    )


def _adopted() -> IdentityDeclarations:
    return IdentityDeclarations(
        title=_value("Adopted Title", "adopted"),
        publisher=_value("Adopted Press", "adopted"),
        year=_value("2019", "adopted"),
        creators=[
            Creator(name="Ada Example", family="Example", role="author", provenance="adopted")
        ],
    )


def test_declaring_a_field_undoes_its_clearing_and_clearing_drops_its_value() -> None:
    cleared = clear(declare(no_declarations(), "year", _value("2019", "operator")), "year")
    assert cleared.year is None and cleared.cleared == ["year"]

    again = declare(cleared, "year", _value("2020", "operator"))
    assert again.year is not None and again.cleared == [] and declares(again, "year")
    assert not declares(again, "title")


def test_an_adoption_keeps_what_a_person_decided_and_replaces_an_earlier_adoption() -> None:
    existing = clear(
        declare(
            declare(no_declarations(), "publisher", _value("Orbit House", "operator")),
            "title",
            _value("Old Adopted Title", "adopted"),
        ),
        "year",
    )

    merged = with_adoption(existing, _adopted())

    assert merged.publisher == _value("Orbit House", "operator")
    assert merged.title == _value("Adopted Title", "adopted")
    assert merged.year is None and merged.cleared == ["year"]
    assert merged.creators is not None and merged.creators[0].provenance == "adopted"
    assert with_adoption(None, _adopted()) == _adopted()
