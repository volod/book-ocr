"""Survey declarations for served candidates."""

from book_ocr.recovery.evaluation.survey.candidates.spec import (
    BODY,
    FORMULA,
    LOCAL,
    ROUTE_DOCKER,
    SMOKE_SERVED,
    STAGE_CONVERT,
    STAGE_FORMULA,
    STAGE_LAYOUT,
    STAGE_OCR,
    STAGE_TABLE,
    TABLE,
    TWO_COLUMN,
    VLLM_IMAGE,
    Candidate,
    Smoke,
    VllmServer,
)

_DOTS_LAYOUT_PROMPT = (
    "Please output the layout information from the PDF image, including each layout element's "
    "bbox, its category, and the corresponding text content within the bbox.\n\n"
    "1. Bbox format: [x1, y1, x2, y2]\n\n"
    "2. Layout Categories: The possible categories are ['Caption', 'Footnote', 'Formula', "
    "'List-item', 'Page-footer', 'Page-header', 'Picture', 'Section-header', 'Table', 'Text', "
    "'Title'].\n\n"
    "3. Text Extraction & Formatting Rules:\n"
    "    - Picture: For the 'Picture' category, the text field should be omitted.\n"
    "    - Formula: Format its text as LaTeX.\n"
    "    - Table: Format its text as HTML.\n"
    "    - All Others (Text, Title, etc.): Format their text as Markdown.\n\n"
    "4. Constraints:\n"
    "    - The output text must be the original text from the image, with no translation.\n"
    "    - All layout elements must be sorted according to human reading order.\n\n"
    "5. Final Output: The entire output must be a single JSON object."
)

_OLMOCR_PROMPT = (  # olmocr.prompts.build_no_anchoring_v4_yaml_prompt
    "Attached is one page of a document that you must process. Just return the plain text "
    "representation of this document as if you were reading it naturally. Convert equations to "
    "LateX and tables to HTML.\nIf there are any figures or charts, label them with the following "
    "markdown syntax ![Alt text describing the contents of the figure]"
    "(page_startx_starty_width_height.png)\nReturn your output as markdown, with a front matter "
    "section on top specifying values for the primary_language, is_rotation_valid, "
    "rotation_correction, is_table, and is_diagram parameters."
)

SERVED_CANDIDATES: tuple[Candidate, ...] = (
    # --- vLLM-only document VLMs, served from the pinned vLLM image ------------------------------
    *(
        Candidate(
            id=cid,
            name=f"{label} served by vLLM in Docker",
            stages=stages,
            version=f"{model}, {VLLM_IMAGE}",
            licence=licence,
            locality=LOCAL,
            route=ROUTE_DOCKER,
            source=f"https://huggingface.co/{model}",
            claims=claims,
            smoke=Smoke(
                SMOKE_SERVED,
                model=model,
                prompt=prompt,
                timeout_s=900,
                server=VllmServer(model, args),
                max_image_side=max_side,
            ),
        )
        for cid, label, model, licence, stages, claims, prompt, args, max_side in (
            (
                "dots-ocr",
                "dots.ocr 3B (layout JSON)",
                "rednote-hilab/dots.ocr",
                "MIT",
                (STAGE_LAYOUT, STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
                (BODY, TWO_COLUMN, FORMULA, TABLE),
                _DOTS_LAYOUT_PROMPT,
                (
                    "--trust-remote-code",
                    "--max-model-len",
                    "16384",
                    "--gpu-memory-utilization",
                    "0.85",
                    "--max-num-seqs",
                    "4",
                ),
                None,
            ),
            (
                "olmocr-2",
                "olmOCR-2 7B (FP8)",
                "allenai/olmOCR-2-7B-1025-FP8",
                "Apache-2.0",
                (STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
                (BODY, FORMULA, TABLE),
                _OLMOCR_PROMPT,
                (  # at 0.92 the 12k context lacked 0.01 GiB of KV cache on a 12 GiB card
                    "--max-model-len",
                    "12288",
                    "--gpu-memory-utilization",
                    "0.95",
                    "--max-num-seqs",
                    "2",
                ),
                1288,  # olmOCR's own pipeline renders pages at 1288 px on the longest side
            ),
            (
                "deepseek-ocr-2",
                "DeepSeek-OCR-2 3.4B",
                "deepseek-ai/DeepSeek-OCR-2",
                "Apache-2.0",
                (STAGE_OCR, STAGE_FORMULA, STAGE_TABLE, STAGE_CONVERT),
                (BODY, FORMULA, TABLE),
                "<|grounding|>Convert the document to markdown.",
                (
                    "--trust-remote-code",
                    "--max-model-len",
                    "8192",
                    "--gpu-memory-utilization",
                    "0.85",
                    "--max-num-seqs",
                    "2",
                    "--no-enable-prefix-caching",
                    "--mm-processor-cache-gb",
                    "0",
                ),
                None,
            ),
        )
    ),
)
