"""Analysis values and the unweighted estimator for retained Metropolis states."""

from dataclasses import dataclass
from math import fsum
from typing import Iterable


class EvidenceError(ValueError):
    """The selected evidence cannot support the requested degree curves."""


@dataclass(frozen=True)
class DegreeMeasurement:
    attempt: int
    d_max: float
    d_avg: float


@dataclass(frozen=True)
class RecordedPoint:
    alpha: float
    measurements: Iterable[DegreeMeasurement]


@dataclass(frozen=True)
class RecordedSweep:
    sweep_id: str
    n: int
    beta: float
    burn_in: int
    samples: int
    points: Iterable[RecordedPoint]


@dataclass(frozen=True)
class PointEstimate:
    alpha: float
    samples: int
    mean_d_max: float
    mean_d_avg: float


@dataclass(frozen=True)
class DegreeCurve:
    sweep_id: str
    n: int
    beta: float
    points: tuple[PointEstimate, ...]


def estimate_point(
    alpha: float, burn_in: int, samples: int, measurements: Iterable[DegreeMeasurement]
) -> PointEstimate:
    """Average both observables over the same complete production window."""
    maxima = []
    averages = []
    for expected, row in enumerate(measurements, start=burn_in + 1):
        if row.attempt != expected:
            raise EvidenceError(f"alpha={alpha}: expected attempt {expected}, found {row.attempt}")
        if not 0 <= row.d_avg <= row.d_max <= 1:
            raise EvidenceError(f"alpha={alpha}: invalid normalized degrees at attempt {expected}")
        maxima.append(row.d_max)
        averages.append(row.d_avg)
    if samples <= 0 or len(maxima) != samples:
        raise EvidenceError(f"alpha={alpha}: expected {samples} paired measurements, found {len(maxima)}")
    return PointEstimate(alpha, samples, fsum(maxima) / samples, fsum(averages) / samples)
