"""现实对应案例护栏检查（纯标准库，多文件版）。

现实对应已按学段部署在 13-19 七篇例题/案例页，本篇脚本扫描这七篇
"## 现实对应"节的表格，检查：
1. 崩坏条件非空 —— 准入条件（无崩坏条件不收）
2. 三态/出处档标注齐全
3. 挂的题库 ID 在对应题库篇真实存在，且学段匹配（防挂空）

用法：python tools/check_analogies.py
退出码：存在 FAIL 时返回 1。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROADMAP = ROOT / "roadmap"

# 学段 -> (承载篇, 题库篇)
SEG_FILES = {
    "幼儿园": ("14-幼儿园例题精讲.md", "28-幼儿园题库.md"),
    "小学": ("13-小学例题精讲.md", "29-小学题库.md"),
    "初中": ("15-初中例题精讲.md", "30-初中题库.md"),
    "高中": ("16-高中例题精讲.md", "31-高中题库.md"),
    "本科": ("17-本科案例精讲.md", "32-本科题库.md"),
    "硕士": ("18-硕士案例精讲.md", "33-硕士题库.md"),
    "博士": ("19-博士案例精讲.md", "34-博士题库.md"),
}
ID_RE = re.compile(r"P(幼儿园|小学|初中|高中|本科|硕士|博士)-(\d{2})")
SECTION_RE = re.compile(r"^##\s+现实对应")
PLACEHOLDERS = {"", "—", "-", "无", "待补", "N/A", "TODO"}
SKIP_HEADERS = ("现实物", "CS/IT 对应", "---")


def load_bank_ids():
    ids = set()
    for _, bank in SEG_FILES.values():
        p = ROADMAP / bank
        if p.exists():
            ids.update(m.group(0) for m in ID_RE.finditer(p.read_text(encoding="utf-8")))
    return ids


def extract_section(text: str):
    """取'## 现实对应'节的内容，到下一个二级标题为止。"""
    lines, inside = [], False
    for line in text.splitlines():
        if SECTION_RE.match(line):
            inside = True
            continue
        if inside and line.startswith("## "):
            break
        if inside:
            lines.append(line)
    return lines


def parse_table(lines, seg, bank_ids, fails):
    """解析该节表格，返回 (案例数, 检查项数)。"""
    cases, checks = 0, 0
    for lineno, line in enumerate(lines, 1):
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 4:
            continue
        if any(cells[0].startswith(h) for h in SKIP_HEADERS):
            continue
        if all(set(c) <= set("-: ") for c in cells):  # 分隔行
            continue

        id_cell, break_cond, grade = cells[1], cells[2], cells[3]
        cases += 1

        # 1) 崩坏条件准入
        checks += 1
        if break_cond.replace("**", "").strip() in PLACEHOLDERS:
            fails.append(f"{seg} 第{lineno}行：崩坏条件为空/占位符")

        # 2) 三态/出处档
        checks += 1
        if not any(k in grade for k in ("实", "猜", "未", "【")):
            fails.append(f"{seg} 第{lineno}行：缺三态/出处档标注")

        # 3) 题库 ID
        for seg_name, num in ID_RE.findall(id_cell):
            full = f"P{seg_name}-{num}"
            checks += 1
            if full not in bank_ids:
                fails.append(f"{seg} 第{lineno}行：题库 ID {full} 不存在")
            if seg_name != seg:
                fails.append(f"{seg} 第{lineno}行：挂了 {seg_name} 的 ID {full}")

        # 简写检测：出现"、"后跟纯数字且无 P 前缀的，无法核验
        if re.search(r"、\s*\d{2}(?!\d)", id_cell):
            fails.append(f"{seg} 第{lineno}行：ID 简写（如 02、03）无法核验，请写完整 ID")
    return cases, checks


def main():
    bank_ids = load_bank_ids()
    total_cases = total_checks = 0
    fails = []
    for seg, (fname, _) in SEG_FILES.items():
        p = ROADMAP / fname
        if not p.exists():
            fails.append(f"找不到承载篇：{fname}")
            continue
        lines = extract_section(p.read_text(encoding="utf-8"))
        if not lines:
            fails.append(f"{fname}：找不到'## 现实对应'节")
            continue
        cases, checks = parse_table(lines, seg, bank_ids, fails)
        total_cases += cases
        total_checks += checks
        print(f"[{seg:<3}] {fname}：{cases} 条 / {checks} 项")

    print(f"\n合计：{total_cases} 条案例 / {total_checks} 项检查 / 题库真实 ID {len(bank_ids)} 个")
    if fails:
        print(f"FAIL={len(fails)}")
        for f in fails:
            print("  -", f)
        return 1
    print("FAIL=0  （崩坏条件非空 / 三态标注齐 / 题库 ID 全部真实且学段匹配）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
