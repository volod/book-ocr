"""The synthetic edition recovered from its worn and clean scans, once per module."""

from pathlib import Path

import pytest

from book_ocr.testing.multiscan import (
    CLEAN,
    SECOND,
    WORN,
    clean_layout,
    recover_scan,
    worn_layout,
)


@pytest.fixture(scope="module")
def worn_and_clean(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """The worn scan's run and the clean scan's run, the clean one lacking the cover and p. 9."""
    root = tmp_path_factory.mktemp("multiscan")
    return (
        recover_scan(root, "worn", WORN, worn_layout()),
        recover_scan(root, "clean", CLEAN, clean_layout()),
    )


@pytest.fixture(scope="module")
def complete_clean(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A clean scan that holds every page of the edition."""
    root = tmp_path_factory.mktemp("multiscan-complete")
    return recover_scan(root, "clean", CLEAN, clean_layout(complete=True))


@pytest.fixture(scope="module")
def second_edition(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A complete scan of the next edition: the same text, another year, edition, and ISBN."""
    root = tmp_path_factory.mktemp("multiscan-second")
    return recover_scan(root, "second", SECOND, clean_layout(complete=True))
