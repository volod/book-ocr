"""What a synthetic edition prints about itself: its title page and its colophon.

The title page carries the title and subtitle as headings, the author, and the publisher; the
colophon on the edition's last page repeats the title and gives the copyright year, the edition,
and the ISBN. No text is a real book's.
"""

from dataclasses import dataclass, replace

Region = tuple[str, tuple[float, ...], str]
_TITLE = (60.0, 150.0, 540.0, 210.0)
_SUBTITLE = (60.0, 230.0, 540.0, 260.0)
_AUTHOR = (60.0, 400.0, 540.0, 420.0)
_PUBLISHER = (60.0, 700.0, 540.0, 720.0)


@dataclass(frozen=True, slots=True)
class Imprint:
    """What the title page and the colophon print about one edition."""

    title: str
    subtitle: str
    author: str
    publisher: str
    year: str
    edition: str
    isbn: str


IMPRINT = Imprint(
    title="Spacecraft Handbook",
    subtitle="Systems and Operations",
    author="Ada Example",
    publisher="Orbit House Press",
    year="2019",
    edition="Second edition",
    isbn="978-1-23456-789-7",
)
SECOND_IMPRINT = replace(IMPRINT, year="2023", edition="Third edition", isbn="978-0-306-40615-7")


def title_page(imprint: Imprint) -> tuple[Region, ...]:
    """The regions of the title page, in reading order."""
    return (
        ("heading", _TITLE, imprint.title),
        ("heading", _SUBTITLE, imprint.subtitle),
        ("body", _AUTHOR, imprint.author),
        ("body", _PUBLISHER, imprint.publisher),
    )


def colophon(imprint: Imprint) -> str:
    """The lines the edition's last page prints under its text."""
    return "\n".join(
        (
            f"{imprint.title}.",
            f"Copyright (c) {imprint.year} {imprint.publisher}.",
            f"{imprint.edition}.",
            f"ISBN {imprint.isbn}",
        )
    )
