/* ============================================================================
 * 节点速查  nodes.js
 * ----------------------------------------------------------------------------
 * 玩家侧页面：把 21 类节点的五维取值摊开成一张可搜索、可排序的表，
 * 并且能切换目标模式实时看到「同一个节点在不同玩法下值多少分」。
 *
 * 数据来源：node-data.js（与地图规划器共用同一份数值，不另存一套）。
 * 页面三块：
 *   工具条 —— 搜索框 / 排序按钮 / 模式下拉
 *   主表   —— 节点名 + 五维 + 当前模式得分（负分标红）
 *   抽屉   —— 点任意一行弹出，显示五维条形图 + 四种模式得分对比
 * ==========================================================================*/
(function () {
  const D = window.NODE_DATA;
  const { types: TYPES, value: VALUE, modes: MODES, dims: DIMS } = D;

  const $ = (s) => document.querySelector(s);

  // 界面状态：关键词、当前模式、排序方式
  let kw = "", mode = "safe_clear", sort = "default";

  /* 单节点得分。公式必须和 planner.js 里完全一致，否则速查页说「+0.35」
     而规划器算出来是别的数，玩家会以为工具算错了。
     风险项是减法；成本项固定按 0.1 乘权重。 */
  const score = (type, w) => {
    const v = VALUE[type] || [0.25,0.25,0.3,0.15,0.2];   // 未登记类型给中性值
    return w[0]*v[0] + w[1]*v[1] - w[2]*v[2] + w[3]*v[3] + w[4]*v[4] - w[5]*0.1;
  };

  // 得分统一显示三位小数并带正负号，方便一眼分辨收益/亏损
  const fmt = (n) => (n >= 0 ? "+" : "") + n.toFixed(3);

  /* 先按关键词过滤，再按当前排序方式重排。
     四种排序各自对应一个维度下标：风险=2、目标=4、信息（VOI）=3；
     「按当前得分」则用当前模式的权重实时算分排序。 */
  function rows(){
    let list = TYPES.filter(t => !kw || t.name.includes(kw) || t.desc.includes(kw));
    const w = MODES[mode].w;
    if (sort === "risk") list = list.slice().sort((a,b)=>VALUE[b.name][2]-VALUE[a.name][2]);
    if (sort === "goal") list = list.slice().sort((a,b)=>VALUE[b.name][4]-VALUE[a.name][4]);
    if (sort === "voi") list = list.slice().sort((a,b)=>VALUE[b.name][3]-VALUE[a.name][3]);
    if (sort === "score") list = list.slice().sort((a,b)=>score(b.name,w)-score(a.name,w));
    return list;
  }

  /* 渲染主表：每行一个节点，五维各一列，最后一列是当前模式下的得分。
     风险列固定红色（它是负向项），得分列按正负切换颜色。 */
  function render(){
    const w = MODES[mode].w;
    const list = rows();
    $("#rows").innerHTML = list.map(t => {
      const v = VALUE[t.name];
      const s = score(t.name, w);
      return `<tr data-n="${t.name}" style="cursor:pointer">
        <td><b>${t.name}</b><div class="mute" style="font-size:11px">${t.desc}</div></td>
        <td class="num">${v[0].toFixed(2)}</td><td class="num">${v[1].toFixed(2)}</td>
        <td class="num bad">${v[2].toFixed(2)}</td><td class="num">${v[3].toFixed(2)}</td>
        <td class="num">${v[4].toFixed(2)}</td>
        <td class="num ${s>=0?'ok':'bad'}">${fmt(s)}</td>
      </tr>`;
    }).join("") || '<tr><td colspan="7" class="mute">没有匹配的节点。</td></tr>';
    // 点行开抽屉（表格重建后需要重新挂事件）
    document.querySelectorAll("#rows tr[data-n]").forEach(tr => {
      tr.onclick = () => open(tr.dataset.n);
    });
  }

  /* 详情抽屉：
       五维条形图 —— 宽度 = 取值 × 100%，风险那一根染红以便区分正负向
       得分对比   —— 同一节点在四种模式下的得分，当前模式高亮
     这样玩家能直接看出「羽瞰点在追结局下和速通下差多少」。 */
  function open(name){
    const t = TYPES.find(x => x.name === name);
    const v = VALUE[name];

    const bars = DIMS.map((d, i) => `
      <div style="margin-bottom:9px">
        <div style="display:flex;justify-content:space-between;font-size:12px;color:var(--dim)">
          <span>${d}</span><span style="font-family:var(--mono)">${v[i].toFixed(2)}</span></div>
        <div class="bar"><i style="width:${Math.round(v[i]*100)}%;
          background:${i===2?'var(--blood)':'var(--cyan)'}"></i></div>
      </div>`).join("");

    const scores = Object.entries(MODES).map(([k,m]) => {
      const s = score(name, m.w);
      const on = k === mode;
      return `<tr style="${on?'background:rgba(63,224,200,.07)':''}">
        <td>${m.name}${on?' <span class="tag">当前</span>':''}</td>
        <td class="num ${s>=0?'ok':'bad'}">${fmt(s)}</td></tr>`;
    }).join("");

    $("#dbody").innerHTML = `
      <div class="kicker">NODE</div>
      <h2 style="margin:4px 0 4px">${name}</h2>
      <p style="margin-top:0">${t.desc}</p>
      <h3>五维取值</h3>${bars}
      <h3>各模式得分</h3>
      <div class="tw"><table><thead><tr><th>模式</th><th class="num">得分</th></tr></thead>
      <tbody>${scores}</tbody></table></div>
      <p class="hint" style="margin-top:12px">得分 = 加权求和 − 成本×0.1。风险为负向项，
      所以高风险节点在「稳健通关」下可能为负。</p>`;
    $("#drawer").classList.add("on");
  }

  /* 初始化：填充模式下拉、排序按钮，绑定搜索（这里不做防抖，数据只有 21 行） */
  function init(){
    $("#mode").innerHTML = Object.entries(MODES)
      .map(([k,m]) => `<option value="${k}" ${k===mode?"selected":""}>${m.name}</option>`).join("");
    $("#mode").onchange = (e) => { mode = e.target.value; render(); };

    const sorts = [["default","默认顺序"],["score","按当前得分"],["risk","按风险"],["goal","按目标相关"],["voi","按信息价值"]];
    $("#sorts").innerHTML = sorts.map(([k,label],i) =>
      `<button data-s="${k}" class="${i===0?"on":""}">${label}</button>`).join("");
    $("#sorts").onclick = (e) => {
      const b = e.target.closest("button"); if (!b) return;
      sort = b.dataset.s;
      document.querySelectorAll("#sorts button").forEach(x => x.classList.toggle("on", x === b));
      render();
    };

    $("#q").oninput = (e) => { kw = e.target.value.trim(); render(); };
    render();
  }
  init();
})();
