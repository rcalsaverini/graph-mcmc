import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.environment = dict(os.environ)
        source = Path(__file__).resolve().parents[1] / "src"
        self.environment["PYTHONPATH"] = os.pathsep.join(
            [str(source), self.environment.get("PYTHONPATH", "")]
        )
        self.environment["MPLCONFIGDIR"] = str(self.root / "mpl")

    def run_python(self, arguments):
        return subprocess.run(
            [sys.executable, *arguments], capture_output=True, text=True,
            cwd=self.root, env=self.environment, timeout=45,
        )

    def simulate(self, n=2, samples=5):
        result = self.run_python([
            "-m", "graph_hamiltonian", "--n", str(n), "--beta", "0",
            "--alphas", "2", "0.5", "--seed", "42", "--burn-in", "3",
            "--samples", str(samples), "--out", str(self.root / "sweeps"),
        ])
        self.assertEqual(result.returncode, 0, result.stderr)
        png = Path(result.stdout.strip())
        self.assertEqual(png.name, "degrees.png")
        self.assertTrue(png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        return png

    def test_two_vertex_chain_retains_every_forbidden_bridge_deletion(self):
        first = self.simulate().parent
        meta = json.loads((first / "manifest.json").read_text())
        self.assertEqual([point["alpha"] for point in meta["points"]], [2, 0.5])
        self.assertNotEqual(meta["points"][0]["seed"], meta["points"][1]["seed"])
        tables = sorted(first.rglob("measurements.csv"))
        self.assertEqual(len(tables), 2)
        for table in tables:
            with table.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([int(row["attempt"]) for row in rows], list(range(4, 9)))
            self.assertTrue(all(float(row["d_max"]) == 1 for row in rows))
            self.assertTrue(all(float(row["d_avg"]) == 1 for row in rows))
            self.assertTrue(all(int(row["accepted"]) == 0 for row in rows))


    def test_seeded_nontrivial_runs_have_new_identity_and_repeatable_measurements(self):
        first = self.simulate(n=3, samples=50).parent
        second = self.simulate(n=3, samples=50).parent
        self.assertNotEqual(first, second)
        tables = sorted(first.rglob("measurements.csv"))
        self.assertEqual(len(tables), 2)
        for table in tables:
            with table.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual({float(row["d_avg"]) for row in rows}, {2 / 3, 1})
            self.assertEqual(table.read_bytes(), (second / table.relative_to(first)).read_bytes())

    def test_fresh_process_rebuilds_figure_with_inference_disconnected(self):
        png = self.simulate()
        expected = (png.parent / "summary.csv").read_bytes()
        (png.parent / "summary.csv").unlink()
        png.unlink()
        program = """
import runpy
import sys

class ForbidSampling:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith(('graph_hamiltonian.numerical_inference', 'networkx')):
            raise RuntimeError(f'Analysis attempted to load {fullname}')

sys.meta_path.insert(0, ForbidSampling())
sys.argv = ['graph_hamiltonian', 'analyze', sys.argv[1]]
runpy.run_module('graph_hamiltonian', run_name='__main__')
"""
        replay = self.run_python(["-c", program, str(png.parent)])
        self.assertEqual(replay.returncode, 0, replay.stderr)
        self.assertEqual((png.parent / "summary.csv").read_bytes(), expected)
        self.assertTrue(png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_incremental_sweep_matches_full_and_replays(self):
        args = ["-m", "graph_hamiltonian", "--n", "6", "--beta", "7", "--alphas",
                "0.1", "1", "4", "--burn-in", "20", "--samples", "200"]
        def run(flags):
            result = self.run_python(args + flags)
            self.assertEqual(result.returncode, 0, result.stderr)
            return Path(result.stdout.strip()).parent
        baseline = run([])
        cached = run(["--evaluator", "incremental"])
        for path in [baseline / "summary.csv", *baseline.glob("point-*/measurements.csv")]:
            self.assertEqual(path.read_bytes(), (cached / path.relative_to(baseline)).read_bytes())
        manifest = json.loads((cached / "manifest.json").read_text())
        self.assertIn("incremental", manifest["evaluator"])
        self.assertIn("numpy_version", manifest)
        (cached / "summary.csv").unlink()
        replay = self.run_python(["-m", "graph_hamiltonian", "analyze", str(cached)])
        self.assertEqual(replay.returncode, 0, replay.stderr)
        self.assertEqual((cached / "summary.csv").read_bytes(), (baseline / "summary.csv").read_bytes())

    def test_invalid_sweep_rejected_before_creating_an_execution(self):
        output = self.root / "invalid"
        for arguments in [
            ["--n", "1", "--beta", "1"],
            ["--n", "3", "--beta", "nan"],
            ["--n", "3", "--beta", "1", "--alphas", "2", "2.0"],
            ["--n", "3", "--beta", "1", "--alphas", "0"],
            ["--n", "3", "--beta", "1", "--samples", "0"],
        ]:
            with self.subTest(arguments=arguments):
                result = self.run_python(["-m", "graph_hamiltonian", *arguments, "--out", str(output)])
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(result.stderr.strip())
                self.assertEqual(list(output.rglob("manifest.json")), [])
