"""Translate Experimentation's one-point contract to a sampling invocation."""
from collections.abc import Iterator
from typing import Callable

from ..experimentation import DegreeMeasurement, RunPlan
from ..numerical_inference import FlipProblem, sample_degrees


class MetropolisMethod:
    def __init__(self, problem_at: Callable[[RunPlan], FlipProblem]) -> None:
        self.problem_at = problem_at

    def __call__(self, point: RunPlan) -> Iterator[DegreeMeasurement]:
        samples = sample_degrees(
            self.problem_at(point), burn_in=point.burn_in, samples=point.samples, seed=point.seed
        )
        for sample in samples:
            yield DegreeMeasurement(sample.attempt, sample.d_max, sample.d_avg, sample.accepted)
