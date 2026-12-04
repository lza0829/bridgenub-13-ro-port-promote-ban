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
    rows = client.get("/只读口表").json()
    return next(r for r in rows if r["口名"] == 口名)


def test_只读声明成功口名钉号钉时可核(client, 场景):
    口 = 场景["甲"]
    声明 = client.post("/只读声明", json={"口名": 口}).json()
    assert 声明["结果"] == "绿"
    assert 声明["只读徽"] == "亮" and 声明["只读态"] == "只读"
    assert 声明["钉号"].startswith("只钉-") and 声明["钉时"]

    行 = 口行(client, 口)
    assert 行["口名"] == 口
    assert 行["只读徽"] == "亮"
    assert 行["钉证"] == "有" and 行["钉号"] == 声明["钉号"]
    assert 行["钉时"] == 声明["钉时"]
    assert 行["只读态"] == "只读"

    钉 = client.get("/钉证").json()
    assert any(x["钉号"] == 声明["钉号"] and x["口名"] == 口 for x in 钉)
    核 = client.get("/桥纽核").json()
    核行 = next(x for x in 核["只读口核"] if x["口名"] == 口)
    assert 核行["只读钉"] == "有"


def test_只读后升写必须红(client, 场景):
    口 = 场景["甲"]
    钉号 = client.post("/只读声明", json={"口名": 口}).json()["钉号"]

    带钉 = client.post("/升写", json={"口名": 口, "钉号": 钉号}).json()
    assert 带钉["结果"] == "红"
    assert 带钉["错码"] == "只读禁升写"
    assert 带钉["只读徽"] == "亮"

    缺钉 = client.post("/升写", json={"口名": 口}).json()
    assert 缺钉["结果"] == "红"
    assert 缺钉["错码"] == "只读钉空"
    assert 缺钉["钉号"] == ""
    assert 缺钉["只读徽"] == "亮"

    # 解钉清态后才许升写；假票不许清徽
    假 = client.post("/解钉", json={"口名": 口, "钉号": "只钉-nope"}).json()
    assert 假["结果"] == "红" and 假["只读徽"] == "亮"
    assert client.post("/升写", json={"口名": 口, "钉号": 钉号}).json()["结果"] == "红"

    真 = client.post("/解钉", json={"口名": 口, "钉号": 钉号}).json()
    assert 真["结果"] == "绿" and 真["只读徽"] == "灭"
    行 = 口行(client, 口)
    assert 行["只读态"] == "未声明" and 行["钉证"] == "无"

    升 = client.post("/升写", json={"口名": 口, "钉号": 钉号}).json()
    assert 升["结果"] == "绿" and 升["钉号"] == 钉号


def test_升写回包缺钉固定错码(client, 场景):
    口 = 场景["甲"]
    client.post("/只读声明", json={"口名": 口})
    缺 = client.post("/升写", json={"口名": 口}).json()
    assert 缺["错码"] == "只读钉空" and 缺["钉号"] == ""


def test_邻口钉证禁串(client, 场景):
    甲, 乙 = 场景["甲"], 场景["乙"]
    钉号 = client.post("/只读声明", json={"口名": 甲}).json()["钉号"]
    串 = client.post("/升写", json={"口名": 乙, "钉号": 钉号}).json()
    assert 串["结果"] == "红" and 串["错码"] == "只读钉空"
    assert 串["旁注"] == "邻口钉证禁串"
    # 邻口仍无钉、未被借证点亮
    b = 口行(client, 乙)
    assert b["只读徽"] == "灭" and b["钉证"] == "无"


def test_只钉号禁运营手填(client, 场景):
    口 = 场景["甲"]
    r = client.post("/只读声明", json={"口名": 口, "手填钉号": "只钉-运营"}).json()
    assert r["结果"] == "红" and r["错码"] == "只钉号禁手填"
    assert 口行(client, 口)["只读徽"] == "灭"


def test_升写闸账与核同源(client, 场景):
    口 = 场景["甲"]
    client.post("/只读声明", json={"口名": 口})
    client.post("/升写", json={"口名": 口})
    账 = client.get("/口闸账").json()
    assert 账[0]["入口"] == "升写" and 账[0]["结果"] == "红"
    核 = client.get("/桥纽核").json()
    核行 = next(x for x in 核["只读口核"] if x["口名"] == 口)
    assert 核行["升写"] == "红"
    assert 核["只读钉数"] == 1
    # 只读徽与钉有无：桥纽核与只读口表同源
    assert 核行["只读钉"] == 口行(client, 口)["钉证"]
