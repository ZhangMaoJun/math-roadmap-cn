"""现实对应案例护栏检查（纯标准库）。

检查三件事：
1. 表格里每个案例块的六栏齐全（学段/对应物/ID/成立条件/崩坏条件/档）
2. "崩坏条件"非空且不是占位符 —— 这是本篇的准入条件
3. 挂的题库 ID 在对应题库篇里真实存在（防挂空）

例外：对应物写"无"/"无日常对应物"且成立条件为"—"的行是合法声明，
但其崩坏条件栏仍必须说明为什么不能用，不可留空。

用法：python tools/check_analogies.py [markdown路径]
退出码：存在 FAIL 时返回 1。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MD = ROOT / "roadmap" / "39-现实对应案例.md"

BANK_FILE = {
    "幼儿园": "28-幼儿园题库.md",
    "小学": "29-小学题库.md",
    "初中": "30-初中题库.md",
    "高中": "31-高中题库.md",
    "本科": "32-本科题库.md",
    "硕士": "33-硕士题库.md",
    "博士": "34-博士题库.md",
}
SEGMENTS = "|".join(BANK_FILE)
ID_RE = re.compile(rf"P({SEGMENTS})-(\d{{2}})")
ROW_RE = re.compile(r"^\|\s*([^|]+?)\s*\|(.+?)\|\s*$")
PLACEHOLDERS = {"", "—", "-", "无", "待补", "N/A", "TODO"}


def load_bank_ids():
    """读七段题库，收集真实存在的 ID 集合。"""
    ids = set()
    for seg, fname in BANK_FILE.items():
        p = ROOT / "roadmap" / fname
        if p.exists():
            ids.update(m.group(0) for m in ID_RE.finditer(p.read_text(encoding="utf-8")))
    return ids


def normalize_seg(label: str):
    """学段列可能是"小学低""硕士/博士"，归一到题库学段名。"""
    if label in BANK_FILE:
        return label
    hits = [s for s in BANK_FILE if s in label]
    return hits[0] if hits else None


def parse_rows(text: str):
    """从表格行提取案例：返回 (行号, 学段, 对应物, ID, 成立条件, 崩坏条件, 档)。"""
    rows = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.startswith("|"):
            continue
        m = ROW_RE.match(line)
        if not m:
            continue
        first, rest = m.group(1).strip(), m.group(2)
        first = normalize_seg(first)
        if first is None:
            continue
        cells = [c.strip() for c in rest.split("|")]
        if len(cells) < 5:
            rows.append((lineno, first, cells, "栏数不足"))
            continue
        # 单元格顺序：对应物 / ID / 成立条件 / 崩坏条件 / 档
        rows.append((lineno, first, cells[:5], None))
    return rows


def main():
    md = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_MD
    if not md.exists():
        print(f"找不到文件：{md}")
        return 2

    text = md.read_text(encoding="utf-8")
    bank_ids = load_bank_ids()
    fails, checks = [], 0

    for lineno, seg, cells, err in parse_rows(text):
        if err:
            fails.append(f"第 {lineno} 行：{err}")
            continue
        example, item_id, cond, break_cond, grade = cells
        im = ID_RE.search(item_id)

        # 1) 崩坏条件准入检查（无对应物的行也必须有说明）
        bc = break_cond.replace("**", "").strip()
        checks += 1
        if bc in PLACEHOLDERS:
            fails.append(f"第 {lineno} 行：崩坏条件为空/占位符（{seg}）")

        # 2) 档位标注检查
        checks += 1
        if not grade or (not any(k in grade for k in ("实", "猜", "未", "【"))):
            fails.append(f"第 {lineno} 行：缺少三态/出处档标注（{seg}）")

        # 3) 题库 ID 存在性检查
        if im:
            full = im.group(0)
            checks += 1
            if full not in bank_ids:
                fails.append(f"第 {lineno} 行：题库 ID {full} 不存在于 {BANK_FILE[seg]}")
            if im.group(1) != seg:
                fails.append(f"第 {lineno} 行：学段 {seg} 挂了 {im.group(1)} 的 ID {full}")

    # 4) 全篇所有 ID 引用都必须是真 ID（含讲解示例段）
    for m in ID_RE.finditer(text):
        if m.group(0) not in bank_ids:
            fails.append(f"正文引用了不存在的题库 ID：{m.group(0)}")

    print(f"检查项：{checks}；案例行：{len(parse_rows(text))}；题库真实 ID：{len(bank_ids)}")
    if fails:
        print(f"FAIL={len(fails)}")
        for f in fails:
            print("  -", f)
        return 1
    print("FAIL=0  （崩坏条件非空 / 三态标注齐 / 题库 ID 全部真实存在）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
