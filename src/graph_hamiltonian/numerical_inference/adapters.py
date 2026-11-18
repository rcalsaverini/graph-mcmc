from ..physical_modeling import Configuration, GraphEvaluator
from .domain import Proposal


class GraphFlipProblem:
    def __init__(self, evaluator: GraphEvaluator) -> None:
        self.evaluator = evaluator

    @property
    def n(self) -> int:
        return self.evaluator.model.n

    def initial(self) -> Configuration:
        return self.evaluator.complete()

    def propose(self, state: Configuration, pair: tuple[int, int]) -> Proposal[Configuration] | None:
        candidate = self.evaluator.flip(state, pair)
        if candidate is None:
            return None
        return Proposal(candidate, self.evaluator.model.log_weight_change(state, candidate))

    def degrees(self, state: Configuration) -> tuple[float, float]:
        return state.d_max, state.d_avg
