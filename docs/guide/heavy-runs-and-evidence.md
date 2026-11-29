# Heavy Runs and Their Evidence

Read this before a real-engine or real-model run, while winding one down, and before writing a
measured result into the current docs or a task record. [AGENTS.md](../../AGENTS.md) carries the
one-line norms; the procedure is here.

## Choosing a model for a local run

The optional `correct` stage and the vision candidates of the survey use a local model. For any
run recorded as evidence, pick the strongest model that fits the host with room for the page image
and the engine beside it -- never a sub-7B smoke model unless the operator asks for one. On a
12-16 GiB GPU that is the 12B-14B class, not a 24B+ quantization that barely fits and swaps. CI
fixtures and injected fakes are exempt.

## GPU runs

Every development host has an NVIDIA GPU, and a recovery profile that names a GPU engine relies
on it. `book-ocr run` refuses such a profile before any page when `nvidia-smi` cannot report a
usable GPU, or when another process leaves less free memory than the profile's `vram_mb` budget.
It repeats the check before each batch. It stops the run, exit code 3, when an engine call held
no GPU memory -- a silent CPU fallback. Fix the cause and resume the same run directory:
committed stages are kept. Do not work around the stop by switching to a CPU engine inside a GPU
profile. That is a different profile and gets its own run.

Before a long GPU run, check `nvidia-smi` for resident models and stop them, for example
`ollama stop <model>`. Sample `nvidia-smi --query-compute-apps=pid,used_memory` during the run
when its evidence will cite VRAM. A CPU profile, such as the hybrid Tesseract route, says so in
its evidence even on a GPU host, so no reader takes an idle GPU for an absent one.

## Citing a measured result

Evidence must stay checkable on a machine that never held the run, so a page cites neither a
`$DATA_DIR/<method>/<run-id>/` path (host-local, deleted, absent elsewhere) nor a bare run label.
A `$DATA_DIR` template that describes where a command writes is fine -- that documents the tool.

Write instead:

- **What ran, on what, and when.** The command, the source scan described by its domain and
  format, the page selection, the engines and models with versions, the knobs the reading depends
  on, the date, and the host in recognisable terms ("RTX PRO 3000 Blackwell 12 GB laptop").
  Use the domain for sample directory names too, as in `samples/aerospace-engineering/`.
- **Every load-bearing number, and its reading.** Counts, rates, and intervals, then what they
  mean: direction, size in operator terms, whether a gate is cleared, and what it licenses.
- **What would overturn it,** and the boundaries -- a page class the slice did not contain, a
  fallback that ran, a timeout.
- **Both sides of a comparison, in words.** "byte-identical to the clean run over the same 64
  pages", never two run labels.

The code version is recovered from the date: `git rev-list -1 --before='<date> 23:59' <branch>` is
the tree a run executed on. A page owes an accurate date, and nothing else about code, except where
the run diverged from what landed -- measured before a fix, for example. Never commit a page image
or recovered text of a copyrighted book as evidence; cite counts and checksums.

## Leaving the host clean after a run

- **Background tasks:** every background task a session started has exited before the work is
  reported done; one that was stopped rather than finished is reported as such.
- **No poller for work the harness tracks,** and a watcher never matches its own command line
  (`pgrep -f` finds the shell that runs it).
- **The GPU and ports:** no model server, survey container, or run this work started may be left
  holding the GPU or a port. Check `nvidia-smi` and `docker ps` after a survey smoke or a full run.
- **A quiet host for measurements:** nothing else may use the GPU while a VRAM or timing reading is
  taken; Ollama evicts a resident model the moment another client asks for memory.
- **Run artifacts stay:** what a real run wrote under `$DATA_DIR` is evidence, not scratch. Clean up
  only what the session scaffolded.
