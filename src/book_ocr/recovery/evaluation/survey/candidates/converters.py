"""Survey declarations for converters candidates."""

from book_ocr.recovery.evaluation.survey.candidates.spec import (
    BODY,
    FIGURE,
    FORMULA,
    LOCAL,
    ROUTE_VENV,
    SMOKE_COMMAND,
    SMOKE_RUNNER,
    STAGE_CONVERT,
    STAGE_FORMULA,
    STAGE_LAYOUT,
    STAGE_OCR,
    STAGE_TABLE,
    TABLE,
    TWO_COLUMN,
    Candidate,
    Smoke,
    VllmServer,
)

_MARKDOWN = "**/*.md"

_SURYA_SERVER = VllmServer(
    "datalab-to/surya-ocr-2.5",
    (
        "--dtype",
        "bfloat16",
        "--max-model-len",
        "24576",
        "--gpu-memory-utilization",
        "0.85",
        "--max-num-seqs",
        "8",
        "--enable-prefix-caching",
        "--mm-processor-kwargs",
        '{"min_pixels": 3136, "max_pixels": 6291456}',
    ),
)

CONVERTERS_CANDIDATES: tuple[Candidate, ...] = (
    Candidate(
        id="marker-fast",
        name="Marker fast mode (Indra ONNX layout and OCR, CPU)",
        stages=(STAGE_LAYOUT, STAGE_OCR, STAGE_TABLE, STAGE_CONVERT),
        version="2.2.0",
        licence="Apache-2.0 code; weights modified OpenRAIL-M (revenue cap)",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="marker",
        source="https://github.com/datalab-to/marker",
        claims=(BODY, TWO_COLUMN, TABLE),
        smoke=Smoke(
            SMOKE_COMMAND,
            (
                "{bin}/marker_single",
                "{pdf}",
                "--mode",
                "fast",
                "--force_ocr",
                "--output_dir",
                "{out}",
            ),
            reading=_MARKDOWN,
            timeout_s=1800,
        ),
    ),
    Candidate(
        id="marker-balanced",
        name="Marker balanced mode (Surya 2.5 VLM for formulas, tables, scans)",
        stages=(STAGE_LAYOUT, STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
        version="2.2.0 with surya-ocr 0.23",
        licence="Apache-2.0 code; weights modified OpenRAIL-M (revenue cap)",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="marker",
        source="https://github.com/datalab-to/marker",
        claims=(BODY, TWO_COLUMN, FORMULA, TABLE, FIGURE),
        smoke=Smoke(
            SMOKE_COMMAND,
            (
                "{bin}/marker_single",
                "{pdf}",
                "--mode",
                "balanced",
                "--force_ocr",
                "--output_dir",
                "{out}",
            ),
            reading=_MARKDOWN,
            timeout_s=1800,
            fail_on="falling back to Indra",
            server=_SURYA_SERVER,
            env=(("SURYA_INFERENCE_URL", "{server}/v1"),),
        ),
        notes=(
            "Left alone it spawns vLLM in Docker as root, mounting the home directory's model "
            "cache; the survey serves Surya 2.5 itself and attaches Marker through "
            "SURYA_INFERENCE_URL. Without a server it exits 0 after silently falling back to "
            "fast mode, so the smoke fails it on that log line.",
        ),
    ),
    Candidate(
        id="pp-structurev3",
        name="PP-StructureV3 (PP-DocLayout, PP-OCR, PP-FormulaNet, SLANet tables)",
        stages=(STAGE_LAYOUT, STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
        version="paddleocr 3.7.0",
        licence="Apache-2.0",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="paddle",
        source="https://github.com/PaddlePaddle/PaddleOCR",
        claims=(BODY, TWO_COLUMN, FORMULA, TABLE, FIGURE),
        smoke=Smoke(
            SMOKE_RUNNER,
            ("{python}", "-I", "{runners}/paddle_runner.py", "structure", "{image}", "{out}"),
            reading="reading.md",
            timeout_s=1800,
        ),
    ),
    Candidate(
        id="paddleocr-vl",
        name="PaddleOCR-VL-1.6 (0.9B document VLM, Transformers engine)",
        stages=(STAGE_LAYOUT, STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
        version="paddleocr 3.7.0, PaddleOCR-VL-1.6",
        licence="Apache-2.0",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="paddle",
        source="https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.6",
        claims=(BODY, TWO_COLUMN, FORMULA, TABLE, FIGURE),
        smoke=Smoke(
            SMOKE_RUNNER,
            ("{python}", "-I", "{runners}/paddle_runner.py", "vl", "{image}", "{out}"),
            reading="reading.md",
            timeout_s=1800,
        ),
    ),
    *(
        Candidate(
            id=f"{base}-paddle-engine",
            name=f"{label} on the PaddlePaddle 3.4 framework engine",
            stages=(STAGE_LAYOUT, STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
            version="paddleocr 3.7.0, paddlepaddle-gpu 3.4.0 (cu130)",
            licence="Apache-2.0",
            locality=LOCAL,
            route=ROUTE_VENV,
            env="paddle-fw",
            source="https://github.com/PaddlePaddle/PaddleOCR",
            claims=(BODY, TWO_COLUMN, FORMULA, TABLE, FIGURE),
            smoke=Smoke(
                SMOKE_RUNNER,
                (
                    "{python}",
                    "-I",
                    "{runners}/paddle_runner.py",
                    mode,
                    "{image}",
                    "{out}",
                    "paddle",
                ),
                reading="reading.md",
                timeout_s=1800,
            ),
        )
        for base, label, mode in (
            ("pp-structurev3", "PP-StructureV3", "structure"),
            ("paddleocr-vl", "PaddleOCR-VL-1.6", "vl"),
        )
    ),
)
