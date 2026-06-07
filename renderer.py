"""
[UI] 主渲染器
整合棋盘、实体、HUD的渲染管线。
游戏 "人往高处走，水往低处流" v2.0

交互流程（两段式）：
  1. 点击角色 → 选中角色，显示可移动绿格
  2. 点击有效目标格 → 蓝框标记目标
  3. 点击操作按钮 → 以选中的目标执行操作
"""

from __future__ import annotations
import pygame
from config import SCREEN_WIDTH, SCREEN_HEIGHT
from enums import ActionType, Stance, ElementType
from board_renderer import BoardRenderer
from entity_renderer import EntityRenderer
from hud import HUD
from game_state import GameState
from character import get_valid_moves


class Renderer:
    """
    主渲染器 — 管理所有子渲染器并协调渲染顺序。
    """

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT),
                                              pygame.RESIZABLE)
        pygame.display.set_caption("Humans Aim Higher, Water Flows Lower "
                                   "(人往高处走，水往低处流)")
        self.clock = pygame.time.Clock()
        self.running = True

        # 子渲染器
        self.board = BoardRenderer()
        self.entities = EntityRenderer(self.board)
        self.hud = HUD()

        # 字体
        self.font_small: pygame.font.Font | None = None
        self.font_medium: pygame.font.Font | None = None

        # 输入状态
        self.dragging = False
        self.drag_start = (0, 0)

        # 回合阶段: "terrain" | "action" | "end"
        self.turn_phase = "action"

    def init_fonts(self):
        """初始化字体"""
        try:
            self.font_small = pygame.font.SysFont("simhei", 14)
            self.font_medium = pygame.font.SysFont("simhei", 18)
        except Exception:
            self.font_small = pygame.font.Font(None, 16)
            self.font_medium = pygame.font.Font(None, 20)
        self.hud.init_fonts()

    def render(self, game_state: GameState,
               current_character: "Character | None" = None):
        """渲染完整帧。"""
        self.screen.fill((15, 15, 25))

        # 绘制棋盘
        self.board.render(
            self.screen, game_state.heights,
            game_state.element_grid,
            self.font_small or pygame.font.Font(None, 14)
        )

        # 绘制角色
        self.entities.render_characters(
            self.screen, game_state.characters,
            game_state.heights,
            self.font_small or pygame.font.Font(None, 14)
        )

        # 绘制HUD（含阶段指示器）
        self.hud.turn_phase = self.turn_phase
        self.hud.render(
            self.screen,
            game_state.turn,
            game_state.characters,
            game_state.event_log.entries,
            current_character,
            game_state.winner,
            game_state.game_over,
        )

        # 阶段覆盖层
        if self.turn_phase == "terrain":
            self._render_phase_banner("Terrain Changing...")

        pygame.display.flip()

    def _render_phase_banner(self, text: str):
        """渲染阶段横幅"""
        if self.font_medium:
            banner = self.font_medium.render(text, True, (255, 200, 50))
            bg = pygame.Surface((banner.get_width() + 20, banner.get_height() + 10),
                               pygame.SRCALPHA)
            bg.fill((0, 0, 0, 180))
            bx = (SCREEN_WIDTH - bg.get_width()) // 2
            by = 10
            self.screen.blit(bg, (bx, by))
            self.screen.blit(banner, (bx + 10, by + 5))

    # ================================================================
    # 事件处理
    # ================================================================

    def handle_events(self, game_state: GameState) -> dict | None:
        """处理输入事件，返回操作dict或None。"""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return None
            if event.type == pygame.KEYDOWN:
                result = self._handle_key(event, game_state)
                if result is not None:
                    return result
            if event.type == pygame.MOUSEBUTTONDOWN:
                result = self._handle_mouse_down(event, game_state)
                if result is not None:
                    return result
            if event.type == pygame.MOUSEMOTION:
                self._handle_mouse_move(event, game_state)
            if event.type == pygame.VIDEORESIZE:
                self.screen = pygame.display.set_mode(
                    (event.w, event.h), pygame.RESIZABLE
                )
        return None

    def _handle_key(self, event: pygame.event.Event,
                    game_state: GameState) -> dict | None:
        """处理键盘输入"""
        if event.key == pygame.K_ESCAPE:
            self.hud.show_menu = not self.hud.show_menu
            return None
        if self.hud.show_menu:
            return None

        # 重新开始/退出
        if event.key == pygame.K_r and game_state.game_over:
            return {"menu_action": "restart"}
        if event.key == pygame.K_q and game_state.game_over:
            self.running = False
            return None

        # 姿态快捷键 (1/2/3)
        if event.key == pygame.K_1:
            self.hud.selected_stance = Stance.SWIFT
            if self.hud.require_stance_selection:
                self.hud.require_stance_selection = False
                self.hud.info_message = ""
                return self._build_action(ActionType.COMBAT)
        if event.key == pygame.K_2:
            self.hud.selected_stance = Stance.HEAVY
            if self.hud.require_stance_selection:
                self.hud.require_stance_selection = False
                self.hud.info_message = ""
                return self._build_action(ActionType.COMBAT)
        if event.key == pygame.K_3:
            self.hud.selected_stance = Stance.GUARD
            if self.hud.require_stance_selection:
                self.hud.require_stance_selection = False
                self.hud.info_message = ""
                return self._build_action(ActionType.COMBAT)

        return None

    def _handle_mouse_down(self, event: pygame.event.Event,
                           game_state: GameState) -> dict | None:
        """处理鼠标按下 — 两段式交互"""
        pos = event.pos

        # ---- 第一步：检查HUD按钮 ----
        hud_result = self.hud.handle_click(pos)
        if hud_result:
            if "menu_action" in hud_result:
                return hud_result
            # HUD按钮返回的操作需要结合当前选中的目标
            return self._finalize_action(hud_result, game_state)

        # ---- 第二步：检查棋盘点击 ----
        cell = self.board.from_screen(pos[0], pos[1], game_state.heights)
        current = self._get_current_character(game_state)

        if cell and current:
            r, c = cell

            # 选中角色后点击有效移动格 → 标记为目标（蓝色高亮）
            if cell in self.board.highlight_cells:
                self.board.selected_target = cell
                self.hud.info_message = f"Target: ({r},{c}) — click action button"
                return None

            # 点击同格敌方角色所在格 → 标记为作战目标
            enemy = next(
                (ch for ch in game_state.characters
                 if ch.alive and ch.player != current.player
                 and ch.row == r and ch.col == c),
                None
            )
            if enemy:
                self.board.selected_target = cell
                self.hud.info_message = f"Combat target: {enemy.name} — select stance"
                return None

            # 点击其他格子 → 清除目标
            self.board.selected_target = None
            self.hud.info_message = ""

        # ---- 第三步：检查角色点击（选中角色） ----
        character = self.entities.get_character_at_screen(
            pos, game_state.characters, game_state.heights
        )
        if character and character.player == 0 and character.alive and not character.acted:
            self._select_character(character, game_state)

        return None

    def _handle_mouse_move(self, event: pygame.event.Event,
                           game_state: GameState):
        """处理鼠标移动"""
        pos = event.pos
        cell = self.board.from_screen(pos[0], pos[1], game_state.heights)
        self.board.hovered_cell = cell

    # ================================================================
    # 交互辅助
    # ================================================================

    def _select_character(self, character, game_state: GameState):
        """选中一个角色：显示可移动格"""
        self.entities.selected_character_id = character.id
        self.board.selected_target = None
        self.board.selected_cell = (character.row, character.col)

        # 计算可移动目标
        occupied = {(ch.row, ch.col) for ch in game_state.characters
                    if ch.alive and ch.player != character.player}
        valid = get_valid_moves(character, game_state.heights, occupied)
        self.board.highlight_cells = valid

        # 构建操作面板
        self.hud.build_action_panel(character)
        self.hud.info_message = f"Selected: {character.name}"

    def _finalize_action(self, hud_action: dict,
                         game_state: GameState) -> dict | None:
        """
        将HUD操作与当前选中的目标结合，生成最终操作。
        对于需要目标的动作（移动、作战），使用 selected_target。
        """
        act_type = hud_action.get("action")
        if act_type is None:
            return None

        current = self._get_current_character(game_state)
        if current is None or current.acted:
            return None

        # 移动：需要预先点击目标格
        if act_type == ActionType.MOVE:
            target = self.board.selected_target
            if target is None:
                self.hud.info_message = "Click a target cell first"
                return None
            if target not in self.board.highlight_cells:
                self.hud.info_message = "Invalid target — must be higher"
                return None
            return {
                "action": ActionType.MOVE,
                "target": target,
                "stance": None,
                "elem_type": None,
            }

        # 作战：需要同格有敌人
        if act_type == ActionType.COMBAT:
            stance = hud_action.get("stance", self.hud.selected_stance)
            return {
                "action": ActionType.COMBAT,
                "target": self.board.selected_target,
                "stance": stance,
                "elem_type": None,
            }

        # 释放元素
        if act_type == ActionType.RELEASE_ELEMENT:
            elem_type = hud_action.get("elem_type", self.hud.selected_element)
            return {
                "action": ActionType.RELEASE_ELEMENT,
                "target": None,
                "stance": None,
                "elem_type": elem_type,
            }

        # 使用道具
        if act_type == ActionType.USE_ITEM:
            return {
                "action": ActionType.USE_ITEM,
                "target": None,
                "stance": None,
                "elem_type": None,
            }

        return None

    def _build_action(self, act_type: ActionType) -> dict:
        """根据当前状态构建完整操作dict"""
        target = self.board.selected_target
        return {
            "action": act_type,
            "target": target,
            "stance": self.hud.selected_stance,
            "elem_type": self.hud.selected_element,
        }

    def _get_current_character(self, game_state: GameState
                               ) -> "Character | None":
        """获取当前待行动的角色"""
        if self.entities.selected_character_id is not None:
            char = game_state.get_character_by_id(
                self.entities.selected_character_id
            )
            if char and char.alive and not char.acted:
                return char
        # 返回第一个存活且未行动的玩家角色
        for ch in game_state.characters:
            if ch.player == 0 and ch.alive and not ch.acted:
                return ch
        return None

    def clear_selection(self):
        """清除所有选中状态"""
        self.board.highlight_cells = []
        self.board.selected_cell = None
        self.board.selected_target = None
        self.entities.selected_character_id = None
        self.hud.info_message = ""
        self.hud.require_stance_selection = False
        self.hud.require_element_selection = False

    def tick(self, fps: int = 60):
        """控制帧率"""
        self.clock.tick(fps)
