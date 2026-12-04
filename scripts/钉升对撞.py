"""钉升对撞：只钉证与升写闸交错对撞自检。

用法：python scripts/钉升对撞.py
不依赖服务，直接对临时库跑模块入口；退出码非 0 表示有绿方无钉。
逐段：
  1. 声明只读 → 带钉升写必须红（只读禁升写）。
  2. 声明只读 → 无钉升写必须红（只读钉空）。
  3. 假解钉票 → 真只读徽不清，升写仍红。
  4. 真解钉 → 留揭钉，带揭钉升写才绿，且绿包必带钉号。
  5. 交错：甲只读未解时，乙口用甲的钉升写必须红（禁串证），且乙不得绿。
  6. 败方检查：任何「红」回包若结果为绿但钉号为空 → 直接判错。
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.db import 连接  # noqa: E402
import app.db as dbmod  # noqa: E402
from app.modules import 桥纽栈, 只读口禁升  # noqa: E402


def 新库(tmp: Path) -> "sqlite3.Connection":
    dbmod.数据目录 = tmp
    dbmod.库路径 = tmp / "桥纽.db"
    c = 连接()
    桥纽栈.初始化(c)
    只读口禁升.初始化(c)
    桥纽栈.演示清台(c)
    return c


def 判(名: str, 条件: bool, 详情: str = "") -> bool:
    print(f"[{'过' if 条件 else '败'}] {名}" + (f" — {详情}" if 详情 and not 条件 else ""))
    return 条件


def 绿方无钉(回: dict) -> bool:
    return 回.get("结果") == "绿" and not 回.get("钉号")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="钉升对撞_") as td:
        c = 新库(Path(td))
        try:
            对 = 桥纽栈.演示成对(c)
            桥 = 桥纽栈.演示建桥(c, "域甲")["桥号"]
            甲, 乙 = 对["甲端"], 对["乙端"]
            全过 = True

            d1 = 只读口禁升.声明只读(c, 甲)
            全过 &= 判("声明带只钉号", d1["结果"] == "绿" and d1["钉号"].startswith("只钉-"))

            r1 = 只读口禁升.升写(c, 甲, d1["钉号"])
            全过 &= 判("带钉升写红", r1["结果"] == "红" and r1["错码"] == "只读禁升写", str(r1))

            r2 = 只读口禁升.升写(c, 甲, "")
            全过 &= 判(
                "无钉升写红且固定错码",
                r2["结果"] == "红" and r2["错码"] == "只读钉空" and r2["钉号"] == "",
                str(r2),
            )

            r3 = 只读口禁升.可写挂(c, 甲, 桥)
            全过 &= 判("只读在钉可写挂红", r3["结果"] == "红" and r3["错码"] == "只读禁可写挂", str(r3))

            假 = 只读口禁升.解钉(c, 甲, "只钉-对撞假")
            全过 &= 判("假解钉票红且真徽未清", 假["结果"] == "红" and 假["只读徽"] == "亮", str(假))
            r4 = 只读口禁升.升写(c, 甲, d1["钉号"])
            全过 &= 判("假解钉后升写仍红", r4["结果"] == "红", str(r4))

            交错 = 只读口禁升.升写(c, 乙, d1["钉号"])
            全过 &= 判(
                "邻口串钉红",
                交错["结果"] == "红" and 交错["钉号"] == "" and not 绿方无钉(交错),
                str(交错),
            )
            乙快 = 只读口禁升.单口快照(c, 乙)
            全过 &= 判("乙口未被借证点亮", 乙快["只读徽"] == "灭" and 乙快["钉证"] == "无", str(乙快))

            真 = 只读口禁升.解钉(c, 甲, d1["钉号"])
            全过 &= 判("真解钉清态留揭钉", 真["结果"] == "绿" and 真["只读徽"] == "灭", str(真))
            揭 = c.execute(
                "SELECT 态 FROM 钉证 WHERE 钉号=? AND 口名=?", (d1["钉号"], 甲)
            ).fetchone()
            全过 &= 判("钉证落揭", 揭 is not None and 揭["态"] == "揭", str(揭))

            r5 = 只读口禁升.升写(c, 甲, d1["钉号"])
            全过 &= 判(
                "解钉清态后带揭钉升写绿",
                r5["结果"] == "绿" and r5["钉号"] == d1["钉号"],
                str(r5),
            )

            r6 = 只读口禁升.升写(c, 甲, "")
            全过 &= 判("无揭钉升写红", r6["结果"] == "红" and not 绿方无钉(r6), str(r6))

            筛 = [d1, r1, r2, r3, 假, r4, 交错, 真, r5, r6]
            全过 &= 判("全程无绿方无钉", not any(绿方无钉(x) for x in 筛))

            核 = 桥纽栈.桥纽核(c)
            全过 &= 判("桥纽核不漂移", 核["核对位"] == "通过", str(核["问题"]))
            全过 &= 判("半截钉数为零", 核["半截钉数"] == 0, str(核["半截钉数"]))

            print("\n对撞结论：" + ("全过" if 全过 else "有败方"))
            return 0 if 全过 else 1
        finally:
            c.close()


if __name__ == "__main__":
    raise SystemExit(main())
