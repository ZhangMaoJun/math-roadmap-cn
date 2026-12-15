"""本地同步备份：给仓库做第一层冗余（同机、同盘之外的第二个存储位置）。

做两件事：
  1. 单文件 bundle（全历史，316K 左右）：方便拷到 U 盘/网盘/别的机器
     → <target>/math-roadmap-cn-YYYYMMDD.bundle
  2. bare mirror（若不存在则 clone --mirror，存在则 remote update 同步）
     → <target>/math-roadmap-cn.git

诚实边界（20 篇第六节）：
  这只是"冗余"的第一层——**同一台电脑里**的第二个位置。
  真正的冗余（异地、离线、多介质）没做到：电脑坏了/丢了，两个都在里面。
  要真正冗余，把那个 .bundle 拷到 U 盘或另一台设备上。

用法：
    python tools/backup_local.py                 # 默认备份到 D:/backup
    python tools/backup_local.py E:/some_dir     # 指定目录
退出码：出错 1，成功 0。
"""

import datetime
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TARGET = Path("D:/backup")


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("FAILED:", " ".join(str(c) for c in cmd))
        print(r.stdout[-800:])
        print(r.stderr[-800:])
        sys.exit(1)
    return r.stdout.strip()


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TARGET
    target.mkdir(parents=True, exist_ok=True)

    date = datetime.date.today().strftime("%Y%m%d")
    bundle = target / f"math-roadmap-cn-{date}.bundle"

    # 1. bundle（覆盖当天同名文件）
    run(["git", "bundle", "create", str(bundle), "--all"], cwd=ROOT)
    verify = run(["git", "bundle", "verify", str(bundle)], cwd=ROOT)
    print(f"bundle OK: {bundle} ({bundle.stat().st_size // 1024} KB)")
    print("  verify:", verify.splitlines()[-1] if verify else "(no output)")

    # 2. mirror（存在则同步，不存在则首次 clone）
    mirror = target / "math-roadmap-cn.git"
    if mirror.exists():
        run(["git", "-C", str(mirror), "remote", "update"], cwd=ROOT)
        print(f"mirror updated: {mirror}")
    else:
        run(["git", "clone", "--mirror", "-q", str(ROOT), str(mirror)], cwd=ROOT)
        print(f"mirror created: {mirror}")

    head = run(["git", "-C", str(mirror), "log", "-1", "--oneline"], cwd=ROOT)
    print("mirror HEAD:", head)
    print("提醒：同机备份 ≠ 真冗余。把 .bundle 拷到 U 盘/另一台设备，才算异地/离线。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
