import unittest

from evaluator_contract import EvaluatorContract
from graph_hamiltonian.physical_modeling.incremental import IncrementalGraphEvaluator


class IncrementalEvaluatorTests(EvaluatorContract, unittest.TestCase):
    make_evaluator = staticmethod(IncrementalGraphEvaluator)
