"""Execute one identified sweep against consumer-owned ports."""

from collections.abc import Iterable
from typing import Protocol

from .domain import DegreeMeasurement, RunPlan, SweepPlan


class InferenceMethod(Protocol):
    def __call__(self, point: RunPlan) -> Iterable[DegreeMeasurement]: ...


class RunStore(Protocol):
    def create_sweep(self, plan: SweepPlan, runs: tuple[RunPlan, ...]) -> str: ...
    def complete_point(self, sweep_id: str, run: RunPlan, measurements: Iterable[DegreeMeasurement]) -> None: ...
    def fail_point(self, sweep_id: str, run: RunPlan, reason: str) -> None: ...


class SweepFailed(RuntimeError):
    def __init__(self, sweep_id: str, point: RunPlan, reason: str) -> None:
        self.sweep_id = sweep_id
        self.point_index = point.index
        super().__init__(f"sweep {sweep_id}, point {point.index} (alpha={point.alpha:g}): {reason}")


def execute_sweep(plan: SweepPlan, method: InferenceMethod, store: RunStore) -> str:
    runs = plan.runs()
    sweep_id = store.create_sweep(plan, runs)
    for run in runs:
        try:
            store.complete_point(sweep_id, run, run.retained(method(run)))
        except Exception as exc:
            reason = f"{type(exc).__name__}: {exc}"
            try:
                store.fail_point(sweep_id, run, reason)
            except Exception as publication_error:
                reason += f" (could not publish failure: {publication_error})"
            raise SweepFailed(sweep_id, run, reason) from exc
    return sweep_id
