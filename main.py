"""
[MAIN] 游戏入口
人往高处走，水往低处流 — v2.0
Pygame主循环，两阶段回合制：地形重构 → 行动阶段
"""

from __future__ import annotations
import sys
import pygame
from config import SCREEN_WIDTH, SCREEN_HEIGHT
from enums import Difficulty, VictoryMode, ActionType, Stance, ElementType
from game_state import GameState
from renderer import Renderer
from character import get_valid_moves
from turn_loop import TurnLoop


class Game:
    """
    游戏主控制器。
    每回合两个阶段：
      Phase 1 — 地形重构（自动）
      Phase 2 — 行动阶段（玩家操作 → AI操作）
    每个角色每回合只能选择一项行动：移动/释放元素/作战/道具。
    """

    def __init__(self):
        self.game_state = GameState()
        self.renderer = Renderer()
        self.renderer.init_fonts()
        self.terrain_phase_frames = 0  # 地形阶段的显示帧计数

    def run(self):
        """运行游戏"""
        self.game_state.setup_game(
            difficulty=Difficulty.NORMAL,
            victory_mode=VictoryMode.A,
            seed=42
        )
        self._begin_new_turn()

        while self.renderer.running:
            self.renderer.tick(60)

            # ---- 地形阶段：短暂展示后自动过渡 ----
            if self.renderer.turn_phase == "terrain":
                self.terrain_phase_frames += 1
                if self.terrain_phase_frames > 45:  # ~0.75秒
                    self._enter_action_phase()
                    self.terrain_phase_frames = 0

            # ---- 处理输入（仅在行动阶段） ----
            if self.renderer.turn_phase == "action":
                action = self.renderer.handle_events(self.game_state)
                if action:
                    self._process_action(action)

                # 所有玩家角色已行动 → AI行动 + 结束回合
                if self._all_player_characters_acted() and not self.game_state.game_over:
                    self._advance_turn()

            # ---- 渲染 ----
            self.renderer.render(
                self.game_state,
                self._get_player_character()
            )

        pygame.quit()
        sys.exit()

    # ================================================================
    # 阶段管理
    # ================================================================

    def _begin_new_turn(self):
        """
        开始新回合 → Phase 1: 地形重构阶段。
        TurnLoop执行地形变化和TGC修复。
        """
        self.game_state.turn_loop.begin_turn()
        self.renderer.turn_phase = "terrain"
        self.renderer.hud.turn_phase = "terrain"
        self.terrain_phase_frames = 0
        self.renderer.clear_selection()
        self.game_state.event_log.log("--- TERRAIN CHANGE PHASE ---")

    def _enter_action_phase(self):
        """
        进入 Phase 2: 行动阶段。
        玩家和AI各角色依次选择行动。
        """
        self.renderer.turn_phase = "action"
        self.renderer.hud.turn_phase = "action"
        self.game_state.event_log.log("--- ACTION PHASE ---")
        # 自动选中第一个可用角色
        first_char = self._get_player_character()
        if first_char:
            self._auto_select_character(first_char)

    def _auto_select_character(self, character):
        """自动选中角色并显示可移动格"""
        occupied = {(ch.row, ch.col) for ch in self.game_state.characters
                    if ch.alive and ch.player != character.player}
        valid = get_valid_moves(character, self.game_state.heights, occupied)
        self.renderer.entities.selected_character_id = character.id
        self.renderer.board.selected_cell = (character.row, character.col)
        self.renderer.board.selected_target = None
        self.renderer.board.highlight_cells = valid
        self.renderer.hud.build_action_panel(character)
        self.renderer.hud.info_message = f"{character.name} — choose ONE action"

    def _advance_turn(self):
        """推进回合：AI行动 → 结束回合 → 新回合"""
        if self.game_state.game_over:
            return

        # AI自动行动
        self.renderer.turn_phase = "end"
        self.renderer.hud.turn_phase = "end"
        self.renderer.clear_selection()
        self.game_state.turn_loop.execute_ai_actions()

        # 结束回合（元素扩散/反应/胜利判定）
        winner = self.game_state.turn_loop.end_turn()
        if winner is not None:
            self.game_state.winner = winner
            self.game_state.game_over = True
            self.renderer.hud.build_action_panel(None)
            self.game_state.event_log.log(f"Game Over! Winner: {'Player' if winner == 0 else 'AI'}")
        else:
            self._begin_new_turn()

    # ================================================================
    # 操作处理
    # ================================================================

    def _process_action(self, action: dict):
        """处理来自UI的操作"""
        # 菜单操作
        if "menu_action" in action:
            menu_act = action["menu_action"]
            if menu_act == "resume":
                self.renderer.hud.show_menu = False
            elif menu_act == "quit":
                self.renderer.running = False
            elif menu_act == "restart":
                self.game_state.setup_game(
                    self.game_state.difficulty,
                    self.game_state.victory_mode,
                    seed=42
                )
                self._begin_new_turn()
            elif menu_act.startswith("new_"):
                diff_str = menu_act[4:].upper()
                diff = getattr(Difficulty, diff_str, Difficulty.NORMAL)
                self.game_state.setup_game(diff, VictoryMode.A, seed=42)
                self.renderer.hud.show_menu = False
                self._begin_new_turn()
            return

        act_type = action.get("action")
        if act_type is None:
            return

        char = self._get_player_character()
        if char is None or char.acted:
            return

        # 执行行动（通过TurnLoop统一处理）
        action_dict = self._build_action_dict(action, char)
        self.game_state.turn_loop.execute_character_action(char, action_dict)

        # 行动后清理选中状态
        self.renderer.clear_selection()

        # 如果还有未行动的玩家角色，自动选中下一个
        next_char = self._get_player_character()
        if next_char:
            self._auto_select_character(next_char)
        else:
            self.renderer.hud.build_action_panel(None)

    def _build_action_dict(self, action: dict, char) -> dict:
        """构建TurnLoop兼容的action dict"""
        return {
            "action": action.get("action"),
            "target": action.get("target"),
            "stance": action.get("stance", char.stance),
            "elem_type": action.get("elem_type", char.elem_type),
        }

    def _get_player_character(self):
        """获取当前可用的玩家角色（未行动，存活）"""
        player_chars = [ch for ch in self.game_state.characters
                        if ch.player == 0 and ch.alive and not ch.acted]
        return player_chars[0] if player_chars else None

    def _all_player_characters_acted(self) -> bool:
        """检查是否所有玩家角色都已行动"""
        player_chars = [ch for ch in self.game_state.characters
                        if ch.player == 0 and ch.alive]
        if not player_chars:
            return True
        return all(ch.acted for ch in player_chars)


# ================================================================
# Entry point
# ================================================================
if __name__ == "__main__":
    game = Game()
    game.run()
