"""
[ITEM] 道具系统
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
from models import Item, Character

# ================================================================
# 道具定义
# ================================================================

ITEMS = {
    "ITEM-01": Item(
        item_id="ITEM-01",
        name="滑翔翼",
        description="本回合无视高度差，可向任意相邻格移动1次"
    ),
    "ITEM-02": Item(
        item_id="ITEM-02",
        name="元素瓶",
        description="向当前格注入25点指定元素（不消耗行动）"
    ),
    "ITEM-03": Item(
        item_id="ITEM-03",
        name="地形锚",
        description="使用后，当前格在下回合地形重构阶段必定不变化"
    ),
    "ITEM-04": Item(
        item_id="ITEM-04",
        name="斥力靴",
        description="下回合元素扩散时，自身所在格视为高度+20进行扩散判定"
    ),
}


def use_glider(character: Character, target: tuple[int, int]) -> str:
    """
    ITEM-01 滑翔翼：无视高度差移动1次。
    """
    character.row, character.col = target
    character.remove_item("ITEM-01")
    return f"{character.name}使用滑翔翼飞到{target}"


def use_element_bottle(character: Character,
                       element_grid: list[list[list[float]]],
                       elem_type: int) -> str:
    """
    ITEM-02 元素瓶：注入25点元素，不消耗行动。
    """
    from elements import add_element
    r, c = character.row, character.col
    add_element(element_grid, r, c, elem_type, 25.0)
    character.remove_item("ITEM-02")
    from elements import ELEMENT_NAMES
    return f"{character.name}使用元素瓶，注入25点{ELEMENT_NAMES[elem_type]}元素"


def use_terrain_anchor(character: Character,
                       anchored_cells: set[tuple[int, int]]) -> str:
    """
    ITEM-03 地形锚：标记当前格，下回合地形不变。
    """
    anchored_cells.add((character.row, character.col))
    character.remove_item("ITEM-03")
    return f"{character.name}使用地形锚，({character.row},{character.col})下回合不变化"


def use_repulsion_boots(character: Character) -> str:
    """
    ITEM-04 斥力靴：下回合扩散时自身格高度视为+20。
    （效果在扩散阶段由调用者检查）
    """
    character.remove_item("ITEM-04")
    return f"{character.name}使用斥力靴，下回合扩散时免疫元素流入"


def get_item(item_id: str) -> Item | None:
    """根据ID获取道具定义"""
    return ITEMS.get(item_id)


def create_starting_items() -> list[Item]:
    """创建初始道具分配"""
    # 每个角色初始携带1个随机道具
    import random
    return [random.choice(list(ITEMS.values()))]
