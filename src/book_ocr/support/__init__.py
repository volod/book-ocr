"""Host and filesystem helpers the recovery pipeline needs and owns.

Nothing here knows about a consuming project: paths come from the caller or `DATA_DIR`, GPU and
RAM probes use the host's own tools, and optional readers (NVML, Ollama) fail soft so a host
without them still runs every CPU stage.
"""
