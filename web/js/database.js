/* ============================================================================
 * 表浏览器  database.js
 * ----------------------------------------------------------------------------
 * 管理端页面：把后端 models.py 导出的 26 张表结构做成可浏览的界面。
 * 数据来源：schema-data.js（由 tools/export_schema.py 自动生成，不要手改）。
 *
 * 页面三块：
 *   左  —— 表列表（按域分组，支持搜索 + 域筛选）
 *   右  —— 选中表的详情（字段、约束与索引、引用关系）
 *   顶  —— 域筛选按钮 + 搜索框
 *
 * 交互约定：选中哪张表会写进地址栏 #t=表名，所以刷新和分享链接都能保持定位。
 * ==========================================================================*/
(function () {
  // 全部表结构；SCHEMA 由后端模型导出，缺失时退化为空数组，页面不至于白屏
  const TABLES = (window.SCHEMA && window.SCHEMA.tables) || [];

  // 域筛选项，第一个是「全部」；其余对应后端按业务域给表打的标签
  const DOMS = ["全部", "词条", "对局", "识别", "用户与运维", "改表新增", "运维"];

  const $ = (s) => document.querySelector(s);

  // 当前筛选状态：域、关键词、选中的表名
  let dom = "全部", kw = "", cur = null;

  // 转义 HTML：字段名和注释里可能出现 < >，直接拼进 innerHTML 会破坏结构
  const esc = (s) => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

  // 表名 → 表对象的索引，选中时 O(1) 取详情
  const byName = Object.fromEntries(TABLES.map(t => [t.name, t]));

  /* 反查「谁引用了我」：扫所有表的字段，凡外键指向本表的都算子引用。
     外键存成 "表名.字段名" 格式，所以按 "." 前段比对即可。 */
  function childrenOf(name){
    const out = [];
    TABLES.forEach(t => t.columns.forEach(c => {
      if (c.fk && c.fk.split(".")[0] === name) out.push(`${t.name}.${c.name}`);
    }));
    return out;
  }

  /* 按当前域 + 关键词过滤表。
     关键词同时匹配三种内容：表名、表说明、字段名 —— 这样输入 "snapshot_id"
     也能找到表的归属，比只搜表名好用。 */
  function listFiltered(){
    const k = kw.trim().toLowerCase();
    return TABLES.filter(t => {
      if (dom !== "全部" && t.domain !== dom) return false;
      if (!k) return true;
      return t.name.includes(k) || (t.desc || "").includes(k)
        || t.columns.some(c => c.name.includes(k));
    });
  }

  /* 渲染左侧列表：先按域归组，每组一个标题行（域 · 数量）
     每张表显示表名 + 列数 + 一句说明，当前选中的加 .on 高亮 */
  function renderList(){
    const items = listFiltered();
    const groups = {};
    items.forEach(t => (groups[t.domain] = groups[t.domain] || []).push(t));
    let h = "";
    if (!items.length) h = '<p class="hint" style="padding:12px">没有匹配的表。</p>';
    Object.keys(groups).forEach(g => {
      h += `<div class="domgrp">${g} · ${groups[g].length}</div>`;
      groups[g].forEach(t => {
        h += `<a class="it ${cur===t.name?"on":""}" data-t="${t.name}">
          <b>${t.name}</b><span>${t.columns.length} 列 · ${esc(t.desc || "")}</span></a>`;
      });
    });
    const box = $("#tlist"); box.innerHTML = h;
    // 列表是重建的，事件必须重新挂
    box.querySelectorAll(".it").forEach(el => el.onclick = () => select(el.dataset.t));
  }

  /* 渲染右侧详情，三块内容：
       ① 字段表：字段名（标 PK/FK）、类型、能否为空、外键指向、默认值
       ② 约束与索引：唯一约束、CHECK、普通/唯一索引，名称缺失时显示「—」
       ③ 引用关系：本表指向谁（外键）、谁引用本表（子表）
     末尾补一句主键与删除策略说明。 */
  function renderDetail(name){
    const t = byName[name];
    if (!t) return;

    const pk = t.columns.filter(c => c.pk).map(c => c.name);
    const fks = t.columns.filter(c => c.fk);
    const kids = childrenOf(name);

    // ① 字段行
    const rows = t.columns.map(c => `<tr>
      <td><code>${c.name}</code>${c.pk?' <span class="tag pk">PK</span>':''}${c.fk?' <span class="tag fk">FK</span>':''}</td>
      <td><span class="mute">${esc(c.type)}</span></td>
      <td>${c.nullable?'<span class="mute">可空</span>':'<span class="bad">必填</span>'}</td>
      <td>${c.fk?`<code>${esc(c.fk)}</code>`:'<span class="mute">—</span>'}</td>
      <td>${c.default!=null?`<span class="mute">${esc(c.default)}</span>`:'<span class="mute">—</span>'}</td>
    </tr>`).join("");

    // ② 三类约束合并成同一张表，用「类型」列区分
    const cons = [];
    (t.unique||[]).forEach(u => cons.push(`<tr><td>唯一</td><td><code>${u.name?esc(u.name):"—"}</code></td>
      <td>${u.cols.map(c=>`<code>${c}</code>`).join(", ")}</td></tr>`));
    (t.checks||[]).forEach(c => cons.push(`<tr><td>CHECK</td><td><code>${c.name?esc(c.name):"—"}</code></td>
      <td><span class="mute">${esc(c.sql)}</span></td></tr>`));
    (t.indexes||[]).forEach(i => cons.push(`<tr><td>${i.unique?"唯一索引":"索引"}</td>
      <td><code>${i.name?esc(i.name):"—"}</code></td><td>${i.cols.map(c=>`<code>${c}</code>`).join(", ")}</td></tr>`));

    $("#detail").innerHTML = `
      <div style="display:flex;justify-content:space-between;gap:10px;align-items:baseline;flex-wrap:wrap">
        <div>
          <div class="kicker">${t.domain}</div>
          <h2 style="margin:4px 0 2px"><code style="font-size:19px;background:none;padding:0">${t.name}</code></h2>
          <p style="margin:0">${esc(t.desc || "")}</p>
        </div>
        <span class="tag">${t.columns.length} 列</span>
      </div>

      <h3>字段</h3>
      <div class="tw"><table>
        <thead><tr><th>字段</th><th>类型</th><th>空值</th><th>外键</th><th>默认</th></tr></thead>
        <tbody>${rows}</tbody></table></div>

      <h3>约束与索引</h3>
      ${cons.length?`<div class="tw"><table>
        <thead><tr><th>类型</th><th>名称</th><th>列 / 条件</th></tr></thead>
        <tbody>${cons.join("")}</tbody></table></div>`:'<p class="hint">无额外约束。</p>'}

      <h3>引用关系</h3>
      <div class="grid g2">
        <div class="card flat"><div class="kicker">指向（本表外键）</div>
          <p style="margin:6px 0 0">${fks.length?fks.map(c=>`<code>${c.name}</code> → <code>${esc(c.fk)}</code>`).join("<br>"):'<span class="mute">无外键</span>'}</p></div>
        <div class="card flat"><div class="kicker">被引用（子表）</div>
          <p style="margin:6px 0 0">${kids.length?kids.map(k=>`<code>${k}</code>`).join("<br>"):'<span class="mute">暂无子表</span>'}</p></div>
      </div>

      <p class="hint" style="margin-top:12px">主键：${pk.map(p=>`<code>${p}</code>`).join("、")||"—"}。
      删除策略：SQLite 外键默认 RESTRICT，软删除用 <code>deleted_at</code>（仅 snapshot）。</p>`;
  }

  /* 选中一张表：更新高亮、写地址栏、刷新详情、滚回顶部 */
  function select(name){
    cur = name; location.hash = "t=" + name;
    renderList(); renderDetail(name);
    window.scrollTo({top: 0, behavior: "smooth"});
  }

  /* 初始化：域按钮、搜索框（120ms 防抖，避免每敲一个字母就重排列表）、
     以及根据地址栏 hash 决定首屏打开哪张表（默认第一张）。 */
  function init(){
    $("#doms").innerHTML = DOMS.map(d => `<button data-d="${d}" class="${d===dom?"on":""}">${d}</button>`).join("");
    $("#doms").onclick = (e) => {
      const b = e.target.closest("button"); if (!b) return;
      dom = b.dataset.d;
      document.querySelectorAll("#doms button").forEach(x => x.classList.toggle("on", x === b));
      renderList();
    };
    let timer = 0;
    $("#q").oninput = (e) => {
      clearTimeout(timer);
      timer = setTimeout(() => { kw = e.target.value; renderList(); }, 120);
    };
    renderList();
    // 支持 database.html#t=snapshot 直接定位；hash 里的表名不存在就退回第一张
    const m = location.hash.match(/t=([\w]+)/);
    select(m && byName[m[1]] ? m[1] : (TABLES[0] && TABLES[0].name));
  }
  init();
})();
