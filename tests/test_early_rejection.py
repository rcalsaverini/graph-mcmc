import math
import unittest
from unittest.mock import patch

from graph_hamiltonian.numerical_inference import sample_degrees
from graph_hamiltonian.numerical_inference.adapters import GraphFlipProblem, StagedGraphFlipProblem
from graph_hamiltonian.numerical_inference.application import _accepted_candidate
from graph_hamiltonian.physical_modeling import GraphEvaluator, ThesisModel
from graph_hamiltonian.physical_modeling.adapters import NetworkXDistances
from graph_hamiltonian.physical_modeling import incremental


class EarlyRejectionTests(unittest.TestCase):
    def test_bound_stops_traversal_and_preserves_cache(self):
        model = ThesisModel(5, alpha=2, beta=7)
        problem = StagedGraphFlipProblem(incremental.IncrementalGraphEvaluator(model))
        current = problem.initial()
        with patch.object(incremental, "_distance_row", wraps=incremental._distance_row) as row:
            stages = problem.propose(current, (0, 1))
            self.assertIsNone(_accepted_candidate(stages, 0.5))
            self.assertEqual(row.call_count, 1)
            self.assertEqual(current.distances[0, 1], 1)
            proposal = _accepted_candidate(problem.propose(current, (0, 1)), 0.0001)
            self.assertEqual(proposal.state.distances[0, 1], 2)
            self.assertEqual(row.call_count, 3)

    def test_exact_tie_and_beta_zero_complete_the_proposal(self):
        for beta, uniform in [(math.log(2), 0.5), (0, 1.0)]:
            problem = StagedGraphFlipProblem(incremental.IncrementalGraphEvaluator(ThesisModel(3, 2, beta)))
            current = problem.initial()
            proposal = _accepted_candidate(problem.propose(current, (0, 1)), uniform)
            self.assertEqual(len(proposal.state.edges), 2)
            self.assertIsNone(problem.propose(proposal.state, (0, 2)))

    def test_seeded_acceptances_and_observations_match_the_full_problem(self):
        for alpha, beta in [(0.1, 7), (1, 7), (4, 7), (2, 0), (1e308, 1e-308)]:
            model = ThesisModel(5, alpha, beta)
            full = GraphFlipProblem(GraphEvaluator(model, NetworkXDistances()))
            cached = StagedGraphFlipProblem(incremental.IncrementalGraphEvaluator(model))
            settings = dict(burn_in=0, samples=500, seed=123)
            self.assertEqual(list(sample_degrees(full, **settings)), list(sample_degrees(cached, **settings)))
