"""The connected labeled-graph ensemble of thesis Eq. 3.4 in units of one edge."""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

Edge = tuple[int, int]


@dataclass(frozen=True)
class Configuration:
    """Evaluated state on vertices 0 through n-1, produced by GraphEvaluator."""
    edges: frozenset[Edge]
    distance_sum: int
    d_max: float
    d_avg: float


@dataclass(frozen=True)
class ThesisModel:
    n: int
    alpha: float
    beta: float

    def __post_init__(self) -> None:
        if type(self.n) is not int or self.n < 2:
            raise ValueError("n must be an integer of at least 2")
        if type(self.alpha) not in (int, float) or not isfinite(self.alpha) or self.alpha <= 0:
            raise ValueError("alpha must be positive and finite")
        if type(self.beta) not in (int, float) or not isfinite(self.beta) or self.beta < 0:
            raise ValueError("beta must be nonnegative and finite")

    @property
    def pair_count(self) -> int:
        return self.n * (self.n - 1) // 2

    def edge(self, u: int, v: int) -> Edge:
        if type(u) is not int or type(v) is not int or not (
            0 <= u < self.n and 0 <= v < self.n and u != v
        ):
            raise ValueError("an edge must connect distinct integer labels in range(n)")
        return (u, v) if u < v else (v, u)

    def configuration(
        self, edges: frozenset[Edge], distance_sum: int | None
    ) -> Configuration | None:
        if distance_sum is None:
            return None
        degrees = [0] * self.n
        for u, v in edges:
            degrees[u] += 1
            degrees[v] += 1
        return Configuration(
            edges=edges,
            distance_sum=distance_sum,
            d_max=max(degrees) / (self.n - 1),
            d_avg=len(edges) / self.pair_count,
        )

    def energy(self, state: Configuration) -> float:
        """H = m + alpha * (sum of pair distances), one unit of energy per edge."""
        return len(state.edges) + self.alpha * state.distance_sum

    def log_weight_change(self, current: Configuration, proposed: Configuration) -> float:
        return self.log_weight_delta(
            len(proposed.edges) - len(current.edges), proposed.distance_sum - current.distance_sum
        )

    def log_weight_delta(self, dm: int, ds: int) -> float:
        """Change in log weight for increments in edge count and unordered distance sum."""
        if self.beta == 0:
            return 0.0
        # Difference of sufficient statistics avoids subtracting two large total energies.
        delta = -self.beta * (dm + self.alpha * ds)
        if isfinite(delta):
            return delta
        # Very large alpha can overflow the product even when the difference itself is finite.
        exact = -Fraction(self.beta) * (dm + Fraction(self.alpha) * ds)
        try:
            return float(exact)
        except OverflowError:
            return float("inf") if exact > 0 else float("-inf")
