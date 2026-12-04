from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import 连接
from app.modules import 桥纽栈, 只读口禁升

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "桥纽"}


@api.get("/总览")
def 总览():
    c = 连接()
    try:
        return 桥纽栈.总览(c)
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/网域袋")
def 列域():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 网域袋 ORDER BY 入册时, 域号").fetchall()]
    c.close()
    return rows


@api.get("/对端口")
def 列对():
    c = 连接()
    try:
        全部 = [行(r) for r in c.execute(
            "SELECT * FROM 对端口 ORDER BY 成对时 DESC").fetchall()]
        # 只读态为派生投影，权威仍在只读声明侧；此处不落第二份列。
        for r in 全部:
            r["甲端只读态"] = 只读口禁升.单口快照(c, r["甲端"])["只读态"]
            r["乙端只读态"] = 只读口禁升.单口快照(c, r["乙端"])["只读态"]
        return 全部
    finally:
        c.close()


@api.get("/桥盘台")
def 列桥():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 桥盘台 ORDER BY 建时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/挂缆单")
def 列缆():
    c = 连接()
    try:
        rows = [行(r) for r in c.execute(
            "SELECT * FROM 挂缆单 ORDER BY 挂时 DESC").fetchall()]
        # 挂缆单与对端口只读态同动：同样派生，不落库。
        for r in rows:
            r["只读态"] = 只读口禁升.单口快照(c, r["口名"])["只读态"]
        return rows
    finally:
        c.close()


@api.get("/通断试")
def 列试():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 通断试 ORDER BY 记时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/拆缆账")
def 列拆():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 拆缆账 ORDER BY 记时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/桥纽核")
def 核():
    c = 连接()
    try:
        return 桥纽栈.桥纽核(c)
    finally:
        c.close()


@api.post("/演示清台")
def 清台():
    c = 连接()
    try:
        return 桥纽栈.演示清台(c)
    finally:
        c.close()


@api.post("/演示成对")
def 成对():
    c = 连接()
    try:
        return 桥纽栈.演示成对(c)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 建桥体(BaseModel):
    域号: str = "域甲"


@api.post("/演示建桥")
def 建桥(body: 建桥体):
    c = 连接()
    try:
        return 桥纽栈.演示建桥(c, body.域号)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 挂缆体(BaseModel):
    桥号: str = ""
    口名: str = ""


@api.post("/挂缆入桥")
def 挂缆(body: 挂缆体):
    c = 连接()
    try:
        return 桥纽栈.挂缆入桥(c, body.桥号, body.口名)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 忙体(BaseModel):
    缆号: str = ""


@api.post("/占忙点")
def 占忙(body: 忙体):
    c = 连接()
    try:
        return 桥纽栈.占忙点(c, body.缆号)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 拆体(BaseModel):
    缆号: str


@api.post("/强拆挂缆")
def 强拆(body: 拆体):
    c = 连接()
    try:
        return 桥纽栈.强拆挂缆(c, body.缆号)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 试体(BaseModel):
    源口: str = ""
    目标口: str = ""


@api.post("/通断一试")
def 一试(body: 试体):
    c = 连接()
    try:
        return 桥纽栈.通断一试(c, body.源口, body.目标口)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 声明体(BaseModel):
    口名: str = ""
    手填钉号: str = ""


@api.post("/只读声明")
def 声明(body: 声明体):
    c = 连接()
    try:
        return 只读口禁升.声明只读(c, body.口名, body.手填钉号)
    finally:
        c.close()


class 升写体(BaseModel):
    口名: str = ""
    钉号: str = ""


@api.post("/升写")
def 升写(body: 升写体):
    c = 连接()
    try:
        return 只读口禁升.升写(c, body.口名, body.钉号)
    finally:
        c.close()


class 可写挂体(BaseModel):
    口名: str = ""
    桥号: str = ""


@api.post("/可写挂")
def 可写挂(body: 可写挂体):
    c = 连接()
    try:
        return 只读口禁升.可写挂(c, body.口名, body.桥号)
    finally:
        c.close()


class 解钉体(BaseModel):
    口名: str = ""
    钉号: str = ""


@api.post("/解钉")
def 解钉(body: 解钉体):
    c = 连接()
    try:
        return 只读口禁升.解钉(c, body.口名, body.钉号)
    finally:
        c.close()


@api.get("/只读口表")
def 只读口表():
    c = 连接()
    try:
        return 只读口禁升.只读口表(c)
    finally:
        c.close()


@api.get("/钉证")
def 钉证():
    c = 连接()
    rows = [行(r) for r in c.execute(
        "SELECT * FROM 钉证 ORDER BY rowid DESC").fetchall()]
    c.close()
    return rows


@api.get("/口闸账")
def 口闸账():
    c = 连接()
    rows = [行(r) for r in c.execute(
        "SELECT * FROM 口闸账 ORDER BY rowid DESC").fetchall()]
    c.close()
    return rows


@api.get("/解钉票")
def 解钉票():
    c = 连接()
    rows = [行(r) for r in c.execute(
        "SELECT * FROM 解钉票 ORDER BY rowid DESC").fetchall()]
    c.close()
    return rows
