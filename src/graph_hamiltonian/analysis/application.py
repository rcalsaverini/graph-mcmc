"""Calculate degree curves from the Experimentation context's published output."""

from typing import Protocol

from .domain import DegreeCurve, EvidenceError, RecordedSweep, estimate_point


class RecordedRuns(Protocol):
    def read(self) -> RecordedSweep: ...


def analyze_sweep(source: RecordedRuns) -> DegreeCurve:
    sweep = source.read()
    points = tuple(
        estimate_point(point.alpha, sweep.burn_in, sweep.samples, point.measurements)
        for point in sweep.points
    )
    if not points:
        raise EvidenceError("The selected sweep contains no points")
    return DegreeCurve(sweep.sweep_id, sweep.n, sweep.beta, points)
