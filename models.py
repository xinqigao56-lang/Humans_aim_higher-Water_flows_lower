"""
[DATA] 核心数据结构
游戏 "人往高处走，水往低处流" v2.0
使用dataclass定义Cell、Character、Item、Modifier。
"""

from dataclasses import dataclass, field
from enums import ElementType, Stance, ModifierType
from config import (
    HP_DEFAULT, ATK_DEFAULT, DEF_DEFAULT, MOVE_RANGE_DEFAULT,
    CELL_ELEMENT_CAP, MINIMUM_ELEMENT,
)


@dataclass
class Modifier:
    """格子持续状态"""
    type: ModifierType
    turns_remaining: int = 1  # 剩余持续回合数

    def tick(self) -> bool:
        """减少持续回合，返回是否已过期"""
        self.turns_remaining -= 1
        return self.turns_remaining <= 0


@dataclass
class Cell:
    """格子节点 — 对应设计文档 [DATA] Cell"""
    height: float = 50.0  # [0, 100]
    # 元素量字典: ElementType → float
    elements: dict[int, float] = field(default_factory=dict)
    # 位于本格的角色ID列表
    character_ids: list[int] = field(default_factory=list)
    # 持续状态
    modifiers: list[Modifier] = field(default_factory=list)

    def get_element(self, elem_type: int) -> float:
        """获取某元素量"""
        return self.elements.get(elem_type, 0.0)

    def set_element(self, elem_type: int, amount: float):
        """设置某元素量（自动钳制）"""
        self.elements[elem_type] = max(0.0, min(amount, CELL_ELEMENT_CAP))

    def add_element(self, elem_type: int, amount: float) -> float:
        """
        增加某元素量，返回实际增加量。
        超出的部分返回（供调用者处理溢出扩散）。
        """
        current = self.get_element(elem_type)
        new_amount = current + amount
        if new_amount > CELL_ELEMENT_CAP:
            self.elements[elem_type] = CELL_ELEMENT_CAP
            return new_amount - CELL_ELEMENT_CAP  # 溢出量
        elif new_amount < MINIMUM_ELEMENT:
            self.elements[elem_type] = 0.0
            return 0.0
        else:
            self.elements[elem_type] = new_amount
            return 0.0

    def total_elements(self) -> float:
        """本格所有元素总量"""
        return sum(self.elements.values())

    def present_element_types(self) -> list[int]:
        """返回本格存在的所有元素类型（高于阈值）"""
        return [et for et, amt in self.elements.items() if amt >= MINIMUM_ELEMENT]

    def has_modifier(self, mod_type: ModifierType) -> bool:
        """检查是否有某类持续状态"""
        return any(m.type == mod_type for m in self.modifiers)

    def tick_modifiers(self):
        """推进所有持续状态，移除过期的"""
        self.modifiers = [m for m in self.modifiers if not m.tick()]


@dataclass
class Item:
    """道具对象 — 对应设计文档 [ITEM]"""
    item_id: str          # ITEM-01 ~ ITEM-04
    name: str
    description: str

    def use(self, character: "Character", cell: "Cell", **kwargs):
        """使用道具（由items模块实现具体效果）"""
        raise NotImplementedError


@dataclass
class Character:
    """角色对象 — 对应设计文档 [DATA] Character"""
    id: int
    name: str
    player: int            # 0=玩家, 1=AI
    row: int
    col: int
    hp: float = HP_DEFAULT
    atk: float = ATK_DEFAULT
    defense: float = DEF_DEFAULT
    elem_type: ElementType = ElementType.FIRE
    move_range: int = MOVE_RANGE_DEFAULT
    stance: Stance = Stance.SWIFT
    items: list[Item] = field(default_factory=list)
    alive: bool = True
    turns_on_high: int = 0  # 连续停留在最高格的回合数(模式A)
    acted: bool = False     # 本回合是否已行动

    @property
    def pos(self) -> tuple[int, int]:
        return (self.row, self.col)

    @pos.setter
    def pos(self, value: tuple[int, int]):
        self.row, self.col = value

    def take_damage(self, damage: float) -> float:
        """受到伤害，返回实际伤害值"""
        actual = min(damage, self.hp)
        self.hp -= actual
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
        return actual

    def heal(self, amount: float) -> float:
        """恢复生命，返回实际恢复值"""
        old_hp = self.hp
        self.hp = min(self.hp + amount, HP_DEFAULT)
        return self.hp - old_hp

    def has_item(self, item_id: str) -> bool:
        """是否持有指定道具"""
        return any(it.item_id == item_id for it in self.items)

    def remove_item(self, item_id: str) -> bool:
        """移除指定道具，返回是否成功"""
        for i, it in enumerate(self.items):
            if it.item_id == item_id:
                self.items.pop(i)
                return True
        return False
