# CUDA setup checks

## Work contract

Check host dependencies before CUDA recovery, including Python headers, Ninja and attention
acceleration. Keep the base package independent of recognition engines.

## Implementation and decisions

Run the probe under the selected engine interpreter. Test compilation and kernels directly.

## Acceptance evidence

Host probes below. Automated checks cover aggregate failures, sampler selection, the compiler
include directory and stopping quick-start before downloading weights.

### Host verification

On 2026-12-18 on a Linux RTX 4060 Ti 16 GB host, the MinerU 4.2.3 CUDA quick-start
(vLLM 0.30.0, Python 3.12.16) failed at Triton startup on missing Python.h before it could
read an aerospace scan. A compiler check passed with matching libpython3.12-dev headers.
The resumed server reported FlashAttention 2 for the standard profile.

With the installed headers and no CPATH workaround, `VLLM_USE_FLASHINFER_SAMPLER=0 make doctor`
ran the CUDA attention and native sampler probes successfully. Default `make doctor-cuda`
failed on nvcc 12.4 rejecting a compression option. With CUDA_HOME selecting 12.6 it refused
GCC 15. With the same toolkit, CXX=g++-13 and NVCC_PREPEND_FLAGS=-ccbin=g++-13, the FlashInfer
sample passed. These are kernel checks on this host, not throughput measurements. A cached
extension can bypass compilation. Repeat on a clean cache after changing the toolchain.
MinerU's HTTP defaults use temperature zero. vLLM returns early for all-greedy requests
before top-k/top-p sampling, so changing that sampler offers no benefit on those requests.

Removed the deprecated mypy show_error_codes option. An intentional assignment type error
still reported its assignment code.

## Handoff

Direct request. No plan changes. The full gate passed with 1,009 tests.
