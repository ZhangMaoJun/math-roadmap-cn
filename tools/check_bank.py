#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""题库护栏校验器：把三条护栏从纸面声明变成真正执行的检查。

用法：
    python tools/check_bank.py            # 检查全部七段
    python tools/check_bank.py 初中        # 只检查初中段（试点）
    python tools/check_bank.py 初中 --json # 机器可读输出

设计原则（Ponytail，纯标准库）：
- 结构护栏 = 可自动判定的部分：ID 唯一/格式、五栏齐全、状态声明、报错入口。
- 答案护栏 = 独立写的数学断言，真正执行；断言不抄答案栏，而是独立算出期望值。
- 不可程序验的题明确跳过并计数，不假装验过——覆盖率是真实数字，不是估计。

三态诚实：脚本只报告它真能判定的东西。判定不了的（讲解对错、错解预测）一律不报 PASS。
"""
import re
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROADMAP = ROOT / "roadmap"

# 学段 -> 题库文件名
BANK_FILES = {
    "幼儿园": "28-幼儿园题库.md",
    "小学": "29-小学题库.md",
    "初中": "30-初中题库.md",
    "高中": "31-高中题库.md",
    "本科": "32-本科题库.md",
    "硕士": "33-硕士题库.md",
    "博士": "34-博士题库.md",
}

# 五栏别名：不同学段对同一栏的叫法
FIELD_ALIASES = {
    "题目": ["题目"],
    "答案": ["答案", "答案（预期行为）"],
    "讲解": ["讲解"],
    "错解": ["错解", "错解（常见反应）"],
    "出处": ["出处"],
}

TAGS = ["【实", "【猜", "【未"]

# 每题标题行里的 ID，形如 "## 题 1 · P初中-05｜..." 或 "## 活动 3 · P幼儿园-03｜..."
# 只认标题行，避免把正文/报错入口里引用的 ID（如示例 P初中-06）误判成题目
HEADING_ID_RE = re.compile(
    r"^#{2,4}\s*(?:题|活动)\s*\d+\s*·\s*P(幼儿园|小学|初中|高中|本科|硕士|博士)-(\d{2})",
    re.M,
)
# 五栏 label 行
FIELD_RE = re.compile(r"^-\s*\*\*(.+?)\*\*", re.M)


# ---------- 答案断言表：独立数学事实，不抄答案栏 ----------
# 每个断言是一个无参函数，返回 True/False。断言的期望值由数学事实独立算出。
# 只放"能程序验"的题；不可验的题不放进来，由覆盖率统计显式记为跳过。
def _abs_sign():
    return abs(-3) == 3 and -abs(3) == -3 and abs(-3) != -abs(3)


def _diff_squares():
    # (x+3)(x-3) 展开应无一次项、常数 -9：取若干 x 逐点核对恒等式
    return all((x + 3) * (x - 3) == x * x - 9 for x in range(-10, 11))


def _discriminant():
    d = 2**2 - 4 * 1 * 5
    return d == -16 and d < 0


def _linear_rate():
    return all((2 * (x + 1) + 1) - (2 * x + 1) == 2 for x in range(-10, 11))


def _coin_prob():
    import math
    exact7 = math.comb(10, 7) / 2**10
    ge7 = sum(math.comb(10, k) for k in range(7, 11)) / 2**10
    # 答案栏口径：恰好7次≈0.117，≥7次≈0.172
    return abs(exact7 - 0.117) < 0.001 and abs(ge7 - 0.172) < 0.001


# ---------- 小学断言 ----------
def _place_value():
    from itertools import permutations
    nums = [int("".join(p)) for p in permutations("305") if p[0] != "0"]
    return max(nums) == 530 and min(nums) == 305


def _mult_as_add():
    return 12 * 3 == 36 and sum([12, 12, 12]) == 36


def _more_than():
    return 8 - 3 == 5


def _units():
    return 2 * 100 == 200 and 200 > 150


def _fraction():
    return abs(3 / 4 - 0.75) < 1e-12 and 2 / 4 == 1 / 2


def _decimal_add():
    return abs((0.8 + 0.2) - 1.0) < 1e-12


def _perimeter_area():
    return 2 * (5 + 3) == 16 and 5 * 3 == 15


def _percent_roundtrip():
    return abs(200 * 1.1 * 0.9 - 198) < 1e-9


def _simple_equation():
    return 3 * 5 + 5 == 20


def _negative_sub():
    return 3 - 5 == -2


# ---------- 高中断言 ----------
def _quantifier_order():
    # A=∀x∃y(y>x)：对样本每个 x，见证 y=x+1 都成立
    a = all((x + 1) > x for x in range(-100, 101))
    # B=∃y∀x(y>x)：样本里任取"候选最大"M，总有 x=M+1>M ⇒ 无最大 ⇒ B 假
    b = all(any(x > M for x in range(M + 1, M + 3)) for M in range(-100, 100))
    return a and b  # 这是对量词结论的有界抽查，不是无限域证明


def _inverse_not_monotonic():
    f = lambda x: 1 / x
    # 递减要求 x1<x2 ⇒ f(x1)>f(x2)；取 -1<1 但 f(-1)=-1 < f(1)=1，反例成立
    return f(-1) == -1.0 and f(1) == 1.0 and not (f(-1) > f(1))


def _instant_velocity():
    # s=t² 的导数 2t 在 t=2 为 4；用差商趋近抽查
    s = lambda t: t * t
    approx = (s(2 + 1e-6) - s(2)) / 1e-6
    return abs(approx - 4) < 1e-3 and 2 * 2 == 4


def _conditional_prob():
    space = [(a, b) for a in "HT" for b in "HT"]
    given = [o for o in space if "H" in o]
    return len(given) == 3 and sum(1 for o in given if o == ("H", "H")) == 1


def _complex_i():
    return (1j) ** 2 == -1


# ---------- 本科断言 ----------
def _matrix_row_col():
    A = [[1, 2], [3, 4]]
    B = [[5, 6], [7, 8]]
    prod = [[sum(A[i][k] * B[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    elemwise = [[A[i][j] * B[i][j] for j in range(2)] for i in range(2)]
    # 行乘列得 [[19,22],[43,50]]，且不等于逐元素相乘 [[5,12],[21,32]]
    return prod == [[19, 22], [43, 50]] and prod != elemwise


# 学段 -> {ID: (断言函数, 断言在验什么)}
# 原则：断言的期望值来自数学事实，不照抄答案栏文字。
ANSWER_CHECKS = {
    "幼儿园": {},  # 全是活动/预期行为，无数值可验（整页声明）
    "小学": {
        "P小学-01": (_place_value, "3/0/5 组三位数：最大 530、最小 305"),
        "P小学-02": (_mult_as_add, "12×3=36=12+12+12"),
        "P小学-03": (_more_than, "8−3=5"),
        "P小学-04": (_units, "2 米=200 cm>150 cm"),
        "P小学-05": (_fraction, "3/4；2/4=1/2"),
        "P小学-06": (_decimal_add, "0.8+0.2=1.0"),
        "P小学-07": (_perimeter_area, "周长 16、面积 15"),
        "P小学-08": (_percent_roundtrip, "200×1.1×0.9=198"),
        "P小学-09": (_simple_equation, "3x+5=20 ⇒ x=5"),
        "P小学-11": (_negative_sub, "3−5=−2"),
        # P小学-10 图表为非数值答案，不可程序验
    },
    "初中": {
        "P初中-01": (_abs_sign, "|−3|=3 且 −|3|=−3 且两者不等"),
        "P初中-02": (_diff_squares, "(x+3)(x−3)=x²−9 逐点恒等"),
        "P初中-03": (_discriminant, "Δ=2²−4·1·5=−16<0"),
        "P初中-04": (_linear_rate, "y=2x+1 每步增量恒为 2"),
        "P初中-06": (_coin_prob, "C(10,7)/2¹⁰≈0.117；≥7 次≈0.172"),
        # P初中-05 证明题不可程序验，故意不列入
    },
    "高中": {
        "P高中-01": (_quantifier_order, "量词顺序：A 真、B 假（有界抽查佐证）"),
        "P高中-02": (_inverse_not_monotonic, "1/x 全域非递减：反例 −1<1 但 f(−1)<f(1)"),
        "P高中-03": (_instant_velocity, "s=t² 在 t=2 瞬时速度 4"),
        "P高中-07": (_conditional_prob, "条件概率 =1/3（枚举样本空间）"),
        "P高中-08": (_complex_i, "i²=−1"),
        # 04/05/06 不可程序验（极限/空间几何/圆锥曲线来源）
    },
    "本科": {
        "P本科-02": (_matrix_row_col, "矩阵行乘列数值：AB=[[19,22],[43,50]]≠逐元素积"),
        # 其余 6 题是定义动机/证明，不可程序验（整页声明）
    },
    "硕士": {},  # 全 4 题判断类，不可程序验（整页声明）
    "博士": {},  # 全 6 题判断类，不可程序验（整页声明）
}

# 整页"一律不可程序验"的声明写法——合法，checker 据此认定跳过，不报 WARN
BLANKET_SKIP_PHRASES = [
    "全部不可程序验", "所有条目不可程序验", "全部活动不可程序验",
    "没有一步有标准答案", "全部标",
]


def parse_items(text, seg):
    """按 ID 把正文切成题目块，返回 [(id, block_text)]。"""
    marks = list(HEADING_ID_RE.finditer(text))
    items = []
    for i, m in enumerate(marks):
        item_id = f"P{seg}-{m.group(2)}"
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        items.append((item_id, text[m.start():end]))
    return items


def check_structure(text, seg):
    """结构护栏：返回 (结果列表, 题目块列表)。每条结果为 (级别, 检查项, 详情)。"""
    results = []

    def add(level, name, detail):
        results.append((level, name, detail))

    # 护栏 1：ID
    items = parse_items(text, seg)
    ids = [i for i, _ in items]
    if not ids:
        add("FAIL", "ID-存在", "未找到任何题目 ID")
        return results, items
    add("PASS", "ID-存在", f"找到 {len(ids)} 道题")

    nums = [int(i.rsplit("-", 1)[1]) for i in ids]
    if nums != list(range(1, len(nums) + 1)):
        add("FAIL", "ID-连续", f"序号非 1..N 连续：{nums}")
    else:
        add("PASS", "ID-连续", f"序号 1..{len(nums)} 连续")

    if len(set(ids)) != len(ids):
        dup = [i for i in set(ids) if ids.count(i) > 1]
        add("FAIL", "ID-唯一", f"重复 ID：{dup}")
    else:
        add("PASS", "ID-唯一", "无重复 ID")

    wrong_seg = [i for i in ids if not i.startswith(f"P{seg}-")]
    if wrong_seg:
        add("FAIL", "ID-学段一致", f"学段前缀错误：{wrong_seg}")
    else:
        add("PASS", "ID-学段一致", "前缀与文件名一致")

    # 五栏齐全
    for item_id, block in items:
        labels = FIELD_RE.findall(block)
        missing = []
        for canon, aliases in FIELD_ALIASES.items():
            if not any(lbl in aliases for lbl in labels):
                missing.append(canon)
        if missing:
            add("FAIL", f"{item_id}-五栏", f"缺栏：{missing}")
        else:
            add("PASS", f"{item_id}-五栏", "五栏齐全")

    # 三态标注：每个题目块至少含一个三态标签
    for item_id, block in items:
        found = [t for t in TAGS if t in block]
        if not found:
            add("FAIL", f"{item_id}-三态", "整题无任何【实/猜/未】标注")
        else:
            add("PASS", f"{item_id}-三态", "含 " + "/".join(found))

    # 护栏 2：报错入口
    if "报错入口" in text:
        add("PASS", "护栏2-报错入口", "篇末有报错入口")
    else:
        add("FAIL", "护栏2-报错入口", "缺报错入口")
    if "github.com/ZhangMaoJun/math-roadmap-cn/issues" in text:
        add("PASS", "护栏2-issue链接", "含具体 issue 链接")
    else:
        add("FAIL", "护栏2-issue链接", "缺 issue 链接")
    if "[题库]" in text:
        add("PASS", "护栏2-标题前缀", "规定 [题库] 前缀")
    else:
        add("FAIL", "护栏2-标题前缀", "缺 [题库] 前缀")

    # 状态声明（四态：Draft｜数学审核｜教学测试｜形式化）
    if "Draft" in text and ("数学审核:未" in text or "未专业审核" in text):
        add("PASS", "护栏4-状态", "标 Draft 四态状态声明")
    else:
        add("FAIL", "护栏4-状态", "缺 Draft 状态声明")

    return results, items


def check_answers(seg, items, text):
    """答案护栏：执行断言表，返回 (结果列表, 可验数, 不可验数, 未标注数)。"""
    results = []
    table = ANSWER_CHECKS.get(seg, {})
    blanket_skip = any(p in text for p in BLANKET_SKIP_PHRASES)
    verifiable = []
    skipped = []
    unmarked = []

    for item_id, block in items:
        if item_id in table:
            fn, what = table[item_id]
            try:
                ok = fn()
            except Exception as exc:  # 断言本身出错也算 FAIL，不吞
                ok = False
                what = f"{what}（断言异常：{exc}）"
            results.append(("PASS" if ok else "FAIL", f"{item_id}-答案断言", what))
            verifiable.append(item_id)
        else:
            # 看答案栏是否声明了不可程序验
            ans_line = ""
            m = re.search(r"\*\*答案[^*]*\*\*(.+)", block)
            if m:
                ans_line = m.group(1)
            declared = ("不可程序验" in ans_line) or ("非数值答案" in ans_line) or blanket_skip
            if declared:
                skipped.append(item_id)
            else:
                unmarked.append(item_id)

    for item_id in unmarked:
        results.append(("WARN", f"{item_id}-可验性未标",
                        "既无断言、答案栏也未声明不可程序验——护栏3覆盖状态不明"))

    return results, len(verifiable), len(skipped), unmarked


def run(seg):
    path = ROADMAP / BANK_FILES[seg]
    text = path.read_text(encoding="utf-8")
    struct, items = check_structure(text, seg)
    ans, n_ver, n_skip, unmarked = check_answers(seg, items, text)
    all_results = struct + ans
    return {
        "segment": seg,
        "file": str(path.relative_to(ROOT)),
        "items": len(items),
        "checks": all_results,
        "answer": {
            "verifiable": n_ver,
            "skipped_declared": n_skip,
            "unmarked": unmarked,
            "coverage": f"{n_ver}/{len(items)}",
        },
        "n_fail": sum(1 for r in all_results if r[0] == "FAIL"),
        "n_warn": sum(1 for r in all_results if r[0] == "WARN"),
        "n_pass": sum(1 for r in all_results if r[0] == "PASS"),
    }


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    segs = args if args else list(BANK_FILES)
    for s in segs:
        if s not in BANK_FILES:
            print(f"未知学段：{s}。可选：{'/'.join(BANK_FILES)}")
            sys.exit(2)

    reports = [run(s) for s in segs]

    if as_json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
        return

    for rep in reports:
        print(f"\n=== {rep['segment']}段（{rep['file']}）共 {rep['items']} 题 ===")
        for level, name, detail in rep["checks"]:
            if level != "PASS" or True:  # 全量列出，便于人工核对
                print(f"  [{level:4}] {name}: {detail}")
        a = rep["answer"]
        print(f"  -- 答案护栏：可程序验 {a['verifiable']} / 声明跳过 {a['skipped_declared']} "
              f"/ 未标注 {len(a['unmarked'])}；覆盖率 {a['coverage']}")
        print(f"  -- 汇总：PASS {rep['n_pass']} / FAIL {rep['n_fail']} / WARN {rep['n_warn']}")

    total_fail = sum(r["n_fail"] for r in reports)
    print(f"\n总计 FAIL：{total_fail}")
    sys.exit(1 if total_fail else 0)


if __name__ == "__main__":
    main()
