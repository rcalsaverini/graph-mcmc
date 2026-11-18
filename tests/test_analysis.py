import csv
import json
from pathlib import Path
import tempfile
import unittest

from graph_hamiltonian.analysis import EvidenceError, analyze_sweep
from graph_hamiltonian.analysis.adapters import FileRecordedRuns, write_summary, render_degrees
from graph_hamiltonian.analysis.domain import DegreeMeasurement, RecordedPoint, RecordedSweep


class MemoryRuns:
    def read(self):
        observations = (
            DegreeMeasurement(3, 1, 1),
            DegreeMeasurement(4, 1, 2 / 3),
            DegreeMeasurement(5, 1, 2 / 3),
        )
        return RecordedSweep("fixture", 3, 0, 2, 3, (RecordedPoint(2.0, observations),))


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.point = self.root / "point-0000"
        self.point.mkdir()
        self.manifest = {
            "schema_version": 1, "sweep_id": "fixture", "n": 3, "beta": 0,
            "seed": 234, "burn_in": 2, "samples": 3,
            "points": [{"index": 0, "alpha": 2, "seed": 123}],
            "model_revision": "thesis-eq-3.4-v1", "method_revision": "single-edge-metropolis-v1",
            "energy": "edge_count_plus_alpha_distance_sum_v1",
            "retention": "paired_post_decision_degrees_every_production_attempt",
            "step_unit": "attempted_edge_flip",
            "observables": ["normalized_max_degree_v1", "normalized_average_degree_v1"],
        }
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))
        self.outcome = {"status": "completed", "sweep_id": "fixture", "index": 0,
                        "alpha": 2, "seed": 123, "rows": 3, "stopping_reason": "attempt_budget"}
        (self.point / "outcome.json").write_text(json.dumps(self.outcome))
        self.csv = self.point / "measurements.csv"
        self.csv.write_text("attempt,d_max,d_avg,accepted\n3,1,1,0\n"
                            "4,1,0.6666666666666666,1\n5,1,0.6666666666666666,0\n")
        self.source = FileRecordedRuns(self.root)

    def test_fake_and_disk_share_equal_weight_paired_evidence_contract(self):
        for source in (MemoryRuns(), self.source):
            with self.subTest(source=source):
                curve = analyze_sweep(source)
                self.assertEqual(curve.sweep_id, "fixture")
                estimate, = curve.points
                self.assertEqual(estimate.samples, 3)
                self.assertEqual(estimate.mean_d_max, 1)
                self.assertAlmostEqual(estimate.mean_d_avg, 7 / 9)

    def test_reader_explains_missing_failed_or_mismatched_run(self):
        path = self.point / "outcome.json"
        path.unlink()
        with self.assertRaisesRegex(EvidenceError, "point-0000"):
            analyze_sweep(self.source)
        path.write_text(json.dumps({**self.outcome, "status": "failed", "reason": "disk full"}))
        with self.assertRaisesRegex(EvidenceError, "disk full"):
            analyze_sweep(self.source)
        path.write_text(json.dumps({**self.outcome, "sweep_id": "elsewhere"}))
        with self.assertRaisesRegex(EvidenceError, "disagrees"):
            analyze_sweep(self.source)

    def test_incompatible_definitions(self):
        self.manifest["observables"] = ["raw_mean_degree"]
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(EvidenceError, "observables"):
            analyze_sweep(self.source)
        # A sweep recorded under the superseded energy convention must not be reinterpreted.
        self.manifest["observables"] = ["normalized_max_degree_v1", "normalized_average_degree_v1"]
        self.manifest["model_revision"] = "thesis-eq-3.3-v1"
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(EvidenceError, "model_revision"):
            analyze_sweep(self.source)

    def test_incomplete_or_invalid_production_data(self):
        body = self.csv.read_text()
        for broken in (body.splitlines()[0] + "\n", body.replace("4,1,", "5,1,"),
                       body.replace(",1,0.666", ",1,nan"), body.replace(",1,0.666", ",0.5,0.666"),
                       body.replace("3,1,1,0", "3,1,,0"), body.replace("4,1,", "4,1,1,")):
            with self.subTest(csv=broken):
                self.csv.write_text(broken)
                with self.assertRaises(EvidenceError):
                    analyze_sweep(self.source)

    def test_products_rebuild_from_only_evidence(self):
        curve = analyze_sweep(self.source)
        path = write_summary(curve, self.root / "summary.csv")
        with path.open(newline="") as stream:
            row, = list(csv.DictReader(stream))
        self.assertEqual(int(row["samples"]), 3)
        self.assertAlmostEqual(float(row["mean_d_avg"]), 7 / 9)
        png = render_degrees(curve, self.root / "degrees.png")
        original = png.read_bytes()
        self.assertTrue(original.startswith(b"\x89PNG\r\n\x1a\n"))
        render_degrees(analyze_sweep(self.source), png)
        self.assertEqual(png.read_bytes(), original)
