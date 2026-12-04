import React, { useEffect, useState } from "react";
import { 取, 发 } from "../api.js";
import Table from "../Table.jsx";

// 连通屏只读徽与桥纽核钉有无同源：每轮都从服务端重取，禁本地加减。
export default function 只读口() {
  const [口表, set口表] = useState([]);
  const [核, set核] = useState(null);
  const [选, set选] = useState("");
  const [错, set错] = useState("");
  const [回, set回] = useState(null);

  const 刷新 = async () => {
    set错("");
    try {
      const [p, k] = await Promise.all([取("/只读口表"), 取("/桥纽核")]);
      set口表(p);
      set核(k);
      if (!选 && p.length) set选(p[0].口名);
    } catch (e) {
      set错(String(e.message || e));
    }
  };
  useEffect(() => { 刷新(); }, []);

  const 跑 = async (path, body) => {
    set错("");
    try {
      const r = await 发(path, body);
      set回(r);
      await 刷新();
    } catch (e) {
      set错(String(e.message || e));
    }
  };

  const 现行 = 口表.find((x) => x.口名 === 选);
  const 核行 = (核?.只读口核 || []).find((x) => x.口名 === 选);
  // 同源徽：以桥纽核「只读钉」为准，再回落到口表钉证。
  const 钉有 = 核行 ? 核行.只读钉 : 现行?.钉证;
  const 徽亮 = 钉有 === "有" && 现行?.只读徽 === "亮";
  const 已声明 = 现行?.只读态 === "只读" && 徽亮;

  const 钉号 = 现行?.钉号 || "";

  return (
    <div className="卡">
      <h2>只读口</h2>
      <p>
        只读声明、升写闸、可写挂三入口分键；只读徽与桥纽核钉有无同源跳变。
        只读在钉：升写、可写挂必须红；解除声明同时清只读态与钉证，之后才许升写。
      </p>

      <div className="钮行">
        <select value={选} onChange={(e) => set选(e.target.value)}>
          {口表.map((x) => (
            <option key={x.口名} value={x.口名}>{x.口名}</option>
          ))}
        </select>
        <button onClick={刷新}>刷新</button>
      </div>

      {现行 && (
        <p>
          口名 <b>{现行.口名}</b> · 域 {现行.域号} ·{" "}
          <span className={徽亮 ? "徽亮" : "徽灭"}>只读徽：{徽亮 ? "亮" : "灭"}</span>{" "}
          · 只读钉：{钉有 || "无"}
          {现行.钉时 && <> · 钉时 {现行.钉时}</>}
          {现行.半截 && <span className="漂"> · 半截钉</span>}
        </p>
      )}

      <div className="钮行">
        <button
          className="主"
          onClick={() => 跑("/只读声明", { 口名: 选 })}
        >
          声明只读
        </button>
        {/* 升写 / 可写挂不再因无钉而禁用：无钉点击必须以红「只读钉空」回包 */}
        <button className="次主" onClick={() => 跑("/升写", { 口名: 选, 钉号 })}>
          升写{已声明 ? "（只读禁升）" : ""}
        </button>
        <button onClick={() => 跑("/可写挂", { 口名: 选 })}>可写挂</button>
        <button
          disabled={!钉号 || !已声明}
          onClick={() => 跑("/解钉", { 口名: 选, 钉号 })}
        >
          解钉
        </button>
      </div>

      {错 && <p className="错">{错}</p>}
      {回 && (
        <p className={回.结果 === "绿" ? "过" : "漂"}>
          {回.入口}：{回.结果}
          {回.错码 && ` · 错码 ${回.错码}`}
          {回.钉号 && ` · 钉 ${回.钉号}`}
          {!回.钉号 && 回.入口 === "升写" && " · 钉栏空"}
        </p>
      )}

      <Table rows={口表} />
    </div>
  );
}
