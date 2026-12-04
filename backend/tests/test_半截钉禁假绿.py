import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["数据目录"] = str(Path(__file__).resolve().parent / "_testdata")

from app.main import app  # noqa: E402
from app.db import 连接  # noqa: E402
import app.db as dbmod  # noqa: E402
from app.modules import 只读口禁升  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path))
    from app import seed

    dbmod.数据目录 = Path(tmp_path)
    dbmod.库路径 = Path(tmp_path) / "桥纽.db"
    seed.初始化库()
    cli = TestClient(app)
    yield cli
    cli.close()


@pytest.fixture()
def 场景(client):
    assert client.post("/演示清台").status_code == 200
    pair = client.post("/演示成对").json()
    桥 = client.post("/演示建桥", json={"域号": "域甲"}).json()["桥号"]
    return {"甲": pair["甲端"], "乙": pair["乙端"], "桥": 桥}


def 口行(client, 口名):
    return next(r for r in client.get("/只读口表").json() if r["口名"] == 口名)


def test_半截钉拉起禁假只读绿(client, 场景):
    口 = 场景["甲"]
    声明 = client.post("/只读声明", json={"口名": 口}).json()
    assert 声明["只读徽"] == "亮"

    # 做半截：钉时缺
    c = 连接()
    try:
        c.execute("UPDATE 钉证 SET 钉时='' WHERE 钉号=?", (声明["钉号"],))
        c.commit()
        只读口禁升.启动校验(c)
        快 = 只读口禁升.单口快照(c, 口)
        assert 快["半截"] is True
        assert 快["只读徽"] == "灭" and 快["只读态"] == "未声明"
        assert 快["钉证"] == "无"
    finally:
        c.close()

    # 半截钉拉起后只读徽与升写按钮都得是未声明态
    行 = 口行(client, 口)
    assert 行["只读徽"] == "灭" and 行["只读态"] == "未声明"
    assert 行["半截"] is True

    # 禁假只读绿：拉升写只能是红「只读钉空」
    升 = client.post("/升写", json={"口名": 口, "钉号": 声明["钉号"]}).json()
    assert 升["结果"] == "红"
    assert 升["错码"] == "只读钉空"
    assert 升["只读徽"] != "亮"


def test_邻口钉证贴本口切开(client, 场景):
    甲, 乙 = 场景["甲"], 场景["乙"]
    d甲 = client.post("/只读声明", json={"口名": 甲}).json()
    d乙 = client.post("/只读声明", json={"口名": 乙}).json()

    # 把甲钉的钉证贴到乙：口名不符
    c = 连接()
    try:
        c.execute("UPDATE 钉证 SET 口名=? WHERE 钉号=?", (乙, d甲["钉号"]))
        c.commit()
        只读口禁升.启动校验(c)
    finally:
        c.close()

    甲行 = 口行(client, 甲)
    乙行 = 口行(client, 乙)
    # 甲钉被切走 → 甲失钉判半截，徽灭
    assert 甲行["半截"] is True and 甲行["只读徽"] == "灭" and 甲行["钉证"] == "无"
    # 乙沿用自己真钉，不被串
    assert 乙行["钉证"] == "有" and 乙行["只读徽"] == "亮"
    assert 乙行["钉号"] == d乙["钉号"]

    # 乙的升写仍看自己钉
    assert client.post("/升写", json={"口名": 乙, "钉号": d乙["钉号"]}).json()["结果"] == "红"
    # 甲失钉，升写红「只读钉空」
    assert client.post("/升写", json={"口名": 甲}).json()["错码"] == "只读钉空"


def test_假解钉票态不被冒充真票(client, 场景):
    口 = 场景["甲"]
    d = client.post("/只读声明", json={"口名": 口}).json()
    假 = client.post("/解钉", json={"口名": 口, "钉号": "只钉-假"}).json()
    assert 假["结果"] == "红" and 假["只读徽"] == "亮"
    # 假票不得清掉真只读徽
    assert 口行(client, 口)["只读徽"] == "亮"
    assert 口行(client, 口)["钉证"] == "有"
    # 假票落地可数
    assert client.get("/桥纽核").json()["假解钉票数"] >= 1
    # 升写仍红
    assert client.post("/升写", json={"口名": 口, "钉号": d["钉号"]}).json()["结果"] == "红"


def test_只钉号前缀与样张倒序(client):
    rows = client.get("/只读口表").json()
    # 无声明时口表按口名倒序
    if len(rows) >= 2:
        names = [r["口名"] for r in rows]
        assert names == sorted(names, reverse=True)

    # 料袋样张齐全且倒序
    for p in ("ro_port_ok", "ro_port_promote"):
        d = json.loads(
            (Path(__file__).resolve().parents[2] / "fixtures" / p / "样张.json").read_text(
                encoding="utf-8"
            )
        )
        items = d.get("口") or d.get("样张")
        names = [x["口名"] for x in items]
        assert names == sorted(names, reverse=True)
        raw = json.dumps(d, ensure_ascii=False)
        assert "mount" not in raw and "umount" not in raw
        if p == "ro_port_ok":
             for x in items:
                 assert x["只读徽"] == "亮" and x["钉号"].startswith("只钉-")
                 assert x["钉时"]
        else:
             for x in items:
                 assert x["结果"] == "红"
                 if not x["带钉"]:
                     assert x["错码"] == "只读钉空"
