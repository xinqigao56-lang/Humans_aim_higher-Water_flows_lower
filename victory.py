"""
[SYSTEM] 胜利条件判定
三种胜利模式。
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
from models import Character
from terrain import get_highest_cells, get_max_height
from config import VICTORY_HEIGHT_THRESHOLD, VICTORY_HIGH_TURNS, MAX_TURNS
from enums import VictoryMode


def check_victory(characters: list[Character],
                  heights: list[list[float]],
                  turn: int,
                  mode: VictoryMode = VictoryMode.A,
                  exit_cells: list[tuple[int, int]] | None = None
                  ) -> int | None:
    """
    检查胜利条件，返回获胜方player_id，无获胜者返回None。

    模式A [占领制高点]：任一角色连续2回合停留在全场最高格（高度≥90）
    模式B [歼灭]：敌方所有角色HP归零
    模式C [逃亡]（PvE）：玩家角色抵达地图边缘的"出口格"
    """
    if mode == VictoryMode.A:
        return _check_mode_a(characters, heights)
    elif mode == VictoryMode.B:
        return _check_mode_b(characters)
    elif mode == VictoryMode.C:
        return _check_mode_c(characters, exit_cells or [])
    return None


def _check_mode_a(characters: list[Character],
                  heights: list[list[float]]) -> int | None:
    """模式A：占领制高点"""
    highest = get_highest_cells(heights)
    max_h = get_max_height(heights)

    # 最高格高度必须≥90
    if max_h < VICTORY_HEIGHT_THRESHOLD:
        return None

    for char in characters:
        if not char.alive:
            char.turns_on_high = 0
            continue

        if (char.row, char.col) in highest:
            # 检查同格是否有敌方角色
            has_enemy = False
            for other in characters:
                if other.id != char.id and other.alive and other.player != char.player:
                    if (other.row, other.col) == (char.row, char.col):
                        has_enemy = True
                        break

            if not has_enemy:
                char.turns_on_high += 1
                if char.turns_on_high >= VICTORY_HIGH_TURNS:
                    return char.player
            else:
                char.turns_on_high = 0
        else:
            char.turns_on_high = 0

    return None


def _check_mode_b(characters: list[Character]) -> int | None:
    """模式B：歼灭 — 检查是否只剩一方存活"""
    alive_players = set()
    for char in characters:
        if char.alive:
            alive_players.add(char.player)
    if len(alive_players) == 1:
        return alive_players.pop()
    return None


def _check_mode_c(characters: list[Character],
                  exit_cells: list[tuple[int, int]]) -> int | None:
    """模式C：逃亡 — 玩家角色抵达出口格"""
    for char in characters:
        if char.player == 0 and char.alive:  # 玩家角色
            if (char.row, char.col) in exit_cells:
                return 0  # 玩家获胜
    # AI获胜条件：全歼玩家（复用模式B逻辑）
    return _check_mode_b(characters)


def check_max_turns(turn: int) -> bool:
    """检查是否达到最大回合数（平局）"""
    return turn >= MAX_TURNS
