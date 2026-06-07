"""
[PARAM] 全局参数配置
游戏 "人往高处走，水往低处流" v2.0
所有可调参数集中管理。
"""

# ============================================================
# [GRID] 棋盘参数
# ============================================================
GRID_SIZE: int = 8
CELL_HEIGHT_MIN: float = 0.0
CELL_HEIGHT_MAX: float = 100.0
INITIAL_HEIGHT_MIN: float = 20.0
INITIAL_HEIGHT_MAX: float = 80.0

# ============================================================
# [CHARACTER] 角色参数
# ============================================================
HP_DEFAULT: float = 100.0
ATK_DEFAULT: float = 20.0
DEF_DEFAULT: float = 10.0
MOVE_RANGE_DEFAULT: int = 2
VISION_DEFAULT: int = 3
ELEMENT_RELEASE_Q: float = 25.0
FALL_DAMAGE_THRESHOLD: float = 20.0  # 高度差超过此值才受伤

# ============================================================
# [ELEMENT] 元素参数
# ============================================================
DIFFUSE_ALPHA: float = 0.4          # 每回合扩散比例
CELL_ELEMENT_CAP: float = 100.0     # 单格元素上限
MINIMUM_ELEMENT: float = 0.5        # 环境稀释阈值
NUM_ELEMENT_TYPES: int = 6

# ============================================================
# [TGC] 地形梯度约束参数
# ============================================================
TGC_MAX_ITER: int = 200
VIRTUAL_HIGH: float = 101.0         # 边界虚拟高格
VIRTUAL_LOW: float = -1.0           # 边界虚拟低格

# ============================================================
# [DIFFICULTY] 难度参数
# ============================================================
DIFFICULTY_PRESETS = {
    "EASY": {
        "p_change": 0.15,
        "mu": 0.0,
        "sigma": 5.0,
        "enemy_count": 1,
        "ai_aggression": "low",
    },
    "NORMAL": {
        "p_change": 0.30,
        "mu": 2.0,
        "sigma": 8.0,
        "enemy_count": 2,
        "ai_aggression": "medium",
    },
    "HARD": {
        "p_change": 0.50,
        "mu": 0.0,
        "sigma": 15.0,
        "enemy_count": 3,
        "ai_aggression": "high",
    },
    "NIGHTMARE": {
        "p_change": 0.70,
        "mu": -3.0,
        "sigma": 12.0,
        "enemy_count": 3,
        "ai_aggression": "extreme",
        "boss": True,
    },
}

# ============================================================
# [COMBAT] 作战参数
# ============================================================
SWIFT_MULTIPLIER: float = 0.8
HEAVY_MULTIPLIER: float = 1.5
GUARD_REDUCTION: float = 0.5        # 防御时减免系数
GUARD_REFLECT_RATIO: float = 0.3    # 防御反弹比例
HEAVY_VS_GUARD_BONUS: float = 1.2   # 力击破防加成

# ============================================================
# [GAME] 游戏参数
# ============================================================
MAX_TURNS: int = 50
VICTORY_HIGH_TURNS: int = 2         # 模式A：连续停留回合数
VICTORY_HEIGHT_THRESHOLD: float = 90.0  # 模式A：最高格高度阈值
DEFAULT_VICTORY_MODE: str = "A"

# ============================================================
# [RENDER] 渲染参数
# ============================================================
SCREEN_WIDTH: int = 1024
SCREEN_HEIGHT: int = 768
TILE_WIDTH: int = 64
TILE_HEIGHT: int = 32
HEIGHT_SCALE: float = 0.3           # 高度→像素缩放

# Height颜色渐变 (0→100)
HEIGHT_COLORS = [
    (0, 0, 100),       # 0: 深蓝
    (34, 139, 34),     # 20: 翠绿
    (218, 165, 32),    # 50: 金黄
    (255, 140, 0),     # 80: 橙色
    (255, 255, 255),   # 100: 白色
]
HEIGHT_COLOR_STOPS = [0, 20, 50, 80, 100]

# 元素显示颜色
ELEMENT_COLORS = {
    "FIRE":    (255, 60, 0),
    "WATER":   (30, 100, 255),
    "WIND":    (180, 255, 180),
    "EARTH":   (139, 90, 43),
    "THUNDER": (255, 220, 0),
    "ICE":     (180, 240, 255),
}
