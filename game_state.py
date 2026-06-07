"""
[STATE] 游戏状态管理器
顶层状态机，持有所有子状态。
游戏 "人往高处走，水往低处流" v2.0
"""

from __future__ import annotations
from dataclasses import dataclass, field
from models import Character, Modifier
from enums import ElementType, Difficulty, VictoryMode, Stance
from config import (
    GRID_SIZE, HP_DEFAULT, ATK_DEFAULT, DEF_DEFAULT,
    MOVE_RANGE_DEFAULT, DIFFICULTY_PRESETS, DEFAULT_VICTORY_MODE,
)
from terrain import generate_initial_heights
from elements import create_element_grid
from event_log import EventLog
from turn_loop import TurnLoop


@dataclass
class GameState:
    """
    顶层游戏状态。

    持有：
    - heights[8][8]: 地形高度
    - element_grid[8][8][6]: 元素量
    - modifiers[8][8]: 格子持续状态列表
    - characters: 角色列表
    - turn: 当前回合数
    - 其他游戏配置
    """
    heights: list[list[float]] = field(default_factory=generate_initial_heights)
    element_grid: list[list[list[float]]] = field(default_factory=create_element_grid)
    modifiers: list[list[list[Modifier]]] = field(default_factory=lambda: [
        [[] for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)
    ])
    characters: list[Character] = field(default_factory=list)
    turn: int = 0
    difficulty: Difficulty = Difficulty.NORMAL
    victory_mode: VictoryMode = VictoryMode.A
    exit_cells: list[tuple[int, int]] = field(default_factory=list)
    event_log: EventLog = field(default_factory=EventLog)
    turn_loop: TurnLoop | None = None
    winner: int | None = None
    game_over: bool = False
    phase: str = "idle"

    def __post_init__(self):
        if self.turn_loop is None:
            self.turn_loop = TurnLoop(self)

    def difficulty_preset(self) -> dict:
        """返回当前难度预设"""
        return DIFFICULTY_PRESETS[self.difficulty.value]

    def setup_game(self, difficulty: Difficulty = Difficulty.NORMAL,
                   victory_mode: VictoryMode = VictoryMode.A,
                   seed: int | None = None):
        """
        初始化游戏：
        - 生成地形
        - 创建角色
        - 设置难度
        """
        import random
        rng = random.Random(seed)

        self.difficulty = difficulty
        self.victory_mode = victory_mode
        self.turn = 0
        self.winner = None
        self.game_over = False
        self.phase = "idle"

        # 生成地形
        self.heights = generate_initial_heights(seed)
        self.element_grid = create_element_grid()
        self.modifiers = [[[] for _ in range(GRID_SIZE)] for _ in range(GRID_SIZE)]
        self.event_log.clear()

        # 创建角色
        self.characters = []
        preset = self.difficulty_preset()
        enemy_count = preset["enemy_count"]

        # 玩家角色（1个）
        player = Character(
            id=0,
            name="玩家",
            player=0,
            row=rng.randint(0, GRID_SIZE - 1),
            col=rng.randint(0, GRID_SIZE - 1),
            hp=HP_DEFAULT,
            atk=ATK_DEFAULT,
            defense=DEF_DEFAULT,
            elem_type=rng.choice(list(ElementType)),
            move_range=MOVE_RANGE_DEFAULT,
            stance=Stance.SWIFT,
        )
        self.characters.append(player)

        # AI角色
        for i in range(enemy_count):
            # 确保不与已有角色重叠
            for _ in range(100):
                er = rng.randint(0, GRID_SIZE - 1)
                ec = rng.randint(0, GRID_SIZE - 1)
                occupied = {(c.row, c.col) for c in self.characters}
                if (er, ec) not in occupied:
                    break

            enemy = Character(
                id=i + 1,
                name=f"敌人{i+1}",
                player=1,
                row=er,
                col=ec,
                hp=HP_DEFAULT,
                atk=ATK_DEFAULT,
                defense=DEF_DEFAULT,
                elem_type=rng.choice(list(ElementType)),
                move_range=MOVE_RANGE_DEFAULT,
                stance=Stance.HEAVY,
            )
            self.characters.append(enemy)

        # Boss（噩梦难度）
        if preset.get("boss", False):
            for _ in range(100):
                br = rng.randint(0, GRID_SIZE - 1)
                bc = rng.randint(0, GRID_SIZE - 1)
                occupied = {(c.row, c.col) for c in self.characters}
                if (br, bc) not in occupied:
                    break
            boss = Character(
                id=enemy_count + 1,
                name="Boss",
                player=1,
                row=br,
                col=bc,
                hp=HP_DEFAULT * 1.5,
                atk=ATK_DEFAULT * 1.5,
                defense=DEF_DEFAULT * 1.3,
                elem_type=ElementType.THUNDER,
                move_range=MOVE_RANGE_DEFAULT + 1,
                stance=Stance.HEAVY,
            )
            self.characters.append(boss)

        # 设置出口（模式C用）
        self.exit_cells = [
            (0, 0), (0, GRID_SIZE - 1),
            (GRID_SIZE - 1, 0), (GRID_SIZE - 1, GRID_SIZE - 1)
        ]

        self.event_log.log(f"游戏初始化完成：难度={difficulty.value}，"
                          f"敌人数量={enemy_count}")

    def next_turn(self) -> int | None:
        """
        执行下一回合。
        返回获胜方player_id（-1=平局），否则None。
        """
        if self.game_over:
            return self.winner
        if self.turn_loop is None:
            self.turn_loop = TurnLoop(self)
        winner = self.turn_loop.execute_turn()
        if winner is not None:
            self.winner = winner
            self.game_over = True
            self.phase = "victory"
        return winner

    def get_cell_characters(self, r: int, c: int) -> list[Character]:
        """获取指定格子的所有角色"""
        return [ch for ch in self.characters
                if ch.alive and ch.row == r and ch.col == c]

    def get_alive_characters(self, player: int | None = None) -> list[Character]:
        """获取存活角色列表，可选按player过滤"""
        chars = [ch for ch in self.characters if ch.alive]
        if player is not None:
            chars = [ch for ch in chars if ch.player == player]
        return chars

    def get_character_by_id(self, char_id: int) -> Character | None:
        """根据ID查找角色"""
        for ch in self.characters:
            if ch.id == char_id:
                return ch
        return None


