"""Cached, exact evaluation of single-edge flips on unweighted graphs."""
from collections import deque
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
from numpy.typing import NDArray

from .domain import Configuration, Edge, ThesisModel


Neighbors = tuple[frozenset[int], ...]
Distances = NDArray[np.int64]


@dataclass(frozen=True)
class CachedConfiguration(Configuration):
    """Physical state and its run-local traversal data, published together."""
    distances: Distances = field(repr=False, compare=False)
    neighbors: Neighbors = field(repr=False, compare=False)


def _after_flip(neighbors: Neighbors, edge: Edge) -> Neighbors:
    u, v = edge
    new = list(neighbors)
    new[u] = neighbors[u] ^ {v}
    new[v] = neighbors[v] ^ {u}
    return tuple(new)


def _distance_row(neighbors: Neighbors, source: int) -> Distances | None:
    """Breadth-first distances from one vertex, or None for a disconnected graph."""
    lengths = [-1] * len(neighbors)
    lengths[source] = 0
    queue = deque([source])
    while queue:
        vertex = queue.popleft()
        for other in neighbors[vertex]:
            if lengths[other] == -1:
                lengths[other] = lengths[vertex] + 1
                queue.append(other)
    if -1 in lengths:
        return None
    return np.asarray(lengths, dtype=np.int64)


def _affected_sources(distances: Distances, neighbors: Neighbors, edge: Edge) -> Iterator[int]:
    u, v = edge
    for source, row in enumerate(distances):
        if row[u] == row[v]:
            continue
        near, far = (u, v) if row[u] < row[v] else (v, u)
        # An alternative last hop to 'far' preserves every old distance from source.
        if not any(row[w] == row[near] for w in neighbors[far]):
            yield source


def _deletion_rows(
    current: CachedConfiguration, edge: Edge, neighbors: Neighbors, first_row: Distances
) -> Iterator[tuple[int, Distances]]:
    yield edge[0], first_row
    for source in _affected_sources(current.distances, neighbors, edge):
        if source != edge[0]:
            row = _distance_row(neighbors, source)
            assert row is not None  # first_row already established connectivity
            yield source, row


def _row_increase(current: CachedConfiguration, source: int, row: Distances) -> int:
    # Each unordered pair contributes once, even when both endpoints need new rows.
    return int((row[source + 1:] - current.distances[source, source + 1:]).sum())


class IncrementalGraphEvaluator:
    def __init__(self, model: ThesisModel) -> None:
        self.model = model

    def _configuration(
        self, edges: frozenset[Edge], neighbors: Neighbors, distances: Distances, distance_sum: int
    ) -> CachedConfiguration:
        state = self.model.configuration(edges, distance_sum)
        assert state is not None
        distances.setflags(write=False)
        return CachedConfiguration(edges, distance_sum, state.d_max, state.d_avg, distances, neighbors)

    def complete(self) -> CachedConfiguration:
        n = self.model.n
        vertices = frozenset(range(n))
        edges = frozenset(combinations(range(n), 2))
        neighbors = tuple(vertices - {i} for i in range(n))
        distances = np.ones((n, n), dtype=np.int64)
        np.fill_diagonal(distances, 0)
        return self._configuration(edges, neighbors, distances, self.model.pair_count)

    def evaluate(self, edges: Iterable[Edge]) -> CachedConfiguration | None:
        edge_set = frozenset(self.model.edge(u, v) for u, v in edges)
        adjacent = [set() for _ in range(self.model.n)]
        for u, v in edge_set:
            adjacent[u].add(v)
            adjacent[v].add(u)
        neighbors = tuple(frozenset(row) for row in adjacent)
        distances = np.empty((self.model.n, self.model.n), dtype=np.int64)
        for source in range(self.model.n):
            row = _distance_row(neighbors, source)
            if row is None:
                return None
            distances[source] = row
        return self._configuration(edge_set, neighbors, distances, int(distances.sum()) // 2)

    def flip(self, current: CachedConfiguration, pair: Edge) -> CachedConfiguration | None:
        stages = self.prepare_flip(current, pair)
        if stages is not None:
            for stage in stages:
                if isinstance(stage, CachedConfiguration):
                    return stage
        return None

    def prepare_flip(
        self, current: CachedConfiguration, pair: Edge
    ) -> Iterator[float | CachedConfiguration] | None:
        """Check feasibility, then emit upper bounds followed by the exact candidate."""
        edge = self.model.edge(*pair)
        u, v = edge
        neighbors = _after_flip(current.neighbors, edge)
        if edge not in current.edges:
            via_edge = current.distances[:, u, None] + 1 + current.distances[v, :]
            distances = np.minimum(current.distances, np.minimum(via_edge, via_edge.T))
            state = self._configuration(current.edges | {edge}, neighbors, distances,
                                        int(distances.sum()) // 2)
            return iter((state,))

        first_row = _distance_row(neighbors, u)
        if first_row is None:
            return None
        return self._stage_deletion(current, edge, neighbors, first_row)

    def _stage_deletion(
        self, current: CachedConfiguration, edge: Edge, neighbors: Neighbors, first_row: Distances
    ) -> Iterator[float | CachedConfiguration]:
        changes = []
        increase = 0
        for source, row in _deletion_rows(current, edge, neighbors, first_row):
            extra = _row_increase(current, source, row)
            if extra:
                increase += extra
                # Later rows can only add to the unordered distance sum.
                yield self.model.log_weight_delta(-1, increase)
            changes.append((source, row))
        distances = current.distances.copy()
        for source, row in changes:
            distances[source] = row
        yield self._configuration(current.edges - {edge}, neighbors, distances,
                                  current.distance_sum + increase)
