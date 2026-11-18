from collections.abc import Iterable
from itertools import combinations
from typing import Protocol

from .domain import Configuration, Edge, ThesisModel


class DistanceFacts(Protocol):
    def distance_sum(self, n: int, edges: frozenset[Edge]) -> int | None:
        """Sum distances over unordered pairs, or return None for a disconnected graph."""
        ...


class GraphEvaluator:
    def __init__(self, model: ThesisModel, distances: DistanceFacts) -> None:
        self.model = model
        self.distances = distances

    def _edge(self, u: int, v: int) -> Edge:
        if type(u) is not int or type(v) is not int or not (
            0 <= u < self.model.n and 0 <= v < self.model.n and u != v
        ):
            raise ValueError("an edge must connect distinct integer labels in range(n)")
        return (u, v) if u < v else (v, u)

    def _evaluate(self, edges: frozenset[Edge]) -> Configuration | None:
        distance_sum = self.distances.distance_sum(self.model.n, edges)
        return self.model.configuration(edges, distance_sum)

    def evaluate(self, edges: Iterable[Edge]) -> Configuration | None:
        """Interpret an undirected edge set on all n labels, including isolated vertices."""
        return self._evaluate(frozenset(self._edge(u, v) for u, v in edges))

    def complete(self) -> Configuration:
        state = self._evaluate(frozenset(combinations(range(self.model.n), 2)))
        if state is None:
            raise RuntimeError("distance provider reported a disconnected complete graph")
        return state

    def flip(self, current: Configuration, pair: Edge) -> Configuration | None:
        edge = self._edge(*pair)
        return self._evaluate(current.edges ^ {edge})
