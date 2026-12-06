"""PDF-native evidence and local recognition in rendered-page coordinates."""

HYBRID_STAGE = "hybrid"
PDF_NATIVE = "pdf-native"
PDF_HIDDEN = "hidden-native"
PDF_SUSPECT = "suspect-native"
PDF_VISUAL = "pdf-visual"
OCR_ENGINE = "tesseract"
ORIGINAL = "original"
PARTIAL_OCR = "partial-ocr"
AUDIT_VARIANTS = frozenset({PDF_HIDDEN, PDF_SUSPECT, PARTIAL_OCR})
