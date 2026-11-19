import unittest

from graph_hamiltonian.physical_modeling import GraphEvaluator
from graph_hamiltonian.physical_modeling.adapters import NetworkXDistances

from evaluator_contract import EvaluatorContract


class FullEvaluatorTests(EvaluatorContract, unittest.TestCase):
    def make_evaluator(self, model):
        return GraphEvaluator(model, NetworkXDistances())
