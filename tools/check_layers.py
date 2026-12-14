"""分层标注校验：必经 / 弯路 / 辅助 三层是否标到位、有没有标空。

背景：20 篇第六节把"备份能不能解压"落成三层——
  必经（删了种子发不了芽）、弯路（删了会重踩坑）、辅助（删了门槛变高）。
  阶段篇按**节**标，例题篇按**栏**标（因为 `## 例 N` 里混了必经与弯路）。

本脚本检查 14 篇（01-07、13-19）：
  1. 开头有「分层导航」块；
  2. 块里三层都点到（必经 / 弯路 / 辅助）；
  3. 块里用反引号点名的节名或栏名，**在本篇真实存在**——防"标空"，
     即防出现"本页的 `易错点` 属弯路"但本篇根本没有 `易错点` 节。

为什么第 3 条重要：篇型不同、栏名随学段变
  （小/初/高是 `错解分析`，幼儿园是 `常见反应`，本科以上是 `概念性困难`），
  凭记忆写标注必然错几处。这条检查就是抓那个的。

用法：python tools/check_layers.py
退出码：有 FAIL 则 1（可接 CI）。
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROADMAP = ROOT / "roadmap"

STAGES = ["01-幼儿园", "02-小学", "03-初中", "04-高中", "05-本科", "06-硕士", "07-博士"]
EXAMPLES = ["13-小学例题精讲", "14-幼儿园例题精讲", "15-初中例题精讲", "16-高中例题精讲",
            "17-本科案例精讲", "18-硕士案例精讲", "19-博士案例精讲"]
TARGETS = STAGES + EXAMPLES

NAV_MARK = "分层导航"
LAYERS = ["必经", "弯路", "辅助"]
TOKEN_RE = re.compile(r"`([^`]+)`")


def find_nav(text: str):
    for line in text.splitlines():
        if NAV_MARK in line:
            return line
    return None


def collect_anchors(text: str):
    """本篇可被点名的锚：二级标题文字 + 加粗栏名。"""
    heads, bolds = [], []
    for line in text.splitlines():
        if line.startswith("## "):
            heads.append(line[3:].strip())
        for m in re.finditer(r"\*\*([^*\n]{1,30})\*\*", line):
            bolds.append(m.group(1))
    return heads, bolds


def token_exists(token: str, heads, bolds) -> bool:
    token = token.strip()
    if not token:
        return False
    prefix_mode = token.endswith("…") or token.endswith("...")
    key = token.rstrip("…").rstrip(".")
    for h in heads:
        if (h.startswith(key) if prefix_mode else key in h):
            return True
    for b in bolds:
        if (b.startswith(key) if prefix_mode else key == b or key in b):
            return True
    return False


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    fails = []
    print(f"{'篇目':<26}{'导航块':>8}{'三层':>8}{'锚点':>8}")
    print("-" * 52)

    for name in TARGETS:
        path = ROADMAP / f"{name}.md"
        if not path.exists():
            fails.append(f"{name}: 文件不存在")
            print(f"{name:<26}{'MISS':>8}")
            continue
        text = path.read_text(encoding="utf-8")
        nav = find_nav(text)

        has_nav = nav is not None
        if not has_nav:
            fails.append(f"{name}: 缺「分层导航」块")
            print(f"{name:<26}{'FAIL':>8}{'-':>8}{'-':>8}")
            continue

        missing_layers = [l for l in LAYERS if l not in nav]
        if missing_layers:
            fails.append(f"{name}: 导航块缺层 {missing_layers}")

        heads, bolds = collect_anchors(text)
        tokens = [t for t in TOKEN_RE.findall(nav)]
        bad_tokens = [t for t in tokens if not token_exists(t, heads, bolds)]
        if bad_tokens:
            fails.append(f"{name}: 点名的节/栏在本篇不存在 → {bad_tokens}")

        ok_nav = "OK" if not missing_layers else "WARN"
        ok_anc = "OK" if tokens and not bad_tokens else ("FAIL" if bad_tokens else "NONE")
        print(f"{name:<26}{'OK':>8}{ok_nav:>8}{ok_anc:>8}")

    print("-" * 52)
    if fails:
        print(f"FAIL={len(fails)}")
        for f in fails:
            print("  -", f)
        return 1
    print(f"PASS：{len(TARGETS)} 篇全部标注到位，点名的节/栏全部在本篇真实存在。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
