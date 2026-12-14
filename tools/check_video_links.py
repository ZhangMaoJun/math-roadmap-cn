"""外部视频链接可达性检查（纯标准库）。

设计原则：诚实分类，不把"网络不可达"误报成"链接失效"。
- OK      HTTP 2xx/3xx，链接可达
- FAIL    明确的 404/410，链接失效
- UNKNOWN 反爬(403/412/429)、超时、DNS/SSL 错误、网络不可达 —— 不是链接失效的证据
- SKIP    YouTube —— 国内不可直连，按项目护栏只作溯源，不作为可达性结论

退出码：仅存在 FAIL 时返回 1；其余返回 0。
用法：python tools/check_video_links.py [markdown路径]
"""
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_MD = Path(__file__).resolve().parent.parent / "roadmap" / "38-外部视频资源映射.md"
TIMEOUT = 8  # 秒，避免长时间挂起
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 " \
     "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"

UNKNOWN_CODES = {400, 401, 403, 405, 406, 408, 409, 412, 429, 451, 500, 502, 503, 504}
FAIL_CODES = {404, 410}


def extract_links(text: str):
    """从 Markdown 提取 http(s) 链接，去重保序。"""
    out, seen = [], set()
    for m in re.finditer(r"\[[^\]]*\]\((https?://[^)]+)\)", text):
        url = m.group(1).rstrip("/")
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out


def classify(url: str):
    if "youtube.com" in url or "youtu.be" in url:
        return "SKIP", "国内不可直连，按护栏只作溯源"

    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            code = resp.getcode()
    except urllib.error.HTTPError as e:
        code = e.code
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return "UNKNOWN", f"网络层失败：{type(e).__name__}"

    if code in FAIL_CODES:
        return "FAIL", f"HTTP {code}"
    if code in UNKNOWN_CODES:
        return "UNKNOWN", f"HTTP {code}（反爬或临时故障，非失效证据）"
    if 200 <= code < 400:
        return "OK", f"HTTP {code}"
    return "UNKNOWN", f"HTTP {code}（未分类）"


def main():
    md = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_MD
    if not md.exists():
        print(f"找不到文件：{md}")
        return 2

    links = extract_links(md.read_text(encoding="utf-8"))
    counts = {"OK": 0, "FAIL": 0, "UNKNOWN": 0, "SKIP": 0}
    for url in links:
        status, reason = classify(url)
        counts[status] += 1
        print(f"[{status:<7}] {reason}\n          {url}")

    print("\n=== 汇总 ===")
    print("  ".join(f"{k}={v}" for k, v in counts.items()))
    print("退出码规则：仅 FAIL>0 时返回 1；UNKNOWN 不计失败（墙/反爬不是失效）")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
