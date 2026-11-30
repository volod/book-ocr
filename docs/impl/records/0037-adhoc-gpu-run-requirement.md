# 0037 -- adhoc-gpu-run-requirement

## Work contract

Direct request from the owner on 2026-11-29: every development host has an NVIDIA GPU, so a run
that can use the GPU must fail explicitly when there is no usable NVIDIA GPU or access to it
fails -- never fall back to the CPU silently. Refresh the run evidence with a GPU run where one
is needed.

The specification gained the promise in
[Scanned book recovery](../../design/spec.md#scanned-book-recovery) ("A GPU engine fails instead
of falling back") and a registry clause. AGENTS.md and the
[heavy-runs guide](../../guide/heavy-runs-and-evidence.md#gpu-runs) carry the operator rule.

## Implementation and decisions

Before this change the only GPU check was a total-VRAM comparison at preflight. It ran only when
a profile declared `vram_mb`. Nothing noticed a broken driver, a GPU another process held, a GPU
lost during a run, or an engine that silently read on the CPU. MinerU's llama.cpp ships a CPU
backend beside its Vulkan backend, so the last case was a real risk.

- **Declaration.** `AdapterSpec.gpu` marks a GPU engine. `engines/shortlist.py` lists the CPU
  readers in `CPU_ENGINES` (`rapidocr`), and every other shortlisted adapter is a GPU engine.
  An engine with a positive `vram_mb` budget counts too, as does an `ollama:` correction model.
  A stage exposes these through `gpu_users(spec)`.
- **Preflight.** `stages/gpu.gpu_errors` refuses the dry run, start, and resume when
  `nvidia-smi` is missing, fails, times out, or lists no GPU. The refusal quotes the first line of
  `nvidia-smi`'s message. It also refuses when another process leaves less free memory than the
  largest declared budget that fits the device. A budget above the device's total stays the
  existing VRAM refusal. A caller that passes `host_vram_mb` declares the host's GPU as well, so
  existing host-simulation tests stay hermetic.
- **Each batch.** The runner repeats the availability check before every batch of a GPU stage.
  Free memory is not rechecked there, because a server the previous batch closed may still be
  releasing memory.
- **Each call.** A process engine runs under `GpuUseWatch`. It samples
  `nvidia-smi --query-compute-apps` every 0.25 s and walks `/proc` parents to the engine's PID.
  A call whose process tree never held GPU memory raises `GpuRequirementError`. Where the driver
  lists no processes at all, a device-memory rise of at least 256 MB counts as use. An Ollama
  engine must report the model in VRAM. A served vLLM engine cannot start without the GPU, and
  the NVIDIA container runtime check already refuses its host.
- **Stopping.** `run_stage` re-raises `GpuRequirementError` instead of retrying or recording a
  failed page. The runner logs `stage_gpu_unusable` and `run_stopped`, publishes the manifest,
  and re-raises with the run directory. The CLI exits `3`. Resume discards the interrupted
  attempt and continues.
- **Unchanged.** The watch does not change a stage key, so the cached runs stay valid. CPU
  engines keep the `subprocess.run` path, and a CPU-only profile such as the hybrid profile never
  probes the GPU.

## Acceptance evidence

Status: accepted on 2026-11-29.

| Check | Result |
| --- | --- |
| `tests/recovery/test_gpu_requirement.py` | Eight tests: probe messages; process-tree attribution and the device-rise fallback; engine flags; refusal before the run, including a busy GPU, with nothing written; a GPU lost before batch 3 stopping the run and resume reading only the remaining page; an engine CPU fallback on page 2 stopping the run without a failed-page record; the CLI exit code `3`; and the watched call path |
| Guards shown failing | Removing the batch check failed the lost-GPU test. Catching `GpuRequirementError` as an ordinary attempt failure failed the fallback and CLI tests, which recorded page 2 as failed and finished the run. Removing the preflight check failed the refusal and lost-GPU tests |
| Full suite on the GPU host and `make ci` | 532 passed, and `make ci` passed |
| Full suite with every probe forced to report no GPU | 531 passed. The one failure is the probe unit test, which the simulation replaces by design; a CI runner without a GPU runs the real probe with its injected runner |

### On the GPU host

On 2026-11-29 the ASUS V16 V3607VH with a GeForce RTX 5050 Laptop GPU (8,151 MiB, driver
595.99.02) ran the
[MinerU Standard profile](../../../samples/aerospace-engineering/provisional-mineru-standard.yaml)
on PDF pages 30 and 31 of the aerospace engineering handbook scan.

| Case | Result |
| --- | --- |
| Busy GPU | The full-book MinerU run held 2,781 MiB, leaving 4,928 MiB free. A dry run of the same profile with a 6,000 MB budget was refused three times out of three with exit code `2`: `requires 6000 MB of free VRAM, but the GPU has 4928 MB free; another process holds the GPU`. Nothing was written. The real 3,000 MB profile passed its dry run under the same load |
| GPU available | A fresh two-page run passed both watched `layout` calls and finished 12 stages in 38.85 s |
| Vulkan hidden | With `VK_ICD_FILENAMES` naming a missing file, MinerU loaded no GPU device and read page 30 on the CPU at 266% CPU, with no process in `nvidia-smi`. The call took about 711 s against 11.7 s per page on the GPU. The guard then logged `stage_gpu_unusable` and `run_stopped`, and the CLI exited `3` with `engine mineru-standard ran without the GPU: none of its processes held GPU memory, so it fell back to the CPU`. Page 30 kept `render`, `signals`, and `classes` and had no `layout` record |
| Resume | Without the override, `book-ocr run --resume` discarded the interrupted attempt, reused six committed stages, and ran the remaining six on the GPU in 37 s |
| Full book | The full-book MinerU run in [record 0036](0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md#full-mineru-gpu-run-on-the-target-scan) read every page on the GPU. Its cache-only resume passed the new GPU preflight and the per-batch checks |

The silent fallback costs one page's CPU time before the run stops, because the check reads the
whole call. Unguarded, the full book on this CPU would have taken roughly eight to nine days and
still recorded the GPU profile's identity. An engine that keeps reading on the CPU while holding
GPU memory for something unrelated would pass the check; no shortlisted engine is known to.

## Handoff

No plan task changes. The rule is in AGENTS.md, the heavy-runs guide, the usage guide, and
[pipeline and resume](../current/book-recovery/pipeline-and-resume.md#gpu-requirement).
