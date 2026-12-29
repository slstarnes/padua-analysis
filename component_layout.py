"""Layout for the PADUA closest-match forest. No third-party imports."""
from collections import deque


def component_layout(nodes, edges):
    """Return {reader: [x, y]} for a 600-unit SVG with radius-20 nodes.

    Accept (a, b) or (a, b, weight) edges. The closest-match graph is a
    forest after reciprocal links are combined. Draw each tree separately.
    Edge weights affect the report's styling, not placement.
    """
    graph = {u: set() for u in nodes}
    for u, v, *_ in edges:
        if u != v:
            graph[u].add(v)
            graph[v].add(u)

    def distances(start):
        depth = {start: 0}
        queue = deque([start])
        while queue:
            u = queue.popleft()
            for v in sorted(graph[u], key=str):
                if v not in depth:
                    depth[v] = depth[u] + 1
                    queue.append(v)
        return depth

    # Root at a tree center. Place each child subtree in its own interval.
    def tree(group):
        root = min(group, key=lambda u: (
            max(distances(u).values()), -len(graph[u]), str(u)))
        points = {}
        leaf = 0

        def visit(u, parent, level):
            nonlocal leaf
            children = sorted(graph[u] - {parent}, key=str)
            if children:
                xs = [visit(v, u, level + 1) for v in children]
                x = (xs[0] + xs[-1]) / 2
            else:
                x = leaf * 64
                leaf += 1
            points[u] = (x, level * 62)
            return x

        visit(root, None, 0)
        width = (leaf - 1) * 64
        height = max(y for x, y in points.values())
        # Rotate very wide trees and two-person groups when useful.
        if width > 540 or len(group) == 2:
            points = {u: (y, x) for u, (x, y) in points.items()}
            width, height = height, width
        if width > 540:
            raise ValueError("Tree too wide for the 600-unit report.")
        return width, height, points

    unseen = set(graph)
    boxes, isolates = [], []
    while unseen:
        start = min(unseen, key=str)
        group = set(distances(start))
        unseen -= group
        if len(group) == 1:
            isolates.append(start)
        elif sum(len(graph[u]) for u in group) != 2 * (len(group) - 1):
            raise ValueError("Expected a forest. Use component_layout only for taste mode.")
        else:
            boxes.append(tree(group))

    # Pack the tallest trees first. Each box measures center-to-center.
    # Reserve at least 88 units between boxes, leaving 48 between circles.
    rows = []
    for box in sorted(boxes, key=lambda b: (-b[1], -b[0])):
        for row in rows:
            if sum(b[0] + 88 for b in row) + box[0] <= 540:
                row.append(box)
                break
        else:
            rows.append([box])

    heights = [max(b[1] for b in row) for row in rows]
    gaps = max(0, len(rows) - 1)
    span = max(400, sum(heights) + 88 * gaps)
    gap = (span - sum(heights)) / max(1, gaps)
    top = 32 if gaps else 32 + gap / 2
    xy = {}
    for row, height in zip(rows, heights):
        # Distribute leftover space without pushing groups to the borders.
        width = sum(b[0] for b in row) + 88 * (len(row) - 1)
        pad = (540 - width) / (len(row) + 1)
        left = 30 + pad
        for w, h, points in row:
            for u, (x, y) in points.items():
                xy[u] = [round(left + x, 2), round(top + (height - h) / 2 + y, 2)]
            left += w + 88 + pad
        top += height + gap

    # Match the original report's horizontal separator at y=465.
    for i, u in enumerate(isolates):
        xy[u] = [40 + 65 * (i % 9), max(505, span + 120) + 65 * (i // 9)]
    return xy
