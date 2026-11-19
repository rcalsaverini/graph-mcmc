"""The frozen protocol and retained evidence for a fixed-beta sweep."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import Enum
import hashlib
from math import isfinite


def _check_integer(name: str, value: int, minimum: int) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def _finite_number(value: object) -> bool:
    return type(value) in (int, float) and isfinite(value)


class Evaluator(Enum):
    """Reproducible implementations of the thesis model's edge-flip evaluation."""
    FULL = "networkx-full-distance-sum-v1"
    INCREMENTAL = "numpy-incremental-distance-sum-v2"


@dataclass(frozen=True)
class RunPlan:
    index: int
    n: int
    beta: float
    alpha: float
    burn_in: int
    samples: int
    seed: int
    evaluator: Evaluator = Evaluator.FULL

    def retained(self, rows: Iterable[DegreeMeasurement]) -> Iterator[DegreeMeasurement]:
        """Only a complete, consecutively indexed production window can be published."""
        count = 0
        for count, row in enumerate(rows, start=1):
            if count > self.samples or row.attempt != self.burn_in + count:
                raise ValueError(f"unexpected attempt {row.attempt} at retained row {count}")
            yield row
        if count != self.samples:
            raise ValueError(f"expected {self.samples} retained attempts, received {count}")


@dataclass(frozen=True)
class SweepPlan:
    n: int
    beta: float
    alphas: tuple[float, ...]
    burn_in: int
    samples: int
    seed: int
    evaluator: Evaluator = Evaluator.FULL

    def __post_init__(self) -> None:
        _check_integer("n", self.n, 2)
        _check_integer("burn_in", self.burn_in, 0)
        _check_integer("samples", self.samples, 1)
        _check_integer("seed", self.seed, 0)
        if not isinstance(self.evaluator, Evaluator):
            raise ValueError("expected an Evaluator for the sweep")
        if not _finite_number(self.beta) or self.beta < 0:
            raise ValueError("beta must be finite and >= 0")
        alphas = tuple(self.alphas)
        if not alphas or any(not _finite_number(a) or a <= 0 for a in alphas):
            raise ValueError("alphas must be a nonempty sequence of finite positive values")
        alphas = tuple(float(a) for a in alphas)
        if len(set(alphas)) != len(alphas):
            raise ValueError("alpha values must be distinct")
        object.__setattr__(self, "alphas", alphas)
        object.__setattr__(self, "beta", float(self.beta))

    def runs(self) -> tuple[RunPlan, ...]:
        runs = []
        for index, alpha in enumerate(self.alphas):
            # Key by coordinate so rerunning a single point reproduces its stream.
            key = f"graph-hamiltonian-v1/{self.seed}/{alpha.hex()}".encode("ascii")
            seed = int.from_bytes(hashlib.sha256(key).digest()[:8], "big")
            runs.append(RunPlan(index, self.n, self.beta, alpha, self.burn_in, self.samples,
                                seed, self.evaluator))
        return tuple(runs)


@dataclass(frozen=True)
class DegreeMeasurement:
    attempt: int
    d_max: float
    d_avg: float
    accepted: bool

    def __post_init__(self) -> None:
        _check_integer("attempt", self.attempt, 1)
        if not (_finite_number(self.d_avg) and _finite_number(self.d_max)
                and 0 <= self.d_avg <= self.d_max <= 1):
            raise ValueError("expected finite normalized degrees 0 <= d_avg <= d_max <= 1")
        if type(self.accepted) is not bool:
            raise ValueError("accepted must be a boolean")
