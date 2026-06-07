"""
[UI] 棋盘渲染器
等距投影(isometric) + 高度颜色梯度 + 元素覆盖层。
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
import pygame
import math
from config import (
    GRID_SIZE, SCREEN_WIDTH, SCREEN_HEIGHT,
    TILE_WIDTH, TILE_HEIGHT, HEIGHT_SCALE,
    HEIGHT_COLORS, HEIGHT_COLOR_STOPS, ELEMENT_COLORS,
    CELL_ELEMENT_CAP, MINIMUM_ELEMENT,
)
from models import Character


class BoardRenderer:
    """
    等距棋盘渲染器。

    坐标转换：
      screen_x = origin_x + (col - row) * tile_w / 2
      screen_y = origin_y + (row + col) * tile_h / 2 - height * height_scale
    """

    def __init__(self, origin_x: float = None, origin_y: float = None):
        self.origin_x = origin_x or (SCREEN_WIDTH // 2)
        self.origin_y = origin_y or 120
        self.tile_w = TILE_WIDTH
        self.tile_h = TILE_HEIGHT
        self.height_scale = HEIGHT_SCALE
        self.hovered_cell: tuple[int, int] | None = None
        self.selected_cell: tuple[int, int] | None = None
        self.highlight_cells: list[tuple[int, int]] = []  # 可移动高亮（绿色）
        self.selected_target: tuple[int, int] | None = None  # 选中的目标格（蓝色）

    def to_screen(self, row: int, col: int, height: float) -> tuple[float, float]:
        """将网格坐标转换为屏幕坐标"""
        x = self.origin_x + (col - row) * (self.tile_w / 2)
        y = self.origin_y + (row + col) * (self.tile_h / 2) - height * self.height_scale
        return x, y

    def from_screen(self, screen_x: float, screen_y: float,
                    heights: list[list[float]]) -> tuple[int, int] | None:
        """将屏幕坐标转换为网格坐标（点击检测）"""
        # 反算等距投影
        rel_x = screen_x - self.origin_x
        rel_y = screen_y - self.origin_y

        col = (rel_x / (self.tile_w / 2) + rel_y / (self.tile_h / 2)) / 2
        row = (rel_y / (self.tile_h / 2) - rel_x / (self.tile_w / 2)) / 2

        r = int(round(row))
        c = int(round(col))

        if 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE:
            return r, c
        return None

    def get_height_color(self, height: float) -> tuple[int, int, int]:
        """
        将高度映射到颜色（线性插值）。
        0=深蓝 → 20=翠绿 → 50=金黄 → 80=橙色 → 100=白色
        """
        h = max(0.0, min(100.0, height))

        # 找所在区间
        stops = HEIGHT_COLOR_STOPS
        colors = HEIGHT_COLORS

        if h <= stops[0]:
            return colors[0]
        if h >= stops[-1]:
            return colors[-1]

        for i in range(len(stops) - 1):
            if stops[i] <= h <= stops[i + 1]:
                t = (h - stops[i]) / (stops[i + 1] - stops[i])
                c1 = colors[i]
                c2 = colors[i + 1]
                return (
                    int(c1[0] + t * (c2[0] - c1[0])),
                    int(c1[1] + t * (c2[1] - c1[1])),
                    int(c1[2] + t * (c2[2] - c1[2])),
                )

        return colors[-1]

    def get_element_tint(self, row: int, col: int,
                         element_grid: list[list[list[float]]]
                         ) -> tuple[int, int, int] | None:
        """
        获取格子的元素染色。
        返回主导元素的颜色（若元素量≥阈值），否则返回None。
        颜色强度与元素量成正比。
        """
        from elements import ELEMENT_NAMES
        best_et = -1
        best_amt = 0.0
        for et in range(6):
            amt = element_grid[row][col][et]
            if amt > best_amt:
                best_amt = amt
                best_et = et

        if best_et < 0 or best_amt < MINIMUM_ELEMENT:
            return None

        ename = ELEMENT_NAMES[best_et]
        base_color = ELEMENT_COLORS.get(ename, (200, 200, 200))
        # 强度：元素越多颜色越浓（0.15~0.85）
        intensity = 0.15 + 0.7 * min(best_amt / CELL_ELEMENT_CAP, 1.0)
        return (
            int(base_color[0] * intensity),
            int(base_color[1] * intensity),
            int(base_color[2] * intensity),
        )

    def draw_tile(self, surface: pygame.Surface, row: int, col: int,
                  height: float, tint: tuple[int, int, int] | None = None):
        """绘制单个等距菱形格，可选元素染色叠加"""
        sx, sy = self.to_screen(row, col, height)
        base_color = self.get_height_color(height)

        # 菱形四个顶点
        half_w = self.tile_w / 2
        half_h = self.tile_h / 2
        points = [
            (sx, sy),                    # 顶部
            (sx + half_w, sy + half_h),  # 右侧
            (sx, sy + self.tile_h),      # 底部
            (sx - half_w, sy + half_h),  # 左侧
        ]

        # 如果有元素，与元素颜色混合
        if tint:
            final_color = (
                min(255, base_color[0] + tint[0]),
                min(255, base_color[1] + tint[1]),
                min(255, base_color[2] + tint[2]),
            )
        else:
            final_color = base_color

        pygame.draw.polygon(surface, final_color, points)
        pygame.draw.polygon(surface, (80, 80, 80), points, 1)  # 边框

    def draw_height_text(self, surface: pygame.Surface, row: int, col: int,
                         height: float, font: pygame.font.Font):
        """在格子上绘制高度数值"""
        sx, sy = self.to_screen(row, col, height)
        text = font.render(f"{int(height)}", True, (255, 255, 255))
        text_rect = text.get_rect(center=(sx, sy + self.tile_h // 2 - 8))
        # 黑色阴影
        shadow = font.render(f"{int(height)}", True, (0, 0, 0))
        shadow_rect = shadow.get_rect(center=(sx + 1, sy + self.tile_h // 2 - 7))
        surface.blit(shadow, shadow_rect)
        surface.blit(text, text_rect)

    def draw_highlight(self, surface: pygame.Surface, row: int, col: int,
                       height: float, color: tuple[int, int, int],
                       alpha: int = 100):
        """绘制高亮覆盖层"""
        sx, sy = self.to_screen(row, col, height)
        half_w = self.tile_w / 2
        half_h = self.tile_h / 2
        points = [
            (sx, sy),
            (sx + half_w, sy + half_h),
            (sx, sy + self.tile_h),
            (sx - half_w, sy + half_h),
        ]

        # 创建半透明表面
        overlay = pygame.Surface((self.tile_w + 4, self.tile_h + 4),
                                 pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 0))
        local_points = [(x - sx + self.tile_w // 2 + 2, y - sy + 2) for x, y in points]
        pygame.draw.polygon(overlay, (*color, alpha), local_points)
        surface.blit(overlay, (sx - self.tile_w // 2 - 2, sy - 2))

    def render(self, surface: pygame.Surface,
               heights: list[list[float]],
               element_grid: list[list[list[float]]],
               font: pygame.font.Font):
        """
        完整渲染棋盘。
        按从后到前的顺序绘制（按行序遍历即可，因为等距投影中行号越小越靠后）。
        """
        # 绘制格子（从后到前：逐行），元素以整格染色呈现
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                h = heights[r][c]
                tint = self.get_element_tint(r, c, element_grid)
                self.draw_tile(surface, r, c, h, tint)

        # 绘制高度文本（独立循环以放在最上层）
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                h = heights[r][c]
                self.draw_height_text(surface, r, c, h, font)

        # 绘制可移动高亮
        for r, c in self.highlight_cells:
            h = heights[r][c]
            self.draw_highlight(surface, r, c, h, (100, 255, 100), 80)

        # 绘制选中格高亮
        if self.selected_cell:
            r, c = self.selected_cell
            h = heights[r][c]
            self.draw_highlight(surface, r, c, h, (255, 255, 100), 120)

        # 绘制悬停格高亮
        if self.hovered_cell:
            r, c = self.hovered_cell
            h = heights[r][c]
            self.draw_highlight(surface, r, c, h, (200, 200, 255), 60)

        # 绘制已选目标格高亮（蓝色脉冲色）
        if self.selected_target:
            r, c = self.selected_target
            h = heights[r][c]
            self.draw_highlight(surface, r, c, h, (100, 180, 255), 150)

    def get_cell_bounds(self, row: int, col: int,
                        height: float) -> pygame.Rect:
        """获取格子在屏幕上的包围矩形（用于碰撞检测）"""
        sx, sy = self.to_screen(row, col, height)
        return pygame.Rect(
            sx - self.tile_w // 2, sy - 2,
            self.tile_w, self.tile_h + 4
        )
