from dataclasses import dataclass
from math import log
from typing import Generic, TypeVar

State = TypeVar("State")


@dataclass(frozen=True)
class Proposal(Generic[State]):
    state: State
    log_weight_change: float


@dataclass(frozen=True)
class Sample:
    attempt: int
    d_max: float
    d_avg: float
    accepted: bool


def accepts(log_weight_change: float, uniform: float) -> bool:
    """Metropolis decision for a feasible symmetric proposal with 0 < u <= 1."""
    return log(uniform) <= min(log_weight_change, 0.0)
