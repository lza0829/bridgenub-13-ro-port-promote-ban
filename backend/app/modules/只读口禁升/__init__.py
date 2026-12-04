"""只读口禁升：只读声明、只钉证、升写闸、可写挂闸。

权威单一：只读态以「只读声明」为唯一权威；钉证表只由声明服务写入，
对端口与挂缆单只做投影，不落第二份只读列（双写即错）。

入口分键：声明 / 升写 / 可写挂 各走独立路由；解钉单独一票。
- 只读在钉：升写、可写挂一律红。
- 解钉清态：声明删去，钉证改「揭」，留下的揭钉是升写对票。
- 升写绿必带钉号；回包缺钉一律固定错码「只读钉空」。
- 半截钉（钉时缺、态非钉、邻口贴错）拉起即判未声明，禁假只读绿。
"""
from __future__ import annotations

from app.modules import 桥纽栈

只钉前缀 = "只钉"
错码_只读钉空 = "只读钉空"
错码_只读禁升写 = "只读禁升写"
错码_只读禁可写挂 = "只读禁可写挂"


def 初始化(c) -> None:
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 只读声明 (
  口名 TEXT PRIMARY KEY,
  钉号 TEXT NOT NULL UNIQUE,
  只读徽 TEXT NOT NULL DEFAULT '亮',
  声明时 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '声明'
);
CREATE TABLE IF NOT EXISTS 钉证 (
  钉号 TEXT PRIMARY KEY,
  口名 TEXT NOT NULL,
  前缀 TEXT NOT NULL DEFAULT '只钉',
  钉时 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL DEFAULT '钉',
  来路 TEXT NOT NULL DEFAULT '声明',
  注 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 口闸账 (
  账号 TEXT PRIMARY KEY,
  口名 TEXT NOT NULL,
  入口 TEXT NOT NULL,
  结果 TEXT NOT NULL,
  错码 TEXT NOT NULL DEFAULT '',
  钉号 TEXT NOT NULL DEFAULT '',
  记时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 解钉票 (
  票号 TEXT PRIMARY KEY,
  口名 TEXT NOT NULL,
  钉号 TEXT NOT NULL DEFAULT '',
  结果 TEXT NOT NULL,
  错码 TEXT NOT NULL DEFAULT '',
  记时 TEXT NOT NULL
);
"""
    )
    c.commit()


def 启动校验(c) -> None:
    """拉起自检：半截钉 / 邻口贴错一律判半钉，声明徽灭，禁假只读绿。"""
    声明行 = c.execute("SELECT * FROM 只读声明").fetchall()
    for 声明 in 声明行:
        钉 = c.execute(
            "SELECT * FROM 钉证 WHERE 钉号=? AND 口名=?",
            (声明["钉号"], 声明["口名"]),
        ).fetchone()
        坏 = (
            钉 is None
            or 钉["态"] != "钉"
            or not (钉["钉时"] or "").strip()
            or 钉["前缀"] != 只钉前缀
        )
        if 坏:
            c.execute("UPDATE 只读声明 SET 只读徽='灭' WHERE 口名=?", (声明["口名"],))
            if 钉 is not None:
                c.execute(
                    "UPDATE 钉证 SET 态='半钉', 注=? WHERE 钉号=? AND 口名=?",
                    ("半截钉/邻口切开", 声明["钉号"], 声明["口名"]),
                )
    for 钉 in c.execute("SELECT * FROM 钉证 WHERE 态='钉'").fetchall():
        绑 = c.execute(
            "SELECT 1 FROM 只读声明 WHERE 口名=? AND 钉号=?",
            (钉["口名"], 钉["钉号"]),
        ).fetchone()
        if not 绑:
            c.execute(
                "UPDATE 钉证 SET 态='半钉', 注='无声明钉' WHERE 钉号=?",
                (钉["钉号"],),
            )
    c.commit()


def _活口(c, 口名: str):
    if not 口名:
        return None
    return c.execute(
        "SELECT * FROM 对端口 WHERE (甲端=? OR 乙端=?) AND 态='活'",
        (口名, 口名),
    ).fetchone()


def 单口快照(c, 口名: str) -> dict:
    """单口只读投影：唯一权威来自只读声明 + 钉证，不读对端口旁列。"""
    声明 = c.execute("SELECT * FROM 只读声明 WHERE 口名=?", (口名,)).fetchone()
    钉 = None
    if 声明:
        钉 = c.execute(
            "SELECT * FROM 钉证 WHERE 口名=? AND 钉号=?",
            (口名, 声明["钉号"]),
        ).fetchone()
    有效 = bool(
        声明
        and 钉
        and 声明["只读徽"] == "亮"
        and 钉["态"] == "钉"
        and 钉["前缀"] == 只钉前缀
        and (钉["钉时"] or "").strip()
        and 钉["口名"] == 声明["口名"]
    )
    if 有效:
        return {
            "口名": 口名,
            "只读态": "只读",
            "只读徽": "亮",
            "钉证": "有",
            "钉号": 钉["钉号"],
            "钉时": 钉["钉时"],
            "半截": False,
            "有声明": True,
        }
    return {
        "口名": 口名,
        "只读态": "未声明",
        "只读徽": "灭",
        "钉证": "无",
        "钉号": "",
        "钉时": "",
        "半截": 声明 is not None,
        "有声明": 声明 is not None,
    }


def _红(口名, 入口, 钉号, 错码, 旁注="", 徽="灭", 态=None) -> dict:
    # 升写回包缺钉须带固定错码「只读钉空」；旁注保留原拒因便于核对。
    if 入口 == "升写" and not 钉号 and 错码 != 错码_只读钉空:
        旁注 = 错码 if not 旁注 else f"{错码}/{旁注}"
        错码 = 错码_只读钉空
    return {
        "口名": 口名,
        "入口": 入口,
        "结果": "红",
        "错码": 错码,
        "钉号": 钉号,
        "旁注": 旁注,
        "只读徽": 徽,
        "只读态": 态 if 态 is not None else ("只读" if 徽 == "亮" else "未声明"),
    }


def _记(c, 口名, 入口, 结果, 错码, 钉号) -> None:
    c.execute(
        "INSERT INTO 口闸账(账号,口名,入口,结果,错码,钉号,记时) VALUES(?,?,?,?,?,?,?)",
        (桥纽栈.新号("闸"), 口名, 入口, 结果, 错码, 钉号, 桥纽栈.现在()),
    )


def 声明只读(c, 口名: str = "", 手填钉号: str = "") -> dict:
    """声明入口：只钉号禁运营手填；声明 + 钉证一次改齐。"""
    if 手填钉号:
        return _红(口名, "声明", 手填钉号, "只钉号禁手填", "运营禁填钉号")
    if not _活口(c, 口名):
        return _红(口名, "声明", "", "无活口")
    快 = 单口快照(c, 口名)
    if 快["只读态"] == "只读":
        return _红(口名, "声明", 快["钉号"], "已声明", "只读徽已亮", 徽="亮")
    旧 = c.execute("SELECT * FROM 只读声明 WHERE 口名=?", (口名,)).fetchone()
    if 旧:
        # 半截旧声明重声明：切掉旧钉，禁邻口串证
        c.execute("DELETE FROM 只读声明 WHERE 口名=?", (口名,))
        c.execute(
            "UPDATE 钉证 SET 态='半钉', 注='重声明切旧' WHERE 钉号=? AND 口名=?",
            (旧["钉号"], 口名),
        )
    钉时 = 桥纽栈.现在()
    钉号 = 桥纽栈.新号(只钉前缀)
    c.execute(
        "INSERT INTO 只读声明(口名,钉号,只读徽,声明时,态) VALUES(?,?,?,?,?)",
        (口名, 钉号, "亮", 钉时, "声明"),
    )
    c.execute(
        "INSERT INTO 钉证(钉号,口名,前缀,钉时,态,来路,注) VALUES(?,?,?,?,?,?,?)",
        (钉号, 口名, 只钉前缀, 钉时, "钉", "声明", ""),
    )
    _记(c, 口名, "声明", "绿", "", 钉号)
    c.commit()
    return {
        "口名": 口名,
        "入口": "声明",
        "结果": "绿",
        "错码": "",
        "钉号": 钉号,
        "旁注": "",
        "只读徽": "亮",
        "只读态": "只读",
        "钉时": 钉时,
        "钉证": "有",
    }


def 升写(c, 口名: str = "", 钉号: str = "") -> dict:
    """升写闸：只读在钉必须红；解钉清态后凭揭钉才绿；绿必带钉号。"""
    快 = 单口快照(c, 口名)
    if 快["半截"]:
        r = _红(口名, "升写", "", 错码_只读钉空, "半截钉禁升写")
    elif 快["只读态"] == "只读":
        if not 钉号:
            r = _红(口名, "升写", "", 错码_只读钉空, "只读缺钉", 徽="亮")
        elif 钉号 == 快["钉号"]:
            r = _红(口名, "升写", 钉号, 错码_只读禁升写, "只读在钉", 徽="亮")
        else:
            邻 = c.execute(
                "SELECT 1 FROM 钉证 WHERE 钉号=? AND 口名!=?",
                (钉号, 口名),
            ).fetchone()
            r = _红(
                口名,
                "升写",
                "",
                错码_只读钉空,
                "邻口钉证禁串" if 邻 else "钉证不符",
                徽="亮",
            )
    else:
        揭 = c.execute(
            "SELECT * FROM 钉证 WHERE 口名=? AND 态='揭' "
            "ORDER BY rowid DESC LIMIT 1",
            (口名,),
        ).fetchone()
        if 揭 and 钉号 and 钉号 == 揭["钉号"]:
            r = {
                "口名": 口名,
                "入口": "升写",
                "结果": "绿",
                "错码": "",
                "钉号": 钉号,
                "旁注": "解钉后升写",
                "只读徽": "灭",
                "只读态": "未声明",
            }
        elif not 钉号:
            r = _红(口名, "升写", "", 错码_只读钉空, "无揭钉")
        else:
            邻 = c.execute(
                "SELECT 1 FROM 钉证 WHERE 钉号=? AND 口名!=?",
                (钉号, 口名),
            ).fetchone()
            r = _红(
                口名,
                "升写",
                "",
                错码_只读钉空,
                "邻口钉证禁串" if 邻 else "无揭钉",
            )
    _记(c, 口名, "升写", r["结果"], r["错码"], r["钉号"])
    c.commit()
    return r


def 可写挂(c, 口名: str = "", 桥号: str = "") -> dict:
    """可写挂入口：只读在钉红；半截钉禁；未声明才许可写挂入桥。"""
    if not _活口(c, 口名):
        return _红(口名, "可写挂", "", "无活口")
    快 = 单口快照(c, 口名)
    if 快["只读态"] == "只读":
        r = _红(
            口名, "可写挂", 快["钉号"], 错码_只读禁可写挂, "只读在钉", 徽="亮"
        )
    elif 快["半截"]:
        r = _红(口名, "可写挂", "", 错码_只读钉空, "半截钉禁可写挂")
    else:
        try:
            m = 桥纽栈.挂缆入桥(c, 桥号, 口名)
        except 桥纽栈.桥纽异常 as e:
            r = _红(口名, "可写挂", "", str(e), "挂缆拒")
        else:
            r = {
                "口名": 口名,
                "入口": "可写挂",
                "结果": "绿",
                "错码": "",
                "钉号": "",
                "旁注": "",
                "只读徽": "灭",
                "只读态": "未声明",
                "缆号": m["缆号"],
            }
    _记(c, 口名, "可写挂", r["结果"], r["错码"], r["钉号"])
    c.commit()
    return r


def 解钉(c, 口名: str = "", 钉号: str = "") -> dict:
    """解钉入口：真票清态并留揭钉；假票清不掉真只读徽，单记红。"""
    声明 = c.execute("SELECT * FROM 只读声明 WHERE 口名=?", (口名,)).fetchone()
    票号 = 桥纽栈.新号("解票")
    ts = 桥纽栈.现在()
    if not 声明:
        c.execute(
            "INSERT INTO 解钉票(票号,口名,钉号,结果,错码,记时) VALUES(?,?,?,?,?,?)",
            (票号, 口名, 钉号, "假", "无只读声明", ts),
        )
        _记(c, 口名, "解钉", "红", "无只读声明", "")
        c.commit()
        return {
            "口名": 口名,
            "入口": "解钉",
            "结果": "红",
            "错码": "无只读声明",
            "钉号": "",
            "旁注": "假解钉票",
            "只读徽": "灭",
            "只读态": "未声明",
            "票号": 票号,
        }
    if not 钉号 or 钉号 != 声明["钉号"]:
        c.execute(
            "INSERT INTO 解钉票(票号,口名,钉号,结果,错码,记时) VALUES(?,?,?,?,?,?)",
            (票号, 口名, 钉号, "假", "假解钉票", ts),
        )
        _记(c, 口名, "解钉", "红", "假解钉票", 声明["钉号"])
        c.commit()
        return {
            "口名": 口名,
            "入口": "解钉",
            "结果": "红",
            "错码": "假解钉票",
            "钉号": 声明["钉号"],
            "旁注": "真只读徽未清",
            "只读徽": "亮",
            "只读态": "只读",
            "票号": 票号,
        }
    c.execute("DELETE FROM 只读声明 WHERE 口名=?", (口名,))
    c.execute(
        "UPDATE 钉证 SET 态='揭', 注='解钉' WHERE 钉号=? AND 口名=?",
        (钉号, 口名),
    )
    c.execute(
        "INSERT INTO 解钉票(票号,口名,钉号,结果,错码,记时) VALUES(?,?,?,?,?,?)",
        (票号, 口名, 钉号, "真", "", ts),
    )
    _记(c, 口名, "解钉", "绿", "", 钉号)
    c.commit()
    return {
        "口名": 口名,
        "入口": "解钉",
        "结果": "绿",
        "错码": "",
        "钉号": 钉号,
        "旁注": "留揭钉待升写",
        "只读徽": "灭",
        "只读态": "未声明",
        "票号": 票号,
    }


def 只读口表(c) -> list[dict]:
    """可声明只读的活口一行；样张按口名倒序回翻。"""
    行 = []
    见 = set()
    for 对 in c.execute(
        "SELECT * FROM 对端口 WHERE 态='活' ORDER BY 成对时 DESC"
    ).fetchall():
        for 口, 域 in ((对["甲端"], 对["甲域"]), (对["乙端"], 对["乙域"])):
            if 口 in 见:
                continue
            见.add(口)
            快 = 单口快照(c, 口)
            票 = c.execute(
                "SELECT 结果 FROM 解钉票 WHERE 口名=? AND 结果='真' "
                "ORDER BY rowid DESC LIMIT 1",
                (口,),
            ).fetchone()
            行.append(
                {
                    "口名": 口,
                    "域号": 域,
                    "只读态": 快["只读态"],
                    "只读徽": 快["只读徽"],
                    "钉证": 快["钉证"],
                    "钉号": 快["钉号"],
                    "钉时": 快["钉时"],
                    "半截": 快["半截"],
                    "解钉票": 票["结果"] if 票 else "无",
                }
            )
    行.sort(key=lambda x: x["口名"], reverse=True)
    return 行


def 总览增量(c) -> dict:
    口表 = 只读口表(c)
    return {
        "只读口数": sum(1 for x in 口表 if x["只读态"] == "只读"),
        "只读钉数": sum(1 for x in 口表 if x["钉证"] == "有"),
        "半截钉数": sum(1 for x in 口表 if x["半截"]),
    }


def 核段(c) -> dict:
    """桥纽核取数：口名 / 只读钉有无 / 升写结果，与只读口表同源。"""
    口表 = 只读口表(c)
    行 = []
    问题 = []
    for 口 in 口表:
        末 = c.execute(
            "SELECT 结果 FROM 口闸账 WHERE 口名=? AND 入口='升写' "
            "ORDER BY rowid DESC LIMIT 1",
            (口["口名"],),
        ).fetchone()
        行.append(
            {
                "口名": 口["口名"],
                "只读钉": 口["钉证"],
                "升写": 末["结果"] if 末 else "未试",
                "只读徽": 口["只读徽"],
                "只读态": 口["只读态"],
            }
        )
        if 口["半截"]:
            问题.append(f"半截钉{口['口名']}")
        if 口["只读徽"] == "亮" and 口["钉证"] != "有":
            问题.append(f"只读无钉{口['口名']}")
    # 假解钉票在票面单记红；核只数，不把一次性拒票算作长期漂移。
    return {
        "只读口核": 行,
        "只读钉数": sum(1 for x in 口表 if x["钉证"] == "有"),
        "半截钉数": sum(1 for x in 口表 if x["半截"]),
        "假解钉票数": c.execute(
            "SELECT COUNT(*) FROM 解钉票 WHERE 结果='假'"
        ).fetchone()[0],
        "问题": 问题,
    }
