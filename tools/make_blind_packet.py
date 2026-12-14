#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""盲题包生成器：从题库里只抽题干，物理剔除答案/讲解/错解/出处。

目的：让另一个 AI 在看不到本库答案与断言的前提下独立作答，打破"同源"——
原断言是我写的、期望值也是我算的，若犯同一个错，check_bank.py 抓不到。
盲题包是把独立性从"换个人"降级为"换个没看过答案的模型"的最小可行做法。

用法：
    python tools/make_blind_packet.py 初中              # 打印初中盲题包
    python tools/make_blind_packet.py all -o out/        # 七段写到 out/ 目录
    python tools/make_blind_packet.py 初中 --no-source   # 去掉"改编自X篇"来源提示
"""
import re
import sys
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROADMAP = ROOT / "roadmap"

BANK_FILES = {
    "幼儿园": "28-幼儿园题库.md",
    "小学": "29-小学题库.md",
    "初中": "30-初中题库.md",
    "高中": "31-高中题库.md",
    "本科": "32-本科题库.md",
    "硕士": "33-硕士题库.md",
    "博士": "34-博士题库.md",
}

HEADING_ID_RE = re.compile(
    r"^#{2,4}\s*(?:题|活动)\s*\d+\s*·\s*P(幼儿园|小学|初中|高中|本科|硕士|博士)-(\d{2})",
    re.M,
)

HEADER = """# 盲题包 · {seg}段

以下题目来自一份数学学习题库。**请只根据题干独立作答**：
- 不要假设任何"标准答案"，也不要猜测出题人想听什么。
- 逐题给出：①独立算出的答案 ②关键计算/推理依据 ③你的把握程度（高/中/低）。
- 若题目本身有歧义或条件不足，直接指出，不要强行给一个答案。
- 你的输出会被拿去和题库原有答案逐条比对；**不一致的地方才是最有价值的**，请不要迁就。

共 {n} 题。
"""


def extract_questions(text, seg, keep_source=True):
    """按 ID 切块，只取题目栏内容。返回 [(id, 题干)]。"""
    marks = list(HEADING_ID_RE.finditer(text))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        block = text[m.start():end]
        qm = re.search(r"\*\*题目\*\*(?:【[^】]*】)?[：:]\s*(.+)", block)
        if not qm:
            continue
        q = qm.group(1).strip()
        # Markdown 链接转纯文字：盲题包里相对链接会断，且跨篇引用泄漏上下文
        q = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", q)
        if not keep_source:
            # 去掉括号里的"改编自13篇例1"之类来源提示，避免暗示答案位置
            q = re.sub(r"[（(]改编自[^)）]*[)）]", "", q).strip()
        out.append((f"P{seg}-{m.group(2)}", q))
    return out


def build_packet(seg, keep_source=True):
    path = ROADMAP / BANK_FILES[seg]
    text = path.read_text(encoding="utf-8")
    qs = extract_questions(text, seg, keep_source)
    lines = [HEADER.format(seg=seg, n=len(qs))]
    for qid, q in qs:
        lines.append(f"## {qid}\n\n{q}\n")
    return "\n".join(lines), len(qs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("segments", nargs="+", help="学段名，或 all")
    ap.add_argument("-o", "--outdir", help="输出目录；不写则打印到 stdout")
    ap.add_argument("--no-source", action="store_true", help="去掉题目里的来源提示")
    args = ap.parse_args()

    segs = list(BANK_FILES) if "all" in args.segments else args.segments
    for s in segs:
        if s not in BANK_FILES:
            print(f"未知学段：{s}。可选：{'/'.join(BANK_FILES)} / all", file=sys.stderr)
            sys.exit(2)

    outdir = Path(args.outdir) if args.outdir else None
    if outdir:
        outdir.mkdir(parents=True, exist_ok=True)

    total = 0
    for s in segs:
        packet, n = build_packet(s, keep_source=not args.no_source)
        total += n
        if outdir:
            dest = outdir / f"盲题包-{s}.md"
            dest.write_text(packet, encoding="utf-8")
            print(f"写出 {dest}（{n} 题）")
        else:
            print(packet)
    print(f"\n合计 {total} 题")


if __name__ == "__main__":
    main()
