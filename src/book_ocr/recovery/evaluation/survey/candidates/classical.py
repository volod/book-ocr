"""Survey declarations for classical candidates."""

from book_ocr.recovery.evaluation.survey.candidates.spec import (
    BODY,
    CURVED,
    LOCAL,
    ROTATED,
    ROUTE_NONE,
    ROUTE_SYSTEM,
    ROUTE_VENV,
    SHADOWED,
    SMOKE_COMMAND,
    SMOKE_RUNNER,
    STAGE_OCR,
    STAGE_PREPROCESS,
    TWO_COLUMN,
    Candidate,
    Smoke,
)

CLASSICAL_CANDIDATES: tuple[Candidate, ...] = (
    # --- preprocessing -------------------------------------------------------------------------
    Candidate(
        id="opencv",
        name="OpenCV classical preprocessing (deskew, background normalisation)",
        stages=(STAGE_PREPROCESS,),
        version="opencv-python-headless 5.1.0.95",
        licence="Apache-2.0",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="light",
        source="https://github.com/opencv/opencv-python",
        claims=(SHADOWED, ROTATED),
        smoke=Smoke(
            SMOKE_RUNNER,
            ("{python}", "-I", "{runners}/opencv_preprocess.py", "{image}", "{out}"),
            image_output="normalized.png",
            timeout_s=120,
        ),
        notes=("Deskew by minimum-area rectangle of ink, background by a large median blur.",),
    ),
    Candidate(
        id="page-dewarp",
        name="page-dewarp (cubic sheet model, text-line fit)",
        stages=(STAGE_PREPROCESS,),
        version="0.3.4",
        licence="MIT",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="light",
        source="https://github.com/lmmx/page-dewarp",
        claims=(CURVED, ROTATED),
        smoke=Smoke(
            SMOKE_COMMAND,
            ("{bin}/page-dewarp", "-nb", "1", "-x", "0", "-y", "0", "-o", "{out}", "{image}"),
            image_output="*_thresh.png",
            timeout_s=300,
        ),
        notes=(
            "Binarises by default; `-nb 1` keeps grey, which the spec requires. Its default page "
            "margins (50 x 20 px) crop text at both edges and shrink the page; `-x 0 -y 0` keeps "
            "every line at about the native size.",
        ),
    ),
    Candidate(
        id="uvdoc",
        name="UVDoc text-image unwarping (PaddleOCR module)",
        stages=(STAGE_PREPROCESS,),
        version="paddleocr 3.7.0, UVDoc",
        licence="Apache-2.0",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="paddle",
        source="https://github.com/PaddlePaddle/PaddleOCR",
        claims=(CURVED,),
        smoke=Smoke(
            SMOKE_RUNNER,
            ("{python}", "-I", "{runners}/paddle_runner.py", "unwarp", "{image}", "{out}"),
            image_output="unwarped.png",
        ),
    ),
    Candidate(
        id="scantailor-advanced",
        name="ScanTailor Advanced",
        stages=(STAGE_PREPROCESS,),
        version="1.2.1",
        licence="GPL-3.0",
        locality=LOCAL,
        route=ROUTE_NONE,
        source="https://github.com/ScanTailor-Advanced/scantailor-advanced",
        claims=(CURVED, SHADOWED, ROTATED),
        blocker=(
            "GUI-only: the Advanced fork ships no batch command-line interface (only an AppImage "
            "and a .deb), so it cannot run as a per-page stage. Reopens if a CLI returns."
        ),
    ),
    Candidate(
        id="unpaper",
        name="unpaper (OCRmyPDF --clean)",
        stages=(STAGE_PREPROCESS,),
        version="7.0.0 (Ubuntu noble)",
        licence="GPL-2.0",
        locality=LOCAL,
        route=ROUTE_NONE,
        source="https://github.com/unpaper/unpaper",
        claims=(SHADOWED, ROTATED),
        blocker=(
            "Needs `sudo apt install unpaper`, unavailable to the agent on this host; it also "
            "binarises by design, which the spec forbids by default. Reopens as an OCRmyPDF "
            "`--clean` variant once installed."
        ),
    ),
    # --- line OCR ------------------------------------------------------------------------------
    Candidate(
        id="tesseract",
        name="Tesseract (LSTM)",
        stages=(STAGE_OCR,),
        version="5.3.4 (Ubuntu noble; upstream 5.5.4)",
        licence="Apache-2.0",
        locality=LOCAL,
        route=ROUTE_SYSTEM,
        source="https://github.com/tesseract-ocr/tesseract",
        claims=(BODY, TWO_COLUMN),
        smoke=Smoke(
            SMOKE_COMMAND,
            ("tesseract", "{image}", "{out}/page", "--psm", "3", "-l", "eng"),
            reading="page.txt",
            timeout_s=120,
        ),
    ),
    Candidate(
        id="ocrmypdf",
        name="OCRmyPDF (Tesseract with deskew and page rotation)",
        stages=(STAGE_OCR, STAGE_PREPROCESS),
        version="17.14.2",
        licence="MPL-2.0",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="light",
        source="https://github.com/ocrmypdf/OCRmyPDF",
        claims=(BODY, TWO_COLUMN, ROTATED),
        smoke=Smoke(
            SMOKE_COMMAND,
            (
                "{bin}/ocrmypdf",
                "--deskew",
                "--rotate-pages",
                "--sidecar",
                "{out}/text.txt",
                "-l",
                "eng",
                "{pdf}",
                "{out}/ocr.pdf",
            ),
            reading="text.txt",
            timeout_s=300,
        ),
        notes=(
            "Its product is a searchable PDF, which the spec does not produce; only its "
            "sidecar text and deskew are of use.",
        ),
    ),
    Candidate(
        id="rapidocr",
        name="RapidOCR (PP-OCRv6 det/rec on ONNX Runtime)",
        stages=(STAGE_OCR,),
        version="3.10.0, PP-OCRv6 small",
        licence="Apache-2.0",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="light",
        source="https://github.com/RapidAI/RapidOCR",
        claims=(BODY, ROTATED),
        smoke=Smoke(
            SMOKE_RUNNER,
            ("{python}", "-I", "{runners}/rapidocr_runner.py", "{image}", "{out}"),
            reading="reading.md",
            timeout_s=300,
        ),
    ),
)
