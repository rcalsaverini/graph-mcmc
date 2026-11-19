from itertools import combinations
import math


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
