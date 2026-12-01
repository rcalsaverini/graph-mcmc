from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from graph_hamiltonian.adapters.metropolis import MetropolisMethod
from graph_hamiltonian.adapters.storage import DirectoryStore
from graph_hamiltonian.experimentation import (
    DegreeMeasurement, SweepFailed, SweepPlan, execute_sweep, linear_grid
)


def plan():
    return SweepPlan(n=3, beta=1, alphas=(2, 4, 8), burn_in=3, samples=2, seed=42)


def retained(run):
    return [DegreeMeasurement(run.burn_in + i, 1., 2/3, False)
            for i in range(1, run.samples + 1)]


class InMemoryStore:
    """Store complete terminal values once, with the same identity as the disk adapter."""

    def __init__(self):
        self.points = {}

    def create_sweep(self, specification, runs):
        sweep_id = str(uuid4())
        self.points[sweep_id] = {}
        return sweep_id

    def _publish(self, sweep_id, index, outcome):
        committed = self.points[sweep_id].setdefault(index, outcome)
        if committed != outcome:
            raise FileExistsError(index)

    def complete_point(self, sweep_id, run, rows):
        self._publish(sweep_id, run.index, ("completed", tuple(rows)))

    def fail_point(self, sweep_id, run, reason):
        self._publish(sweep_id, run.index, ("failed", reason))


class RunStoreTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = DirectoryStore(Path(directory.name))
        self.spec = plan()
        self.runs = self.spec.runs()

    def test_terminal_publication_contract(self):
        for store in (InMemoryStore(), self.store):
            with self.subTest(store=type(store).__name__):
                first, second, _ = self.runs
                sweep_id = store.create_sweep(self.spec, self.runs)
                self.assertNotEqual(sweep_id, store.create_sweep(self.spec, self.runs))
                original = retained(first)
                store.complete_point(sweep_id, first, iter(original))
                store.complete_point(sweep_id, first, iter(original))
                changed = [replace(original[0], accepted=True), original[1]]
                with self.assertRaises(FileExistsError):
                    store.complete_point(sweep_id, first, iter(changed))
                with self.assertRaises(FileExistsError):
                    store.fail_point(sweep_id, first, "late failure")
                store.fail_point(sweep_id, second, "original failure")
                store.fail_point(sweep_id, second, "original failure")
                with self.assertRaises(FileExistsError):
                    store.fail_point(sweep_id, second, "different failure")
                with self.assertRaises(FileExistsError):
                    store.complete_point(sweep_id, second, retained(second))

    def test_concurrent_retries_produce_one_immutable_run(self):
        run = self.runs[0]
        sweep_id = self.store.create_sweep(self.spec, self.runs)

        def publish(_):
            self.store.complete_point(sweep_id, run, retained(run))

        with ThreadPoolExecutor(max_workers=3) as executor:
            list(executor.map(publish, range(6)))
        point = self.store.directory(sweep_id) / "point-0000"
        self.assertEqual(json.loads((point / "outcome.json").read_text())["status"], "completed")
        with (point / "measurements.csv").open(newline="") as stream:
            self.assertEqual([int(row["attempt"]) for row in csv.DictReader(stream)], [4, 5])

    def test_stream_failure_preserves_completed_points_and_records_failed_outcome(self):
        def method(run):
            for row in retained(run):
                yield row
                if run.index == 1:
                    raise ArithmeticError("lost sample")

        with self.assertRaises(SweepFailed) as caught:
            execute_sweep(self.spec, method, self.store)
        self.assertEqual(caught.exception.point_index, 1)
        directory = self.store.directory(caught.exception.sweep_id)
        def outcome(index):
            return json.loads((directory / f"point-{index:04d}" / "outcome.json").read_text())

        self.assertEqual(outcome(0)["status"], "completed")
        self.assertEqual(outcome(1)["status"], "failed")
        self.assertIn("lost sample", outcome(1)["reason"])
        self.assertTrue((directory / "point-0000" / "measurements.csv").is_file())
        self.assertFalse((directory / "point-0001" / "measurements.csv").exists())
        self.assertFalse((directory / "point-0002").exists())

    def test_method_output_must_cover_every_retained_attempt_once(self):
        valid = retained(self.runs[0])
        for rows in [valid[:1], valid[::-1], valid + valid[:1]]:
            with self.subTest(rows=rows):
                with self.assertRaises(SweepFailed):
                    execute_sweep(self.spec, lambda _: rows, InMemoryStore())

    def test_each_alpha_keeps_its_seed_when_rerun_or_reordered(self):
        def seeds(spec):
            return {run.alpha: run.seed for run in spec.runs()}

        original = seeds(self.spec)
        self.assertEqual(seeds(replace(self.spec, alphas=(8, 4, 2))), original)
        self.assertEqual(seeds(replace(self.spec, alphas=(4,))), {4: original[4]})
        self.assertNotEqual(seeds(replace(self.spec, seed=43)), original)


class LinearGridTests(unittest.TestCase):
    def test_decimal_steps_reproduce_the_typed_literals(self):
        typed = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5)
        generated = linear_grid(0.1, 1.5, 0.1)
        self.assertEqual(generated, typed)
        self.assertEqual(tuple(value.hex() for value in generated),
                         tuple(value.hex() for value in typed))

    def test_stop_is_included_only_when_the_step_lands_on_it(self):
        self.assertEqual(linear_grid(0.1, 1.4, 0.5), (0.1, 0.6, 1.1))
        self.assertEqual(linear_grid(1, 10, 9), (1.0, 10.0))

    def test_degenerate_ranges_are_rejected(self):
        for arguments in [(1, 0.5, 0.1), (0.1, 0.1, 0.1), (0.1, 1.5, 0), (0, 1, 0.1),
                          ("0.1", 1.5, 0.1), (0.1, float("nan"), 0.1)]:
            with self.subTest(arguments=arguments):
                with self.assertRaises(ValueError):
                    linear_grid(*arguments)

    def test_a_range_must_hold_between_two_and_ten_thousand_points(self):
        with self.assertRaises(ValueError):
            linear_grid(0.1, 1.5, 2)
        with self.assertRaises(ValueError):
            linear_grid(0.0001, 10, 0.0001)


class InferenceMethodContractTests(unittest.TestCase):
    def test_methods_report_exact_requested_window_and_post_decision_measurements(self):
        from graph_hamiltonian.numerical_inference.adapters import GraphFlipProblem
        from graph_hamiltonian.physical_modeling import GraphEvaluator, ThesisModel
        from graph_hamiltonian.physical_modeling.adapters import NetworkXDistances

        run = replace(plan(), n=2).runs()[0]
        expected = [DegreeMeasurement(4, 1, 1, False), DegreeMeasurement(5, 1, 1, False)]
        seen = []

        def bind(point):
            seen.append(point)
            model = ThesisModel(point.n, point.alpha, point.beta)
            return GraphFlipProblem(GraphEvaluator(model, NetworkXDistances()))

        def always_at_single_edge(point):
            return (DegreeMeasurement(i, 1, 1, False) for i in
                    range(point.burn_in + 1, point.burn_in + point.samples + 1))

        for method in (always_at_single_edge, MetropolisMethod(bind)):
            with self.subTest(method=method):
                self.assertEqual(list(method(run)), expected)
        self.assertEqual(seen, [run])
