from collections.abc import Iterator
from itertools import combinations
from random import Random
from typing import Protocol

from .domain import Proposal, Sample, State, accepts


class FlipProblem(Protocol[State]):
    @property
    def n(self) -> int: ...

    def initial(self) -> State: ...

    def propose(self, state: State, pair: tuple[int, int]) -> Proposal[State] | None: ...

    def degrees(self, state: State) -> tuple[float, float]:
        """Return normalized maximum and average degree, in that order."""
        ...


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
        accepted = proposal is not None and accepts(proposal.log_weight_change, 1 - rng.random())
        if accepted:
            current = proposal.state
        if attempt > burn_in:
            d_max, d_avg = problem.degrees(current)
            yield Sample(attempt, d_max, d_avg, accepted)
