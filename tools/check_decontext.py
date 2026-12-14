"""脱壳检验：统计各篇对"当代制度外壳 / 文化外壳"的依赖密度。

用途：README 与 20 篇说的"备份能不能解压"，需要一个可跑的代理指标。
      —— 剥掉学制名、课标、考试、教材名、中文典故之后，这篇还剩多少？

设计要点（避免把主题词当噪声）：
  1. 七阶段名（幼儿园/小学/初中/高中/本科/硕士/博士）**不计入外壳**。
     它们是骨架参数，24 篇已规定"骨架可直译、参数可替换"，不是当代语境。
  2. 只统计两类真正的壳：
     A 制度壳：课标、义教、中考、高考、教材版本、年级、学制、教育部……
     B 文化壳：学记、论语、九章算术、算盘、大衍求一、祖冲之……
  3. 输出密度 = 命中次数 / 每千字，便于跨篇比较长度不同的文章。

诚实边界（写在 20 篇里）：这是代理指标，不是充分检验。
  密度低 ≠ 可解压（可能压根没提中国，也可能处处默认读者懂）；
  密度高 ≠ 不可用（可能已就地解释过）。真检验只有真人照着读。

用法：python tools/check_decontext.py            # 全部篇目排行
     python tools/check_decontext.py 03 09 20    # 只看指定篇
退出码恒为 0：这是观察指标，不是合规检查，不该让 CI 变红。
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROADMAP = ROOT / "roadmap"

# A 组：制度外壳（脱离中国教育制度即失效或需解释）
INSTITUTIONAL = [
    "课标", "课程标准", "义教", "义务教育", "中考", "高考", "会考",
    "人教版", "北师大版", "苏教版", "沪教版", "部编",
    "教育部", "学制", "年级", "双减", "PISA", "教材",
]
# B 组：文化外壳（需要向不同文化背景的读者解释才成立）
CULTURAL = [
    "学记", "论语", "九章算术", "算盘", "大衍求一", "祖冲之",
    "勾股", "周髀", "杨辉", "秦九韶", "刘徽", "海岛算经",
    "不躐等", "中庸", "荀子",
]

# 排版/元信息噪音：统计前剔除，避免把表格线、链接地址算成正文
NOISE_RE = re.compile(r"```.*?```|`[^`]*`|\]\([^)]*\)|<https?://[^>]*>|https?://\S+")


def count_hits(text: str, words) -> list:
    """返回 [(词, 次数)]，只保留命中过的。"""
    hits = []
    for w in words:
        n = text.count(w)
        if n:
            hits.append((w, n))
    return hits


def analyze(path: Path):
    raw = path.read_text(encoding="utf-8")
    body = NOISE_RE.sub("", raw)
    # 字数：按非空白字符计，中文一字一符，够用
    chars = len(re.sub(r"\s", "", body))
    a = count_hits(body, INSTITUTIONAL)
    b = count_hits(body, CULTURAL)
    na = sum(n for _, n in a)
    nb = sum(n for _, n in b)
    per_k = (na + nb) / (chars / 1000) if chars else 0.0
    return {
        "name": path.name,
        "chars": chars,
        "a": na,
        "b": nb,
        "per_k": per_k,
        "a_words": a,
        "b_words": b,
    }


def fmt_hits(hits) -> str:
    return "、".join(f"{w}×{n}" for w, n in hits) if hits else "—"


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    args = sys.argv[1:]
    files = sorted(ROADMAP.glob("*.md"))
    if args:
        files = [f for f in files if any(f.name.startswith(a) for a in args)]
        if not files:
            print("没有匹配的篇目：", args)
            return 0

    rows = [analyze(f) for f in files]
    rows.sort(key=lambda r: -r["per_k"])

    print(f"{'篇目':<34}{'千字密度':>8}{'制度':>6}{'文化':>6}{'字数':>7}")
    print("-" * 64)
    for r in rows:
        print(f"{r['name']:<34}{r['per_k']:>8.1f}{r['a']:>6}{r['b']:>6}{r['chars']:>7}")

    total_chars = sum(r["chars"] for r in rows)
    total_hits = sum(r["a"] + r["b"] for r in rows)
    overall = total_hits / (total_chars / 1000) if total_chars else 0
    print("-" * 64)
    print(f"合计：{len(rows)} 篇 / {total_chars} 字 / 命中 {total_hits} 处 / 总体密度 {overall:.1f} 次每千字")

    # 分档提示（不是判定，只帮读者找"最依赖当代土壤"的篇）
    high = [r for r in rows if r["per_k"] >= 8]
    print(f"高依赖（≥8 次/千字）：{len(high)} 篇" + ("" if not high else "——" + "、".join(r["name"] for r in high)))

    # 明细：只列有命中的，方便回填到 20 篇
    print("\n明细（仅列有命中的词）：")
    for r in rows:
        if r["a"] or r["b"]:
            print(f"  {r['name']}  制度：{fmt_hits(r['a_words'])}；文化：{fmt_hits(r['b_words'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
