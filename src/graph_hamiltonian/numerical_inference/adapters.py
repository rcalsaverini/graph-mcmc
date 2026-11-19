from typing import Generic, Protocol, TypeVar

from ..physical_modeling import Configuration, ThesisModel
from .domain import Proposal


Graph = TypeVar("Graph", bound=Configuration)


class FlipEvaluator(Protocol[Graph]):
    """Physical evaluations needed by the graph binding for single-edge Metropolis."""

    @property
    def model(self) -> ThesisModel: ...

    def complete(self) -> Graph: ...

    def flip(self, current: Graph, pair: tuple[int, int]) -> Graph | None:
        """Stage a toggled configuration, or return None when the flip is forbidden."""
        ...


class GraphFlipProblem(Generic[Graph]):
    def __init__(self, evaluator: FlipEvaluator[Graph]) -> None:
        self.evaluator = evaluator

    @property
    def n(self) -> int:
        return self.evaluator.model.n

    def initial(self) -> Graph:
        return self.evaluator.complete()

    def propose(self, state: Graph, pair: tuple[int, int]) -> Proposal[Graph] | None:
        candidate = self.evaluator.flip(state, pair)
        if candidate is None:
            return None
        return Proposal(candidate, self.evaluator.model.log_weight_change(state, candidate))

    def degrees(self, state: Graph) -> tuple[float, float]:
        return state.d_max, state.d_avg
