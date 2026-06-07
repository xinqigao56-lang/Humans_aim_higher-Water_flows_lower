"""
[ELEM] 元素反应系统
[ALGO-REACT] 按优先级链依次结算6种元素反应。
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
from config import GRID_SIZE, NUM_ELEMENT_TYPES, MINIMUM_ELEMENT
from enums import ElementType, ModifierType
from models import Modifier
from elements import present_elements, clean_threshold

# 简写
FIRE = ElementType.FIRE
WATER = ElementType.WATER
WIND = ElementType.WIND
EARTH = ElementType.EARTH
THUNDER = ElementType.THUNDER
ICE = ElementType.ICE


def _ratio(a: float, b: float) -> float:
    """计算 a/b 比例，b=0时返回inf"""
    if b < 0.001:
        return float('inf')
    return a / b


def _is_dominant(a: float, b: float) -> bool:
    """判断a是否对b占主导（a ≥ 2×b）"""
    return a >= 2 * b


def _is_balanced(a: float, b: float) -> bool:
    """判断是否均衡（0.5 < a/b < 2）"""
    r = _ratio(a, b)
    return 0.5 < r < 2.0


class ReactionResult:
    """单次反应的结果记录"""
    def __init__(self, row: int, col: int,
                 elem_a: ElementType, elem_b: ElementType,
                 result_a: float, result_b: float,
                 effects: list[str]):
        self.row = row
        self.col = col
        self.elem_a = elem_a
        self.elem_b = elem_b
        self.result_a = result_a
        self.result_b = result_b
        self.effects = effects

    def __repr__(self):
        eff = ", ".join(self.effects) if self.effects else "none"
        return (f"Reaction({self.row},{self.col}): "
                f"{self.elem_a.name}+{self.elem_b.name} → "
                f"{self.elem_a.name}={self.result_a:.1f}, "
                f"{self.elem_b.name}={self.result_b:.1f} [{eff}]")


def resolve_cell_reactions(grid: list[list[list[float]]],
                           r: int, c: int,
                           modifiers_grid: list[list[list[Modifier]]],
                           heights: list[list[float]],
                           event_log: list[str] | None = None
                           ) -> list[ReactionResult]:
    """
    对单格(r,c)按优先级链依次结算元素反应。

    返回本格发生的所有反应列表。
    """
    results = []
    # 标记本回合已参与反应的元素（每种元素最多参与1次）
    consumed = set()

    # 获取当前存在的元素类型
    present = set(present_elements(grid, r, c))

    # ================================================================
    # [REACTION-1] FIRE + WATER (优先级最高)
    # ================================================================
    if FIRE in present and WATER in present and FIRE not in consumed and WATER not in consumed:
        fire_amt = grid[r][c][FIRE]
        water_amt = grid[r][c][WATER]
        if fire_amt >= MINIMUM_ELEMENT and water_amt >= MINIMUM_ELEMENT:
            effects = []
            if _is_dominant(water_amt, fire_amt):
                # 水 ≥ 2×火 → 熄灭
                grid[r][c][FIRE] = 0.0
                grid[r][c][WATER] = max(0.0, water_amt - fire_amt)
                effects.append("熄灭：火元素清除")
            elif _is_dominant(fire_amt, water_amt):
                # 火 ≥ 2×水 → 水被蒸发
                grid[r][c][WATER] = 0.0
                grid[r][c][FIRE] = fire_amt - water_amt * 0.5
                effects.append("蒸发：水元素清除，火势减弱")
            else:
                # 均衡：生成蒸汽
                grid[r][c][FIRE] *= 0.5
                grid[r][c][WATER] *= 0.5
                modifiers_grid[r][c].append(Modifier(ModifierType.STEAM, turns_remaining=1))
                effects.append("蒸汽：生成STEAM修饰，下回合视野-1")

            consumed.add(FIRE)
            consumed.add(WATER)
            results.append(ReactionResult(r, c, FIRE, WATER,
                           grid[r][c][FIRE], grid[r][c][WATER], effects))
            if event_log is not None:
                event_log.append(f"({r},{c}) FIRE+WATER → {effects[0]}")

    # ================================================================
    # [REACTION-2] EARTH + FIRE
    # ================================================================
    if EARTH in present and FIRE in present and EARTH not in consumed and FIRE not in consumed:
        earth_amt = grid[r][c][EARTH]
        fire_amt = grid[r][c][FIRE]
        if earth_amt >= MINIMUM_ELEMENT and fire_amt >= MINIMUM_ELEMENT:
            effects = []
            if _is_dominant(earth_amt, fire_amt):
                # 土 ≥ 2×火 → 熔岩
                grid[r][c][EARTH] = 0.0
                # 火保留
                modifiers_grid[r][c].append(Modifier(ModifierType.MAGMA, turns_remaining=2))
                effects.append("熔岩：生成MAGMA修饰(2回合)，对停留角色造成10点真实伤害")
            else:
                # 均衡/火主导 → 烧结
                grid[r][c][EARTH] *= 0.6
                grid[r][c][FIRE] *= 0.6
                heights[r][c] = min(100.0, heights[r][c] + 5.0)
                effects.append("烧结：地形永久抬升+5")

            consumed.add(EARTH)
            consumed.add(FIRE)
            results.append(ReactionResult(r, c, EARTH, FIRE,
                           grid[r][c][EARTH], grid[r][c][FIRE], effects))
            if event_log is not None:
                event_log.append(f"({r},{c}) EARTH+FIRE → {effects[0]}")

    # ================================================================
    # [REACTION-3] WATER + THUNDER
    # ================================================================
    if WATER in present and THUNDER in present and WATER not in consumed and THUNDER not in consumed:
        water_amt = grid[r][c][WATER]
        thun_amt = grid[r][c][THUNDER]
        if water_amt >= MINIMUM_ELEMENT and thun_amt >= MINIMUM_ELEMENT:
            effects = []
            if _is_dominant(thun_amt, water_amt):
                # 雷 ≥ 2×水 → 感电传导
                grid[r][c][WATER] = 0.0
                grid[r][c][THUNDER] = max(0.0, thun_amt - water_amt)
                effects.append("感电传导：对同格及相邻格角色造成伤害（在combat中结算）")
            else:
                # 均衡 → 电解
                grid[r][c][WATER] *= 0.7
                grid[r][c][THUNDER] *= 0.7
                modifiers_grid[r][c].append(Modifier(ModifierType.CONDUCTIVE, turns_remaining=1))
                effects.append("电解：生成CONDUCTIVE修饰，迅击伤害+20%")

            consumed.add(WATER)
            consumed.add(THUNDER)
            results.append(ReactionResult(r, c, WATER, THUNDER,
                           grid[r][c][WATER], grid[r][c][THUNDER], effects))
            if event_log is not None:
                event_log.append(f"({r},{c}) WATER+THUNDER → {effects[0]}")

    # ================================================================
    # [REACTION-4] WATER + ICE
    # ================================================================
    if WATER in present and ICE in present and WATER not in consumed and ICE not in consumed:
        water_amt = grid[r][c][WATER]
        ice_amt = grid[r][c][ICE]
        if water_amt >= MINIMUM_ELEMENT and ice_amt >= MINIMUM_ELEMENT:
            effects = []
            if _is_dominant(ice_amt, water_amt):
                # 冰 ≥ 2×水 → 冻结
                grid[r][c][WATER] = 0.0
                grid[r][c][ICE] *= 1.5
                modifiers_grid[r][c].append(Modifier(ModifierType.FROZEN, turns_remaining=1))
                effects.append("冻结：生成FROZEN修饰，角色移动力-1")
            else:
                # 均衡/水主导 → 寒潮
                grid[r][c][WATER] *= 0.7
                grid[r][c][ICE] *= 0.7
                effects.append("寒潮：本格及相邻格角色下回合ATK-10%")

            consumed.add(WATER)
            consumed.add(ICE)
            results.append(ReactionResult(r, c, WATER, ICE,
                           grid[r][c][WATER], grid[r][c][ICE], effects))
            if event_log is not None:
                event_log.append(f"({r},{c}) WATER+ICE → {effects[0]}")

    # ================================================================
    # [REACTION-5] WIND + THUNDER
    # ================================================================
    if WIND in present and THUNDER in present and WIND not in consumed and THUNDER not in consumed:
        wind_amt = grid[r][c][WIND]
        thun_amt = grid[r][c][THUNDER]
        if wind_amt >= MINIMUM_ELEMENT and thun_amt >= MINIMUM_ELEMENT:
            effects = []
            if _is_dominant(thun_amt, wind_amt):
                # 雷 ≥ 2×风 → 雷暴扩散
                grid[r][c][WIND] = 0.0
                grid[r][c][THUNDER] *= 1.3
                effects.append("雷暴扩散：向随机3个更低格投射雷元素（在resolve中处理）")
            else:
                # 均衡 → 充能
                grid[r][c][WIND] *= 0.5
                grid[r][c][THUNDER] *= 0.5
                effects.append("充能：下回合首个在此格释放元素的角色释放量+10")

            consumed.add(WIND)
            consumed.add(THUNDER)
            results.append(ReactionResult(r, c, WIND, THUNDER,
                           grid[r][c][WIND], grid[r][c][THUNDER], effects))
            if event_log is not None:
                event_log.append(f"({r},{c}) WIND+THUNDER → {effects[0]}")

    # ================================================================
    # [REACTION-6] FIRE + WIND
    # ================================================================
    if FIRE in present and WIND in present and FIRE not in consumed and WIND not in consumed:
        fire_amt = grid[r][c][FIRE]
        wind_amt = grid[r][c][WIND]
        if fire_amt >= MINIMUM_ELEMENT and wind_amt >= MINIMUM_ELEMENT:
            effects = []
            if _is_dominant(fire_amt, wind_amt):
                # 火 ≥ 2×风 → 烈焰扩散
                grid[r][c][FIRE] *= 1.2
                grid[r][c][WIND] = 0.0
                effects.append("烈焰扩散：火元素向四周强制蔓延1格")
            else:
                # 均衡/风主导 → 助燃
                grid[r][c][FIRE] *= 1.1
                grid[r][c][WIND] = 0.0
                effects.append("助燃：火元素×1.1，风清除")

            consumed.add(FIRE)
            consumed.add(WIND)
            results.append(ReactionResult(r, c, FIRE, WIND,
                           grid[r][c][FIRE], grid[r][c][WIND], effects))
            if event_log is not None:
                event_log.append(f"({r},{c}) FIRE+WIND → {effects[0]}")

    # 清理低于阈值的残余元素
    clean_threshold(grid, r, c)

    return results


def resolve_all_reactions(grid: list[list[list[float]]],
                          modifiers_grid: list[list[list[Modifier]]],
                          heights: list[list[float]],
                          event_log: list[str] | None = None
                          ) -> list[ReactionResult]:
    """
    对全图所有格子执行反应结算。
    同时处理"雷暴扩散"等跨格效果。
    """
    import random

    all_results = []

    # 第一遍：逐格结算反应
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            results = resolve_cell_reactions(
                grid, r, c, modifiers_grid, heights, event_log
            )
            all_results.extend(results)

    # 第二遍：处理雷暴扩散（向随机3个更低格投射）
    for result in all_results:
        if "雷暴扩散" in str(result.effects):
            thun_amount = grid[result.row][result.col][THUNDER] * 0.1
            if thun_amount < MINIMUM_ELEMENT:
                continue
            from geometry import find_lower_neighbors
            lower = find_lower_neighbors(result.row, result.col, heights)
            if lower:
                targets = random.sample(lower, min(3, len(lower)))
                for tr, tc in targets:
                    grid[tr][tc][THUNDER] = min(
                        CELL_ELEMENT_CAP,
                        grid[tr][tc][THUNDER] + thun_amount
                    )
                    if event_log is not None:
                        event_log.append(
                            f"雷暴扩散: ({result.row},{result.col}) → ({tr},{tc}) +{thun_amount:.1f} THUNDER"
                        )

    # 第三遍：处理烈焰扩散（火元素强制蔓延1格，无视高度差）
    for result in all_results:
        if "烈焰扩散" in str(result.effects):
            fire_amount = grid[result.row][result.col][FIRE] * 0.2
            if fire_amount < MINIMUM_ELEMENT:
                continue
            from geometry import neighbors_of
            nbrs = neighbors_of(result.row, result.col)
            import random as _random
            targets = _random.sample(nbrs, min(4, len(nbrs)))
            for tr, tc in targets:
                grid[tr][tc][FIRE] = min(
                    CELL_ELEMENT_CAP,
                    grid[tr][tc][FIRE] + fire_amount
                )
                if event_log is not None:
                    event_log.append(
                        f"烈焰扩散: ({result.row},{result.col}) → ({tr},{tc}) +{fire_amount:.1f} FIRE"
                    )

    return all_results


# 保留对CELL_ELEMENT_CAP的引用
from config import CELL_ELEMENT_CAP
