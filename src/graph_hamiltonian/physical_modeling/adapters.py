import networkx as nx

from .domain import Edge


class NetworkXDistances:
    def distance_sum(self, n: int, edges: frozenset[Edge]) -> int | None:
        graph = nx.Graph()
        graph.add_nodes_from(range(n))
        graph.add_edges_from(edges)
        ordered_sum = 0
        for _, lengths in nx.all_pairs_shortest_path_length(graph):
            if len(lengths) != n:
                return None
            ordered_sum += sum(lengths.values())
        return ordered_sum // 2
