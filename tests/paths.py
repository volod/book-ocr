"""Repository locations the tests read committed fixtures, samples, and schemas from."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_ROOT = PROJECT_ROOT / "schemas"
SAMPLES_ROOT = PROJECT_ROOT / "samples"
# The committed synthetic reference transcription the metrics and pilot tests score against.
REFERENCE_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "metrics" / "reference"
HYBRID_PROFILE = SAMPLES_ROOT / "hybrid-pdf" / "recovery.yaml"
