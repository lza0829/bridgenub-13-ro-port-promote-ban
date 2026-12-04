import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["数据目录"] = str(Path(__file__).resolve().parent / "_testdata")

from app.main import app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path))
    from app import seed
    import app.db as dbmod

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


def test_只读后可写挂必须红(client, 场景):
    口, 桥 = 场景["甲"], 场景["桥"]
    声明 = client.post("/只读声明", json={"口名": 口}).json()
    挂 = client.post("/可写挂", json={"口名": 口, "桥号": 桥}).json()
    assert 挂["结果"] == "红"
    assert 挂["错码"] == "只读禁可写挂"
    assert 挂["只读徽"] == "亮"
    # 挂缆单不许因拒写落行
    assert client.get("/挂缆单").json() == []
    assert 口行(client, 口)["只读态"] == "只读"
    assert 声明["钉证"] == "有"


def test_只读不动对端口旁列(client, 场景):
    口 = 场景["甲"]
    client.post("/只读声明", json={"口名": 口})
    # 权威只在只读声明侧：对端口 / 挂缆单表不落第二份「只读态」列，
    # 对外列出的只读态是派生投影。
    对 = client.get("/对端口").json()[0]
    assert "只读态" not in 对 and "只读徽" not in 对
    甲端 = 场景["甲"]
    assert 对["甲端只读态"] == ("只读" if 对["甲端"] == 甲端 else 对["甲端只读态"])
    assert 对["甲端只读态"] == "只读"

    缆 = client.post("/可写挂", json={"口名": 口, "桥号": 场景["桥"]}).json()
    assert 缆["结果"] == "红"


def test_解钉后才许可写挂(client, 场景):
    口, 桥 = 场景["甲"], 场景["桥"]
    钉号 = client.post("/只读声明", json={"口名": 口}).json()["钉号"]

    假 = client.post("/解钉", json={"口名": 口, "钉号": "只钉-x"}).json()
    assert 假["结果"] == "红" and 假["只读徽"] == "亮"
    assert client.post("/可写挂", json={"口名": 口, "桥号": 桥}).json()["结果"] == "红"

    真 = client.post("/解钉", json={"口名": 口, "钉号": 钉号}).json()
    assert 真["结果"] == "绿" and 真["只读徽"] == "灭"
    assert 口行(client, 口)["钉证"] == "无"

    挂 = client.post("/可写挂", json={"口名": 口, "桥号": 桥}).json()
    assert 挂["结果"] == "绿" and 挂["缆号"]
    缆 = client.get("/挂缆单").json()
    assert len(缆) == 1 and 缆[0]["口名"] == 口


def test_未声明可写挂可通(client, 场景):
    口, 桥 = 场景["乙"], 场景["桥"]
    # 乙端属旁路域乙，桥在域甲：跨域串挂禁仍生效，先建乙桥
    assert client.post("/可写挂", json={"口名": 口, "桥号": 桥}).json()["结果"] == "红"
    桥乙 = client.post("/演示建桥", json={"域号": "域乙"}).json()["桥号"]
    挂 = client.post("/可写挂", json={"口名": 口, "桥号": 桥乙}).json()
    assert 挂["结果"] == "绿" and 挂["缆号"]


def test_半截钉忍禁可写挂(client, 场景):
    # 占位：半截钉单测由 test_半截钉禁假绿.py 覆盖，这里只保证可写挂入口有半钉闸
    口 = 场景["甲"]
    client.post("/只读声明", json={"口名": 口})
    # 人为做半截：清空钉时后拉起校验
    from app.db import 连接
    import app.db as dbmod
    from app.modules import 只读口禁升

    c = 连接()
    try:
        行 = c.execute("SELECT * FROM 钉证 WHERE 口名=?", (口,)).fetchone()
        c.execute("UPDATE 钉证 SET 钉时='' WHERE 钉号=?", (行["钉号"],))
        c.commit()
        只读口禁升.启动校验(c)
        快 = 只读口禁升.单口快照(c, 口)
        assert 快["半截"] and 快["只读徽"] == "灭"
        r = 只读口禁升.可写挂(c, 口, 场景["桥"])
        assert r["结果"] == "红" and r["错码"] == "只读钉空"
    finally:
        c.close()
