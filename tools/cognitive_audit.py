#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""认知层复核器：把"讲解对不对/错解真不真/适龄"里可自动判定的部分跑出来。

三个维度（严格区分 AI 能判与不能判）：
- D1 讲解可内审：讲解栏是否含回链 + 是否挂条件 —— 文本可判，属【AI内审，同源】，不等于正确。
- D2 错解真实性：错解栏标【实，有出处】=有文献记录；标【猜】=预测，列为"暂时存疑"候选升级。
- D3 出处可查：出处栏含【实】=概念出处可查；含【未】=缺出处，标"暂时存疑"。

不能判的（诚实跳过）：讲解逻辑对错、错解是否真发生在读者身上、适龄是否符合课标具体条款。
这些需要人读 / 真人试读 / 逐条查课标，脚本不假装验过。

用法：
    python tools/cognitive_audit.py            # 全部七段
    python tools/cognitive_audit.py 初中        # 单段
    python tools/cognitive_audit.py --json     # 机器可读
"""
import re
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROADMAP = ROOT / "roadmap"

BANK_FILES = {
    "幼儿园": "28-幼儿园题库.md", "小学": "29-小学题库.md",
    "初中": "30-初中题库.md", "高中": "31-高中题库.md",
    "本科": "32-本科题库.md", "硕士": "33-硕士题库.md",
    "博士": "34-博士题库.md",
}
HEADING_ID_RE = re.compile(
    r"^#{2,4}\s*(?:题|活动)\s*\d+\s*·\s*P(幼儿园|小学|初中|高中|本科|硕士|博士)-(\d{2})",
    re.M,
)
FIELD_RE = re.compile(r"^-\s*\*\*(.+?)\*\*(.+)$", re.M)


def parse_fields(block):
    """返回 {栏名: 内容}，栏名去掉括注。"""
    out = {}
    for name, content in FIELD_RE.findall(block):
        canon = name.split("（")[0]
        out[canon] = content.strip()
    return out


def audit_item(item_id, block):
    f = parse_fields(block)
    res = {"id": item_id, "d1": {}, "d2": {}, "d3": {}}

    # D1 讲解可内审
    expl = f.get("讲解", "")
    backlink = bool(re.search(r"\]\(.+\.md\)", expl)) or "见 " in expl or "回链" in expl
    condition = "条件" in expl
    res["d1"] = {"backlink": backlink, "condition": condition,
                 "verdict": "可内审" if backlink else "缺回链，暂不可内审"}

    # D2 错解真实性
    wrong = f.get("错解", "")
    has_source = "【实" in wrong and ("出处" in wrong or "见 10 篇" in wrong or "研究" in wrong)
    is_guess = "【猜" in wrong
    if has_source:
        res["d2"] = {"verdict": "有文献记录", "level": "【实，有出处】"}
    elif is_guess:
        res["d2"] = {"verdict": "暂时存疑（预测，待升级）", "level": "【猜】"}
    else:
        res["d2"] = {"verdict": "标注不明，暂时存疑", "level": "【未】"}

    # D3 出处可查
    src = f.get("出处", "")
    if "【实" in src:
        res["d3"] = {"verdict": "概念出处可查"}
    elif "【未" in src:
        res["d3"] = {"verdict": "暂时存疑（出处缺失）"}
    else:
        res["d3"] = {"verdict": "标注不明，暂时存疑"}
    return res


def run(seg):
    text = (ROADMAP / BANK_FILES[seg]).read_text(encoding="utf-8")
    marks = list(HEADING_ID_RE.finditer(text))
    items = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        items.append(audit_item(f"P{seg}-{m.group(2)}", text[m.start():end]))
    return {"segment": seg, "items": items}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    segs = args or list(BANK_FILES)
    for s in segs:
        if s not in BANK_FILES:
            print(f"未知学段：{s}。可选：{'/'.join(BANK_FILES)}", file=sys.stderr)
            sys.exit(2)

    reports = [run(s) for s in segs]
    if as_json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
        return

    for rep in reports:
        items = rep["items"]
        d2_src = sum(1 for i in items if i["d2"]["verdict"] == "有文献记录")
        d2_pending = sum(1 for i in items if "暂时存疑" in i["d2"]["verdict"])
        d1_ok = sum(1 for i in items if i["d1"]["verdict"] == "可内审")
        d3_ok = sum(1 for i in items if i["d3"]["verdict"] == "概念出处可查")
        d3_pending = sum(1 for i in items if "暂时存疑" in i["d3"]["verdict"])
        print(f"\n=== {rep['segment']}段（{len(items)} 题）===")
        print(f"  D1 讲解可内审：{d1_ok}/{len(items)}（含回链；同源内审，不等于正确）")
        print(f"  D2 错解有文献记录：{d2_src}/{len(items)}；暂时存疑待升级：{d2_pending}")
        print(f"  D3 出处可查：{d3_ok}/{len(items)}；暂时存疑：{d3_pending}")
        pend = [i["id"] for i in items if "暂时存疑" in i["d2"]["verdict"]]
        if pend:
            print(f"  → 错解存疑题号：{' '.join(pend)}")


if __name__ == "__main__":
    main()
