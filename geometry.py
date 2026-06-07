"""
[UTIL] 几何工具函数
提供八方向邻居、距离计算等基础几何操作。
"""

from config import GRID_SIZE, VIRTUAL_HIGH, VIRTUAL_LOW

# 八方向偏移 (上、下、左、右、四对角)
DIRECTIONS_8 = [
    (-1, -1), (-1, 0), (-1, 1),
    (0, -1),           (0, 1),
    (1, -1),  (1, 0),  (1, 1),
]


def in_bounds(r: int, c: int) -> bool:
    """检查坐标是否在棋盘内"""
    return 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE


def neighbors_of(r: int, c: int) -> list[tuple[int, int]]:
    """返回(r,c)的所有八方向有效邻居坐标列表"""
    result = []
    for dr, dc in DIRECTIONS_8:
        nr, nc = r + dr, c + dc
        if in_bounds(nr, nc):
            result.append((nr, nc))
    return result


def neighbor_heights(r: int, c: int, heights: list[list[float]],
                     use_virtual: bool = True) -> list[float]:
    """
    返回(r,c)的所有八方向邻居高度。
    若use_virtual=True，边界外的邻居使用虚高度(VIRTUAL_HIGH/VIRTUAL_LOW)。
    """
    result = []
    for dr, dc in DIRECTIONS_8:
        nr, nc = r + dr, c + dc
        if in_bounds(nr, nc):
            result.append(heights[nr][nc])
        elif use_virtual:
            # 虚拟邻居：同时提供高和低虚格
            # 这里我们返回两个虚值，让调用者自行判断
            result.append(VIRTUAL_HIGH)
            result.append(VIRTUAL_LOW)
    return result


def has_higher_neighbor(r: int, c: int, heights: list[list[float]]) -> bool:
    """检查(r,c)是否有严格更高的邻居(含虚拟边界)"""
    h = heights[r][c]
    for dr, dc in DIRECTIONS_8:
        nr, nc = r + dr, c + dc
        if not in_bounds(nr, nc):
            # 虚拟高格=101，远高于任何真实格
            if VIRTUAL_HIGH > h:
                return True
            continue
        if heights[nr][nc] > h:
            return True
    return False


def has_lower_neighbor(r: int, c: int, heights: list[list[float]]) -> bool:
    """检查(r,c)是否有严格更低的邻居(含虚拟边界)"""
    h = heights[r][c]
    for dr, dc in DIRECTIONS_8:
        nr, nc = r + dr, c + dc
        if not in_bounds(nr, nc):
            # 虚拟低格=-1，远低于任何真实格
            if VIRTUAL_LOW < h:
                return True
            continue
        if heights[nr][nc] < h:
            return True
    return False


def find_higher_neighbors(r: int, c: int, heights: list[list[float]]) -> list[tuple[int, int]]:
    """返回(r,c)所有严格更高的邻居坐标列表"""
    h = heights[r][c]
    result = []
    for dr, dc in DIRECTIONS_8:
        nr, nc = r + dr, c + dc
        if not in_bounds(nr, nc):
            continue
        if heights[nr][nc] > h:
            result.append((nr, nc))
    return result


def find_lower_neighbors(r: int, c: int, heights: list[list[float]]) -> list[tuple[int, int]]:
    """返回(r,c)所有严格更低的邻居坐标列表"""
    h = heights[r][c]
    result = []
    for dr, dc in DIRECTIONS_8:
        nr, nc = r + dr, c + dc
        if not in_bounds(nr, nc):
            continue
        if heights[nr][nc] < h:
            result.append((nr, nc))
    return result


def manhattan_distance(r1: int, c1: int, r2: int, c2: int) -> int:
    """曼哈顿距离"""
    return abs(r1 - r2) + abs(c1 - c2)


def chebyshev_distance(r1: int, c1: int, r2: int, c2: int) -> int:
    """切比雪夫距离(八方向步数)"""
    return max(abs(r1 - r2), abs(c1 - c2))


def cells_within_range(r: int, c: int, max_range: int) -> list[tuple[int, int]]:
    """返回切比雪夫距离≤max_range的所有格子坐标"""
    result = []
    for nr in range(max(0, r - max_range), min(GRID_SIZE, r + max_range + 1)):
        for nc in range(max(0, c - max_range), min(GRID_SIZE, c + max_range + 1)):
            if (nr, nc) == (r, c):
                continue
            if chebyshev_distance(r, c, nr, nc) <= max_range:
                result.append((nr, nc))
    return result
