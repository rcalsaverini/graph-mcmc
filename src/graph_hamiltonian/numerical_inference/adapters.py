from collections.abc import Iterator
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


class _GraphBinding(Generic[Graph]):
    def __init__(self, evaluator: FlipEvaluator[Graph]) -> None:
        self.evaluator = evaluator

    @property
    def n(self) -> int:
        return self.evaluator.model.n

    def initial(self) -> Graph:
        return self.evaluator.complete()

    def degrees(self, state: Graph) -> tuple[float, float]:
        return state.d_max, state.d_avg


class GraphFlipProblem(_GraphBinding[Graph]):
    def propose(self, state: Graph, pair: tuple[int, int]) -> Proposal[Graph] | None:
        candidate = self.evaluator.flip(state, pair)
        if candidate is None:
            return None
        return Proposal(candidate, self.evaluator.model.log_weight_change(state, candidate))


class StagedFlipEvaluator(FlipEvaluator[Graph], Protocol):
    def prepare_flip(self, current: Graph, pair: tuple[int, int]) -> Iterator[float | Graph] | None:
        """Return log-weight upper bounds followed by the candidate, or signal infeasibility."""
        ...


class StagedGraphFlipProblem(_GraphBinding[Graph]):
    def __init__(self, evaluator: StagedFlipEvaluator[Graph]) -> None:
        super().__init__(evaluator)
        self.prepare_flip = evaluator.prepare_flip

    def propose(self, state: Graph, pair: tuple[int, int]) -> Iterator[float | Proposal[Graph]] | None:
        stages = self.prepare_flip(state, pair)
        if stages is None:
            return None
        return self._translate(state, stages)

    def _translate(self, state: Graph, stages: Iterator[float | Graph]) -> Iterator[float | Proposal[Graph]]:
        for stage in stages:
            if isinstance(stage, Configuration):
                yield Proposal(stage, self.evaluator.model.log_weight_change(state, stage))
            else:
                yield stage
