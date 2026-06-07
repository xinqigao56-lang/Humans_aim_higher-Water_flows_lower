"""
[AI] AI角色决策系统
基于贪心策略：优先攀高 → 次选攻击 → 再次释放元素。
游戏 "人往高处走，水往低处流" v2.0
"""

import random
from models import Character
from enums import Stance, ActionType, ElementType
from geometry import find_higher_neighbors, chebyshev_distance, neighbors_of
from character import get_valid_moves


def decide_action(character: Character,
                  heights: list[list[float]],
                  element_grid: list[list[list[float]]],
                  enemy_characters: list[Character],
                  occupied_positions: set[tuple[int, int]],
                  aggression: str = "medium") -> dict:
    """
    AI决策：返回行动字典。

    {
        "action": ActionType,
        "target": (r, c) or None,
        "stance": Stance or None,
        "elem_type": ElementType or None,  # 用于释放元素
    }

    策略优先级：
    1. 如果与敌方同格 → 作战
    2. 如果可以攀高（有更高邻居可到达）→ 移动
    3. 如果相邻格有敌人 → 移动过去准备作战
    4. 释放自身亲和元素
    """
    r, c = character.row, character.col

    # ---- 检查是否有敌方同格 → 作战 ----
    for enemy in enemy_characters:
        if not enemy.alive:
            continue
        if (enemy.row, enemy.col) == (r, c):
            return {
                "action": ActionType.COMBAT,
                "target": (r, c),
                "stance": _choose_stance(character, enemy, heights, element_grid, aggression),
                "elem_type": None,
            }

    # ---- 查找可移动的高处 ----
    valid_moves = get_valid_moves(character, heights, occupied_positions)

    # 尝试使用道具（概率性）
    if character.items and random.random() < 0.15:
        item = character.items[0]
        if item.item_id == "ITEM-01" and random.random() < 0.5:
            # 滑翔翼：随机选择一个视野内的格子
            vision_cells = []
            for nr in range(max(0, r-3), min(8, r+4)):
                for nc in range(max(0, c-3), min(8, c+4)):
                    if (nr, nc) != (r, c) and (nr, nc) not in occupied_positions:
                        vision_cells.append((nr, nc))
            if vision_cells:
                target = random.choice(vision_cells)
                return {
                    "action": ActionType.USE_ITEM,
                    "target": target,
                    "stance": None,
                    "elem_type": None,
                }

    if valid_moves:
        # 按高度排序，优先去最高的
        valid_moves.sort(key=lambda pos: heights[pos[0]][pos[1]], reverse=True)

        # 检查是否有相邻敌人，优先靠近敌人
        enemy_adjacent = []
        for move in valid_moves:
            mr, mc = move
            for enemy in enemy_characters:
                if not enemy.alive:
                    continue
                if chebyshev_distance(mr, mc, enemy.row, enemy.col) <= 1:
                    enemy_adjacent.append(move)
                    break

        if enemy_adjacent and aggression in ("high", "extreme"):
            target = enemy_adjacent[0]  # 最近的可攻击位置
        else:
            # 否则去最高的可达格子
            target = valid_moves[0]

        return {
            "action": ActionType.MOVE,
            "target": target,
            "stance": None,
            "elem_type": None,
        }

    # ---- 无路可走：释放元素 ----
    return {
        "action": ActionType.RELEASE_ELEMENT,
        "target": None,
        "stance": None,
        "elem_type": character.elem_type,
    }


def _choose_stance(character: Character, enemy: Character,
                   heights: list[list[float]],
                   element_grid: list[list[list[float]]],
                   aggression: str) -> Stance:
    """
    选择作战姿态。
    进攻型AI倾向于力击，防御型倾向于防御。
    """
    from elements import present_elements
    r, c = character.row, character.col
    present = present_elements(element_grid, r, c)

    # 元素驱动的姿态选择
    if ElementType.FIRE in present:
        return Stance.HEAVY  # 火→力击
    if ElementType.WATER in present:
        return Stance.SWIFT  # 水→迅击
    if ElementType.EARTH in present:
        return Stance.GUARD  # 土→防御

    # 基于侵略性选择
    if aggression in ("high", "extreme"):
        return random.choice([Stance.HEAVY, Stance.HEAVY, Stance.SWIFT])  # 偏向力击
    elif aggression == "medium":
        return random.choice([Stance.SWIFT, Stance.HEAVY, Stance.GUARD])
    else:
        return random.choice([Stance.GUARD, Stance.GUARD, Stance.SWIFT])  # 偏向防御
