from itertools import combinations
import math
import unittest

from graph_hamiltonian.numerical_inference import accepts, Proposal, sample_degrees
from graph_hamiltonian.numerical_inference.adapters import GraphFlipProblem
from graph_hamiltonian.physical_modeling import GraphEvaluator, ThesisModel
from graph_hamiltonian.physical_modeling.adapters import NetworkXDistances


class ReferenceDistances:
    """Floyd-Warshall on the full label set, independent of the production BFS."""
    def distance_sum(self, n, edges):
        distances = [[0 if i == j else math.inf for j in range(n)] for i in range(n)]
        for i, j in edges:
            distances[i][j] = distances[j][i] = 1
        for k in range(n):
            for i in range(n):
                for j in range(n):
                    distances[i][j] = min(distances[i][j], distances[i][k] + distances[k][j])
        total = sum(distances[i][j] for i, j in combinations(range(n), 2))
        return None if math.isinf(total) else total


class ThreeVertexTable:
    """Four independently enumerated states at alpha=2, beta=6 log(2)."""
    n = 3

    def initial(self):
        return frozenset(combinations(range(3), 2))

    def propose(self, state, pair):
        candidate = state ^ {pair}
        if len(candidate) == 1:
            return None
        change = -6 * math.log(2) if len(candidate) == 2 else 6 * math.log(2)
        return Proposal(candidate, change)

    def degrees(self, state):
        return 1.0, 1.0 if len(state) == 3 else 2 / 3


def evaluator(n=3, alpha=2.0, beta=6 * math.log(2)):
    return GraphEvaluator(ThesisModel(n=n, alpha=alpha, beta=beta), NetworkXDistances())


class ModelTests(unittest.TestCase):
    def test_distance_facts_contract_all_labeled_graphs_on_four_vertices(self):
        pairs = list(combinations(range(4), 2))
        expected = ReferenceDistances()
        actual = NetworkXDistances()
        for mask in range(1 << len(pairs)):
            edges = frozenset(edge for i, edge in enumerate(pairs) if mask & (1 << i))
            with self.subTest(edges=edges):
                self.assertEqual(actual.distance_sum(4, edges), expected.distance_sum(4, edges))

    def test_star_and_path_have_same_density_but_different_maximum_degree(self):
        model = evaluator(n=4)
        path = model.evaluate([(0, 1), (1, 2), (2, 3)])
        star = model.evaluate([(0, 1), (0, 2), (0, 3)])
        self.assertEqual(star.d_avg, path.d_avg)
        self.assertEqual(path.d_avg, 1 / 2)
        self.assertEqual((path.d_max, star.d_max), (2 / 3, 1))
        self.assertEqual(model.evaluate([(1, 0), (2, 1), (3, 2)]), path)

    def test_hamiltonian_and_connectivity(self):
        evaluation = evaluator()
        triangle = evaluation.complete()
        self.assertEqual(evaluation.model.energy(triangle), 9)
        path = evaluation.flip(triangle, (0, 1))
        self.assertAlmostEqual(evaluation.model.energy(path), 10)
        self.assertIsNone(evaluation.flip(path, (0, 2)))
        self.assertEqual(len(triangle.edges), 3)
        self.assertEqual(len(path.edges), 2)

    def test_normalized_coupling_places_the_crossover_at_alpha_one(self):
        # Star and complete graph tie when the distance-to-edge weight ratio, alpha * B, equals B.
        for n in (3, 4, 16):
            evaluation = evaluator(n=n, alpha=1)
            thesis = evaluation.model
            complete = evaluation.complete()
            star = evaluation.evaluate([(0, j) for j in range(1, n)])
            assert star is not None
            with self.subTest(n=n):
                self.assertAlmostEqual(thesis.energy(star), thesis.energy(complete))
                self.assertEqual(thesis.log_weight_change(star, complete), 0.0)
                self.assertEqual(thesis.log_weight_change(complete, star), 0.0)
        below = evaluator(n=16, alpha=0.5)
        sparse = below.evaluate([(0, j) for j in range(1, 16)])
        assert sparse is not None
        # Below the crossover the star is downhill from the complete graph, and above it uphill.
        self.assertGreater(below.model.log_weight_change(below.complete(), sparse), 0.0)
        self.assertLess(below.model.log_weight_change(sparse, below.complete()), 0.0)

    def test_invalid_labels_and_self_loop(self):
        evaluation = evaluator()
        for edge in [(1, 1), (-1, 0), (0, 3)]:
            with self.subTest(edge=edge), self.assertRaises(ValueError):
                evaluation.evaluate([edge])


class TransitionTests(unittest.TestCase):
    def test_complete_transition_matrix_satisfies_detailed_balance(self):
        problem = GraphFlipProblem(evaluator())
        pairs = list(combinations(range(3), 2))
        triangle = problem.initial()
        paths = [problem.propose(triangle, pair).state for pair in pairs]
        states = [triangle, *paths]
        probabilities = [64 / 67, 1 / 67, 1 / 67, 1 / 67]
        transition = [[0.0] * 4 for _ in states]
        for i, state in enumerate(states):
            for pair in pairs:
                move = problem.propose(state, pair)
                if move is None:
                    transition[i][i] += 1 / 3
                else:
                    acceptance = min(1, math.exp(move.log_weight_change))
                    transition[i][states.index(move.state)] += acceptance / 3
                    transition[i][i] += (1 - acceptance) / 3
        for i in range(4):
            self.assertAlmostEqual(sum(transition[i]), 1)
            for j in range(4):
                self.assertAlmostEqual(probabilities[i] * transition[i][j],
                                       probabilities[j] * transition[j][i])
        for i in range(1, 4):
            self.assertAlmostEqual(transition[i][0], 1 / 3)
            self.assertAlmostEqual(transition[0][i], 1 / 192)
        self.assertAlmostEqual(sum(p * s.d_avg for p, s in zip(probabilities, states)), 66 / 67)
        self.assertEqual({s.d_max for s in states}, {1})

    def test_flip_port_and_seeded_chain_match_reference_table(self):
        problem = GraphFlipProblem(evaluator())
        table = ThreeVertexTable()
        for fixture in [table, problem]:
            with self.subTest(fixture=type(fixture).__name__):
                start = fixture.initial()
                path = fixture.propose(start, (0, 2))
                self.assertAlmostEqual(path.log_weight_change, -6 * math.log(2))
                self.assertIsNone(fixture.propose(path.state, (1, 2)))
                reverse = fixture.propose(path.state, (0, 2))
                self.assertAlmostEqual(reverse.log_weight_change, 6 * math.log(2))
                self.assertEqual(reverse.state, start)
        settings = dict(burn_in=3, samples=200, seed=47)
        observed = list(sample_degrees(problem, **settings))
        self.assertEqual(observed, list(sample_degrees(table, **settings)))
        self.assertEqual([s.attempt for s in observed], list(range(4, 204)))
        self.assertTrue(any(s.accepted for s in observed))
        self.assertTrue(any(not s.accepted for s in observed))
        for previous, current in zip(observed, observed[1:]):
            if not current.accepted:
                self.assertEqual(current.d_avg, previous.d_avg)

    def test_symmetric_acceptance_threshold_and_zero_inverse_temperature(self):
        self.assertTrue(accepts(-math.log(2), 0.5))
        self.assertFalse(accepts(-math.log(2), 0.51))
        self.assertTrue(accepts(0, 1))
        at_zero_beta = GraphFlipProblem(evaluator(alpha=0.25, beta=0))
        self.assertEqual(at_zero_beta.propose(at_zero_beta.initial(), (0, 1)).log_weight_change, 0)