# ================================================================
# Headless test
# ================================================================
if __name__ == "__main__":
    print("=" * 60)
    print("人往高处走，水往低处流 — Headless 模拟测试")
    print("=" * 60)

    gs = GameState()
    gs.setup_game(difficulty=Difficulty.NORMAL, victory_mode=VictoryMode.A, seed=42)

    print(f"\n初始地形最高格: {max(max(row) for row in gs.heights):.1f}")
    print(f"角色数量: {len(gs.characters)}")
    for ch in gs.characters:
        print(f"  {ch.name}(ID={ch.id}) @ ({ch.row},{ch.col}) "
              f"HP={ch.hp:.0f} ATK={ch.atk:.0f} 元素={ch.elem_type.name}")

    # 模拟10回合
    for turn_num in range(1, 11):
        print(f"\n--- 回合 {turn_num} ---")
        winner = gs.next_turn()
        if winner is not None:
            if winner == -1:
                print("游戏结束：平局（达到最大回合数）")
            else:
                winner_name = "玩家" if winner == 0 else "AI"
                print(f"游戏结束：{winner_name}获胜！")
            break

    if not gs.game_over:
        print("\n10回合模拟完成，游戏未结束。")
        for ch in gs.characters:
            status = "存活" if ch.alive else "阵亡"
            print(f"  {ch.name} @ ({ch.row},{ch.col}) HP={ch.hp:.0f} {status}")

    # 验证TGC
    from terrain import validate_tgc
    ok, issues = validate_tgc(gs.heights)
    print(f"\nTGC验证: {'通过' if ok else '失败'} ({len(issues)}个问题)")
    for issue in issues[:5]:
        print(f"  {issue}")

    # 显示最近事件
    print("\n最近事件:")
    for entry in gs.event_log.get_recent(10):
        print(f"  {entry}")
