"""
[COMBAT] 作战系统
石头剪刀布（迅击/力击/防御）+ 元素加成。
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
from models import Character
from enums import Stance, ElementType, ModifierType
from elements import present_elements, get_element
from config import MINIMUM_ELEMENT

FIRE = ElementType.FIRE
WATER = ElementType.WATER
WIND = ElementType.WIND
EARTH = ElementType.EARTH
THUNDER = ElementType.THUNDER
ICE = ElementType.ICE


def resolve_combat(attacker: Character, defender: Character,
                   element_grid: list[list[list[float]]],
                   modifiers: list,
                   event_log: list[str] | None = None
                   ) -> dict:
    """
    [FORMULA-K1] 作战结算

    返回:
    {
        "damage_to_defender": float,
        "damage_to_attacker": float,  # 反弹伤害
        "healing": float,
        "stance_result": str,         # 克制结果描述
        "element_effects": list[str], # 元素效果描述
        "defender_alive": bool,
    }
    """
    r, c = attacker.row, attacker.col

    # ================================================================
    # 第一步：姿态克制结算（石头剪刀布）
    # ================================================================
    atk_stance = attacker.stance
    def_stance = defender.stance

    stance_mult = 1.0
    reflect_mult = 0.0
    stance_desc = ""

    if atk_stance == Stance.SWIFT and def_stance == Stance.HEAVY:
        # 迅击克制力击
        stance_mult = 0.8
        stance_desc = "迅击→力击：迅击方先命中，力击方伤害系数降至0.5"
    elif atk_stance == Stance.SWIFT and def_stance == Stance.GUARD:
        # 防御克制迅击
        stance_mult = 0.2
        reflect_mult = 0.3
        stance_desc = "防御→迅击：防御方受到少量伤害并反弹"
    elif atk_stance == Stance.HEAVY and def_stance == Stance.GUARD:
        # 力击破防
        stance_mult = 1.5 * 1.2  # 基础1.5 × 破防加成1.2
        stance_desc = "力击→防御：破防，防御方受到全额伤害×1.2"
    elif atk_stance == Stance.HEAVY and def_stance == Stance.SWIFT:
        # 迅击克制力击（防守方有利）
        stance_mult = 0.5
        stance_desc = "迅击→力击：迅击方躲闪，力击方伤害系数降至0.5"
    elif atk_stance == Stance.GUARD and def_stance == Stance.SWIFT:
        # 防御克制迅击
        stance_mult = 1.0
        stance_desc = "防御→迅击：防御成功阻挡迅击"
    elif atk_stance == Stance.GUARD and def_stance == Stance.HEAVY:
        # 力击破防
        stance_mult = 0.4
        stance_desc = "力击→防御：力击破防，防御效果降低"
    else:
        stance_mult = 1.0
        stance_desc = "相同姿态：正常交锋"

    # ================================================================
    # 第二步：元素加成/惩罚
    # ================================================================
    base_damage = attacker.atk * stance_mult
    element_bonus = 0.0
    element_penalty = 0.0
    healing = 0.0
    element_effects = []
    import random

    present = present_elements(element_grid, r, c)

    # FIRE: 力击加成
    if FIRE in present:
        fire_amt = get_element(element_grid, r, c, FIRE)
        if fire_amt >= 10:
            if atk_stance == Stance.HEAVY:
                element_bonus += fire_amt * 0.2
                element_effects.append(f"火元素加成力击 +{fire_amt*0.2:.1f}")

    # WATER: 迅击加成 + 双方恢复
    if WATER in present:
        water_amt = get_element(element_grid, r, c, WATER)
        if water_amt >= 10:
            if atk_stance == Stance.SWIFT:
                element_bonus += water_amt * 0.15
                element_effects.append(f"水元素加成迅击 +{water_amt*0.15:.1f}")
            healing = water_amt * 0.1
            element_effects.append(f"水元素双方恢复 +{healing:.1f}")

    # THUNDER: 迅击二次伤害
    if THUNDER in present:
        thun_amt = get_element(element_grid, r, c, THUNDER)
        if thun_amt >= 10:
            if atk_stance == Stance.SWIFT and random.random() < 0.3:
                element_bonus += base_damage  # 二次伤害
                element_effects.append("雷元素触发二次伤害！")

    # EARTH: 防御护盾
    shield = 0.0
    if EARTH in present:
        earth_amt = get_element(element_grid, r, c, EARTH)
        if earth_amt >= 10:
            if atk_stance == Stance.GUARD:
                shield = earth_amt * 0.3
                element_effects.append(f"土元素护盾 +{shield:.1f}")

    # ICE: 移动惩罚（战斗后生效）
    move_penalty = 0
    if ICE in present:
        ice_amt = get_element(element_grid, r, c, ICE)
        if ice_amt >= 10:
            move_penalty = 1
            element_effects.append("冰元素：下回合移动力-1")

    # WIND: 迅击加速
    extra_mult = 0.0
    if WIND in present:
        wind_amt = get_element(element_grid, r, c, WIND)
        if wind_amt >= 10:
            if atk_stance == Stance.SWIFT:
                extra_mult += 0.2
                element_effects.append(f"风元素迅击加速 +20%")

    # CONDUCTIVE修饰：迅击伤害+20%
    for mod in modifiers:
        if mod.type == ModifierType.CONDUCTIVE:
            if atk_stance == Stance.SWIFT:
                extra_mult += 0.2
                element_effects.append("导电格：迅击伤害+20%")

    # ================================================================
    # 第三步：伤害计算
    # ================================================================
    base_damage = attacker.atk * stance_mult * (1.0 + extra_mult)
    final_damage = base_damage + element_bonus - element_penalty
    guard_coeff = 0.5 if def_stance == Stance.GUARD else 1.0
    final_damage -= defender.defense * guard_coeff
    final_damage = max(1.0, final_damage)

    # 反弹伤害
    reflect_damage = 0.0
    if reflect_mult > 0:
        reflect_damage = attacker.atk * reflect_mult

    # ================================================================
    # 第四步：应用伤害
    # ================================================================
    defender.take_damage(final_damage)
    if reflect_damage > 0:
        attacker.take_damage(reflect_damage)

    # 治疗
    if healing > 0:
        attacker.heal(healing)
        defender.heal(healing)

    # 冰元素移动惩罚
    if move_penalty > 0:
        attacker.move_range = max(0, attacker.move_range - move_penalty)

    if event_log is not None:
        event_log.append(
            f"作战: {attacker.name}({attacker.stance.name}) vs "
            f"{defender.name}({defender.stance.name}) → "
            f"伤害={final_damage:.0f} 反弹={reflect_damage:.0f} [{stance_desc}]"
        )

    return {
        "damage_to_defender": final_damage,
        "damage_to_attacker": reflect_damage,
        "healing": healing,
        "stance_result": stance_desc,
        "element_effects": element_effects,
        "defender_alive": defender.alive,
        "move_penalty": move_penalty,
    }
