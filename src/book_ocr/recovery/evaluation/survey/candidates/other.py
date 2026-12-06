"""Survey declarations for other candidates."""

from book_ocr.recovery.evaluation.survey.candidates.spec import (
    BODY,
    EXTERNAL,
    FORMULA,
    LOCAL,
    ROUTE_NONE,
    ROUTE_OLLAMA,
    SMOKE_OLLAMA,
    STAGE_CONVERT,
    STAGE_CORRECT,
    STAGE_FORMULA,
    STAGE_OCR,
    STAGE_TABLE,
    TABLE,
    Candidate,
    Smoke,
)

_READ_PAGE = (
    "Transcribe this scanned book page exactly as printed, in reading order, as Markdown. "
    "Write formulas as LaTeX and tables as Markdown tables. Do not add, explain, summarise, "
    "correct, or translate anything; write only what the page shows."
)

OTHER_CANDIDATES: tuple[Candidate, ...] = (
    # --- surveyed, not installed: why, and what would reopen each ------------------------------
    Candidate(
        id="pix2tex",
        name="pix2tex / LaTeX-OCR (formula crops to LaTeX)",
        stages=(STAGE_FORMULA,),
        version="0.1.4 (last release 2025-01-18)",
        licence="MIT",
        locality=LOCAL,
        route=ROUTE_NONE,
        source="https://github.com/lukas-blecher/LaTeX-OCR",
        claims=(FORMULA,),
        blocker=(
            "Unmaintained since January 2025 and superseded by the formula recognisers inside "
            "the converters smoked here (PP-FormulaNet, UniMERNet in MinerU, Docling "
            "CodeFormula) and by the document VLMs, which all emit LaTeX. Not installed."
        ),
    ),
    *(
        Candidate(
            id=service_id,
            name=name,
            stages=(STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
            version="hosted API",
            licence="commercial terms of service",
            locality=EXTERNAL,
            route=ROUTE_NONE,
            source=source,
            claims=(BODY, FORMULA, TABLE),
            blocker=(
                "External service: every page image of a copyrighted book would leave the host, "
                "which the operator's redistribution class and the egress boundary refuse by "
                "default. Justified only if the pilot shows a local pipeline missing formula or "
                "table fidelity the service measurably recovers on the same pages."
            ),
        )
        for service_id, name, source in (
            ("mathpix", "Mathpix Convert API", "https://mathpix.com/docs/convert"),
            ("datalab-api", "Datalab hosted Marker/Chandra API", "https://www.datalab.to"),
            ("mistral-ocr", "Mistral OCR API", "https://docs.mistral.ai/capabilities/document_ai"),
            (
                "azure-document-intelligence",
                "Azure AI Document Intelligence",
                "https://learn.microsoft.com/azure/ai-services/document-intelligence/",
            ),
            ("google-document-ai", "Google Document AI", "https://cloud.google.com/document-ai"),
            ("aws-textract", "Amazon Textract", "https://aws.amazon.com/textract/"),
        )
    ),
    # --- vision models served by Ollama (page reading and region-level correction) -------------
    *(
        Candidate(
            id=f"ollama-{tag.replace(':', '-')}",
            name=f"{label} via Ollama",
            stages=(STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CORRECT),
            version=tag,
            licence=licence,
            locality=LOCAL,
            route=ROUTE_OLLAMA,
            source=f"https://ollama.com/library/{tag.split(':')[0]}",
            claims=(BODY, FORMULA, TABLE),
            smoke=Smoke(SMOKE_OLLAMA, model=tag, prompt=prompt, timeout_s=900),
        )
        for tag, label, licence, prompt in (
            ("glm-ocr:latest", "GLM-OCR 0.9B", "MIT", "Text Recognition:"),
            (
                "deepseek-ocr:3b",
                "DeepSeek-OCR 3B",
                "MIT",
                "<|grounding|>Convert the document to markdown.",
            ),
            ("qwen3-vl:8b", "Qwen3-VL 8B", "Apache-2.0", _READ_PAGE),
            ("qwen2.5vl:7b", "Qwen2.5-VL 7B", "Apache-2.0", _READ_PAGE),
        )
    ),
)
