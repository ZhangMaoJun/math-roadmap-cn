"""概念卡与依赖边校验：41 篇第一批 + 26 篇收敛样例的最小结构检查。

检查六件事：
  1. 每张卡 18 个核心字段齐全（缺的写【未】，不许删栏；17→18 新增 real_anchors）；
  2. 分字段卡额外字段齐全：function 需 definition_school/definition_formal/scope；
     limit 需 definition_sequence/definition_function/definition_metric/definition_scope；
     convergence 需 definition_scope；导数卡 definition 不得混入 ε-N 而不说明序列判别法；
  3. verification_status 为 Draft 起头、四维并列（数学审核/教学测试/形式化）；
  4. real_anchors：可为【未】；有锚必须带"崩坏"条件 + 真实题库 ID；
  5. A/B 两张依赖图各 8 条、6 栏，关系在各自词表内，且跨图引用列非空；
     A = 定义依赖/定理依赖/推论依赖/等价关系/概念关联（逻辑层）；
     B = 必要学习基础/常用学习基础/可替代路径/学段适配与认知门槛（教学认知层）；
  6. 定理依赖 4 条各 7 栏；拉格朗日行须有两个独立反例标记（①/②），
     链式法则行不得写"缺一不可"（充分条件口径）。

不检查：数学对错、依赖判断真假（那是专业审核的事）、有没有所有知识点。
范围：roadmap/41-概念卡与依赖边第一批.md 与 roadmap/26-架构与外部评审回应.md 的 yaml 块，
      以及 41 篇的 A/B 依赖图表与定理依赖表。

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

SPLIT_REQUIRED = {
    "function": ["definition_school", "definition_formal", "scope"],
    "limit": ["definition_sequence", "definition_function", "definition_metric", "definition_scope"],
    "convergence": ["definition_scope"],
}

REL_A = {"定义依赖", "定理依赖", "推论依赖", "等价关系", "概念关联"}
REL_B = {"必要学习基础", "常用学习基础", "可替代路径", "学段适配与认知门槛"}
BANK_ID_RE = re.compile(r"P(?:幼儿园|小学|初中|高中|本科|硕士|博士)-[0-9]{2}")


def load_bank_ids():
    ids = set()
    for i in range(28, 35):
        for p in sorted(ROADMAP.glob(f"{i:02d}-*.md")):
            ids.update(m.group(0) for m in BANK_ID_RE.finditer(p.read_text(encoding="utf-8")))
    return ids


def parse_cards(text: str):
    """提取全部 yaml 块，返回 [(id, dict)]。"""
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
        if all(re.fullmatch(r"[-: ]*", c) for c in cells):
            continue
        data.append(cells)
    return data[1:] if data else []


def check_graph(text, heading, rel_set, label, fails):
    rows = parse_table(text, heading)
    if rows is None:
        fails.append(f"找不到{label}表（heading={heading}）")
        return [], Counter()
    print(f"{label}：{len(rows)} 条")
    dist = Counter()
    for r in rows:
        if len(r) < 6:
            fails.append(f"{label}缺栏（需 6 栏）: {r}")
            continue
        rel = r[2]
        dist[rel] += 1
        if rel not in rel_set:
            fails.append(f"{label}关系不在本图词表内: {r[:3]}")
        if not r[4].strip() or "【未】" in r[4]:
            fails.append(f"{label}缺跨图引用: {r[:3]}")
    print("  关系分布：" + "，".join(f"{k}×{v}" for k, v in dist.items()))
    return rows, dist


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
            fails.append(f"卡 {cid} 缺核心字段: {miss}")
        extra_miss = [f for f in SPLIT_REQUIRED.get(cid, []) if f not in d]
        if extra_miss:
            fails.append(f"卡 {cid} 缺分字段: {extra_miss}")
        if cid == "derivative" and "ε-N" in d.get("definition", "") and "序列判别法" not in d.get("proof_techniques", ""):
            fails.append("卡 derivative 的 definition 混用 ε-N 且 proof_techniques 未说明序列判别法")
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
        nfields = len([k for k in d if k in FIELDS or k in SPLIT_REQUIRED.get(cid, [])])
        print(f"  - {cid}: 字段 {nfields}/{len(FIELDS) + len(SPLIT_REQUIRED.get(cid, []))}，"
              f"状态 {vs.split('（')[0]}，现实锚 {'未' if '【未】' in ra else '已挂'}")
    print("  现实锚分布：" + "，".join(f"{k}×{v}" for k, v in anchor_stats.items()))

    text = DEP_TARGET.read_text(encoding="utf-8")
    deps_a, _ = check_graph(text, "### A 图：数学逻辑依赖", REL_A, "A 图（逻辑）", fails)
    deps_b, _ = check_graph(text, "### B 图：学习路径", REL_B, "B 图（学习）", fails)

    thms = parse_table(text, "## 三、定理依赖")
    if thms is None:
        fails.append("找不到定理依赖表")
        thms = []
    print(f"定理依赖：{len(thms)} 条")
    for r in thms:
        if len(r) < 7:
            fails.append(f"定理依赖缺栏（需 7 栏）: {r}")
        if "拉格朗日" in r[0] and not ("①" in r[4] and "②" in r[4]):
            fails.append("拉格朗日行缺两个独立反例标记（①/②）")
        if "链式法则" in r[0] and "缺一不可" in r[3]:
            fails.append("链式法则行仍写『缺一不可』，未改充分条件口径")

    print("-" * 44)
    if fails:
        print(f"FAIL={len(fails)}")
        for f in fails:
            print("  -", f)
        return 1
    print(f"PASS：{len(cards)} 张卡核心 18 字段齐全、分字段齐全、四维齐、现实锚合规；"
          f"A 图 {len(deps_a)} 条、B 图 {len(deps_b)} 条词表合规；"
          f"定理依赖 {len(thms)} 条各 7 栏且条件口径合规。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
