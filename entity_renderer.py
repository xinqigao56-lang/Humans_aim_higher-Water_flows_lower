"""
[UI] 实体渲染器
角色精灵、血条、选中高亮。
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
import pygame
from models import Character
from enums import Stance
from board_renderer import BoardRenderer


# 玩家/AI颜色
PLAYER_COLOR = (60, 140, 255)    # 蓝色
AI_COLOR = (255, 80, 80)         # 红色
PLAYER_RING = (100, 180, 255)
AI_RING = (255, 140, 140)
SELECTED_RING = (255, 255, 100)


class EntityRenderer:
    """角色和UI覆盖层渲染器"""

    def __init__(self, board_renderer: BoardRenderer):
        self.board = board_renderer
        self.selected_character_id: int | None = None

    def render_characters(self, surface: pygame.Surface,
                          characters: list[Character],
                          heights: list[list[float]],
                          font: pygame.font.Font):
        """渲染所有角色"""
        for char in characters:
            if not char.alive:
                continue
            self.draw_character(surface, char, heights, font)

    def draw_character(self, surface: pygame.Surface,
                       character: Character,
                       heights: list[list[float]],
                       font: pygame.font.Font):
        """绘制单个角色"""
        r, c = character.row, character.col
        h = heights[r][c]
        sx, sy = self.board.to_screen(r, c, h)

        # 角色主体位置（在格子中心偏上）
        cx = int(sx)
        cy = int(sy + self.board.tile_h // 2 - 10)

        # 角色颜色
        if character.player == 0:
            body_color = PLAYER_COLOR
            ring_color = PLAYER_RING
        else:
            body_color = AI_COLOR
            ring_color = AI_RING

        # 选中光环
        if character.id == self.selected_character_id:
            ring_color = SELECTED_RING
            pygame.draw.circle(surface, ring_color, (cx, cy), 14, 3)

        # 角色身体
        pygame.draw.circle(surface, body_color, (cx, cy), 10)
        pygame.draw.circle(surface, ring_color, (cx, cy), 10, 2)

        # 姿态标识
        stance_letters = {Stance.SWIFT: "S", Stance.HEAVY: "H", Stance.GUARD: "G"}
        stance_text = font.render(
            stance_letters.get(character.stance, "?"),
            True, (255, 255, 255)
        )
        stance_rect = stance_text.get_rect(center=(cx, cy))
        surface.blit(stance_text, stance_rect)

        # HP条
        self.draw_hp_bar(surface, cx, cy + 14, character)

        # 名字
        name_text = font.render(character.name, True, (255, 255, 255))
        name_rect = name_text.get_rect(center=(cx, cy - 18))
        # 阴影
        shadow = font.render(character.name, True, (0, 0, 0))
        surface.blit(shadow, (name_rect.x + 1, name_rect.y + 1))
        surface.blit(name_text, name_rect)

    def draw_hp_bar(self, surface: pygame.Surface,
                    cx: int, cy: int,
                    character: Character):
        """绘制HP条"""
        bar_width = 28
        bar_height = 4

        # 背景
        pygame.draw.rect(surface, (60, 60, 60),
                        (cx - bar_width // 2, cy, bar_width, bar_height))

        # 血量
        hp_ratio = max(0.0, character.hp / 100.0)
        if hp_ratio > 0.5:
            hp_color = (60, 220, 60)
        elif hp_ratio > 0.25:
            hp_color = (220, 220, 60)
        else:
            hp_color = (220, 60, 60)

        pygame.draw.rect(surface, hp_color,
                        (cx - bar_width // 2, cy, int(bar_width * hp_ratio), bar_height))
        pygame.draw.rect(surface, (40, 40, 40),
                        (cx - bar_width // 2, cy, bar_width, bar_height), 1)

    def get_character_at_screen(self, screen_pos: tuple[float, float],
                                characters: list[Character],
                                heights: list[list[float]]
                                ) -> Character | None:
        """根据屏幕坐标查找角色"""
        sx, sy = screen_pos
        for char in reversed(characters):
            if not char.alive:
                continue
            csx, csy = self.board.to_screen(char.row, char.col,
                                            heights[char.row][char.col])
            ccy = csy + self.board.tile_h // 2 - 10
            dist = ((sx - csx) ** 2 + (sy - ccy) ** 2) ** 0.5
            if dist <= 12:
                return char
        return None
