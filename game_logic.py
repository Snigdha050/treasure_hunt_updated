import random
from collections import deque


def bfs_distance(graph, start, goal):
    """Shortest path length between two nodes (BFS)."""
    queue = deque([(start, 0)])
    visited = set()
    while queue:
        node, dist = queue.popleft()
        if node == goal:
            return dist
        if node not in visited:
            visited.add(node)
            for n in graph[node]:
                queue.append((n, dist + 1))
    return float("inf")


def get_hint(graph, current, treasure, difficulty):
    """Returns a temperature-style hint based on BFS distance."""
    d = bfs_distance(graph, current, treasure)
    if difficulty == "easy":
        if d == 0:
            return "🎉 Treasure Found!"
        if d == 1:
            return "🔥 VERY HOT!"
        if d == 2:
            return "Warm..."
        return "Cold..."
    if difficulty == "medium":
        if d <= 1:
            return "Very Close!"
        if d <= 3:
            return "Getting Closer..."
        return "Seems Far..."
    if d <= 2:
        return "Close..."
    return "Unclear..."


def generate_graph(n):
    """Build a connected random graph with n nodes (A, B, C, ...)."""
    nodes = [chr(65 + i) for i in range(n)]
    g = {x: [] for x in nodes}
    for i in range(n - 1):
        g[nodes[i]].append(nodes[i + 1])
        g[nodes[i + 1]].append(nodes[i])
    for _ in range(n):
        a, b = random.sample(nodes, 2)
        if b not in g[a]:
            g[a].append(b)
            g[b].append(a)
    return g
