"""Survey declarations for docling candidates."""

from book_ocr.recovery.evaluation.survey.candidates.spec import (
    BODY,
    FIGURE,
    FORMULA,
    LOCAL,
    ROUTE_VENV,
    SMOKE_COMMAND,
    STAGE_CONVERT,
    STAGE_FORMULA,
    STAGE_LAYOUT,
    STAGE_OCR,
    STAGE_TABLE,
    TABLE,
    TWO_COLUMN,
    Candidate,
    LocalServer,
    Smoke,
)

_MARKDOWN = "**/*.md"
_MINERU_STANDARD_SMOKE = (
    "{bin}/mineru-kit",
    "parse",
    "{pdf}",
    "-o",
    "{out}/page.md",
    "--tier",
    "standard",
    "--ocr-mode",
    "ocr",
)
# MinerU's own line when it picks its VLM engine; on the CUDA candidate llama.cpp is a fallback.
MINERU_LLAMA_FALLBACK = "Using llama-cpp-engine as the inference engine"
MINERU_CUDA_ENV: tuple[tuple[str, str], ...] = (
    ("MINERU_MODEL_VLM_ENGINE", "vllm"),
    ("MINERU_MODEL_SMALL_BACKEND", "torch"),
    ("MINERU_DEVICE_MODE", "cuda"),
)

DOCLING_CANDIDATES: tuple[Candidate, ...] = (
    # --- whole-page converters (layout + OCR + formula + table) --------------------------------
    Candidate(
        id="mineru-basic",
        name="MinerU basic tier (ONNX layout, OCR, formula, table)",
        stages=(STAGE_LAYOUT, STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
        version="4.2.3",
        licence="MinerU Open Source License (Apache-2.0 with additional conditions)",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="mineru",
        source="https://github.com/opendatalab/MinerU",
        claims=(BODY, TWO_COLUMN, FORMULA, TABLE, FIGURE),
        smoke=Smoke(
            SMOKE_COMMAND,
            (
                "{bin}/mineru-kit",
                "parse",
                "{pdf}",
                "-o",
                "{out}/page.md",
                "--tier",
                "basic",
                "--ocr-mode",
                "ocr",
            ),
            reading="page.md",
        ),
    ),
    Candidate(
        id="mineru-standard",
        name="MinerU standard tier (VLM on llama.cpp)",
        stages=(STAGE_LAYOUT, STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
        version="4.2.3",
        licence="MinerU Open Source License; MinerU2.5 VLM weights AGPL-3.0",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="mineru",
        source="https://github.com/opendatalab/MinerU",
        claims=(BODY, TWO_COLUMN, FORMULA, TABLE, FIGURE),
        smoke=Smoke(
            SMOKE_COMMAND,
            _MINERU_STANDARD_SMOKE,
            reading="page.md",
            timeout_s=1800,
        ),
    ),
    Candidate(
        id="mineru-standard-cuda",
        name="MinerU standard tier on CUDA (VLM on vLLM, Torch small models)",
        stages=(STAGE_LAYOUT, STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
        version="4.2.3",
        licence="MinerU Open Source License; MinerU2.5 VLM weights AGPL-3.0; vLLM Apache-2.0",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="mineru-cuda",
        source="https://github.com/opendatalab/MinerU",
        claims=(BODY, TWO_COLUMN, FORMULA, TABLE, FIGURE),
        smoke=Smoke(
            SMOKE_COMMAND,
            _MINERU_STANDARD_SMOKE,
            reading="page.md",
            timeout_s=1800,
            # The full-precision MinerU2.5-Pro weights on vLLM, never the Q8_0 GGUF on llama.cpp.
            fail_on=MINERU_LLAMA_FALLBACK,
            # One vLLM server per smoke or batch: starting vLLM in each page's process costs about
            # 25 s of a 32 s page. Each page's command reaches it through MinerU's HTTP client.
            server=LocalServer(
                (
                    "{bin}/mineru-openai-server",
                    "--engine",
                    "vllm",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "{port}",
                ),
                env=MINERU_CUDA_ENV,
            ),
            env=(*MINERU_CUDA_ENV, ("MINERU_MODEL_VLM_SERVER_URL", "{server}")),
        ),
    ),
    Candidate(
        id="docling",
        name="Docling standard pipeline (Heron layout, OCR, TableFormer, formula enrichment)",
        stages=(STAGE_LAYOUT, STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
        version="2.150.1",
        licence="MIT (models: Apache-2.0 / CDLA)",
        locality=LOCAL,
        route=ROUTE_VENV,
        env="docling",
        source="https://github.com/docling-project/docling",
        claims=(BODY, TWO_COLUMN, FORMULA, TABLE, FIGURE),
        smoke=Smoke(
            SMOKE_COMMAND,
            (
                "{bin}/docling",
                "convert",
                "{pdf}",
                "--to",
                "md",
                "--ocr-mode",
                "full_page",
                "--enrich-formula",
                "--image-export-mode",
                "placeholder",
                "--output",
                "{out}",
            ),
            reading=_MARKDOWN,
            timeout_s=1800,
        ),
    ),
    # Docling's VLM pipeline runs these document VLMs on Transformers in the same environment,
    # which is the one route here for models whose own packaging wants vLLM in Docker.
    *(
        Candidate(
            id=f"docling-vlm-{preset.replace('_', '-')}",
            name=f"{label} via the Docling VLM pipeline (Transformers)",
            stages=(STAGE_LAYOUT, STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
            version=f"docling 2.150.1, {weights}",
            licence=licence,
            locality=LOCAL,
            route=ROUTE_VENV,
            env="docling",
            source=f"https://huggingface.co/{weights}",
            claims=(BODY, TWO_COLUMN, FORMULA, TABLE),
            smoke=Smoke(
                SMOKE_COMMAND,
                (
                    "{bin}/docling",
                    "convert",
                    "{pdf}",
                    "--to",
                    "md",
                    "--pipeline",
                    "vlm",
                    "--vlm-model",
                    preset,
                    "--image-export-mode",
                    "placeholder",
                    "--output",
                    "{out}",
                ),
                reading=_MARKDOWN,
                timeout_s=1800,
            ),
        )
        for preset, label, weights, licence in (
            (
                "granite_docling",
                "granite-docling 258M",
                "ibm-granite/granite-docling-258M",
                "Apache-2.0",
            ),
            (
                "surya_ocr2_5",
                "Surya 2.5 0.7B",
                "datalab-to/surya-2.5",
                "weights modified OpenRAIL-M (revenue cap)",
            ),
            (
                "chandra_ocr2",
                "Chandra 2 5.3B",
                "datalab-to/chandra-ocr-2",
                "weights modified OpenRAIL-M (revenue cap, no use competing with the vendor API)",
            ),
            (
                "lightonocr3_4b",
                "LightOnOCR-3 4.5B",
                "lightonai/LightOnOCR-3-4B",
                "Apache-2.0",
            ),
            (
                "mineru2_pro",
                "MinerU2.5-Pro",
                "opendatalab/MinerU2.5-Pro",
                "AGPL-3.0 weights",
            ),
        )
    ),
)
