"""The frozen protocol and retained evidence for a fixed-beta sweep."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from decimal import Decimal
import hashlib
from math import isfinite


_MAX_GRID_POINTS = 10_000


def _check_integer(name: str, value: int, minimum: int) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def _finite_number(value: object) -> bool:
    return type(value) in (int, float) and isfinite(value)


def linear_grid(start: float, stop: float, step: float) -> tuple[float, ...]:
    """Ascending grid of start, start+step, ... not beyond stop.

    The arithmetic is decimal because a point's seed is derived from its binary64 alpha: a step
    accumulated in floating point (0.1 * 3 = 0.30000000000000004) would silently name a different
    experiment than the 0.3 a user types by hand.
    """
    for name, value in (("start", start), ("step", step)):
        if not _finite_number(value) or value <= 0:
            raise ValueError(f"{name} must be finite and positive")
    if not _finite_number(stop):
        raise ValueError("stop must be finite")
    if start >= stop:
        raise ValueError("a range needs start < stop; use a single value instead")
    lower, upper, stride = (Decimal(repr(float(value))) for value in (start, stop, step))
    if stride > upper - lower:
        raise ValueError("a range must contain at least two points; use a single value instead")
    values = []
    count = 0
    while True:
        value = lower + count * stride
        if value > upper:
            return tuple(float(v) for v in values)
        values.append(value)
        count += 1
        if count > _MAX_GRID_POINTS:
            raise ValueError(f"a range may hold at most {_MAX_GRID_POINTS} points; increase the step")


@dataclass(frozen=True)
class RunPlan:
    index: int
    n: int
    beta: float
    alpha: float
    burn_in: int
    samples: int
    seed: int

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

    def __post_init__(self) -> None:
        _check_integer("n", self.n, 2)
        _check_integer("burn_in", self.burn_in, 0)
        _check_integer("samples", self.samples, 1)
        _check_integer("seed", self.seed, 0)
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
            runs.append(RunPlan(index, self.n, self.beta, alpha, self.burn_in, self.samples, seed))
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
