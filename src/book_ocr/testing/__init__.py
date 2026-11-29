"""Synthetic scans and runs with known ground truth, for this package's tests and its consumers.

A consuming project exercises its ingestion of a recovered book without a copyrighted scan:
`scan` writes image-only PDFs, `pages` and `synthetic_pages` draw page images with planted text,
formulas, and tables, `synthetic_book` registers fake engines that read them back exactly,
`project_sample` writes a finished three-page run, `review_run` a one-page run with a review
queue, and `flow_pilot` a three-page pilot with its true flow and planted flow faults. Nothing
here downloads a model or needs a GPU.
"""
