from collections.abc import Iterator
from itertools import combinations
from random import Random
from typing import Protocol

from .domain import Proposal, Sample, State, accepts


class FlipProblem(Protocol[State]):
    @property
    def n(self) -> int: ...

    def initial(self) -> State: ...

    def propose(self, state: State, pair: tuple[int, int]) -> Proposal[State] | Iterator[float | Proposal[State]] | None: ...

    def degrees(self, state: State) -> tuple[float, float]:
        """Return normalized maximum and average degree, in that order."""
        ...


def _accepted_candidate(
    evaluation: Proposal[State] | Iterator[float | Proposal[State]], uniform: float
) -> Proposal[State] | None:
    if isinstance(evaluation, Proposal):
        return evaluation if accepts(evaluation.log_weight_change, uniform) else None
    for stage in evaluation:
        if isinstance(stage, Proposal):
            return stage if accepts(stage.log_weight_change, uniform) else None
        if not accepts(stage, uniform):
            return None
    raise RuntimeError("feasible evaluation ended without a candidate")


def sample_degrees(
    problem: FlipProblem[State], *, burn_in: int, samples: int, seed: int
) -> Iterator[Sample]:
    if type(burn_in) is not int or burn_in < 0:
        raise ValueError("burn_in must be a nonnegative integer")
    if type(samples) is not int or samples < 1:
        raise ValueError("samples must be a positive integer")
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    rng = Random(seed)
    pairs = tuple(combinations(range(problem.n), 2))
    current = problem.initial()
    for attempt in range(1, burn_in + samples + 1):
        proposal = problem.propose(current, rng.choice(pairs))
        # 1 - random() is in (0, 1], so even a zero RNG draw has a defined log.
        chosen = None if proposal is None else _accepted_candidate(proposal, 1 - rng.random())
        accepted = chosen is not None
        if chosen is not None:
            current = chosen.state
        if attempt > burn_in:
            d_max, d_avg = problem.degrees(current)
            yield Sample(attempt, d_max, d_avg, accepted)
