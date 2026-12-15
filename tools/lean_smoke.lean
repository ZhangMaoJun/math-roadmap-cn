-- tools/lean_smoke.lean
-- Lean 4 core 冒烟样例（不依赖 Mathlib）
-- 用途：验证工具链能跑，顺便展示"形式化验证"能验的最小东西
--
-- 运行（已装 Lean 4 后）：
--     lean tools/lean_smoke.lean
-- 或在 Lake 项目里放进来再 `lake env lean tools/lean_smoke.lean`
--
-- ⚠ 本文件**未在本机运行过**（2026-12-15：本机无 Lean，elan 下载 15 分钟只拿到 8MB，已中止）。
-- 它只作起手样例，不代表"形式化验证通过"。真跑通后，41 篇里对应命题才能从
-- "未" 改成 "通过"。

-- 1. 具体算术：字面量直接归约，rfl 即可
example : (2 : Nat) + 2 = 4 := rfl
example : (7 : Nat) * 3 = 21 := rfl

-- 2. 一个带变量的等式：用核心库里的定理
example (n : Nat) : n + 0 = n := Nat.add_zero n

-- 3. 归纳命题示例：前 n 个非负整数之和
def sumTo : Nat → Nat
  | 0 => 0
  | n + 1 => sumTo n + (n + 1)

#check sumTo

-- 说明（别误读）：
--   * 这里能验的只是"算术/核心库能判定的命题"，不是"收敛定义"或"导数定义"。
--   * 后两者要 Mathlib（ε-N 语言、实数完备性、极限）——依赖体积大得多，
--     且在 Lean 里得先把定义写死；转写若歪，证明检查抓不到（见 09 篇）。
--   * 库里任何教学性内容（"为什么这样想"、错解预测、适龄）不在形式化范围内：
--     它们不是命题。
