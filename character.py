"""
[CHAR] 角色系统：移动验证、跌落惩罚、属性管理。
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
from models import Character
from geometry import (
    find_higher_neighbors, cells_within_range, in_bounds,
    DIRECTIONS_8, chebyshev_distance,
)
from config import (
    GRID_SIZE, FALL_DAMAGE_THRESHOLD, MOVE_RANGE_DEFAULT,
)
from enums import ModifierType


def get_valid_moves(character: Character,
                    heights: list[list[float]],
                    occupied_positions: set[tuple[int, int]] | None = None
                    ) -> list[tuple[int, int]]:
    """
    [RULE-C2] 计算角色可移动的目标格列表（仅相邻1格）。

    硬性约束：
    - 八方向相邻（1步）
    - 目标格高度必须严格大于当前格高度
    - 不可移动到有敌方角色的格子（如果occupied_positions提供）
    """
    r, c = character.row, character.col
    valid = []

    for dr, dc in DIRECTIONS_8:
        nr, nc = r + dr, c + dc
        if not in_bounds(nr, nc):
            continue
        # 硬性约束：目标高度必须严格大于当前格高度
        if heights[nr][nc] <= heights[r][c]:
            continue
        # 检查是否被敌方占据
        if occupied_positions and (nr, nc) in occupied_positions:
            continue
        valid.append((nr, nc))

    return valid


def move_character(character: Character, target: tuple[int, int],
                   heights: list[list[float]]) -> str:
    """
    移动角色到目标格。
    返回结果消息。
    """
    old_pos = (character.row, character.col)
    character.row, character.col = target
    return (f"{character.name} 从 {old_pos}(h={heights[old_pos[0]][old_pos[1]]:.0f}) "
            f"移动到 {target}(h={heights[target[0]][target[1]]:.0f})")


def check_fall_damage(character: Character,
                      heights: list[list[float]]) -> float:
    """
    [RULE-C2] 跌落惩罚检查。

    如果角色周围八格均无可移动的高处（被围困），
    强制"跳跃"至视野内最高格，承受坠落伤害。

    返回承受的伤害值（0表示未触发）。
    """
    r, c = character.row, character.col
    higher = find_higher_neighbors(r, c, heights)

    if higher:
        # 仍有可移动的高处，不触发
        return 0.0

    # 被围困：找视野内最高格（切比雪夫距离≤3）
    vision = 3
    max_h = -float('inf')
    best_cell = None
    for nr in range(max(0, r - vision), min(GRID_SIZE, r + vision + 1)):
        for nc in range(max(0, c - vision), min(GRID_SIZE, c + vision + 1)):
            if (nr, nc) == (r, c):
                continue
            if heights[nr][nc] > max_h:
                max_h = heights[nr][nc]
                best_cell = (nr, nc)

    if best_cell is None:
        return 0.0

    # 执行跳跃
    height_diff = max_h - heights[r][c]
    fall_damage = max(0.0, height_diff - FALL_DAMAGE_THRESHOLD)

    character.row, character.col = best_cell
    character.take_damage(fall_damage)

    return fall_damage


def apply_modifier_effects(character: Character,
                           modifiers: list) -> dict:
    """
    根据所在格的持续状态调整角色属性。
    返回调整量字典 {'atk_delta': ..., 'move_delta': ..., 'damage': ...}
    """
    from enums import ModifierType as MT
    effects = {'atk_delta': 0.0, 'move_delta': 0, 'damage': 0.0}

    for mod in modifiers:
        if mod.type == MT.STEAM:
            # 蒸汽：视野-1（不影响战斗）
            pass
        elif mod.type == MT.MAGMA:
            # 熔岩：每回合10点真实伤害
            effects['damage'] += 10.0
        elif mod.type == MT.CONDUCTIVE:
            # 导电：不直接影响属性，在combat中判定
            pass
        elif mod.type == MT.FROZEN:
            # 冻结：移动力-1
            effects['move_delta'] -= 1

    return effects
