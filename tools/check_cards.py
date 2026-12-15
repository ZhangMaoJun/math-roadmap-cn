"""概念卡与依赖边校验：41 篇第一批 + 26 篇收敛样例的最小结构检查。

检查五件事：
  1. 每张卡 18 字段齐全（缺的写【未】，不许删栏；模板 2026-12-15 由 17 扩为 18，新增 real_anchors）；
  2. 每张卡有 verification_status 且为 Draft 起头、四维并列（数学审核/教学测试/形式化）；
  3. 每张卡 real_anchors：可为【未】；有锚时必须带"崩坏"条件 + 至少一个真实题库 ID（28-34 篇存在）；
  4. 依赖边表每条 5 栏，且"关系"必须是四分里的一种
     （必要先修 / 常用先修 / 概念关联 / 应用）；
  5. 定理依赖表每条 7 栏（定理 / 依赖 / 依赖什么 / 条件不可删 / 删掉会怎样 / 后续被用于 / 档）。

不检查：数学对错、依赖判断真假（那是专业审核的事）、有没有所有知识点。
范围：roadmap/41-概念卡与依赖边第一批.md 与 roadmap/26-架构与外部评审回应.md 的 ```yaml 块，
      以及 41 篇的两张表。

用法：python tools/check_cards.py
退出码：有 FAIL 则 1。
"""

import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROADMAP = ROOT / "roadmap"
TARGETS = [
    ROADMAP / "41-概念卡与依赖边第一批.md",
    ROADMAP / "26-架构与外部评审回应.md",
]
DEP_TARGET = TARGETS[0]

FIELDS = ["id", "name", "aliases", "field", "level", "definition", "intuition",
          "prerequisites", "related_concepts", "theorems", "proof_techniques",
          "counterexamples", "applications", "common_misconceptions",
          "learning_objectives", "verification_status", "sources", "real_anchors"]

RELATIONS = {"必要先修", "常用先修", "概念关联", "应用"}
BANK_ID_RE = re.compile(r"P(?:幼儿园|小学|初中|高中|本科|硕士|博士)-[0-9]{2}")


def load_bank_ids():
    ids = set()
    for i in range(28, 35):
        for p in sorted(ROADMAP.glob(f"{i:02d}-*.md")):
            ids.update(m.group(0) for m in BANK_ID_RE.finditer(p.read_text(encoding="utf-8")))
    return ids


def parse_cards(text: str):
    """提取全部 ```yaml 块，返回 [(id, dict)]。"""
    cards = []
    for block in re.findall(r"```yaml\n(.*?)```", text, flags=re.S):
        d = {}
        for line in block.splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                d[k.strip()] = v.strip()
        cards.append((d.get("id", "?"), d))
    return cards


def parse_table(text: str, heading: str):
    """取指定小节后的第一张 markdown 表，返回各数据行（跳过表头和分隔行）。"""
    m = re.search(rf"^{re.escape(heading)}.*$", text, flags=re.M)
    if not m:
        return None
    rest = text[m.end():]
    rows = []
    started = False
    for line in rest.splitlines():
        s = line.strip()
        if s.startswith("|"):
            rows.append(s)
            started = True
        elif started and not s.startswith("|"):
            break
    data = []
    for r in rows:
        cells = [c.strip() for c in r.strip("|").split("|")]
        if all(set(c) <= set("-: ") for c in cells):
            continue
        data.append(cells)
    if len(data) <= 1:
        return []
    return data[1:]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    for t in TARGETS:
        if not t.exists():
            print("找不到目标文件：", t)
            return 1

    fails = []
    bank_ids = load_bank_ids()

    # 1/2/3 概念卡
    cards = []
    for t in TARGETS:
        for cid, d in parse_cards(t.read_text(encoding="utf-8")):
            cards.append((cid, d, t.name))
    counts = " + ".join(
        f"{t.name.split('-')[0]} 篇 {sum(1 for _, _, n in cards if n == t.name)}" for t in TARGETS)
    print(f"概念卡：{len(cards)} 张（{counts}）")
    seen = set()
    anchor_stats = Counter()
    for cid, d, src in cards:
        if cid in seen:
            fails.append(f"卡 {cid} 重复 id")
        seen.add(cid)
        miss = [f for f in FIELDS if f not in d]
        if miss:
            fails.append(f"卡 {cid} 缺字段: {miss}")
        vs = d.get("verification_status", "")
        if not vs.startswith("Draft"):
            fails.append(f"卡 {cid} verification_status 非 Draft 起头: {vs}")
        missing_states = [k for k in ("数学审核", "教学测试", "形式化") if f"{k}:" not in vs]
        if missing_states:
            fails.append(f"卡 {cid} 验证状态缺四维: {missing_states}")
        ra = d.get("real_anchors", "")
        if "【未】" in ra:
            anchor_stats["未"] += 1
        else:
            anchor_stats["挂锚"] += 1
            if "崩坏" not in ra:
                fails.append(f"卡 {cid} real_anchors 缺崩坏条件: {ra}")
            found = BANK_ID_RE.findall(ra)
            if not found:
                fails.append(f"卡 {cid} real_anchors 未挂题库 ID: {ra}")
            for full in found:
                if full not in bank_ids:
                    fails.append(f"卡 {cid} real_anchors 题库 ID 不存在: {full}")
        print(f"  - {cid}: 字段 {len(FIELDS) - len(miss)}/{len(FIELDS)}，"
              f"状态 {vs.split('（')[0]}，现实锚 {'未' if '【未】' in ra else '已挂'}")
    print("  现实锚分布：" + "，".join(f"{k}×{v}" for k, v in anchor_stats.items()))

    # 4 依赖边
    text = DEP_TARGET.read_text(encoding="utf-8")
    deps = parse_table(text, "## 二、依赖边")
    if deps is None:
        fails.append("找不到依赖边表")
        deps = []
    print(f"依赖边：{len(deps)} 条")
    for r in deps:
        if len(r) < 5:
            fails.append(f"依赖边缺栏: {r}")
            continue
        rel = r[2]
        if rel not in RELATIONS:
            fails.append(f"依赖边关系不在四分内: {r[:3]}")
    print("  关系分布：" + "，".join(f"{k}×{v}" for k, v in Counter(r[2] for r in deps if len(r) > 2).items()))

    # 5 定理依赖
    thms = parse_table(text, "## 三、定理依赖")
    if thms is None:
        fails.append("找不到定理依赖表")
        thms = []
    print(f"定理依赖：{len(thms)} 条")
    for r in thms:
        if len(r) < 7:
            fails.append(f"定理依赖缺栏（需 7 栏）: {r}")

    print("-" * 44)
    if fails:
        print(f"FAIL={len(fails)}")
        for f in fails:
            print("  -", f)
        return 1
    print(f"PASS：{len(cards)} 张卡各 18/18 字段、四维齐、现实锚合规，依赖边 {len(deps)} 条合规、定理依赖 {len(thms)} 条各 7 栏有栏。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
