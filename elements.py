"""
[ELEM] 元素系统：存储、查询、扩散
包含 [ALGO-DIFF] 元素扩散算法（水往低处流）。
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
from config import (
    GRID_SIZE, NUM_ELEMENT_TYPES, CELL_ELEMENT_CAP,
    MINIMUM_ELEMENT, DIFFUSE_ALPHA,
)
from geometry import DIRECTIONS_8, in_bounds, find_lower_neighbors


# 元素类型名称映射
ELEMENT_NAMES = ["FIRE", "WATER", "WIND", "EARTH", "THUNDER", "ICE"]


def create_element_grid() -> list[list[list[float]]]:
    """
    创建空的元素网格 [row][col][elem_type_index]
    所有元素量初始为0。
    """
    return [[[0.0] * NUM_ELEMENT_TYPES for _ in range(GRID_SIZE)]
            for _ in range(GRID_SIZE)]


def add_element(grid: list[list[list[float]]], r: int, c: int,
                elem_type: int, amount: float) -> float:
    """
    向格子(r,c)添加指定类型的元素。
    自动处理上限钳制，返回溢出量。
    """
    current = grid[r][c][elem_type]
    new_amount = current + amount
    if new_amount > CELL_ELEMENT_CAP:
        grid[r][c][elem_type] = CELL_ELEMENT_CAP
        return new_amount - CELL_ELEMENT_CAP
    grid[r][c][elem_type] = new_amount
    return 0.0


def get_element(grid: list[list[list[float]]], r: int, c: int,
                elem_type: int) -> float:
    """获取格子(r,c)的某元素量"""
    return grid[r][c][elem_type]


def total_at_cell(grid: list[list[list[float]]], r: int, c: int) -> float:
    """格子(r,c)所有元素总量"""
    return sum(grid[r][c])


def dominant_element(grid: list[list[list[float]]],
                     r: int, c: int) -> int | None:
    """返回格子(r,c)中量最大的元素类型（高于阈值），无则返回None"""
    max_amt = 0.0
    max_type = None
    for et in range(NUM_ELEMENT_TYPES):
        amt = grid[r][c][et]
        if amt > max_amt and amt >= MINIMUM_ELEMENT:
            max_amt = amt
            max_type = et
    return max_type


def present_elements(grid: list[list[list[float]]],
                     r: int, c: int) -> list[int]:
    """返回格子(r,c)中所有高于阈值的元素类型"""
    return [et for et in range(NUM_ELEMENT_TYPES)
            if grid[r][c][et] >= MINIMUM_ELEMENT]


def clean_threshold(grid: list[list[list[float]]], r: int, c: int):
    """清除格子(r,c)中低于阈值的元素"""
    for et in range(NUM_ELEMENT_TYPES):
        if grid[r][c][et] < MINIMUM_ELEMENT:
            grid[r][c][et] = 0.0


def diffuse_all(grid: list[list[list[float]]],
                heights: list[list[float]]) -> None:
    """
    [ALGO-DIFF] 元素扩散算法（水往低处流）

    执行时机：所有角色行动完毕后（回合结束阶段）。
    守恒原则：每种元素类型各自总量守恒（浮点误差允许±0.01）。

    双缓冲机制：先计算所有delta，再一次性应用，
    避免读写污染导致扩散方向依赖遍历顺序。
    """
    # 双缓冲：delta[r][c][et] = 净变化量
    delta = [[[0.0] * NUM_ELEMENT_TYPES for _ in range(GRID_SIZE)]
             for _ in range(GRID_SIZE)]

    for et in range(NUM_ELEMENT_TYPES):
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                amount = grid[r][c][et]
                if amount < MINIMUM_ELEMENT:
                    continue

                # 找出所有严格更低的有效邻居
                lower_nbrs = []
                total_diff = 0.0
                for dr, dc in DIRECTIONS_8:
                    nr, nc = r + dr, c + dc
                    if not in_bounds(nr, nc):
                        continue
                    if heights[nr][nc] < heights[r][c]:
                        diff = heights[r][c] - heights[nr][nc]
                        lower_nbrs.append((nr, nc, diff))
                        total_diff += diff

                if not lower_nbrs:
                    continue

                # 计算流出量
                outflow = DIFFUSE_ALPHA * amount
                outflow = min(outflow, amount - MINIMUM_ELEMENT)
                if outflow <= 0:
                    continue

                # 按高度差比例分配流向
                for nr, nc, diff in lower_nbrs:
                    proportion = diff / total_diff
                    incoming = outflow * proportion
                    # 确保不超过目标格上限
                    room = CELL_ELEMENT_CAP - grid[nr][nc][et]
                    incoming = min(incoming, room)
                    if incoming > 0:
                        delta[r][c][et] -= incoming
                        delta[nr][nc][et] += incoming

    # 一次性应用所有变化
    for et in range(NUM_ELEMENT_TYPES):
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                new_val = grid[r][c][et] + delta[r][c][et]
                grid[r][c][et] = max(0.0, min(CELL_ELEMENT_CAP, new_val))


def get_total_elements_global(grid: list[list[list[float]]],
                              elem_type: int) -> float:
    """获取全场某类型元素总量（用于守恒验证）"""
    total = 0.0
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            total += grid[r][c][elem_type]
    return total
