"""Read published v1 evidence and write the two derived products."""

import csv
from contextlib import contextmanager
import json
from math import isfinite, log10
from pathlib import Path
from tempfile import NamedTemporaryFile

from .domain import DegreeCurve, DegreeMeasurement, EvidenceError, RecordedPoint, RecordedSweep


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise EvidenceError(f"Could not read {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise EvidenceError(f"{path}: expected a JSON object")
    return data


def _integer(record: dict, key: str, minimum: int) -> int:
    value = record.get(key)
    if type(value) is not int or value < minimum:
        raise EvidenceError(f"Expected integer {key} >= {minimum}")
    return value


def _number(record: dict, key: str) -> float:
    value = record.get(key)
    if type(value) not in (float, int):
        raise EvidenceError(f"Expected finite numeric {key}")
    try:
        if isfinite(value):
            return float(value)
    except OverflowError:
        pass
    raise EvidenceError(f"Expected finite numeric {key}")


class FileRecordedRuns:
    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)

    def read(self) -> RecordedSweep:
        meta = _read_json(self.directory / "manifest.json")
        expected = {
            "schema_version": 1,
            "model_revision": "thesis-eq-3.4-v1",
            "method_revision": "single-edge-metropolis-v1",
            "energy": "edge_count_plus_alpha_distance_sum_v1",
            "retention": "paired_post_decision_degrees_every_production_attempt",
            "step_unit": "attempted_edge_flip",
            "observables": ["normalized_max_degree_v1", "normalized_average_degree_v1"],
        }
        for field, value in expected.items():
            if type(meta.get(field)) is not type(value) or meta[field] != value:
                raise EvidenceError(f"Unsupported {field} in manifest: {meta.get(field)!r}")
        sweep_id = meta.get("sweep_id")
        if not isinstance(sweep_id, str) or not sweep_id:
            raise EvidenceError("Expected a sweep_id in the manifest")
        n = _integer(meta, "n", 2)
        beta = _number(meta, "beta")
        if beta < 0:
            raise EvidenceError("Expected beta >= 0")
        burn_in = _integer(meta, "burn_in", 0)
        samples = _integer(meta, "samples", 1)
        _integer(meta, "seed", 0)
        points = meta.get("points")
        if not isinstance(points, list) or not points:
            raise EvidenceError("Expected a nonempty ordered list of points in the manifest")

        def read_points():
            seen = set()
            for index, point in enumerate(points):
                if not isinstance(point, dict) or _integer(point, "index", 0) != index:
                    raise EvidenceError(f"Expected planned point index {index}")
                alpha = _number(point, "alpha")
                if alpha <= 0 or alpha in seen:
                    raise EvidenceError(f"Invalid or repeated planned alpha={alpha}")
                seen.add(alpha)
                seed = _integer(point, "seed", 0)
                directory = self.directory / f"point-{index:04d}"
                outcome = _read_json(directory / "outcome.json")
                if (outcome.get("sweep_id") != sweep_id or _integer(outcome, "index", 0) != index
                        or _number(outcome, "alpha") != alpha or _integer(outcome, "seed", 0) != seed):
                    raise EvidenceError(f"Point {index} (alpha={alpha}): outcome disagrees with manifest")
                if outcome.get("status") != "completed":
                    raise EvidenceError(f"Point {index} (alpha={alpha}): {outcome.get('status')}, "
                                        f"{outcome.get('reason', 'missing completion record')}")
                if (_integer(outcome, "rows", 1) != samples
                        or outcome.get("stopping_reason") != "attempt_budget"):
                    raise EvidenceError(f"Point {index} (alpha={alpha}): incomplete production window")
                yield RecordedPoint(alpha, self._read_measurements(directory / "measurements.csv"))

        return RecordedSweep(sweep_id, n, beta, burn_in, samples, read_points())

    @staticmethod
    def _read_measurements(path: Path):
        try:
            with path.open(encoding="utf-8", newline="") as stream:
                rows = csv.reader(stream, strict=True)
                if next(rows, None) != ["attempt", "d_max", "d_avg", "accepted"]:
                    raise EvidenceError(f"{path}: incompatible measurement columns")
                for fields in rows:
                    if len(fields) != 4 or fields[3] not in ("0", "1"):
                        raise EvidenceError(f"{path}, line {rows.line_num}: invalid measurement row")
                    try:
                        yield DegreeMeasurement(int(fields[0]), float(fields[1]), float(fields[2]))
                    except ValueError as exc:
                        raise EvidenceError(f"{path}, line {rows.line_num}: invalid numeric value") from exc
        except (OSError, UnicodeError, csv.Error) as exc:
            raise EvidenceError(f"Could not read {path}: {exc}") from exc


@contextmanager
def _temporary_path(destination: Path):
    with NamedTemporaryFile(dir=destination.parent, delete=False) as temporary:
        path = Path(temporary.name)
    try:
        yield path
        path.replace(destination)
    finally:
        path.unlink(missing_ok=True)


def write_summary(curve: DegreeCurve, destination: Path) -> Path:
    """Write one mean pair per alpha in the sweep's recorded order."""
    with _temporary_path(destination) as path:
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["alpha", "samples", "mean_d_max", "mean_d_avg"])
            for point in curve.points:
                writer.writerow([point.alpha, point.samples, point.mean_d_max, point.mean_d_avg])
    return destination


def render_degrees(curve: DegreeCurve, destination: Path) -> Path:
    """Plot the two estimated means against bare alpha in numeric order."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    points = sorted(curve.points, key=lambda p: p.alpha)
    # Explicit log coordinates also cover finite alphas at the extremes of binary64.
    x = [log10(p.alpha) for p in points]
    figure = Figure(figsize=(8, 4.6), layout="constrained")
    FigureCanvasAgg(figure)
    axes = figure.subplots()
    axes.plot(x, [p.mean_d_max for p in points], "o-", label="Maximum degree",
              color="#13536e", linewidth=1.8)
    axes.plot(x, [p.mean_d_avg for p in points], "s--", label="Average degree",
              color="#a14823", linewidth=1.6, markerfacecolor="white", markersize=4.5)
    axes.set_title(f"Degree estimates at N = {curve.n} and β = {curve.beta:g}", loc="left")
    axes.set_xlabel("Bare coupling α (log scale)")
    axes.set_ylabel("Mean normalized degree")
    axes.set_ylim(-0.025, 1.05)
    axes.grid(axis="y", alpha=0.23)
    axes.spines[["top", "right"]].set_visible(False)
    if len(x) == 1:
        axes.set_xlim(x[0] - 0.5, x[0] + 0.5)
    tick_count = min(8, len(x))
    indices = [round(i * (len(x) - 1) / max(1, tick_count - 1)) for i in range(tick_count)]
    # Drop labels too close on irregular grids, while retaining each data marker.
    ticks = [indices[0]]
    for i in indices[1:]:
        if x[i] - x[ticks[-1]] >= (x[-1] - x[0]) * 0.105:
            ticks.append(i)
    axes.set_xticks([x[i] for i in ticks], [f"{points[i].alpha:.4g}" for i in ticks])
    axes.legend()
    with _temporary_path(destination) as path:
        figure.savefig(path, format="png", dpi=150)
    return destination
