"""Which configured stages need the GPU, and the refusal a run gets when it is unusable.

A stage declares its GPU users through `gpu_users(spec)`: an engine stage names each engine it
may run whose adapter is flagged as a GPU engine or whose profile gives it a VRAM budget, and the
correction stage names its model. Preflight, the dry run, resume, and every batch ask the same
question, so a GPU profile never starts, or continues, on a host whose GPU it cannot use.
"""

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.recognition.engines.protocol import EngineUnavailable
from book_ocr.recovery.recognition.engines.registry import AdapterRegistry
from book_ocr.recovery.stages import StageRegistry
from book_ocr.support.gpu import GpuProbe, GpuRequirementError, require_gpu


def engine_gpu_users(params: Mapping[str, Any], adapters: AdapterRegistry) -> tuple[str, ...]:
    """`engine <id>` for every engine these parameters can select that runs on the GPU."""
    budgets = params.get("vram_mb")
    budget_of = budgets if isinstance(budgets, dict) else {}
    users: list[str] = []
    for name in _named_engines(params):
        try:
            adapter = adapters.require(name)
        except EngineUnavailable:
            continue  # the engine check refuses it by name
        if getattr(adapter, "gpu", False) or _positive(budget_of.get(name)):
            users.append(f"engine {name}")
    return tuple(dict.fromkeys(users))


def stage_gpu_users(spec: BookStageSpec, registry: StageRegistry) -> tuple[str, ...]:
    """The GPU users one configured stage declares; none for a stage without the hook."""
    if spec.name not in registry:
        return ()
    declare = getattr(registry.get(spec.name), "gpu_users", None)
    return tuple(declare(spec)) if declare is not None else ()


def gpu_errors(
    specs: Sequence[BookStageSpec],
    registry: StageRegistry,
    probe: Callable[[], GpuProbe] | None = None,
) -> list[str]:
    """One refusal when any configured stage needs a GPU this host cannot provide."""
    users = [user for spec in specs for user in stage_gpu_users(spec, registry)]
    if not users:
        return []
    budgets = [_budget(spec.params) for spec in specs]
    try:
        require_gpu(users, need_mb=max(budgets) or None, probe=probe)
    except GpuRequirementError as exc:
        return [f"GpuRequirementError: {exc}"]
    return []


def _budget(params: Mapping[str, Any]) -> int:
    """The largest VRAM budget the profile declares for an engine this stage can select."""
    budgets = params.get("vram_mb")
    if not isinstance(budgets, dict):
        return 0
    needs = [budgets.get(name) for name in _named_engines(params)]
    return max(
        (int(need) for need in needs if isinstance(need, (int, float)) and _positive(need)),
        default=0,
    )


def _named_engines(params: Mapping[str, Any]) -> list[str]:
    names = [params.get("engine")]
    by_class = params.get("by_page_class")
    if isinstance(by_class, dict):
        names.extend(by_class.values())
    return [name for name in dict.fromkeys(names) if isinstance(name, str) and name]


def _positive(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0
