"""Thresholds and file names of the multi-scan comparison, merge, and approval."""

from typing import Final

# Pages with fewer content words than this are not matched or checked by text.
MIN_MATCH_WORDS: Final = 12
# Word-bigram Jaccard at or above which two pages hold the same text.
MATCH_SIMILARITY: Final = 0.5
# Below this, two pages that share a printed number are different pages: a conflict.
CONFLICT_SIMILARITY: Final = 0.2
# How many best-sharing pages a text match compares in full.
MATCH_SHORTLIST: Final = 8
# A word bigram on more pages than this ("of the") is too common to shortlist a match by.
MATCH_INDEX_MAX_PAGES: Final = 64
# Vote weight of a folio read on the page, against 1 for a folio the structure fitted.
OBSERVED_FOLIO_WEIGHT: Final = 2
# A scan sharing less than this share of its pages with the others is flagged: another edition?
SHARED_SHARE: Final = 0.5
# A scan is recommended alone when it leads at least this share of the slots it holds.
USE_SHARE: Final = 0.98

# Block kinds whose words count as page content; furniture and bleed do not.
CONTENT_KINDS: Final = frozenset(
    {"body", "heading", "formula", "table", "figure", "caption", "footnote", "unknown"}
)
# Scan defects that make a page a worse candidate than an undamaged copy.
SEVERE_DEFECTS: Final = frozenset({"dark", "partial"})
# Page-level scan defects a candidate carries into the comparison.
PAGE_DEFECTS: Final = frozenset(
    {"duplicate", "blank", "dark", "partial", "turned", "out-of-order", "repeated-folio"}
)

COMPARISON_JSON: Final = "scan-comparison.json"
COMPARISON_MARKDOWN: Final = "scan-comparison.md"
MERGE_PLAN_JSON: Final = "merge-plan.json"
MERGED_SOURCE_DIRNAME: Final = "source"
MERGED_PDF: Final = "merged.pdf"
MERGED_RUNS_DIRNAME: Final = "runs"
PACKAGE_FILENAME: Final = "knowledge.zip"
