"""Publish the v0 experiment interchange format on a local filesystem."""

from collections.abc import Iterable
from contextlib import contextmanager
import csv
import errno
from filecmp import cmp
from importlib.metadata import version
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from uuid import uuid4

from ..experimentation import DegreeMeasurement, Evaluator, RunPlan, SweepPlan


def _write_json(path: Path, value: dict) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def _point_identity(run: RunPlan) -> dict:
    return {"index": run.index, "alpha": run.alpha, "seed": run.seed}


def _publish(stage: Path, target: Path) -> None:
    """Rename a populated directory. Concurrent identical submissions may both succeed."""
    try:
        stage.rename(target)
    except OSError as exc:
        if exc.errno not in (errno.ENOTEMPTY, errno.EEXIST) or not target.is_dir():
            raise
        staged = sorted(p.name for p in stage.iterdir())
        existing = sorted(p.name for p in target.iterdir())
        if staged != existing or not all(cmp(stage / p, target / p, shallow=False) for p in staged):
            raise FileExistsError(f"conflicting terminal outcome at {target}") from exc


class DirectoryStore:
    def __init__(self, parent: Path):
        self.parent = Path(parent)

    def directory(self, sweep_id: str) -> Path:
        if not sweep_id or Path(sweep_id).name != sweep_id or sweep_id in (".", ".."):
            raise ValueError("invalid sweep identifier")
        return self.parent / sweep_id

    def create_sweep(self, plan: SweepPlan, runs: tuple[RunPlan, ...]) -> str:
        if runs != plan.runs():
            raise ValueError("run plans differ from sweep specification")
        sweep_id = uuid4().hex
        manifest = {
            "schema_version": 1,
            "sweep_id": sweep_id,
            "model_revision": "thesis-eq-3.4-v1",
            "method_revision": "single-edge-metropolis-v1",
            "energy": "edge_count_plus_alpha_distance_sum_v1",
            "observables": ["normalized_max_degree_v1", "normalized_average_degree_v1"],
            "evaluator": plan.evaluator.value,
            "initial_state": "complete_labeled_graph",
            "step_unit": "attempted_edge_flip",
            "retention": "paired_post_decision_degrees_every_production_attempt",
            "rng": "python.random.Random-MT19937",
            "python_version": platform.python_version(),
            "networkx_version": version("networkx"),
            "n": plan.n,
            "beta": plan.beta,
            "burn_in": plan.burn_in,
            "samples": plan.samples,
            "seed": plan.seed,
            "points": [_point_identity(run) for run in runs],
        }
        if plan.evaluator is Evaluator.INCREMENTAL:
            manifest["numpy_version"] = version("numpy")
        self.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=self.parent, prefix=".plan-") as temp:
            stage = Path(temp)
            _write_json(stage / "manifest.json", manifest)
            stage.rename(self.directory(sweep_id))
        return sweep_id

    @contextmanager
    def _point(self, sweep_id: str, run: RunPlan):
        directory = self.directory(sweep_id)
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if (manifest["sweep_id"] != sweep_id or not 0 <= run.index < len(manifest["points"])
                or manifest["points"][run.index] != _point_identity(run)
                or manifest["evaluator"] != run.evaluator.value
                or any(manifest[k] != getattr(run, k) for k in ("n", "beta", "burn_in", "samples"))):
            raise ValueError("run does not belong to the recorded sweep plan")
        target = directory / f"point-{run.index:04d}"
        with TemporaryDirectory(dir=directory, prefix=".run-") as temp:
            stage = Path(temp)
            yield stage
            _publish(stage, target)

    def complete_point(
        self, sweep_id: str, run: RunPlan, measurements: Iterable[DegreeMeasurement]
    ) -> None:
        with self._point(sweep_id, run) as stage:
            count = 0
            with (stage / "measurements.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(("attempt", "d_max", "d_avg", "accepted"))
                for count, row in enumerate(run.retained(measurements), 1):
                    writer.writerow((row.attempt, row.d_max, row.d_avg, int(row.accepted)))
            _write_json(stage / "outcome.json", {
                "sweep_id": sweep_id, **_point_identity(run), "status": "completed",
                "rows": count, "stopping_reason": "attempt_budget",
            })

    def fail_point(self, sweep_id: str, run: RunPlan, reason: str) -> None:
        with self._point(sweep_id, run) as stage:
            _write_json(stage / "outcome.json", {
                "sweep_id": sweep_id, **_point_identity(run), "status": "failed",
                "reason": reason,
            })
