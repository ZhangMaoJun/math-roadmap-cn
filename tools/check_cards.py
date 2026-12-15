"""概念卡与依赖边校验：41 篇第一批的最小结构检查。

检查四件事：
  1. 每张卡 17 字段齐全（缺的写【未】，不许删栏）；
  2. 每张卡有 verification_status 且为 Draft（先发后改）；
  3. 依赖边表每条 5 栏，且"关系"必须是四分里的一种
     （必要先修 / 常用先修 / 概念关联 / 应用）；
  4. 定理依赖表每条 4 栏。

不检查：数学对错、依赖判断真假（那是专业审核的事）、有没有所有知识点。
范围：只扫 roadmap/41-概念卡与依赖边第一批.md 的 ```yaml 块与两张表。

用法：python tools/check_cards.py
退出码：有 FAIL 则 1。
"""

import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "roadmap" / "41-概念卡与依赖边第一批.md"

FIELDS = ["id", "name", "aliases", "field", "level", "definition", "intuition",
          "prerequisites", "related_concepts", "theorems", "proof_techniques",
          "counterexamples", "applications", "common_misconceptions",
          "learning_objectives", "verification_status", "sources"]

RELATIONS = {"必要先修", "常用先修", "概念关联", "应用"}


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
    # 去掉表头与分隔
    data = [r for r in rows if not re.fullmatch(r"\|[\s:\-|]+\|", r)]
    if len(data) <= 1:
        return []
    return [[c.strip() for c in r.strip("|").split("|")] for r in data[1:]]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if not TARGET.exists():
        print("找不到目标文件：", TARGET)
        return 1

    text = TARGET.read_text(encoding="utf-8")
    fails = []

    # 1/2 概念卡
    cards = parse_cards(text)
    print(f"概念卡：{len(cards)} 张")
    for cid, d in cards:
        miss = [f for f in FIELDS if f not in d]
        if miss:
            fails.append(f"卡 {cid} 缺字段: {miss}")
        vs = d.get("verification_status", "")
        if not vs.startswith("Draft"):
            fails.append(f"卡 {cid} verification_status 非 Draft 起头: {vs}")
        missing_states = [k for k in ("数学审核", "教学测试", "形式化") if f"{k}:" not in vs]
        if missing_states:
            fails.append(f"卡 {cid} 验证状态缺四维: {missing_states}")
        print(f"  - {cid}: 字段 {len(FIELDS) - len(miss)}/{len(FIELDS)}，"
              f"状态 {d.get('verification_status','?').split('（')[0]}")

    # 3 依赖边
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
    print(f"  关系分布：" + "，".join(f"{k}×{v}" for k, v in Counter(r[2] for r in deps if len(r) > 2).items()))

    # 4 定理依赖
    thms = parse_table(text, "## 三、定理依赖")
    if thms is None:
        fails.append("找不到定理依赖表")
        thms = []
    print(f"定理依赖：{len(thms)} 条")
    for r in thms:
        if len(r) < 4:
            fails.append(f"定理依赖缺栏: {r}")

    print("-" * 44)
    if fails:
        print(f"FAIL={len(fails)}")
        for f in fails:
            print("  -", f)
        return 1
    print(f"PASS：{len(cards)} 张卡字段齐、依赖边 {len(deps)} 条合规、定理依赖 {len(thms)} 条有栏。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
