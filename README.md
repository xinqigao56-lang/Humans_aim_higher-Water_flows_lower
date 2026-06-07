# 人往高处走，水往低处流 (Humans Aim Higher, Water Flows Lower)

> **v2.0** — 回合制战术策略游戏 (TBS) · 8×8 方格 · 10–15分钟/局

---

## 目录

1. [游戏概述](#1-游戏概述)
2. [项目架构](#2-项目架构)
3. [回合主循环](#3-回合主循环)
4. [地形系统与 TGC 算法](#4-地形系统与-tgc-算法)
5. [角色行动系统](#5-角色行动系统)
6. [元素扩散算法](#6-元素扩散算法)
7. [元素反应系统](#7-元素反应系统)
8. [作战系统](#8-作战系统)
9. [AI 决策算法](#9-ai-决策算法)
10. [道具系统](#10-道具系统)
11. [胜利条件](#11-胜利条件)
12. [难度等级](#12-难度等级)
13. [渲染系统](#13-渲染系统)
14. [运行方法](#14-运行方法)

---

## 1. 游戏概述

### 核心双机制

| 机制 | 规则 | 对应名称 |
|------|------|----------|
| **人往高处走** | 角色只能移动到高度**严格更高**的相邻格子 | 角色移动约束 |
| **水往低处流** | 元素每回合按比例向高度**严格更低**的格子扩散 | 元素扩散约束 |

### 基本参数

| 参数 | 值 |
|------|-----|
| 棋盘 | 8 × 8 方格 |
| 元素类型 | 火 FIRE / 水 WATER / 风 WIND / 土 EARTH / 雷 THUNDER / 冰 ICE |
| 角色 HP | 100（默认） |
| 角色 ATK | 20（默认） |
| 角色 DEF | 10（默认） |
| 移动范围 | 相邻 1 格（八方向） |
| 单格元素上限 | 100 |
| 元素扩散比例 α | 0.4（每回合40%流出） |
| 最高回合数 | 50 |

### 胜利模式

| 模式 | 条件 |
|------|------|
| **A — 占领制高点**（默认） | 任一角色连续 2 回合停留在全场最高格（高度 ≥ 90），且该格无敌方角色 |
| **B — 歼灭** | 敌方所有角色 HP 归零 |
| **C — 逃亡**（PvE） | 玩家角色在限定回合内抵达地图边缘出口格 |

---

## 2. 项目架构

```
humans_aim_higher/
├── main.py              # 游戏入口，Pygame 主循环
├── config.py            # 全局参数常量
├── enums.py             # 枚举类型（ElementType, Stance, ActionType 等）
├── models.py            # 数据类（Cell, Character, Item, Modifier）
├── geometry.py          # 八方向邻居、距离、边界工具
│
├── terrain.py           # [ALGO-TGC] 地形生成 + 高度扰动 + 梯度约束修复
├── elements.py          # [ALGO-DIFF] 元素存储 + 扩散算法
├── reactions.py         # [ALGO-REACT] 6种元素反应（优先级链）
├── character.py         # 角色移动验证 + 跌落惩罚 + 状态效果
├── combat.py            # 石头剪刀布作战 + 元素加成
├── items.py             # 4种道具定义
├── ai.py                # AI 决策系统
│
├── turn_loop.py         # 回合编排器（5阶段时序）
├── game_state.py        # 顶层状态机
├── victory.py           # 胜利条件判定
├── event_log.py         # 事件日志
│
├── renderer.py          # 主渲染器 + 输入处理
├── board_renderer.py    # 等距棋盘 + 高度颜色 + 元素染色
├── entity_renderer.py   # 角色精灵 + HP条
└── hud.py               # 操作面板 + 阶段指示 + 菜单
```

---

## 3. 回合主循环

### 时序图

```
┌──────────────────────────────────────────────────────────┐
│ TURN N                                                   │
│                                                          │
│   Phase 1: TERRAIN CHANGE（地形重构阶段，约0.75秒展示）   │
│   ├── perturb_heights()   — 随机扰动格子高度              │
│   └── enforce_tgc()       — 梯度约束修复                  │
│                                                          │
│   Phase 2: ACTION（行动阶段）                             │
│   ├── 按高度降序排列角色                                  │
│   ├── 应用格子修饰效果（MAGMA伤害、FROZEN移动惩罚）       │
│   ├── 检查跌落惩罚                                        │
│   ├── 玩家角色：通过 UI 选择操作（详见 §5）               │
│   └── AI 角色：自动决策（详见 §9）                        │
│                                                          │
│   Phase 3: COMBAT CLEANUP（作战清理）                     │
│   └── 确保同格敌对角色已完成战斗结算                      │
│                                                          │
│   Phase 4: ELEMENT FLOW（元素流转）                       │
│   ├── diffuse_all()       — 元素扩散（详见 §6）           │
│   ├── 推进格子修饰计时器                                  │
│   └── resolve_all_reactions() — 元素反应（详见 §7）       │
│                                                          │
│   Phase 5: VICTORY CHECK（胜利判定）                      │
│   └── 3种胜利模式检查（详见 §11）                         │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

### 玩家交互流程（两段式）

```
点击角色 → 显示绿色可移动格子
点击目标格 → 蓝色高亮标记
点击操作按钮 → 执行移动/作战/释放元素/道具
```

每个角色每回合只能选择**一项**操作，执行后自动切换到下一个未行动角色。

---

## 4. 地形系统与 TGC 算法

### 4.1 初始地形生成

```
Algorithm: generate_initial_heights(seed)
  for each cell (r,c) in 8×8:
    heights[r][c] ← Uniform(20, 80)
  enforce_tgc(heights)  // 强制梯度约束
  return heights
```

### 4.2 每回合高度扰动

```
Algorithm: perturb_heights(heights, difficulty)
  preset ← DIFFICULTY_PRESETS[difficulty]
  for each cell (r,c):
    if random() < preset.p_change:
      delta ← Gaussian(preset.μ, preset.σ²)
      heights[r][c] ← clamp(heights[r][c] + delta, 0, 100)
```

难度参数见[§12 难度等级](#12-难度等级)。

### 4.3 [ALGO-TGC] 地形梯度约束修复 — 核心算法

**约束**：每个格子必须存在至少 1 个高度**严格更高**的邻居和至少 1 个高度**严格更低**的邻居。

**虚拟边界**：棋盘边缘的"外部"邻居视为：
- 虚拟高格 = 101（保证边缘格必有更高邻居）
- 虚拟低格 = -1（保证边缘格必有更低邻居）

**算法**：混合法（距离分层 + 迭代修补），500/500 随机种子测试通过。

```
Algorithm: enforce_tgc(heights)

  Step 1 — 计算 Chebyshev 距离
    for each cell (r,c):
      dist[r][c] = min(r, c, 7-r, 7-c)  // 到最近边缘的步数

  Step 2 — 按距离分层分配（重叠区间）
    距离层及对应高度区间:
      d=0 (边缘, 28格): [5,  96]   ← 虚拟 HIGH/LOW 兜底
      d=1 (20格):       [20, 80]   ← 上覆 d=0，下覆 d=2
      d=2 (12格):       [40, 90]   ← 上覆 d=1，下覆 d=3
      d=3 (中心 4格):   [55, 95]   ← 上覆 d=2

    区间重叠确保相邻层格子自然形成高低梯度:
      例如 d=2 格 (40-90) 与 d=3 格 (55-95) 重叠，
      因此 d=2 高端格 (85) > d=3 低端格 (60)，天然满足约束

    分配方式：保留原始高度的相对顺序
      ratio = (old_h - 0) / (100 - 0)
      new_h = band_lo + ratio × (band_hi - band_lo)

  Step 3 — 添加噪声（±0.2）打破相等高度

  Step 4 — 迭代修补（双缓冲）
    for iteration ← 1 to 200:
      new_heights ← copy(heights)  // 双缓冲：基于旧状态计算
      fixed_any ← false

      for each cell (r,c):
        max_nbr, min_nbr, has_higher, has_lower ← 分析邻居
        if not has_higher:
          new_heights[r][c] ← max_nbr - random(0.5, 2.0)  // 降到最高邻居之下
          fixed_any ← true
        elif not has_lower:
          new_heights[r][c] ← min_nbr + random(0.5, 2.0)  // 升到最低邻居之上
          fixed_any ← true

      heights ← new_heights
      if not fixed_any: break  // 收敛
```

**为什么双缓冲必要**：若直接修改 `heights`，修复格子 A 会影响格子 B 的邻居判断，导致修复方向错误或振荡。双缓冲确保所有修复基于同一轮快照。

**为什么随机步长**：步长 0.5~2.0 的随机化防止了确定性的"乒乓振荡"（格子 A 降 1→B 升 1→A 降 1→…）。

---

## 5. 角色行动系统

### 5.1 移动规则（人往高处走）

```
Algorithm: get_valid_moves(character, heights, occupied)
  valid ← []
  for each of the 8 neighboring cells (nr,nc):
    if out of bounds: continue
    if heights[nr][nc] ≤ heights[current]: continue  // 必须严格更高
    if (nr,nc) occupied by enemy: continue
    valid.append((nr,nc))
  return valid  // 仅相邻1格
```

**跌落惩罚**：若回合开始时角色周围八格均无更高格可去，强制跳跃至视野内（切比雪夫距离 ≤ 3）最高格，承受 `max(0, 高度差 - 20)` 坠落伤害。

### 5.2 每回合可选操作（4选1）

| 操作 | 说明 | 消耗 |
|------|------|------|
| **移动** (MOVE) | 移至相邻更高格 | 1 移动力 |
| **释放元素** (RELEASE_ELEMENT) | 向当前格注入 25 点自身亲和元素 | 无 |
| **作战** (COMBAT) | 与同格敌方进入战斗（详见 §8） | 无 |
| **使用道具** (USE_ITEM) | 消耗背包中一个道具（详见 §10） | 消耗道具 |

### 5.3 格子修饰效果

角色在每回合开始时受所在格持续状态影响：

| 修饰 | 来源 | 效果 |
|------|------|------|
| STEAM（蒸汽） | FIRE+WATER 均衡反应 | 视野 -1 |
| MAGMA（熔岩） | EARTH ≥ 2× FIRE 反应 | 每回合对停留角色造成 10 点真实伤害 |
| CONDUCTIVE（导电） | WATER+THUNDER 均衡反应 | 迅击伤害 +20% |
| FROZEN（冻结） | ICE ≥ 2× WATER 反应 | 移动力 -1 |

---

## 6. 元素扩散算法

### [ALGO-DIFF] — 双缓冲高度比例扩散

```
Algorithm: diffuse_all(element_grid, heights)
  α ← 0.4  // 每回合扩散比例
  delta[r][c][et] ← 0  // 初始化双缓冲

  for each element type et:
    for each cell (r,c):
      amount ← grid[r][c][et]
      if amount < 0.5: continue  // 低于阈值不扩散

      // 找出所有严格更低的邻居
      lower_nbrs ← []
      total_diff ← 0
      for each neighbor (nr,nc):
        if heights[nr][nc] < heights[r][c]:
          diff ← heights[r][c] - heights[nr][nc]
          lower_nbrs.append((nr,nc, diff))
          total_diff += diff

      if no lower neighbors: continue

      // 流出量
      outflow ← α × amount
      outflow ← min(outflow, amount - 0.5)  // 至少保留阈值

      // 按高度差比例分配（坡度越大→流越多）
      for each (nr,nc,diff) in lower_nbrs:
        proportion ← diff / total_diff
        incoming ← outflow × proportion
        incoming ← min(incoming, 100 - grid[nr][nc][et])  // 不超上限
        delta[r][c][et] -= incoming
        delta[nr][nc][et] += incoming

  // 一次性应用所有变化（双缓冲核心）
  for each (r,c,et):
    grid[r][c][et] ← clamp(grid[r][c][et] + delta[r][c][et], 0, 100)
```

**守恒性**：每种元素类型各自总量守恒（浮点误差 < ±0.01）。双缓冲确保扩散结果与遍历顺序无关。

---

## 7. 元素反应系统

### [ALGO-REACT] — 优先级链 + 量比判定

6 种元素反应按固定优先级依次结算。同一格子上每种元素每回合最多参与 1 次反应。

```
优先级链（数字越小越优先）:
  1. FIRE + WATER    → 熄灭/蒸发/蒸汽
  2. EARTH + FIRE    → 熔岩/烧结
  3. WATER + THUNDER → 感电传导/电解
  4. WATER + ICE     → 冻结/寒潮
  5. WIND + THUNDER  → 雷暴扩散/充能
  6. FIRE + WIND     → 烈焰扩散/助燃
```

**量比判定**：设元素 A 和 B 共存于格，ratio = amount(A) / amount(B)

| 条件 | 判定 |
|------|------|
| ratio ≥ 2 | A 主导 (Dominant) |
| ratio ≤ 0.5 | B 主导 (Dominant) |
| 0.5 < ratio < 2 | 均衡 (Balanced) |

### 各反应详情

#### REACTION-1: FIRE + WATER

| 条件 | 火结果 | 水结果 | 额外效果 |
|------|--------|--------|----------|
| 水 ≥ 2×火 | 0 | Water − Fire | **熄灭**：该格所有火元素清除 |
| 火 ≥ 2×水 | Fire − Water×0.5 | 0 | **蒸发**：水元素清除，火势减弱 |
| 均衡 | Fire×0.5 | Water×0.5 | **蒸汽**：生成 STEAM 修饰（视野-1） |

#### REACTION-2: EARTH + FIRE

| 条件 | 土结果 | 火结果 | 额外效果 |
|------|--------|--------|----------|
| 土 ≥ 2×火 | 0 | 保留 | **熔岩**：生成 MAGMA 修饰（2回合，每回合10真伤） |
| 其他 | Earth×0.6 | Fire×0.6 | **烧结**：该格高度永久 +5 |

#### REACTION-3: WATER + THUNDER

| 条件 | 水结果 | 雷结果 | 额外效果 |
|------|--------|--------|----------|
| 雷 ≥ 2×水 | 0 | Thunder − Water | **感电传导**：同格及相邻格所有角色受雷伤（战斗中结算） |
| 均衡 | Water×0.7 | Thunder×0.7 | **电解**：生成 CONDUCTIVE 修饰（迅击+20%） |

#### REACTION-4: WATER + ICE

| 条件 | 水结果 | 冰结果 | 额外效果 |
|------|--------|--------|----------|
| 冰 ≥ 2×水 | 0 | Ice×1.5 | **冻结**：生成 FROZEN 修饰（移动力-1） |
| 均衡 | Water×0.7 | Ice×0.7 | **寒潮**：本格及相邻格角色下回合 ATK−10% |

#### REACTION-5: WIND + THUNDER

| 条件 | 风结果 | 雷结果 | 额外效果 |
|------|--------|--------|----------|
| 雷 ≥ 2×风 | 0 | Thunder×1.3 | **雷暴扩散**：向随机3个更低格投射 Thunder×0.1 |
| 均衡 | Wind×0.5 | Thunder×0.5 | **充能**：下回合首个在此格释放元素的角色释放量+10 |

#### REACTION-6: FIRE + WIND

| 条件 | 火结果 | 风结果 | 额外效果 |
|------|--------|--------|----------|
| 火 ≥ 2×风 | Fire×1.2 | 0 | **烈焰扩散**：火元素向4个随机邻格强制蔓延（无视高度差） |
| 均衡 | Fire×1.1 | 0 | **助燃**：火元素×1.1，风清除 |

### 反应后清理
- 反应后若某元素量 < 0.5，移除该元素
- 反应造成的地形变化（烧结 +5）在下一回合地形重构前生效

---

## 8. 作战系统

### 8.1 石头剪刀布克制

| 姿态 | 倍率 | 克制 | 被克制 |
|------|------|------|--------|
| **迅击** (Swift) | 0.8× | 力击 | 防御 |
| **力击** (Heavy) | 1.5× | 防御 | 迅击 |
| **防御** (Guard) | 减免 0.5 | 迅击 | 力击 |

**克制结算**：

| 攻→守 | 结果 |
|-------|------|
| 迅击 → 力击 | 迅击方先命中，力击方系数降至 0.5 |
| 迅击 → 防御 | 防御方减免，反弹 ATK×0.3 伤害 |
| 力击 → 防御 | 破防，全额伤害 × 1.2 |
| 防御 → 迅击 | 防御成功阻挡 |
| 防御 → 力击 | 力击破防，防御系数降至 0.4 |

### 8.2 元素战场加成

| 元素 | 条件 | 效果 |
|------|------|------|
| **火** FIRE ≥ 10 | 攻击方用力击 | 伤害 + fire_amount × 0.2 |
| **水** WATER ≥ 10 | 攻击方用迅击 | 伤害 + water_amount × 0.15；双方恢复 water_amount × 0.1 |
| **雷** THUNDER ≥ 10 | 攻击方用迅击，30%概率 | 触发二次伤害（双倍） |
| **土** EARTH ≥ 10 | 防御方用防御 | 护盾 = earth_amount × 0.3 |
| **冰** ICE ≥ 10 | 任意 | 下回合移动力 -1 |
| **风** WIND ≥ 10 | 攻击方用迅击 | 倍率 + 0.2 |

### 8.3 伤害公式

```
final_damage = max(1,  base_damage + element_bonus − element_penalty
                      − defender.DEF × guard_coefficient)

where:
  base_damage = attacker.ATK × stance_multiplier × (1 + wind_bonus + conductive_bonus)
  guard_coefficient = 0.5 (if defender stance = GUARD) else 1.0
```

---

## 9. AI 决策算法

### 贪心优先策略

```
Algorithm: decide_action(character, heights, elements, enemies, occupied, aggression)

  // Priority 1: 同格有敌人 → 作战
  if any enemy at same cell:
    stance ← choose_stance(elements_at_cell, aggression)
    return {action: COMBAT, stance: stance}

  // Priority 2: 有道具 → 概率性使用（15%概率，滑翔翼额外50%概率）
  if has_items and random() < 0.15:
    return {action: USE_ITEM}

  // Priority 3: 有可移动的更高邻格 → 移动
  valid_moves ← get_valid_moves()
  if valid_moves not empty:
    sort valid_moves by height DESC
    if aggression ∈ {high, extreme} and enemy within 1 step of a valid move:
      target ← that move  // 侵略性高时优先靠近敌人
    else:
      target ← highest valid move  // 否则去最高的可达格
    return {action: MOVE, target: target}

  // Priority 4: 无路可走 → 释放自身亲和元素
  return {action: RELEASE_ELEMENT, elem_type: character.elem_type}
```

### 姿态选择算法

```
Algorithm: choose_stance(elements_at_cell, aggression)
  // 元素驱动的选择
  if FIRE present in cell → HEAVY  (火助力击)
  if WATER present in cell → SWIFT (水助迅击)
  if EARTH present in cell → GUARD (土助防御)

  // 基于侵略性的随机加权选择
  if aggression = "high" or "extreme":
    return weighted_random([HEAVY:67%, SWIFT:33%])  // 偏向进攻
  if aggression = "medium":
    return uniform_random([SWIFT, HEAVY, GUARD])
  if aggression = "low":
    return weighted_random([GUARD:67%, SWIFT:33%])  // 偏向防守
```

---

## 10. 道具系统

| ID | 名称 | 效果 |
|----|------|------|
| ITEM-01 | **滑翔翼** | 本回合无视高度差，可向任意相邻格移动 1 次 |
| ITEM-02 | **元素瓶** | 向当前格注入 25 点指定元素（不消耗行动次数） |
| ITEM-03 | **地形锚** | 当前格在下回合地形重构阶段必定不变化 |
| ITEM-04 | **斥力靴** | 下回合元素扩散时，所在格视为高度 +20（阻止元素流入） |

---

## 11. 胜利条件

### 模式 A — 占领制高点（默认）

```
每回合检查:
  highest_cells ← 全场最高格列表
  if max_height < 90: return None  // 高度不够

  for each alive character:
    if character at highest cell:
      if no enemy also at this cell:
        character.turns_on_high += 1
        if character.turns_on_high ≥ 2:
          return character.player  // 获胜
      else:
        character.turns_on_high = 0
    else:
      character.turns_on_high = 0
```

### 模式 B — 歼灭

```
if only one player's characters remain alive:
  return that player
```

### 模式 C — 逃亡 (PvE)

```
if player character at exit cell (corner):
  return PLAYER
if all player characters dead:
  return AI
```

---

## 12. 难度等级

| 参数 | EASY | NORMAL | HARD | NIGHTMARE |
|------|------|--------|------|-----------|
| 变化概率 p_change | 0.15 | 0.30 | 0.50 | 0.70 |
| 正态均值 μ | 0 | 2 | 0 | -3 |
| 正态标准差 σ | 5 | 8 | 15 | 12 |
| 敌方数量 | 1 | 2 | 3 | 3 + Boss |
| AI 侵略性 | low | medium | high | extreme |

**Boss（噩梦专属）**：HP×1.5, ATK×1.5, DEF×1.3, MOVE_RANGE+1, 元素=雷

---

## 13. 渲染系统

### 等距投影 (Isometric)

```
screen_x = origin_x + (col − row) × tile_w / 2
screen_y = origin_y + (row + col) × tile_h / 2 − height × height_scale
```

### 高度颜色梯度

| 高度 | 颜色 | 含义 |
|------|------|------|
| 0 | 深蓝 (0,0,100) | 低洼 |
| 20 | 翠绿 (34,139,34) | 低地 |
| 50 | 金黄 (218,165,32) | 中海拔 |
| 80 | 橙色 (255,140,0) | 高地 |
| 100 | 白色 (255,255,255) | 巅峰 |

使用线性插值确定精确颜色。

### 元素格子染色

替代了原来的小圆点方案，改为**整格染色**：
- 取格子上量最大的主导元素
- 颜色强度与元素量成正比（15%~85% 透明度叠加）
- 火=红、水=蓝、风=浅绿、土=棕、雷=黄、冰=青

### 视觉层次

```
Background → 等距菱形格(含高度色+元素染色) → 高度数字 → 角色精灵 → HP条 → HUD面板
```

---

## 14. 运行方法

### 环境要求

- Python 3.7+
- Pygame 2.0+

```bash
pip install pygame
```

### 启动游戏

```bash
# 交互模式（需要图形界面）
python main.py

# 无界面模拟测试（10回合）
python game_state.py
```

### 操作方式

| 操作 | 方式 |
|------|------|
| 选中角色 | 点击角色 |
| 选择目标格 | 点击高亮格（绿色=可移动，蓝色=已选中） |
| 移动 | 点击目标格 → 点击"移动"按钮（或按 M） |
| 释放元素 | 点击"释放元素"按钮（或按 E）→ 选择元素类型 |
| 作战 | 与敌方同格时点击"作战"按钮（或按 C）→ 选择姿态 |
| 使用道具 | 点击"使用道具"按钮（或按 I） |
| 选择姿态 | 点击 迅击/力击/防御（或按 1/2/3） |
| 暂停菜单 | ESC |
| 重新开始 | R（游戏结束时） |
| 退出 | Q（游戏结束时） |

---

## 附录：算法总览

| 算法 | 文件 | 复杂度 | 核心思想 |
|------|------|--------|----------|
| **[ALGO-TGC]** | terrain.py | O(G²) per iter | 距离分层(重叠区间) + 双缓冲迭代修补 |
| **[ALGO-DIFF]** | elements.py | O(G²×E) | 双缓冲 + 高度差比例分配 |
| **[ALGO-REACT]** | reactions.py | O(G²×R) | 优先级链 + 量比判定(主导/均衡) |
| **AI Decision** | ai.py | O(G²) | 贪心：(1)战斗(2)移动(3)释放元素 |
| **Combat** | combat.py | O(1) | 石头剪刀布克制 + 元素战场加成 |
| **Movement** | character.py | O(1) | 8邻格枚举 + 高度严格递增 |
| **Victory** | victory.py | O(C) | 最高格占领计数 / 存活检测 |

> G=8 (网格边长), E=6 (元素类型), R=6 (反应类型), C≈4 (角色数)
