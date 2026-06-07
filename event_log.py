"""
[SYSTEM] 事件日志
记录每回合发生的事件，供UI展示。
游戏 "人往高处走，水往低处流" v2.0
"""


class EventLog:
    """回合事件日志 — 追加式记录"""

    def __init__(self, max_entries: int = 200):
        self.entries: list[str] = []
        self.max_entries = max_entries

    def log(self, message: str):
        """添加一条日志"""
        self.entries.append(message)
        # 保持不超过max_entries
        if len(self.entries) > self.max_entries:
            self.entries = self.entries[-self.max_entries:]

    def log_turn_start(self, turn: int):
        self.log(f"========== 第 {turn} 回合 开始 ==========")

    def log_turn_end(self, turn: int):
        self.log(f"========== 第 {turn} 回合 结束 ==========")

    def log_terrain_change(self, changes: list):
        if changes:
            self.log(f"地形变化: {len(changes)}个格子高度改变")
            for r, c, delta in changes[:5]:  # 最多显示5个
                direction = "↑" if delta > 0 else "↓"
                self.log(f"  ({r},{c}) {direction}{abs(delta):.1f}")

    def log_move(self, char_name: str, old_pos: tuple, new_pos: tuple,
                 old_h: float, new_h: float):
        self.log(f"{char_name} 移动: {old_pos}(h={old_h:.0f}) → {new_pos}(h={new_h:.0f})")

    def log_element_release(self, char_name: str, elem_name: str, amount: float, pos: tuple):
        self.log(f"{char_name} 在{pos}释放{elem_name}元素 +{amount:.0f}")

    def log_combat(self, attacker: str, defender: str, damage: float, result: str):
        self.log(f"作战: {attacker} → {defender} 伤害={damage:.0f} [{result}]")

    def log_diffusion(self):
        self.log("元素扩散阶段完成")

    def log_reaction(self, reaction_str: str):
        self.log(f"反应: {reaction_str}")

    def log_victory(self, player: int):
        winner = "玩家" if player == 0 else "AI"
        self.log(f"🏆 {winner}获胜！")

    def get_recent(self, n: int = 20) -> list[str]:
        """返回最近n条日志"""
        return self.entries[-n:]

    def clear(self):
        self.entries.clear()
