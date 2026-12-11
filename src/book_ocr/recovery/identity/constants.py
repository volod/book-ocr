"""Parameters of the text key, the relation thresholds, and the identity file names.

The text-key parameters are part of the identity scheme: two results compare only when both
used the same values, which every record states.
"""

from typing import Final

IDENTITY_FILENAME: Final = "document_identity.json"
ANCHORS_FILENAME: Final = "content_anchors.json"
IDENTITY_DIRNAME: Final = "identity"
# The assisted method's files under `<run>/identity/`.
PROMPT_FILENAME: Final = "prompt.md"
PAGES_DIRNAME: Final = "pages"
PROPOSAL_FILENAME: Final = "agent-proposal.json"

# A shingle is this many consecutive words.
SHINGLE_WORDS: Final = 5
# A shingle needs this many words of at least LONG_WORD letters, so function words do not match.
MIN_LONG_WORDS: Final = 2
LONG_WORD: Final = 4
# Every word of a shingle occurs at least this often in the text; misreadings mostly occur once.
MIN_SEEN: Final = 2
# An anchor is a shingle whose hash falls in the lowest 1/SAMPLE_RATE of the 64-bit range.
SAMPLE_RATE: Final = 64
HASH_BYTES: Final = 8
HASH_PERSON: Final = b"book-ocr-key-v1"
KEY_TOKENS: Final = 6
TOKEN_MASK: Final = 0xFFFFFFFF
# A text key needs this many anchors, about two thousand words of reliable text.
MIN_ANCHORS: Final = 32

# Ledger kinds whose resolved text is the book's own prose.
CONTENT_KINDS: Final = frozenset({"body", "heading", "caption", "footnote"})

# Relation thresholds on anchor sets.
SAME_TEXT_JACCARD: Final = 0.3
PART_CONTAINMENT: Final = 0.5
DISJOINT_CONTAINMENT: Final = 0.1
UNRELATED_JACCARD: Final = 0.05
SHARED_TOKENS_SAME_TEXT: Final = 2

# Citation and folder name limits.
TITLE_FOLDER_CHARS: Final = 60
HEADING_CHARS: Final = 80
CHECKSUM_CHARS: Final = 8
