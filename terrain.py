"""
[BOARD] 棋盘与地形系统
包含初始地形生成、每回合高度扰动、以及 [ALGO-TGC] 地形梯度约束修复。
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
import random
from config import (
    GRID_SIZE, CELL_HEIGHT_MIN, CELL_HEIGHT_MAX,
    INITIAL_HEIGHT_MIN, INITIAL_HEIGHT_MAX,
    TGC_MAX_ITER, VIRTUAL_HIGH, VIRTUAL_LOW,
    DIFFICULTY_PRESETS,
)
from geometry import DIRECTIONS_8, in_bounds


def _add_noise(heights: list[list[float]], scale: float = 0.01):
    """为所有格子添加微量随机噪声，打破相等高度导致的振荡。"""
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            heights[r][c] += random.uniform(-scale, scale)
            heights[r][c] = max(CELL_HEIGHT_MIN, min(CELL_HEIGHT_MAX, heights[r][c]))


def _get_neighbor_stats(heights: list[list[float]], r: int, c: int
                        ) -> tuple[float, float, bool, bool]:
    """
    获取(r,c)的邻居统计信息。
    返回: (max_nbr, min_nbr, has_higher, has_lower)
    max_nbr/min_nbr 包含虚拟边界值。
    """
    max_nbr = -float('inf')
    min_nbr = float('inf')
    has_higher = False
    has_lower = False
    h = heights[r][c]

    for dr, dc in DIRECTIONS_8:
        nr, nc = r + dr, c + dc
        if in_bounds(nr, nc):
            nh = heights[nr][nc]
        else:
            # 虚拟边界：同时提供高值和低值
            max_nbr = max(max_nbr, VIRTUAL_HIGH)
            min_nbr = min(min_nbr, VIRTUAL_LOW)
            if VIRTUAL_HIGH > h:
                has_higher = True
            if VIRTUAL_LOW < h:
                has_lower = True
            continue

        max_nbr = max(max_nbr, nh)
        min_nbr = min(min_nbr, nh)
        if nh > h:
            has_higher = True
        if nh < h:
            has_lower = True

    return max_nbr, min_nbr, has_higher, has_lower


def generate_initial_heights(seed: int | None = None) -> list[list[float]]:
    """
    [RULE-B1] 初始地形生成
    8×8格子，每格初始高度 Uniform(20, 80)。
    生成后执行 [ALGO-TGC] 修复。
    """
    rng = random.Random(seed)
    heights = [[0.0] * GRID_SIZE for _ in range(GRID_SIZE)]
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            heights[r][c] = rng.uniform(INITIAL_HEIGHT_MIN, INITIAL_HEIGHT_MAX)
    enforce_tgc(heights)
    return heights


def perturb_heights(heights: list[list[float]], difficulty: str,
                    seed: int | None = None) -> list[tuple[int, int, float]]:
    """
    [RULE-B2] 地形重构阶段 — 每回合开始时随机扰动
    返回变更列表 [(row, col, delta), ...]
    """
    preset = DIFFICULTY_PRESETS[difficulty]
    p_change = preset["p_change"]
    mu = preset["mu"]
    sigma = preset["sigma"]

    rng = random.Random(seed)
    changes = []

    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            if rng.random() < p_change:
                delta = rng.gauss(mu, sigma)
                old_h = heights[r][c]
                new_h = max(CELL_HEIGHT_MIN, min(CELL_HEIGHT_MAX, old_h + delta))
                heights[r][c] = new_h
                changes.append((r, c, new_h - old_h))

    return changes


def enforce_tgc(heights: list[list[float]]) -> int:
    """
    [ALGO-TGC] 地形梯度约束修复（混合法：距离梯度 + 迭代修补）

    策略：
    1. 先按Chebyshev距离分层，确保全局"边缘低→中心高"趋势
    2. 重叠层区间，使高层的底低于低层的顶，保证邻居间有高低
    3. 对残余违规格做单次迭代修补

    返回迭代次数。
    """
    # 1. 计算Chebyshev距离
    dist = [[0] * GRID_SIZE for _ in range(GRID_SIZE)]
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            dist[r][c] = min(r, c, GRID_SIZE - 1 - r, GRID_SIZE - 1 - c)

    # 2. 重叠区间：区间之间相互重叠确保梯度
    #    d=0 (边缘): [5, 96]   — 宽幅，虚拟HIGH/LOW兜底
    #    d=1:        [20, 80]  — 上覆d=0，下覆d=2
    #    d=2:        [40, 90]  — 上覆d=1，下覆d=3
    #    d=3 (中心): [55, 95]  — 上覆d=2
    BANDS = {0: (5.0, 96.0), 1: (20.0, 80.0), 2: (40.0, 90.0), 3: (55.0, 95.0)}

    # 3. 按距离分配基础高度（保留原始相对顺序）
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            d = dist[r][c]
            lo, hi = BANDS[d]
            old_h = heights[r][c]
            ratio = (old_h - CELL_HEIGHT_MIN) / (CELL_HEIGHT_MAX - CELL_HEIGHT_MIN)
            ratio = max(0.0, min(1.0, ratio))
            heights[r][c] = lo + ratio * (hi - lo)

    # 4. 添加噪声打破相等
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            heights[r][c] += random.uniform(-0.2, 0.2)
            heights[r][c] = max(CELL_HEIGHT_MIN, min(CELL_HEIGHT_MAX, heights[r][c]))

    # 5. 迭代修补残余违规（双缓冲，保守修正）
    for iteration in range(1, TGC_MAX_ITER + 1):
        current = [row[:] for row in heights]
        new_heights = [row[:] for row in current]
        fixed_any = False

        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                h = current[r][c]
                max_nbr, min_nbr, has_higher, has_lower = \
                    _get_neighbor_stats(current, r, c)

                if not has_higher:
                    # 无更高邻居：降到 max_nbr 之下
                    new_h = max_nbr - random.uniform(0.5, 2.0)
                    new_heights[r][c] = max(CELL_HEIGHT_MIN,
                                           min(CELL_HEIGHT_MAX, new_h))
                    fixed_any = True
                elif not has_lower:
                    # 无更低邻居：升到 min_nbr 之上
                    new_h = min_nbr + random.uniform(0.5, 2.0)
                    new_heights[r][c] = max(CELL_HEIGHT_MIN,
                                           min(CELL_HEIGHT_MAX, new_h))
                    fixed_any = True

        # 应用修改
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                heights[r][c] = new_heights[r][c]

        if not fixed_any:
            return iteration

    return TGC_MAX_ITER


def get_highest_cells(heights: list[list[float]]) -> list[tuple[int, int]]:
    """返回全场最高格坐标列表"""
    max_h = max(max(row) for row in heights)
    return [(r, c) for r in range(GRID_SIZE) for c in range(GRID_SIZE)
            if abs(heights[r][c] - max_h) < 0.001]


def get_lowest_cells(heights: list[list[float]]) -> list[tuple[int, int]]:
    """返回全场最低格坐标列表"""
    min_h = min(min(row) for row in heights)
    return [(r, c) for r in range(GRID_SIZE) for c in range(GRID_SIZE)
            if abs(heights[r][c] - min_h) < 0.001]


def get_max_height(heights: list[list[float]]) -> float:
    """返回全场最高高度"""
    return max(max(row) for row in heights)


def validate_tgc(heights: list[list[float]]) -> tuple[bool, list[str]]:
    """
    验证地形梯度约束是否满足。
    返回 (是否通过, 问题列表)
    """
    issues = []
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            h = heights[r][c]
            has_higher = False
            has_lower = False
            for dr, dc in DIRECTIONS_8:
                nr, nc = r + dr, c + dc
                if in_bounds(nr, nc):
                    nh = heights[nr][nc]
                else:
                    # 虚拟边界
                    if VIRTUAL_HIGH > h:
                        has_higher = True
                    if VIRTUAL_LOW < h:
                        has_lower = True
                    continue
                if nh > h:
                    has_higher = True
                if nh < h:
                    has_lower = True
            if not has_higher:
                issues.append(f"({r},{c}) h={h:.1f}: no higher neighbor")
            if not has_lower:
                issues.append(f"({r},{c}) h={h:.1f}: no lower neighbor")
    return len(issues) == 0, issues
