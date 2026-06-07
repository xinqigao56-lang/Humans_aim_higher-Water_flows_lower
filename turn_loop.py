"""
[MAIN] 回合主循环
严格时序：地形重构 → 行动 → 作战 → 扩散 → 反应 → 胜利判定
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
from models import Character, Cell
from enums import ActionType, ElementType, VictoryMode, Difficulty, ModifierType
from config import (
    GRID_SIZE, ELEMENT_RELEASE_Q, MOVE_RANGE_DEFAULT,
    DEFAULT_VICTORY_MODE, DIFFICULTY_PRESETS,
)
from terrain import perturb_heights, enforce_tgc, get_highest_cells, get_max_height
from elements import diffuse_all, add_element, ELEMENT_NAMES
from reactions import resolve_all_reactions
from character import (
    get_valid_moves, move_character, check_fall_damage,
    apply_modifier_effects,
)
from combat import resolve_combat
from ai import decide_action
from victory import check_victory, check_max_turns
from event_log import EventLog
from items import use_glider, use_element_bottle, use_terrain_anchor, use_repulsion_boots


class TurnLoop:
    """
    回合主循环控制器。

    时序（每回合）：
      1. 地形重构 → TGC修复
      2. 角色行动阶段（按高度降序）
      3. 作战结算
      4. 元素扩散 → 反应
      5. 胜利判定
    """

    def __init__(self, game_state: "GameState"):
        self.gs = game_state
        self.event_log = game_state.event_log
        self.anchored_cells: set[tuple[int, int]] = set()
        self.repulsion_characters: set[int] = set()

    def begin_turn(self):
        """
        开始新回合：地形重构 + 为所有角色准备行动。
        """
        self.gs.turn += 1
        turn = self.gs.turn
        self.event_log.log_turn_start(turn)

        # 阶段1: 地形重构
        self._phase_terrain()

        # 准备所有角色（应用修饰效果、检查跌落、重置状态）
        alive_chars = [c for c in self.gs.characters if c.alive]
        alive_chars.sort(
            key=lambda c: self.gs.heights[c.row][c.col], reverse=True
        )
        for char in alive_chars:
            char.acted = False
            r, c = char.row, char.col
            cell_mods = self.gs.modifiers[r][c]
            effects = apply_modifier_effects(char, cell_mods)
            if effects['damage'] > 0:
                char.take_damage(effects['damage'])
                self.event_log.log(
                    f"{char.name}受到熔岩伤害 -{effects['damage']:.0f}HP"
                )
            char.move_range = max(0, MOVE_RANGE_DEFAULT + effects['move_delta'])

            # 检查跌落
            fall_dmg = check_fall_damage(char, self.gs.heights)
            if fall_dmg > 0:
                self.event_log.log(
                    f"{char.name}被围困，跳跃至({char.row},{char.col})，"
                    f"坠落伤害 -{fall_dmg:.0f}HP"
                )

    def execute_character_action(self, char: Character, action: dict):
        """
        执行单个角色的行动（由外部调用，用于交互模式）。
        """
        occupied = {(c.row, c.col) for c in self.gs.characters if c.alive}
        self._execute_action(char, action, occupied)

        # 应用磁性修正
        if char.acted:
            r, c = char.row, char.col
            cell_mods = self.gs.modifiers[r][c]
            mag_effects = apply_modifier_effects(char, cell_mods)
            if mag_effects.get('damage', 0) > 0:
                char.take_damage(mag_effects['damage'])

    def execute_ai_actions(self):
        """
        执行所有AI角色的行动。
        按高度降序处理。
        """
        alive_chars = [c for c in self.gs.characters if c.alive]
        alive_chars.sort(
            key=lambda c: self.gs.heights[c.row][c.col], reverse=True
        )
        occupied = {(c.row, c.col) for c in alive_chars}

        for char in alive_chars:
            if not char.alive or char.acted:
                continue
            if char.player != 1:  # 只处理AI
                continue

            r, c = char.row, char.col
            if not char.alive:
                occupied.discard((r, c))
                continue

            self._ai_action(char, occupied)
            occupied = {(c2.row, c2.col) for c2 in self.gs.characters if c2.alive}

    def end_turn(self) -> int | None:
        """
        结束回合：元素扩散→反应→胜利判定。
        返回获胜方player_id或None。
        """
        # 阶段3: 作战清理
        self._phase_combat()

        # 阶段4: 元素扩散 → 反应
        self._phase_elements()

        # 重置角色状态
        for char in self.gs.characters:
            char.acted = False
            char.move_range = MOVE_RANGE_DEFAULT

        # 阶段5: 胜利判定
        winner = self._phase_victory()
        if winner is not None:
            self.event_log.log_victory(winner)
            return winner

        if check_max_turns(self.gs.turn):
            return -1  # 平局

        self.event_log.log_turn_end(self.gs.turn)
        return None

    def execute_turn(self) -> int | None:
        """
        执行完整一回合（headless模式：所有阶段自动化）。
        返回获胜方player_id或None。
        """
        self.begin_turn()

        # 执行所有角色的行动（headless模式：玩家也用AI）
        alive_chars = [c for c in self.gs.characters if c.alive]
        alive_chars.sort(
            key=lambda c: self.gs.heights[c.row][c.col], reverse=True
        )
        occupied = {(c.row, c.col) for c in alive_chars}

        for char in alive_chars:
            if not char.alive:
                continue
            if char.player == 0:
                self._player_action(char, occupied)
            else:
                self._ai_action(char, occupied)
            occupied = {(c2.row, c2.col) for c2 in self.gs.characters if c2.alive}

        return self.end_turn()

    def _phase_terrain(self):
        """阶段1: 地形重构 + TGC修复"""
        # 排除被地形锚保护的格子
        if self.anchored_cells:
            # 保存被保护格子的原始高度
            protected = {pos: self.gs.heights[pos[0]][pos[1]]
                        for pos in self.anchored_cells}
            changes = perturb_heights(self.gs.heights,
                                      self.gs.difficulty.value)
            # 恢复被保护的格子
            for pos, h in protected.items():
                self.gs.heights[pos[0]][pos[1]] = h
        else:
            changes = perturb_heights(self.gs.heights,
                                      self.gs.difficulty.value)

        self.event_log.log_terrain_change(changes)

        # TGC修复
        iterations = enforce_tgc(self.gs.heights)
        if iterations > 10:
            self.event_log.log(f"TGC修复完成 ({iterations}次迭代)")

        # 清理地形锚（仅持续1回合）
        self.anchored_cells.clear()

    def _phase_actions(self):
        """阶段2: 角色行动阶段"""
        # 按高度降序排列
        alive_chars = [c for c in self.gs.characters if c.alive]
        alive_chars.sort(
            key=lambda c: self.gs.heights[c.row][c.col], reverse=True
        )

        occupied = {(c.row, c.col) for c in alive_chars if c.alive}

        for char in alive_chars:
            if not char.alive:
                continue
            char.acted = False

            # 应用所在格的修饰效果
            r, c = char.row, char.col
            cell_mods = self.gs.modifiers[r][c]
            effects = apply_modifier_effects(char, cell_mods)
            if effects['damage'] > 0:
                char.take_damage(effects['damage'])
                self.event_log.log(
                    f"{char.name}受到熔岩伤害 -{effects['damage']:.0f}HP"
                )
            char.move_range = max(0, MOVE_RANGE_DEFAULT + effects['move_delta'])

            # 检查跌落
            fall_dmg = check_fall_damage(char, self.gs.heights)
            if fall_dmg > 0:
                self.event_log.log(
                    f"{char.name}被围困，跳跃至({char.row},{char.col})，"
                    f"坠落伤害 -{fall_dmg:.0f}HP"
                )

            if not char.alive:
                occupied.discard((r, c))
                continue

            if char.player == 0:
                # 玩家角色：等待输入
                self._player_action(char, occupied)
            else:
                # AI角色
                self._ai_action(char, occupied)

            # 更新占用表
            occupied = {(c2.row, c2.col) for c2 in alive_chars if c2.alive}

        # 重置所有角色的acted状态和move_range
        for char in self.gs.characters:
            char.acted = False
            char.move_range = MOVE_RANGE_DEFAULT

    def _player_action(self, char: Character,
                       occupied: set[tuple[int, int]]):
        """
        玩家角色行动 — 在交互模式下由UI触发。
        在headless模式下执行简单的自动策略。
        """
        # Headless模式：简单自动策略
        from ai import decide_action as ai_decide
        enemies = [c for c in self.gs.characters
                   if c.player != char.player and c.alive]
        action = ai_decide(char, self.gs.heights,
                          self.gs.element_grid, enemies,
                          occupied,
                          self.gs.difficulty_preset().get("ai_aggression", "medium"))
        self._execute_action(char, action, occupied)

    def _ai_action(self, char: Character,
                   occupied: set[tuple[int, int]]):
        """AI角色行动"""
        enemies = [c for c in self.gs.characters
                   if c.player != char.player and c.alive]
        action = decide_action(char, self.gs.heights,
                              self.gs.element_grid, enemies,
                              occupied,
                              self.gs.difficulty_preset().get("ai_aggression", "medium"))
        self._execute_action(char, action, occupied)

    def _execute_action(self, char: Character, action: dict,
                        occupied: set[tuple[int, int]]):
        """执行角色行动"""
        act = action["action"]

        if act == ActionType.MOVE:
            target = action["target"]
            if target:
                old_pos = (char.row, char.col)
                old_h = self.gs.heights[old_pos[0]][old_pos[1]]
                move_character(char, target, self.gs.heights)
                new_h = self.gs.heights[target[0]][target[1]]
                self.event_log.log_move(
                    char.name, old_pos, target, old_h, new_h
                )
                char.acted = True

        elif act == ActionType.RELEASE_ELEMENT:
            elem_type = action.get("elem_type", char.elem_type)
            r, c = char.row, char.col
            add_element(self.gs.element_grid, r, c, elem_type, ELEMENT_RELEASE_Q)
            self.event_log.log_element_release(
                char.name, ELEMENT_NAMES[elem_type],
                ELEMENT_RELEASE_Q, (r, c)
            )
            char.acted = True

        elif act == ActionType.COMBAT:
            # 查找同格敌方
            enemies = [e for e in self.gs.characters
                      if e.player != char.player and e.alive
                      and (e.row, e.col) == (char.row, char.col)]
            if enemies:
                target = enemies[0]
                char.stance = action.get("stance", char.stance)
                result = resolve_combat(
                    char, target,
                    self.gs.element_grid,
                    self.gs.modifiers[char.row][char.col],
                    self.event_log.entries
                )
                self.event_log.log_combat(
                    char.name, target.name,
                    result["damage_to_defender"],
                    result["stance_result"]
                )
            char.acted = True

        elif act == ActionType.USE_ITEM:
            if char.items:
                item = char.items[0]
                target = action.get("target")
                if item.item_id == "ITEM-01":
                    use_glider(char, target or (char.row, char.col))
                elif item.item_id == "ITEM-02":
                    use_element_bottle(char, self.gs.element_grid,
                                      char.elem_type)
                elif item.item_id == "ITEM-03":
                    use_terrain_anchor(char, self.anchored_cells)
                elif item.item_id == "ITEM-04":
                    use_repulsion_boots(char)
                    self.repulsion_characters.add(char.id)
                self.event_log.log(f"{char.name}使用了{item.name}")
            char.acted = True

    def _phase_combat(self):
        """阶段3: 作战结算 — 处理同格敌对角色"""
        # 回合行动阶段已即时结算作战，这里是额外的清理
        # 确保所有同格敌对角色都已结算
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                chars_at_cell = [ch for ch in self.gs.characters
                                if ch.alive and ch.row == r and ch.col == c]
                players_at_cell = set(ch.player for ch in chars_at_cell)
                if len(players_at_cell) > 1:
                    # 存在敌对角色，若尚未结算则结算
                    player_char = next((ch for ch in chars_at_cell if ch.player == 0), None)
                    ai_char = next((ch for ch in chars_at_cell if ch.player == 1), None)
                    if player_char and ai_char and not player_char.acted:
                        self.event_log.log(f"({r},{c})存在未结算作战，自动结算")
                        resolve_combat(
                            player_char, ai_char,
                            self.gs.element_grid,
                            self.gs.modifiers[r][c],
                            self.event_log.entries
                        )

    def _phase_elements(self):
        """阶段4: 元素扩散 → 反应"""
        # 处理斥力靴效果：临时提高角色所在格高度
        original_heights = None
        if self.repulsion_characters:
            original_heights = [row[:] for row in self.gs.heights]
            for char in self.gs.characters:
                if char.id in self.repulsion_characters:
                    self.gs.heights[char.row][char.col] = min(
                        100.0,
                        self.gs.heights[char.row][char.col] + 20.0
                    )
            self.repulsion_characters.clear()

        # 扩散
        diffuse_all(self.gs.element_grid, self.gs.heights)
        self.event_log.log_diffusion()

        # 恢复高度（如果被临时修改）
        if original_heights:
            for r in range(GRID_SIZE):
                for c in range(GRID_SIZE):
                    self.gs.heights[r][c] = original_heights[r][c]

        # 推进修饰计时
        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                self.gs.modifiers[r][c] = [
                    m for m in self.gs.modifiers[r][c] if not m.tick()
                ]

        # 反应
        results = resolve_all_reactions(
            self.gs.element_grid,
            self.gs.modifiers,
            self.gs.heights,
            self.event_log.entries
        )
        for res in results:
            self.event_log.log_reaction(str(res))

    def _phase_victory(self) -> int | None:
        """阶段5: 胜利判定"""
        return check_victory(
            self.gs.characters,
            self.gs.heights,
            self.gs.turn,
            self.gs.victory_mode,
            self.gs.exit_cells
        )
