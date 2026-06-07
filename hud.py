"""
[UI] HUD界面
操作面板、回合计数器、事件日志、菜单。
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
import pygame
from config import SCREEN_WIDTH, SCREEN_HEIGHT
from enums import ActionType, Stance, ElementType, Difficulty, VictoryMode
from models import Character
from elements import ELEMENT_NAMES


# 颜色常量
PANEL_BG = (30, 30, 40, 220)
BUTTON_BG = (60, 60, 80)
BUTTON_HOVER = (90, 90, 120)
BUTTON_ACTIVE = (100, 180, 100)
BUTTON_TEXT = (220, 220, 220)
TITLE_COLOR = (255, 200, 100)
TEXT_COLOR = (200, 200, 200)
DANGER_COLOR = (255, 80, 80)


class HUD:
    """
    HUD界面管理器。
    包括：操作面板（右栏）、回合信息（左上）、事件日志（底部）。
    """

    def __init__(self):
        self.font_small: pygame.font.Font | None = None
        self.font_medium: pygame.font.Font | None = None
        self.font_large: pygame.font.Font | None = None
        self.action_buttons: list[dict] = []
        self.stance_buttons: list[dict] = []
        self.element_buttons: list[dict] = []
        self.log_scroll = 0
        self.show_menu = False
        self.menu_buttons: list[dict] = []
        self.selected_action: ActionType | None = None
        self.selected_stance: Stance = Stance.SWIFT
        self.selected_element: ElementType = ElementType.FIRE
        self.hovered_button: int = -1
        self.require_stance_selection = False
        self.require_element_selection = False
        self.info_message = ""
        self.turn_phase = "action"  # "terrain" | "action" | "end"

    def init_fonts(self):
        """初始化字体（需要pygame初始化后调用）"""
        try:
            self.font_small = pygame.font.SysFont("simhei", 14)
            self.font_medium = pygame.font.SysFont("simhei", 18)
            self.font_large = pygame.font.SysFont("simhei", 24)
        except Exception:
            self.font_small = pygame.font.Font(None, 16)
            self.font_medium = pygame.font.Font(None, 20)
            self.font_large = pygame.font.Font(None, 28)

    def build_action_panel(self, character: Character | None):
        """构建操作面板按钮"""
        self.action_buttons = []
        if character is None or not character.alive:
            return

        panel_x = SCREEN_WIDTH - 200
        y = 220
        btn_w, btn_h = 180, 36

        actions = [
            (ActionType.MOVE, "移动 (M)"),
            (ActionType.RELEASE_ELEMENT, "释放元素 (E)"),
            (ActionType.COMBAT, "作战 (C)"),
            (ActionType.USE_ITEM, "使用道具 (I)"),
        ]

        for i, (act, label) in enumerate(actions):
            disabled = False
            if act == ActionType.USE_ITEM and not character.items:
                disabled = True
            self.action_buttons.append({
                "rect": pygame.Rect(panel_x + 10, y + i * (btn_h + 6), btn_w, btn_h),
                "action": act,
                "label": label,
                "disabled": disabled,
            })

        # 姿态选择
        y += len(actions) * (btn_h + 6) + 10
        self.stance_buttons = []
        stances = [
            (Stance.SWIFT, "迅击 (1)"),
            (Stance.HEAVY, "力击 (2)"),
            (Stance.GUARD, "防御 (3)"),
        ]
        for i, (st, label) in enumerate(stances):
            self.stance_buttons.append({
                "rect": pygame.Rect(panel_x + 20 + i * 60, y, 55, 30),
                "stance": st,
                "label": label,
            })

        # 元素选择（用于释放元素）
        y += 40
        self.element_buttons = []
        for i, et in enumerate(ElementType):
            row, col = i // 3, i % 3
            ex = panel_x + 10 + col * 62
            ey = y + row * 32
            self.element_buttons.append({
                "rect": pygame.Rect(ex, ey, 56, 28),
                "elem_type": et,
                "label": ELEMENT_NAMES[et],
            })

    def handle_click(self, pos: tuple[int, int]) -> dict | None:
        """
        处理HUD点击。
        返回操作dict或None。
        """
        mx, my = pos

        # 操作按钮
        for i, btn in enumerate(self.action_buttons):
            if btn["rect"].collidepoint(mx, my) and not btn.get("disabled"):
                act = btn["action"]
                if act == ActionType.COMBAT:
                    self.require_stance_selection = True
                    self.selected_action = act
                    self.info_message = "请选择姿态"
                    return None
                elif act == ActionType.RELEASE_ELEMENT:
                    self.require_element_selection = True
                    self.selected_action = act
                    self.info_message = "请选择元素类型"
                    return None
                else:
                    return {"action": act, "stance": None, "elem_type": None}

        # 姿态按钮
        for btn in self.stance_buttons:
            if btn["rect"].collidepoint(mx, my):
                self.selected_stance = btn["stance"]
                if self.require_stance_selection:
                    self.require_stance_selection = False
                    self.info_message = ""
                    return {
                        "action": self.selected_action,
                        "stance": self.selected_stance,
                        "elem_type": None,
                    }

        # 元素按钮
        for btn in self.element_buttons:
            if btn["rect"].collidepoint(mx, my):
                self.selected_element = btn["elem_type"]
                if self.require_element_selection:
                    self.require_element_selection = False
                    self.info_message = ""
                    return {
                        "action": ActionType.RELEASE_ELEMENT,
                        "stance": None,
                        "elem_type": self.selected_element,
                    }

        # 菜单按钮
        if self.show_menu:
            for btn in self.menu_buttons:
                if btn["rect"].collidepoint(mx, my):
                    return {"menu_action": btn.get("action")}

        return None

    def render(self, surface: pygame.Surface,
               turn: int, characters: list[Character],
               event_entries: list[str],
               current_character: Character | None,
               winner: int | None = None,
               game_over: bool = False):
        """
        渲染完整HUD。
        """
        if not self.font_small:
            self.init_fonts()

        # 半透明右面板背景
        panel_rect = pygame.Rect(SCREEN_WIDTH - 210, 0, 210, SCREEN_HEIGHT)
        panel_surf = pygame.Surface((panel_rect.width, panel_rect.height),
                                    pygame.SRCALPHA)
        panel_surf.fill(PANEL_BG)
        surface.blit(panel_surf, panel_rect)

        # 左上面板 — 回合信息
        self._render_turn_info(surface, turn, characters)

        # 右面板 — 操作按钮
        self._render_action_panel(surface, current_character)

        # 底部事件日志
        self._render_event_log(surface, event_entries)

        # 信息提示
        if self.info_message:
            msg = self.font_medium.render(self.info_message, True, TITLE_COLOR)
            surface.blit(msg, (SCREEN_WIDTH // 2 - 100, SCREEN_HEIGHT - 50))

        # 胜利/游戏结束
        if game_over and winner is not None:
            self._render_game_over(surface, winner)

        # 菜单
        if self.show_menu:
            self._render_menu(surface)

    def _render_turn_info(self, surface: pygame.Surface, turn: int,
                          characters: list[Character]):
        """渲染回合信息面板（含阶段指示）"""
        x, y = 10, 10

        # 回合+阶段
        phase_names = {"terrain": "TERRAIN CHANGE", "action": "ACTION", "end": "RESOLVING"}
        phase_label = phase_names.get(self.turn_phase, "")
        turn_text = self.font_large.render(f"Round {turn} [{phase_label}]", True, TITLE_COLOR)
        surface.blit(turn_text, (x, y))
        y += 30

        # 阶段说明
        phase_desc = {
            "terrain": "Tiles are shifting...",
            "action": "Choose ONE action per character",
            "end": "Elements flowing...",
        }
        desc = self.font_small.render(
            phase_desc.get(self.turn_phase, ""), True, (180, 180, 180)
        )
        surface.blit(desc, (x, y))
        y += 20

        # 角色状态
        for char in characters:
            if not char.alive:
                color = (100, 100, 100)
                status = "Dead"
            else:
                color = PLAYER_COLOR if char.player == 0 else AI_COLOR
                status = f"HP:{char.hp:.0f}"

            name = self.font_small.render(f"{char.name}", True, color)
            hp = self.font_small.render(status, True, color)

            # 背景
            bg_rect = pygame.Rect(x, y, 190, 22)
            pygame.draw.rect(surface, (20, 20, 30), bg_rect)
            pygame.draw.rect(surface, (50, 50, 60), bg_rect, 1)

            surface.blit(name, (x + 4, y + 2))
            surface.blit(hp, (x + 100, y + 2))

            # 高度信息
            from terrain import get_highest_cells, get_max_height
            h_text = self.font_small.render(
                f"@({char.row},{char.col})", True, (150, 150, 150)
            )
            surface.blit(h_text, (x + 140, y + 2))

            y += 24

        # 最高格信息
        from terrain import get_highest_cells, get_max_height
        # 需要从外部传入heights — 这里使用占位
        y += 4

    def _render_action_panel(self, surface: pygame.Surface,
                             character: Character | None):
        """渲染操作按钮面板"""
        if character is None or not character.alive:
            # 显示无可用角色
            if self.font_medium:
                txt = self.font_medium.render("No active character", True, (150, 150, 150))
                surface.blit(txt, (SCREEN_WIDTH - 200, 240))
            return

        x_offset = SCREEN_WIDTH - 200

        # 标题
        title = self.font_medium.render(f"Action: {character.name}", True, TITLE_COLOR)
        surface.blit(title, (x_offset, 190))

        # 操作按钮
        mouse_pos = pygame.mouse.get_pos()
        for btn in self.action_buttons:
            rect = btn["rect"]
            is_hover = rect.collidepoint(mouse_pos)
            color = (80, 80, 100) if btn.get("disabled") else \
                    (BUTTON_HOVER if is_hover else BUTTON_BG)
            pygame.draw.rect(surface, color, rect)
            pygame.draw.rect(surface, (100, 100, 120), rect, 1)
            label = self.font_small.render(btn["label"], True,
                                          (100, 100, 100) if btn.get("disabled")
                                          else BUTTON_TEXT)
            surface.blit(label, (rect.x + 8, rect.y + 8))

        # 姿态选择器
        stance_title = self.font_small.render("Stance:", True, TEXT_COLOR)
        surface.blit(stance_title, (x_offset, 400))
        for btn in self.stance_buttons:
            rect = btn["rect"]
            is_selected = btn["stance"] == self.selected_stance
            is_hover = rect.collidepoint(mouse_pos)
            color = BUTTON_ACTIVE if is_selected else \
                    (BUTTON_HOVER if is_hover else BUTTON_BG)
            pygame.draw.rect(surface, color, rect)
            pygame.draw.rect(surface, (100, 100, 120), rect, 1)
            label = self.font_small.render(btn["label"], True, BUTTON_TEXT)
            surface.blit(label, (rect.x + 2, rect.y + 5))

        # 元素选择器
        elem_title = self.font_small.render("Element:", True, TEXT_COLOR)
        surface.blit(elem_title, (x_offset, 440))
        for btn in self.element_buttons:
            rect = btn["rect"]
            is_selected = btn["elem_type"] == self.selected_element
            is_hover = rect.collidepoint(mouse_pos)
            color = BUTTON_ACTIVE if is_selected else \
                    (BUTTON_HOVER if is_hover else BUTTON_BG)
            pygame.draw.rect(surface, color, rect)
            pygame.draw.rect(surface, (100, 100, 120), rect, 1)
            label = self.font_small.render(btn["label"], True, BUTTON_TEXT)
            surface.blit(label, (rect.x + 4, rect.y + 4))

        # 道具信息
        if character.items:
            item_y = 490
            item_title = self.font_small.render("Items:", True, TEXT_COLOR)
            surface.blit(item_title, (x_offset, item_y))
            for item in character.items:
                item_y += 18
                item_text = self.font_small.render(
                    f"  {item.name}", True, (180, 180, 100)
                )
                surface.blit(item_text, (x_offset, item_y))

    def _render_event_log(self, surface: pygame.Surface,
                          event_entries: list[str]):
        """渲染底部事件日志"""
        log_height = 120
        log_rect = pygame.Rect(10, SCREEN_HEIGHT - log_height - 10,
                              SCREEN_WIDTH - 230, log_height)

        # 半透明背景
        log_surf = pygame.Surface((log_rect.width, log_rect.height),
                                  pygame.SRCALPHA)
        log_surf.fill((20, 20, 30, 200))
        surface.blit(log_surf, log_rect)
        pygame.draw.rect(surface, (60, 60, 80), log_rect, 1)

        # 标题
        title = self.font_small.render("Event Log", True, TITLE_COLOR)
        surface.blit(title, (log_rect.x + 4, log_rect.y + 2))

        # 显示最近的条目
        recent = event_entries[-20:]
        y = log_rect.y + 20
        for entry in reversed(recent):
            if y > log_rect.bottom - 16:
                break
            text = self.font_small.render(
                entry[:80], True, (180, 180, 180)
            )
            surface.blit(text, (log_rect.x + 8, y))
            y += 14

    def _render_game_over(self, surface: pygame.Surface, winner: int):
        """渲染游戏结束画面"""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT),
                                 pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        surface.blit(overlay, (0, 0))

        if winner == -1:
            msg = "Draw! Max turns reached."
        else:
            winner_name = "Player" if winner == 0 else "AI"
            msg = f"{winner_name} Wins!"
        text = self.font_large.render(msg, True, TITLE_COLOR)
        text_rect = text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
        surface.blit(text, text_rect)

        sub = self.font_small.render("Press R to restart, Q to quit",
                                    True, TEXT_COLOR)
        sub_rect = sub.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 40))
        surface.blit(sub, sub_rect)

    def _render_menu(self, surface: pygame.Surface):
        """渲染暂停菜单"""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT),
                                 pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        surface.blit(overlay, (0, 0))

        menu_w, menu_h = 300, 350
        menu_x = (SCREEN_WIDTH - menu_w) // 2
        menu_y = (SCREEN_HEIGHT - menu_h) // 2
        menu_rect = pygame.Rect(menu_x, menu_y, menu_w, menu_h)
        pygame.draw.rect(surface, (40, 40, 55), menu_rect)
        pygame.draw.rect(surface, (100, 100, 130), menu_rect, 2)

        title = self.font_large.render("Pause Menu", True, TITLE_COLOR)
        surface.blit(title, (menu_x + 80, menu_y + 20))

        # 菜单项
        menu_items = [
            ("Continue", "resume"),
            ("New Game (Easy)", "new_easy"),
            ("New Game (Normal)", "new_normal"),
            ("New Game (Hard)", "new_hard"),
            ("New Game (Nightmare)", "new_nightmare"),
            ("Quit", "quit"),
        ]

        self.menu_buttons = []
        mouse_pos = pygame.mouse.get_pos()
        for i, (label, action) in enumerate(menu_items):
            rect = pygame.Rect(menu_x + 40, menu_y + 70 + i * 40, 220, 32)
            is_hover = rect.collidepoint(mouse_pos)
            color = BUTTON_HOVER if is_hover else BUTTON_BG
            pygame.draw.rect(surface, color, rect)
            pygame.draw.rect(surface, (120, 120, 140), rect, 1)
            text = self.font_medium.render(label, True, BUTTON_TEXT)
            surface.blit(text, (rect.x + 40, rect.y + 6))
            self.menu_buttons.append({"rect": rect, "action": action})


# 导入颜色给turn_info使用
from entity_renderer import PLAYER_COLOR, AI_COLOR
