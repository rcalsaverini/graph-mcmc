"""Shared behavior of evaluators as observed at the Metropolis binding."""
from itertools import combinations

from graph_hamiltonian.numerical_inference.adapters import GraphFlipProblem
from graph_hamiltonian.physical_modeling import ThesisModel
from reference_distances import ReferenceDistances


class EvaluatorContract:
    """Mix into a TestCase and supply make_evaluator(model)."""

    def test_all_single_edge_flips_of_connected_five_vertex_graphs(self):
        model = ThesisModel(n=5, alpha=2, beta=7)
        problem = GraphFlipProblem(self.make_evaluator(model))
        pairs = tuple(combinations(range(model.n), 2))
        distances = ReferenceDistances()

        # Precompute graph facts independently, including the disconnected cases.
        facts = {}
        for mask in range(1 << len(pairs)):
            edges = frozenset(edge for bit, edge in enumerate(pairs) if mask & (1 << bit))
            total = distances.distance_sum(model.n, edges)
            if total is not None:
                degrees = [sum(vertex in edge for edge in edges) for vertex in range(model.n)]
                facts[edges] = (total, max(degrees) / (model.n - 1), len(edges) / len(pairs))
        self.assertEqual(len(facts), 728)

        for edges, (old_total, _, _) in facts.items():
            # Every intermediate graph contains the target's connected spanning subgraph.
            state = problem.initial()
            for edge in pairs:
                if edge not in edges:
                    state = problem.propose(state, edge).state
            for edge in pairs:
                with self.subTest(edges=edges, flip=edge):
                    target = edges ^ {edge}
                    proposal = problem.propose(state, edge)
                    if target not in facts:
                        self.assertIsNone(proposal)
                        continue
                    total, d_max, d_avg = facts[target]
                    self.assertIsNotNone(proposal)
                    self.assertEqual(proposal.state.edges, target)
                    self.assertEqual(proposal.state.distance_sum, total)
                    self.assertEqual(problem.degrees(proposal.state), (d_max, d_avg))
                    edge_delta = -1 if edge in edges else 1
                    expected = -model.beta * (edge_delta + model.alpha * (total - old_total))
                    self.assertAlmostEqual(proposal.log_weight_change, expected)

    def test_rejected_shortcut_leaves_next_flip_at_original_graph(self):
        model = ThesisModel(n=4, alpha=1, beta=7)
        problem = GraphFlipProblem(self.make_evaluator(model))
        state = problem.initial()
        for edge in ((0, 2), (0, 3), (1, 3)):
            state = problem.propose(state, edge).state

        # The first proposal would close the four-cycle. Discard it as Metropolis may do.
        discarded = problem.propose(state, (0, 3))
        self.assertEqual(discarded.state.distance_sum, 8)
        self.assertEqual(state.distance_sum, 10)
        self.assertIsNone(problem.propose(state, (1, 2)))
        second = problem.propose(state, (0, 2))
        self.assertEqual(second.state.edges, {(0, 1), (1, 2), (2, 3), (0, 2)})
        self.assertEqual(second.state.distance_sum, 8)
        self.assertEqual(problem.degrees(second.state), (1.0, 4 / 6))
