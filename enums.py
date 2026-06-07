"""
[ENUM] 枚举类型定义
游戏 "人往高处走，水往低处流" v2.0
"""

from enum import IntEnum, Enum, auto


class ElementType(IntEnum):
    """元素类型 — 使用IntEnum便于数组索引"""
    FIRE = 0
    WATER = 1
    WIND = 2
    EARTH = 3
    THUNDER = 4
    ICE = 5

    def __str__(self):
        return self.name


class Stance(IntEnum):
    """作战姿态：迅击/力击/防御"""
    SWIFT = 0   # 迅击：0.8x，穿透弱，克制力击
    HEAVY = 1   # 力击：1.5x，破绽大，克制防御
    GUARD = 2   # 防御：抵消伤害，反弹，克制迅击


class ActionType(Enum):
    """每回合角色行动类型"""
    MOVE = auto()            # 移动
    RELEASE_ELEMENT = auto() # 释放元素
    COMBAT = auto()          # 作战
    USE_ITEM = auto()        # 使用道具


class Difficulty(Enum):
    """游戏难度"""
    EASY = "EASY"
    NORMAL = "NORMAL"
    HARD = "HARD"
    NIGHTMARE = "NIGHTMARE"


class VictoryMode(Enum):
    """胜利模式"""
    A = "A"  # 占领制高点
    B = "B"  # 歼灭
    C = "C"  # 逃亡(PvE)


class ModifierType(Enum):
    """格子持续状态类型"""
    STEAM = "STEAM"            # 蒸汽：视野-1
    MAGMA = "MAGMA"            # 熔岩：每回合10点真实伤害
    CONDUCTIVE = "CONDUCTIVE"  # 导电：迅击伤害+20%
    FROZEN = "FROZEN"          # 冻结：移动力-1
    BURNING = "BURNING"        # 烈焰扩散效果
