"""现实对应护栏检查（纯标准库，多文件版）。

两层检查：
A. 例题篇 13-19 的"## 现实对应"节表格（解题锚点）
   1. 崩坏条件非空 —— 准入条件（无崩坏条件不收）
   2. 三态/出处档标注齐全
   3. 挂的题库 ID 在对应题库篇真实存在，且学段匹配（防挂空）
B. 阶段篇 01-07 的"## 现实入口"节引子（开篇动机）
   1. 每条含 场景/对应/边界/概念卡 四栏，边界非空
   2. 节头有三态标注（【猜/实/未】）
   3. 指向本学段例题篇的链接存在（防挂错篇）
   4. 概念卡栏：要么是真实概念卡 ID（来自 41 篇与 26 篇 yaml），
      要么写"【未建卡】概念名"（诚实缺口，不硬挂）
C. 阶段篇 01-07 的"## 本级接缝"节六问指针（审查者入口）
   1. 含指向 40 篇六问体检的链接
   2. 含"最弱"标注与具体问号（第 N 问）
   3. 有三态标注

用法：python tools/check_analogies.py
退出码：存在 FAIL 时返回 1。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROADMAP = ROOT / "roadmap"

# 学段 -> (例题承载篇, 题库篇)
SEG_FILES = {
    "幼儿园": ("14-幼儿园例题精讲.md", "28-幼儿园题库.md"),
    "小学": ("13-小学例题精讲.md", "29-小学题库.md"),
    "初中": ("15-初中例题精讲.md", "30-初中题库.md"),
    "高中": ("16-高中例题精讲.md", "31-高中题库.md"),
    "本科": ("17-本科案例精讲.md", "32-本科题库.md"),
    "硕士": ("18-硕士案例精讲.md", "33-硕士题库.md"),
    "博士": ("19-博士案例精讲.md", "34-博士题库.md"),
}
# 学段 -> 阶段篇（现实入口引子）
STAGE_FILES = {
    "幼儿园": "01-幼儿园.md",
    "小学": "02-小学.md",
    "初中": "03-初中.md",
    "高中": "04-高中.md",
    "本科": "05-本科.md",
    "硕士": "06-硕士.md",
    "博士": "07-博士.md",
}
ID_RE = re.compile(r"P(幼儿园|小学|初中|高中|本科|硕士|博士)-(\d{2})")
TABLE_SECTION_RE = re.compile(r"^##\s+现实对应")
INTRO_SECTION_RE = re.compile(r"^##\s+现实入口")
SEAM_SECTION_RE = re.compile(r"^##\s+本级接缝")
SIXQ_LINK = "40-六问体检与改进方案.md"
WEAKEST_RE = re.compile(r"最弱[：:]\s*\*\*第\s*[1-6]\s*问")
SCENE_RE = re.compile(r"^-\s*场景：(.+?)\s*→\s*对应：(.+?)。\s*边界：(.+?)\s*概念卡：(.+?)\s*$")
UNBUILT_RE = re.compile(r"^【未建卡】\S+")
CONCEPT_CARD_FILES = ("41-概念卡与依赖边第一批.md", "26-架构与外部评审回应.md")
ID_FIELD_RE = re.compile(r"^id:\s*(\S+)\s*$", re.M)
CARD_REF_RE = re.compile(r"^([a-z][a-z0-9_]*)\s*（[^）]+）$")
PLACEHOLDERS = {"", "—", "-", "无", "待补", "N/A", "TODO"}
SKIP_HEADERS = ("现实物", "CS/IT 对应", "---")


def load_bank_ids():
    ids = set()
    for _, bank in SEG_FILES.values():
        p = ROADMAP / bank
        if p.exists():
            ids.update(m.group(0) for m in ID_RE.finditer(p.read_text(encoding="utf-8")))
    return ids


def load_card_ids():
    ids = set()
    for fname in CONCEPT_CARD_FILES:
        p = ROADMAP / fname
        if p.exists():
            for block in re.findall(r"```yaml\n(.*?)```", p.read_text(encoding="utf-8"), flags=re.S):
                ids.update(ID_FIELD_RE.findall(block))
    return ids


def extract_section(text: str, section_re):
    """取指定节的内容（含节头行，三态标注在节头），到下一个二级标题为止。"""
    lines, inside = [], False
    for line in text.splitlines():
        if section_re.match(line):
            inside = True
            lines.append(line)  # 保留节头：三态标注写在节标题里
            continue
        if inside and line.startswith("## "):
            break
        if inside:
            lines.append(line)
    return lines


def parse_table(lines, seg, bank_ids, fails):
    """解析例题篇表格，返回 (案例数, 检查项数)。"""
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
            fails.append(f"[表]{seg} 第{lineno}行：崩坏条件为空/占位符")

        # 2) 三态/出处档
        checks += 1
        if not any(k in grade for k in ("实", "猜", "未", "【")):
            fails.append(f"[表]{seg} 第{lineno}行：缺三态/出处档标注")

        # 3) 题库 ID
        for seg_name, num in ID_RE.findall(id_cell):
            full = f"P{seg_name}-{num}"
            checks += 1
            if full not in bank_ids:
                fails.append(f"[表]{seg} 第{lineno}行：题库 ID {full} 不存在")
            if seg_name != seg:
                fails.append(f"[表]{seg} 第{lineno}行：挂了 {seg_name} 的 ID {full}")

        # 简写检测
        if re.search(r"、\s*\d{2}(?!\d)", id_cell):
            fails.append(f"[表]{seg} 第{lineno}行：ID 简写（如 02、03）无法核验，请写完整 ID")
    return cases, checks


def parse_intro(lines, seg, example_file, card_ids, fails, stats):
    """解析阶段篇引子节，返回 (引子数, 检查项数)。"""
    cases, checks = 0, 0
    section_text = "\n".join(lines)

    # 节级检查 1：三态标注（节头行在 extract_section 里被跳过，故检查节内导语）
    checks += 1
    if not re.search(r"【\s*(猜|实|未)", section_text):
        fails.append(f"[引]{seg}：现实入口节缺三态标注")

    # 节级检查 2：指向本学段例题篇的链接
    checks += 1
    if example_file not in section_text:
        fails.append(f"[引]{seg}：现实入口节未指向本学段例题篇 {example_file}")

    for lineno, line in enumerate(lines, 1):
        s = line.strip()
        m = SCENE_RE.match(s)
        if not m:
            if s.startswith("- 场景："):
                fails.append(f"[引]{seg} 第{lineno}行：引子格式不符（需 场景→对应。边界：… 概念卡：…）")
            continue  # 非场景行（导语、链接说明）跳过
        cases += 1
        scene, mapping, boundary, card = (g.strip() for g in m.groups())

        # 1) 场景非空
        checks += 1
        if scene in PLACEHOLDERS:
            fails.append(f"[引]{seg} 第{lineno}行：场景为空")

        # 2) 对应非空
        checks += 1
        if mapping in PLACEHOLDERS:
            fails.append(f"[引]{seg} 第{lineno}行：对应为空")

        # 3) 边界非空（准入条件，与例题篇崩坏条件同规）
        checks += 1
        if boundary.replace("**", "").strip() in PLACEHOLDERS:
            fails.append(f"[引]{seg} 第{lineno}行：边界为空/占位符")

        # 4) 概念卡必填：真实卡 ID，或诚实标【未建卡】概念名
        checks += 1
        if not card:
            fails.append(f"[引]{seg} 第{lineno}行：概念卡为空")
        elif card.startswith("【未建卡】"):
            if not UNBUILT_RE.match(card):
                fails.append(f"[引]{seg} 第{lineno}行：未建卡需写概念名")
            stats["unbuilt"] += 1
        else:
            mm = CARD_REF_RE.match(card)
            if not mm:
                fails.append(f"[引]{seg} 第{lineno}行：概念卡格式应为 'id（名称）' 或 '【未建卡】概念名'：{card}")
            elif mm.group(1) not in card_ids:
                fails.append(f"[引]{seg} 第{lineno}行：概念卡 ID 不存在：{mm.group(1)}")
            else:
                stats["anchored"] += 1
    return cases, checks


def check_pointers(lines, seg, fails):
    """检查阶段篇接缝节的六问指针，返回检查项数。"""
    text = "\n".join(lines)
    checks = 0
    if not lines:
        fails.append(f"[六问]{seg}：找不到'## 本级接缝'节")
        return checks
    # 1) 指向 40 篇
    checks += 1
    if SIXQ_LINK not in text:
        fails.append(f"[六问]{seg}：接缝节未指向 {SIXQ_LINK}")
    # 2) 最弱一问标注
    checks += 1
    if not WEAKEST_RE.search(text):
        fails.append(f"[六问]{seg}：接缝节缺'最弱：第 N 问'标注")
    # 3) 三态标注
    checks += 1
    if not re.search(r"【\s*(猜|实|未)", text):
        fails.append(f"[六问]{seg}：六问指针缺三态标注")
    return checks


def main():
    bank_ids = load_bank_ids()
    card_ids = load_card_ids()
    t_cases = t_checks = 0   # 例题篇表格
    i_cases = i_checks = 0   # 阶段篇引子
    p_checks = 0             # 阶段篇六问指针
    fails = []
    stats = {"anchored": 0, "unbuilt": 0}

    print("== A. 例题篇·现实对应表（解题锚点）==")
    for seg, (fname, _) in SEG_FILES.items():
        p = ROADMAP / fname
        if not p.exists():
            fails.append(f"[表]找不到承载篇：{fname}")
            continue
        lines = extract_section(p.read_text(encoding="utf-8"), TABLE_SECTION_RE)
        if not lines:
            fails.append(f"[表]{fname}：找不到'## 现实对应'节")
            continue
        cases, checks = parse_table(lines, seg, bank_ids, fails)
        t_cases += cases
        t_checks += checks
        print(f"[{seg:<3}] {fname}：{cases} 条 / {checks} 项")

    print("\n== B. 阶段篇·现实入口（开篇引子）==")
    for seg, fname in STAGE_FILES.items():
        p = ROADMAP / fname
        if not p.exists():
            fails.append(f"[引]找不到阶段篇：{fname}")
            continue
        lines = extract_section(p.read_text(encoding="utf-8"), INTRO_SECTION_RE)
        if not lines:
            fails.append(f"[引]{fname}：找不到'## 现实入口'节")
            continue
        cases, checks = parse_intro(lines, seg, SEG_FILES[seg][0], card_ids, fails, stats)
        i_cases += cases
        i_checks += checks
        print(f"[{seg:<3}] {fname}：{cases} 条 / {checks} 项")

    print("\n== C. 阶段篇·六问指针（审查者入口）==")
    for seg, fname in STAGE_FILES.items():
        p = ROADMAP / fname
        lines = extract_section(p.read_text(encoding="utf-8"), SEAM_SECTION_RE)
        n = check_pointers(lines, seg, fails)
        p_checks += n
        print(f"[{seg:<3}] {fname}：{n} 项")

    print(f"\n合计：表格 {t_cases} 条 / {t_checks} 项；引子 {i_cases} 条 / {i_checks} 项（已挂卡 {stats['anchored']}、未建卡 {stats['unbuilt']}）；六问指针 {p_checks} 项；题库真实 ID {len(bank_ids)} 个；概念卡 ID {len(card_ids)} 个")
    if fails:
        print(f"FAIL={len(fails)}")
        for f in fails:
            print("  -", f)
        return 1
    print("FAIL=0  （表格：崩坏条件非空 / 三态齐 / ID 真实；引子：场景-对应-边界-概念卡齐 / 卡 ID 真实或标未建卡 / 链接指向本学段；六问：指针指向40篇 / 最弱问标注 / 三态）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
