/* ============================================================================
 * 黑流树海地图规划  planner.js  v5.3
 * ----------------------------------------------------------------------------
 * 一句话：选一张主地图构造 → 画布画出网格与起终点 → 在格子上放节点 →
 *         按行动力搜出 Top-3 走法。
 *
 * 布局对应（planner.html）：
 *   节点栏          —— 三段分组（固定可见 / 险路类 / 追猎类）+ 其他 + 工具笔
 *   顶部工具条      —— 撤销、重做、清空、保存本机、四个开关、节点表、导入导出
 *   「主地图构造」  —— 左侧缩略图列表（1.1、1.2…），点一下即加载
 *   画布            —— 深空底 + 网格；起点黄、终点红、已标注实圈、未标注虚圈
 *   底部结果条      —— 构造摘要、目标模式、行动力、Top-3 路线、逐步明细
 *
 * 数据（map-data.js，由 tools/gen_map_data.py 生成）每张构造含：
 *   cols/rows        网格列数与行数（gridShape 是 [列,行]，已修正）
 *   nodes            { "r,c": "类型" } 只含有确定类型的格子
 *   slots            [ "r,c", ... ]    全部可通行格（含未标注）
 *   edges            [[[r,c],[r,c]]]   无向边
 *   start/terminals  起点与可能的终点（加载后自动高亮，这是本页的核心交互）
 *   action/actionSource  行动力；default 表示按层估算，不是原始数据
 *
 * 坐标：内部一律 "行,列" 字符串 key。数据里已做垂直翻转，
 *       所以 key 直接对应屏幕上的行列。
 * ==========================================================================*/
(function () {
  /* ==========================================================================
   * 1. 常量与权限
   * ========================================================================*/

  const DATA = window.MAP_DATA;
  const { value: VALUE, modes: MODES } = window.NODE_DATA;
  const CAT = window.NODE_CATEGORY || {};
  const ICON = window.NODE_ICON || {};   // 节点名 → 图标 slug

  // 节点类别 → 颜色（圆圈描边色）
  const COLORS = { fight:"#E0847F", gain:"#9BC46A", info:"#8FB9CB", shop:"#E8B366", rest:"#7E9188", exit:"#3FE0C8" };

  // 三种出口：走到即终止路线
  const EXITS = ["险路尽头", "险路小径", "险路恶敌"];

  // 构造数据里的出口类型是英文枚举，这里转成显示用的中文
  const TERM_LABEL = { "danger-end": "险路尽头", "danger-enemy": "险路恶敌", "danger-path": "险路小径" };

  /* 节点栏的三段分组（对应截图里的「固定可见 / 险路类 / 追猎类」）：
       固定可见 —— 地图上位置固定、开图就能看到的
       险路类   —— 出口与高风险节点
       追猎类   —— 与战斗/追猎相关的
       其他     —— 其余事件、资源、信息类，全部在最后一组，避免无处可放 */
  /* 节点栏三段分组，照它前端 Ur 的定义：
       固定可见节点 —— 起点、曲折密道、羽瞰点、险路尽头、险路小径、命运所指、险路恶敌、空
       凶戾类节点   —— 未知的凶戾、居民据点、紧急作战、作战
       诡秘类节点   —— 未知的诡秘、狭路相逢、误入奇境、诡意行商、秘境行商、不期而遇、
                       失与得、先行一步、安全的角落、应急助力、得偿所愿
     「空」不是节点类型，选中后点格子等于把该格擦回空白。 */
  const GROUPS = {
    fixed:    ["起点","曲折密道","羽瞰点","险路尽头","险路小径","命运所指","险路恶敌","空"],
    ferocity: ["未知的凶戾","居民据点","紧急作战","作战"],
    mystery:  ["未知的诡秘","狭路相逢","误入奇境","诡意行商","秘境行商","不期而遇",
               "失与得","先行一步","安全的角落","应急助力","得偿所愿"]
  };

  // 角色：guest 只读；pro/admin 可用自定义权重；仅 admin 有维护向按钮
  const ROLE = (window.Auth && window.Auth.role) ? window.Auth.role() : "admin";
  const GUEST = ROLE === "guest";
  /* pro 权益统一读 Auth.pro()（后端 /auth/me 下发），不再按 role==="pro" 判断：
     赞助者 role 保持 player，只有有效赞助/后台授予才算 pro */
  const CAN_CUSTOM = !!(window.Auth && Auth.pro) ? Auth.pro() : (ROLE === "pro" || ROLE === "admin");

  const W_LABELS = ["资源","战力","风险","信息","目标","成本"];
  let customW = [22, 22, 25, 12, 19, 10];

  const $ = (s) => document.querySelector(s);
  const key = (r,c) => r + "," + c;
  const parse = (k) => k.split(",").map(Number);
  const ekey = (a,b) => a < b ? a + "|" + b : b + "|" + a;

  /* ==========================================================================
   * 2. 楼层与状态
   * ========================================================================*/

  /* 标签页：主地图构造（层 I–VI）/ 树洞（未萌生的摇篮）。
     追忆不是独立的构造，而是层 IV 的同批图 + 参数修正，单独做一个 tab 容易误解，
     所以不放进列表，只在模式里说明。 */
  const FLOORS = DATA.floors.map((f) => ({
    key: f.key,
    label: f.label,
    layerIndex: f.layerIndex,
    items: f.items,
    remembrance: !!f.remembrance,        // 追忆：同一批构造，评分参数不同
    tab: f.layerIndex >= 6 ? "tree" : "main"
  }));

  const state = {
    floors: {},                 // 每层当前的可编辑数据
    cur: FLOORS[0].key,         // 当前楼层
    variant: 0,                 // 当前层第几张构造
    tab: "main",                // 当前标签页
    brush: { kind: "node", type: "作战" },
    picked: null,               // 连线的第一个点
    routes: [], sel: 0,
    budget: 10, mode: "safe_clear",
    opt: { dblDelete: true, hover: true, flash: false, anim: false }
  };

  // 撤销栈（快照存 JSON 字符串）
  const hist = { stack: [], idx: -1 };

  const floorOf = (k) => FLOORS.find((f) => f.key === k);
  const F = () => state.floors[state.cur];
  /* 取某格的类型。优先级：用户放的节点 > 起点 > 构造决定的可能终点 > 无。
     起点与终点不写进 nodes（避免被当成"用户加的节点"），所以这里特判，
     这样搜索时仍能把终点识别为出口、"起点"也能参与展示。 */
  const typeOf = (k) => {
    const f = F();
    if (f.nodes[k]) return f.nodes[k].type;
    if (f.start === k) return "起点";
    if (f.start && (f.terminals || []).includes(k)) return f.terminalName || "终点";
    return null;
  };

  /* 把某层的第 idx 张构造载入为可编辑状态。
     关键：数据结构从 map-data 的「nodes 对象 + slots 数组」转成运行时的
     「nodes 对象（带 visited）+ slots 字典（O(1) 判断可通行）」。
     slots 用对象而不是 Set，是因为撤销快照靠 JSON.stringify，Set 会被序列化成 {}。 */
  function loadVariant(floorKey, idx){
    const def = floorOf(floorKey);
    const item = def.items[Math.min(idx, def.items.length - 1)];
    const nodes = {};
    Object.entries(item.nodes).forEach(([k, type]) => { nodes[k] = { type, visited:false }; });
    const slots = {};
    item.slots.forEach((k) => { slots[k] = 1; });
    const edges = item.edges.map(([a,b]) => ekey(key(a[0],a[1]), key(b[0],b[1])));

    state.floors[floorKey] = {
      nodes, slots, edges,
      // 起点用构造自带的（与网站一致）；用户可以用「起点」笔挪到别处
      start: key(item.refStart[0], item.refStart[1]),
      refStart: (item.refStart || []).slice(),
      terminals: (item.terminals || []).slice(),
      terminalName: TERM_LABEL[item.terminalType] || "终点",
      fixed: item.fixed || {},
      rows: item.rows, cols: item.cols,
      action: item.action,
      actionSource: item.actionSource || "default",
      hasExit: item.hasExit !== false,
      itemIdx: idx,
      code: item.code,
      coordLabel: item.coordLabel,
      name: item.name,
      floorLabel: def.label,
      remembrance: !!def.remembrance
    };
    state.variant = idx;
    state.budget = item.action;
    if ($("#budget")) { $("#budget").value = state.budget; $("#budgetVal").textContent = state.budget; }
  }

  // 启动时每层先载入第 1 张
  FLOORS.forEach((d) => loadVariant(d.key, 0));

  /* ==========================================================================
   * 3. 视图几何
   * --------------------------------------------------------------------------
   * 画布固定 viewBox 640×420，网格按格数缩放并居中。
   * 层 V 有 10 列，格子会小一些；层 I 只有 5×3，格子取上限，不会放大成巨圈。
   * ========================================================================*/
  /* 格子边长固定 64，viewBox 按「列数×行数」算 —— 这样 SVG 会等比缩放铺满画布：
     5 列的层 I 会被放大，10 列的层 V 会自动缩小，两边格子视觉大小接近，
     也不会像固定 640×420 那样小图缩在中间偏右。 */
  const CELL = 64, PAD = 16;

  const view = () => {
    const f = F();
    return {
      cols: f.cols, rows: f.rows, cell: CELL, ox: PAD, oy: PAD,
      w: f.cols * CELL + PAD * 2, h: f.rows * CELL + PAD * 2
    };
  };
  const cx = (c) => { const v = view(); return v.ox + c * v.cell + v.cell / 2; };
  const cy = (r) => { const v = view(); return v.oy + r * v.cell + v.cell / 2; };

  /* ==========================================================================
   * 3.5 节点概率推测
   * --------------------------------------------------------------------------
   * 目标：鼠标停在一格上时，回答「这里会是什么」。
   *   ① 空格          → 若此处生成节点，各类型的概率
   *   ② 未知的凶戾 / 未知的诡秘 → 它揭开后是哪一类
   *   ③ 已知节点      → 不推测，直接显示类型
   *
   * 依据（全部来自 nodetable-data.js，不编数）：
   *   count.rows[type][层]      该层这种节点的数量区间 → 取中点当权重
   *   distance.rows[type][层]   该类型允许出现的「距起点步数」 → 不在范围里的权重归零
   *   官方机制「弥散虚雾」：受影响区域内，作战节点显示为「未知的凶戾」，
   *   非作战节点显示为「未知的诡秘」——所以这两个占位符可以按作战/非作战二分。
   *
   * 口径限制（页面上也要写）：
   *   - VI 层没有独立样本，借用 V 层；树洞完全没有统计，不给推测。
   *   - 只知道「层 + 距离」，不知道种子，所以这是先验概率，不是确定值。
   * ========================================================================*/
  const NT = window.NODETABLE || null;

  // 层 → 统计表列号（表头：I / II / III / IV / IV追忆 / V）
  const PROB_COL = { "I": 0, "II": 1, "III": 2, "IV": 3, "IV·追忆": 4, "V": 5, "VI": 5, "树洞": null };

  // 参与统计的类型：只取「节点表」里有样本的 18 类。
  // 起点 / 险路尽头 / 险路恶敌 / 补给品 / 安全屋 / 休闲娱乐 / 流窜居民 不在样本里，不参与。
  const PROB_TYPES = ["不期而遇", "作战", "先行一步", "失与得", "安全的角落", "居民据点",
    "应急助力", "得偿所愿", "曲折密道", "林间空地", "狭路相逢", "秘境行商",
    "紧急作战", "羽瞰点", "诡意行商", "误入奇境", "险路小径", "命运所指"];

  // 作战类：未知的凶戾 的候选池
  const COMBAT_TYPES = new Set(["作战", "紧急作战", "险路恶敌", "险路尽头"]);

  /* 把 "2–4" / "1,3–7" / "1+" / "—" 解析成区间数组，+ 当作无穷大 */
  function parseDistRanges(s){
    if (!s || s === "—") return [];
    return s.split(",").map((part) => {
      const t = part.trim();
      let m = t.match(/^(\d+)\s*[–\-~]\s*(\d+)$/);
      if (m) return [Number(m[1]), Number(m[2])];
      m = t.match(/^(\d+)\+$/);
      if (m) return [Number(m[1]), Infinity];
      m = t.match(/^(\d+)$/);
      if (m) return [Number(m[1]), Number(m[1])];
      return null;
    }).filter(Boolean);
  }

  /* 当前构造属于哪一层（用 code 前缀判断，比依赖分组 key 稳） */
  function floorKeyOf(f){
    const c = String((f && f.code) || "");
    if (c.startsWith("4R")) return "IV·追忆";
    if (c.startsWith("7")) return "树洞";
    const n = parseInt(c, 10);
    return ["", "I", "II", "III", "IV", "V", "VI"][n] || null;
  }

  /* 该层这种节点的平均数量（数量区间取中点） */
  function countMid(col, type){
    if (!NT || !NT.count) return 0;
    const row = (NT.count.rows || []).find((r) => r.label === type);
    if (!row) return 0;
    const v = (row.values || [])[col];
    if (!v) return 0;
    return (v[0] + v[1]) / 2;
  }

  /* 核心：给定层、距离、池子，返回 [{name, pct}] */
  function probsFor(floorKey, dist, pool){
    const col = PROB_COL[floorKey];
    if (!NT || col === null || col === undefined) return null;

    const distRows = (NT.distance && NT.distance.rows) || [];
    const cand = PROB_TYPES.filter((t) => {
      if (pool === "combat") return COMBAT_TYPES.has(t);
      if (pool === "other") return !COMBAT_TYPES.has(t);
      return true;                                  // pool === "all"：空格用全池
    });

    // 第一步：数量中点当先验权重
    let scored = cand.map((t) => {
      const mid = countMid(col, t);
      const row = distRows.find((r) => r.label === t);
      const ok = (row && dist !== null && dist !== undefined)
        ? parseDistRanges((row.values || [])[col]).some(([a, b]) => dist >= a && dist <= b)
        : null;                                  // null = 无法判断，不参与过滤
      return { name: t, w: mid, ok };
    }).filter((x) => x.w > 0);

    // 第二步：能判断距离的话，把「这个步数不该出现」的类型剔掉。
    // 但如果全被剔光了（说明这张图不符合统计规律，比如玩家自己画的），
    // 就退回只看数量，并标记 distExact=false，避免误伤成空表。
    const anyOk = scored.some((x) => x.ok === true);
    if (anyOk) scored = scored.filter((x) => x.ok === true);

    const sum = scored.reduce((a, b) => a + b.w, 0);
    if (!sum) return null;

    return {
      rows: scored.map((x) => ({ name: x.name, pct: (x.w / sum) * 100 }))
        .sort((a, b) => b.pct - a.pct),
      distExact: !!anyOk
    };
  }

  /* 起点到每一格的步数（四向 BFS，只走可通行格）。
     游戏里的「距起点步数」就是沿路径走的步数，这里用最短路近似。 */
  function distFromStart(f){
    if (!f || !f.start) return null;
    const d = {}; d[f.start] = 0;
    const q = [f.start];
    while (q.length){
      const k = q.shift();
      const [r, c] = parse(k);
      [[r - 1, c], [r + 1, c], [r, c - 1], [r, c + 1]].forEach(([nr, nc]) => {
        const nk = nr + "," + nc;
        if (d[nk] !== undefined) return;
        if (!f.slots[nk]) return;                // 不可通行的格子不参与
        d[nk] = d[k] + 1;
        q.push(nk);
      });
    }
    return d;
  }

  /* ==========================================================================
   * 4. 评分与搜索
   * ========================================================================*/

  const weightsOf = () => {
    let w;
    if (state.mode === "custom"){
      const sum = customW.reduce((a,b)=>a+b,0) || 1;
      w = customW.map((v) => v / sum);
    } else {
      w = MODES[state.mode].w.slice();
    }
    // 追忆修正：信息权重减半、风险权重上浮（针对层 IV 的追忆状态）
    if (state.floors[state.cur] && state.floors[state.cur].remembrance){
      w = w.slice(); w[3] *= 0.5; w[2] *= 1.08;
    }
    return w;
  };

  /* 单节点得分。未标注格传 null → 走中性默认值，既不加分也不过分扣分，
     这样它只作为「过渡格」被计入成本。 */
  const scoreOf = (type, w) => {
    const v = VALUE[type] || [0.25,0.25,0.3,0.15,0.2];
    return w[0]*v[0] + w[1]*v[1] - w[2]*v[2] + w[3]*v[3] + w[4]*v[4] - w[5]*0.1;
  };

  /* 束搜索找 Top-3。
     与旧版的关键差别：可走集合是 slots（含未标注格），不是 nodes ——
     否则路线会被「没标类型但能走」的格子卡住，那正是构造图的常态。 */
  function search(){
    const f = F();
    if (!f.start || !f.slots[f.start]) return { err:"NODE_NOT_SET" };
    const ids = Object.keys(f.slots);
    if (ids.length < 2 || !f.edges.length) return { err:"GRAPH_NOT_READY" };

    const w = weightsOf();
    const adj = {};
    ids.forEach((k) => (adj[k] = []));
    f.edges.forEach((e) => {
      const [a,b] = e.split("|");
      if (f.slots[a] && f.slots[b]) { adj[a].push(b); adj[b].push(a); }
    });

    let beam = [{ path:[f.start], spent:0, score:0, visited:new Set([f.start]) }];
    const done = [];

    for (let d = 0; d < 24; d++){
      const next = [];
      for (const st of beam){
        const curK = st.path[st.path.length-1];
        const t = typeOf(curK);

        // 出口即终点：不再向外扩
        if (EXITS.includes(t)){ if (st.path.length > 1) done.push(st); continue; }

        let expanded = false;
        for (const nb of adj[curK] || []){
          if (st.visited.has(nb) || st.spent + 1 > state.budget) continue;
          next.push({ path: st.path.concat([nb]), spent: st.spent+1,
                      score: st.score + scoreOf(typeOf(nb), w),
                      visited: new Set([...st.visited, nb]) });
          expanded = true;
        }
        if (!expanded && st.path.length > 1) done.push(st);
      }
      if (!next.length) break;
      next.sort((a,b) => b.score - a.score);
      beam = next.slice(0, 32);
    }
    done.push(...beam);

    const seen = new Set(), out = [];
    done.sort((a,b) => b.score - a.score).forEach((st) => {
      const k = st.path.join(">");
      if (seen.has(k) || st.path.length < 2) return;
      seen.add(k); out.push(st);
    });

    const isExit = (st) => EXITS.includes(typeOf(st.path[st.path.length-1]));
    const exits = out.filter(isExit);
    const pool = f.hasExit && exits.length ? exits : out;
    pool.sort((a,b) => b.score - a.score);
    return pool.length ? { list: pool.slice(0,3) } : { err:"NO_PATH" };
  }

  /* 规划入口：跑 search，把结果补上可展示字段，写提示条。 */
  function plan(openResult){
    const res = search(), msg = $("#msg");
    msg.className = "msg";
    if (res.err){
      msg.className = "msg bad on";
      msg.textContent = {
        NODE_NOT_SET: "422 NODE_NOT_SET：先在网格上放一个「起点」",
        GRAPH_NOT_READY: "422 GRAPH_NOT_READY：至少 2 个可通行格且有连线",
        NO_PATH: "409 NO_REACHABLE_PATH：预算内走不通"
      }[res.err];
      state.routes = []; renderRoutes(); draw(); return;
    }
    const f = F();
    state.routes = res.list.map((r) => ({
      ...r,
      names: r.path.map((k) => typeOf(k) || "空"),
      exit: EXITS.includes(typeOf(r.path[r.path.length-1]))
    }));
    state.sel = 0;
    msg.className = "msg ok on";
    msg.textContent = `${state.routes.length} 条 · 行动力 ${state.budget} · ${MODES[state.mode] ? MODES[state.mode].name : "自定义"}`;
    renderRoutes();

    // 只有手动点「规划路线」才展开；自动重算（初始化/撤销/重做）不动用户的选择
    const rb = document.querySelector(".result");
    if (openResult && rb && rb.classList.contains("routes-off")) {
      rb.classList.remove("routes-off");
      const t = $("#routesToggle");
      if (t) t.textContent = "结果 ▴";
    }
    draw();
  }

  /* ==========================================================================
   * 5. 渲染
   * ========================================================================*/


  /* 切标签页：若当前构造不属于目标页，自动载入该页第一层的第一张。
     点击标签和 ?tab= 参数都走这里，避免两处逻辑不一致。 */
  function switchTab(tab){
    state.tab = tab;
    if (floorOf(state.cur).tab !== tab){
      const first = FLOORS.find((f) => f.tab === tab);
      if (first){
        state.cur = first.key;
        loadVariant(first.key, 0);
        state.budget = first.items[0].action;
        if ($("#budget")) { $("#budget").value = state.budget; $("#budgetVal").textContent = state.budget; }
      }
    }
    state.routes = []; state.picked = null;
    renderAll(); plan();
  }

  /* 标签页：主地图构造 / 树洞 */
  function renderTabs(){
    const tabs = [
      { k:"main", label:"主地图构造" },
      { k:"tree", label:"树洞 · 未萌生的摇篮" }
    ];
    $("#mtabs").innerHTML = tabs.map((t) =>
      `<button data-tab="${t.k}" class="${t.k===state.tab?"on":""}">${t.label}</button>`).join("");
    $("#mtabs").querySelectorAll("button").forEach((b) => {
      b.onclick = () => {
        if (b.dataset.tab === state.tab) return;
        switchTab(b.dataset.tab);
      };
    });
  }

  /* 构造列表：按层分组，每张一个缩略图 + 编号 + 起终点坐标。
     缩略图本身就是这张图的「骨架」：圈 + 连线，起点黄、终点红，
     和它的界面一样 —— 不看坐标也能一眼认出形状。 */
  function renderList(){
    const rows = [];
    FLOORS.filter((fl) => fl.tab === state.tab).forEach((fl) => {
      rows.push(`<div class="ngrp" style="margin:10px 2px 6px">${fl.label}</div>`);
      fl.items.forEach((it, i) => {
        const on = (state.cur === fl.key && state.variant === i) ? "on" : "";
        rows.push(`<div class="ccard ${on}" data-f="${fl.key}" data-i="${i}">
          ${thumbSVG(it)}
          <div class="no">${it.code}</div>
          <div class="co">${it.coordLabel}</div>
        </div>`);
      });
    });
    $("#clist").innerHTML = rows.join("");
    // 让当前选中的构造滚进视野（用 ?f=&i= 打开时不至于看不见高亮项）
    const curCard = $("#clist").querySelector(".ccard.on");
    if (curCard && curCard.scrollIntoView) {
      curCard.scrollIntoView({ block: "nearest" });
    }

    $("#clist").querySelectorAll(".ccard").forEach((el) => {
      el.onclick = () => {
        state.cur = el.dataset.f;
        state.tab = floorOf(el.dataset.f).tab;
        loadVariant(el.dataset.f, Number(el.dataset.i));
        state.routes = []; state.picked = null;
        renderAll(); plan();
      };
    });
  }

  /* 缩略图：纯骨架，不写字。按 cols×rows 生成 viewBox，
     圆点半径固定 3.4，线宽 1，起点黄底、终点红底。 */
  function thumbSVG(it){
    const pad = 8, step = 15;
    const w = it.cols * step + pad * 2;
    const h = it.rows * step + pad * 2;
    const px = (c) => pad + c * step + step / 2;
    const py = (r) => pad + r * step + step / 2;
    let s = `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid meet">`;

    // 连线
    it.edges.forEach(([a, b]) => {
      s += `<line x1="${px(a[1])}" y1="${py(a[0])}" x2="${px(b[1])}" y2="${py(b[0])}"
        stroke="#2C5A48" stroke-width="1"/>`;
    });
    // 可通行点
    const ref = it.refStart || [];
    it.slots.forEach((k) => {
      const [r, c] = k.split(",").map(Number);
      // 缩略图照网上的样式画：黄点=构造起点，红点=可能终点（只是示意，不会写进画布）
      const isStart = ref.length === 2 && r === ref[0] && c === ref[1];
      const isTerm = (it.terminals || []).includes(k);
      const fill = isStart ? "#E8A33D" : isTerm ? "#B23A3A" : "#0F241C";
      const stroke = isStart ? "#E8A33D" : isTerm ? "#B23A3A" : "#5E8A76";
      s += `<circle cx="${px(c)}" cy="${py(r)}" r="3.4" fill="${fill}" stroke="${stroke}" stroke-width="1"/>`;
    });
    return s + "</svg>";
  }

  /* 节点栏：四段分组 + 工具笔。ALL 按钮把整组依次选中（多选后再点格子会轮换，
     方便快速铺同一类节点）。 */
  function renderPalette(){
    const tileHTML = (list) => list.map((t) => {
      const color = COLORS[CAT[t] || "rest"];
      const on = state.brush.kind === "node" && state.brush.type === t;
      const slug = ICON[t];
      // 有素材图标就显示图标（与网站一致），没有的退回类别色点
      const mark = slug
        ? `<img src="assets/nodes/${slug}.png" alt="">`
        : `<i style="color:${color}"></i>`;
      return `<button class="tile ${on?"on":""}" data-type="${t}">${mark}<span>${t}</span></button>`;
    }).join("");
    $("#pal-fixed").innerHTML = tileHTML(GROUPS.fixed);
    $("#pal-ferocity").innerHTML = tileHTML(GROUPS.ferocity);
    $("#pal-mystery").innerHTML = tileHTML(GROUPS.mystery);
    document.querySelectorAll("#pal-tools .tile").forEach((b) => {
      b.classList.toggle("on", state.brush.kind === "tool" && state.brush.tool === b.dataset.tool);
    });
  }

  /* 主绘制 —— 五层叠加，顺序不能乱：
       ① defs（发光滤镜，innerHTML 重建后必须重挂）
       ② 底盘 + 格子（棋盘深浅交替，方便数格子）
       ③ 连线（普通边 → 高亮边三层：光晕 / 主线 / 方向箭头 → 命中区）
       ④ 节点（空格 → 已标注 → 起点终点，带类别光环与标签底板）
       ⑤ 选中路线上的步序角标
     配色只有两套：类别色管节点，语义色（琥珀起点 / 血红终点）覆盖类别色。 */
  function draw(){
    const f = F(), v = view(), svg = $("#map");
    // 每帧算一次起点步数：格子最多 10×4，BFS 的开销可以忽略
    const DIST = distFromStart(f);
    const FKEY = floorKeyOf(f);
    svg.setAttribute("viewBox", `0 0 ${v.w} ${v.h}`);
    // 画布是等比缩放的：列数少的图（5 列）若拉满容器，节点和箭头会大到失真。
    // 同时还要管高度：1440×900 的窗口里只按宽度放大，5×3 的图会被挤出竖向滚动条，
    // 所以取「宽度上限」和「可用高度换算出的宽度」两者的小值。
    const stage = $("#stage");
    const availH = Math.max(240, stage.clientHeight - 92);   // 92 留给底部图例与内边距
    const byHeight = Math.floor(availH * (v.w / v.h));
    svg.style.maxWidth = Math.min(Math.round(v.w * 3.2), byHeight) + "px";
    svg.style.margin = "0 auto";

    // 当前选中路线：节点顺序 + 用到的边
    const best = state.routes[state.sel] ? state.routes[state.sel].path : [];
    const order = new Map();
    best.forEach((k, i) => order.set(k, i + 1));
    const bestSet = new Set();
    for (let i = 0; i < best.length - 1; i++) bestSet.add(ekey(best[i], best[i + 1]));

    let h = "";

    // ① 滤镜
    h += `<defs><filter id="fGlow" x="-80%" y="-80%" width="260%" height="260%">` +
      `<feGaussianBlur stdDeviation="3.2" result="b"></feGaussianBlur>` +
      `<feMerge><feMergeNode in="b"></feMergeNode><feMergeNode in="SourceGraphic"></feMergeNode></feMerge>` +
      `</filter></defs>`;

    // ② 底盘 + 格子
    h += `<rect class="board" x="${v.ox-8}" y="${v.oy-8}" ` +
      `width="${v.cols*v.cell+16}" height="${v.rows*v.cell+16}" rx="14"></rect>`;
    // 截图垫底：放在底盘之上、格子之下，格子半透明能让图透出来
    if (state.shot && state.shot.url){
      h += `<image href="${state.shot.url}" x="${v.ox}" y="${v.oy}" ` +
        `width="${v.cols*v.cell}" height="${v.rows*v.cell}" ` +
        `preserveAspectRatio="none" opacity="${state.shot.opacity}" ` +
        `style="pointer-events:none"></image>`;
    }
    for (let r = 0; r < v.rows; r++)
      for (let c = 0; c < v.cols; c++){
        const k = key(r,c);
        const cls = "cell" + (f.slots[k] ? "" : " unwalk") + ((r + c) % 2 ? " alt" : "");
        h += `<rect class="${cls}" data-k="${k}" x="${v.ox+c*v.cell+1}" y="${v.oy+r*v.cell+1}" ` +
          `width="${v.cell-2}" height="${v.cell-2}" rx="6"></rect>`;
      }

    // ③ 连线。先算好「端点缩到圆边」的线段，避免线穿过图标
    const R0 = Math.min(20, v.cell*0.32);
    const seg = (e) => {
      const [a,b] = e.split("|");
      const [r1,c1] = parse(a), [r2,c2] = parse(b);
      const x1 = cx(c1), y1 = cy(r1), x2 = cx(c2), y2 = cy(r2);
      const dx = x2-x1, dy = y2-y1, len = Math.hypot(dx,dy) || 1;
      return {
        x1: x1 + dx/len*R0, y1: y1 + dy/len*R0,
        x2: x2 - dx/len*R0, y2: y2 - dy/len*R0,
        mx: (x1+x2)/2, my: (y1+y2)/2,
        ang: Math.atan2(dy,dx) * 180 / Math.PI
      };
    };

    // 普通边先画，高亮边后画 —— 否则高亮会被普通边盖住
    f.edges.forEach((e) => {
      if (bestSet.has(e)) return;
      const s = seg(e);
      h += `<line class="edge" x1="${s.x1}" y1="${s.y1}" x2="${s.x2}" y2="${s.y2}"></line>`;
    });
    bestSet.forEach((e) => {
      const s = seg(e);
      h += `<line class="edge best-halo" x1="${s.x1}" y1="${s.y1}" x2="${s.x2}" y2="${s.y2}"></line>`;
      h += `<line class="edge best" x1="${s.x1}" y1="${s.y1}" x2="${s.x2}" y2="${s.y2}"></line>`;
      // 方向箭头：一眼看出这条路是往哪边走
      h += `<g transform="translate(${s.mx},${s.my}) rotate(${s.ang})">` +
        `<path class="arrow" d="M-2.8,-2.5 L2.6,0 L-2.8,2.5 Z"></path></g>`;
    });
    // 命中区（点击删线），放在边上、节点下
    f.edges.forEach((e) => {
      const s = seg(e);
      h += `<line class="edge-hit" data-e="${e}" x1="${s.x1}" y1="${s.y1}" ` +
        `x2="${s.x2}" y2="${s.y2}"></line>`;
    });

    // ④ 节点
    const slots = Object.keys(f.slots);
    const blanks = [], labeled = [];
    slots.forEach((k) => {
      // 有类型的节点、起点、以及（设了起点之后的）终点格都要单独画
      const special = (f.start === k) || (!!f.start && (f.terminals || []).includes(k));
      (f.nodes[k] || special ? labeled : blanks).push(k);
    });

    // 标签底板：按字数估宽，长名字不会被裁；底色让文字在任何节点上都读得清
    const label = (x, y, text, color) => {
      const w = text.length * 9.6 + 12;
      return `<rect class="lbl-bg" x="${x-w/2}" y="${y-9}" width="${w}" height="15" rx="7.5"></rect>` +
        `<text class="lbl" x="${x}" y="${y+2}" text-anchor="middle" style="fill:${color}">${text}</text>`;
    };

    // 坐标 → 节点信息，供鼠标悬停浮层读取（每帧重建）
    const meta = {};

    const drawNode = (k, isBlank) => {
      const [r,c] = parse(k);
      const n = f.nodes[k];
      const isStart = f.start === k;
      // 终点只在「已设起点」之后才显示 —— 用户只加起点，系统才匹配对应终点
      const isTerm = !!f.start && (f.terminals || []).includes(k);
      const name = isStart ? "起点"
        : isTerm ? (f.terminalName || "终点")
        : (n ? n.type : "");
      const color = isStart ? "#E8A33D"
        : isTerm ? "#B23A3A"
        : COLORS[CAT[name] || "rest"];
      /* 半径跟着格子宽度走，但设上限。
         原来卡在 19px，而一格在实际窗口里要显示 110px 以上，图标只占三分之一，
         远看就是一串小点 —— 这是"辨识度"最直接的来源。
         空格故意画得小，一眼就能分出「这格是空的」。 */
      const R = isBlank ? Math.min(15, v.cell*0.15) : Math.min(28, v.cell*0.245);
      const X = cx(c), Y = cy(r);
      const vv = VALUE[name] || [0,0,0,0,0];
      const sc = scoreOf(name, weightsOf());

      /* 悬停详情的数据先存起来：SVG 是拼字符串一次性插进 DOM 的，
         事件只能等插入之后再挂，这里只负责把「这一格是什么」记到 meta 里 */
      meta[k] = {
        name, color, isStart, isTerm, blank: isBlank,
        visited: !!(n && n.visited), pending: !!(n && n.pending),
        c, r, vv, sc,
        floorKey: FKEY,
        dist: DIST && DIST[k] !== undefined ? DIST[k] : null
      };

      const cls = ["node-c",
        isBlank ? "blank" : "",
        isStart ? "start" : "",
        isTerm ? "term" : "",
        state.picked === k ? "picked" : "",
        (n && n.visited) ? "visited" : "",
        EXITS.includes(name) ? "risk" : ""].join(" ");

      const slug = name ? ICON[name] : null;
      const S = R * 1.9;                            // 图标几乎顶满圆环，边缘交给描边压住
      const showLabel = v.cell >= 44 || isStart || isTerm;

      h += `<g class="${cls}" data-k="${k}"${name ? ` aria-label="${name}"` : ""}>`;
      // 类别光环：把节点的类别「照」在底盘上，扫一眼就知道这片是战斗还是发育
      if (!isBlank) {
        h += `<circle class="halo" cx="${X}" cy="${Y}" r="${R*1.6}" fill="${color}" opacity=".10"></circle>`;
      }
      // 起点呼吸圈（开启「动态效果」时才动）
      if (isStart && state.opt.anim) {
        h += `<circle class="pulse" cx="${X}" cy="${Y}" r="${R+4}" fill="none" ` +
          `stroke="#E8A33D" stroke-width="1.6"></circle>`;
      }
      /* 三层顺序不能反：底盘 → 图标 → 外圈。
         外圈必须画在图标上层，才能压住素材自带的发光边缘；
         反过来先画圈，光晕会盖掉描边，节点看起来是糊的。 */
      if (!isBlank) {
        h += `<circle class="disc" cx="${X}" cy="${Y}" r="${R}"></circle>`;
      }
      if (slug) {
        h += `<image href="assets/nodes/${slug}.png" x="${X-S/2}" y="${Y-S/2}" ` +
          `width="${S}" height="${S}" preserveAspectRatio="xMidYMid meet" ` +
          `style="pointer-events:none"></image>`;
      } else if (!isBlank && !showLabel) {
        h += `<text class="lbl" x="${X}" y="${Y+3}" text-anchor="middle" ` +
          `style="fill:${color}">${name.slice(0, 2)}</text>`;
      }
      h += `<circle class="ring" cx="${X}" cy="${Y}" r="${R}" ` +
        `style="stroke:${isBlank ? "" : color};stroke-width:${isStart || isTerm ? 3 : 2}"></circle>`;
      // 截图识别来的节点：外圈虚线 + 右上角问号，提醒还没核对类型
      if (n && n.pending) {
        h += `<circle cx="${X}" cy="${Y}" r="${R+3.5}" fill="none" stroke="${color}" ` +
          `stroke-width="1" stroke-dasharray="3 2.5" opacity=".85"></circle>`;
        const qx = X + R*1.05, qy = Y - R*1.05;
        h += `<circle cx="${qx}" cy="${qy}" r="6.2" fill="#E8B366"></circle>` +
          `<text x="${qx}" y="${qy+3.4}" text-anchor="middle" ` +
          `style="fill:#04120E;font-family:var(--mono);font-size:9px;font-weight:700">?</text>`;
      }
      // 终点加一圈虚线，和普通节点区分
      if (isTerm) {
        h += `<circle cx="${X}" cy="${Y}" r="${R+4.5}" fill="none" stroke="#B23A3A" ` +
          `stroke-width="1.1" stroke-dasharray="2 3" opacity=".75"></circle>`;
      }
      if (name && showLabel) h += label(X, Y + R + 20, name, color);
      // 已探索：右下角打勾
      if (n && n.visited) {
        const bx = X + R*1.02, by = Y + R*1.02;
        h += `<circle cx="${bx}" cy="${by}" r="5.6" fill="#3FE0C8"></circle>` +
          `<path d="M${bx-2.3},${by} l1.7,1.8 l3.1,-3.5" fill="none" stroke="#04120E" ` +
          `stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"></path>`;
      }
      // ⑤ 步序角标：第几步走到这里
      if (order.has(k)) {
        const bx = X - R*1.05, by = Y - R*1.05;
        h += `<circle class="step-badge" cx="${bx}" cy="${by}" r="7.6"></circle>` +
          `<text class="step-text" x="${bx}" y="${by+3.2}" text-anchor="middle">${order.get(k)}</text>`;
      }
      h += `</g>`;
    };
    blanks.forEach((k) => drawNode(k, true));
    labeled.forEach((k) => drawNode(k, false));

    svg.innerHTML = h;
    svg.classList.toggle("blink", !!state.opt.flash);
    nodeMeta = meta;
    applyTouchView();   // 重绘会把 viewBox 重置成整张图，这里把触屏缩放盖回去

    // ④ 事件（innerHTML 重建后必须重挂）
    svg.querySelectorAll(".cell").forEach((el) => {
      el.onclick = () => onCell(el.dataset.k);
      el.oncontextmenu = (ev) => cellMenu(ev, el.dataset.k);
    });
    /* 键盘可达：整个网格只放一个 tab 停靠点（tabindex=0），进来之后用方向键移动。
       每个格子都设 0 的话，一次 Tab 要穿过几十个格子才能到下一个控件。 */
    bindGridKeys(svg, meta);
    svg.querySelectorAll(".node-c").forEach((el) => {
      const k = el.dataset.k;
      el.onclick = (ev) => { ev.stopPropagation(); onNode(k); };
      if (state.opt.dblDelete) {
        el.ondblclick = (ev) => { ev.stopPropagation(); eraseNode(k); };
      }
      // 悬停详情：即时跟随鼠标，不依赖浏览器 title 气泡（那个要停 1 秒才出）
      el.onmouseenter = (ev) => showTip(k, ev);
      el.onmousemove = (ev) => placeTip(ev);
      el.onmouseleave = hideTip;
      // 右键：桌面端的主力入口，所有编辑动作都能用鼠标完成
      el.oncontextmenu = (ev) => nodeMenu(ev, k);
    });
    svg.querySelectorAll(".edge-hit").forEach((el) => {
      el.onclick = (ev) => { ev.stopPropagation(); onEdge(el.dataset.e); };
    });

    // ⑤ 画布角标与底部摘要
    const ref = f.refStart || [];
    const refText = ref.length ? `参考起点(${ref[1]},${ref[0]})` : "无参考起点";
    if (f.start){
      const [sr, sc] = parse(f.start);
      $("#stageTag").innerHTML = `构造 <b>${f.code}</b> · ${f.cols}×${f.rows} · ` +
        `起点(${sc},${sr}) · 可能终点 ×${(f.terminals||[]).length}`;
    } else {
      $("#stageTag").innerHTML = `构造 <b>${f.code}</b> · ${f.cols}×${f.rows} · ` +
        `<span style="color:#E8A33D">未设起点</span> · ${refText}`;
    }
    const fixedCount = Object.keys(f.fixed || {}).length;
    $("#summary").textContent = f.start
      ? `${f.code} · ${f.cols}×${f.rows} · 起点(${parse(f.start)[1]},${parse(f.start)[0]}) · ` +
        `可能终点 ${(f.terminals||[]).length} 个 · ${slots.length} 可通行 · ` +
        `构造固定节点 ${fixedCount} · 行动力 ${f.action}（按层估算）`
      : `${f.code} · ${f.cols}×${f.rows} · 未设起点（${refText}） · ${slots.length} 可通行 · ` +
        `构造固定节点 ${fixedCount} · 行动力 ${f.action}（按层估算）`;
  }

  /* 结果条：三条路线横排 + 逐步明细。 */
  function renderRoutes(){
    const box = $("#routes");
    if (!state.routes.length){
      box.innerHTML = "";
      $("#steps").innerHTML = '<tr><td colspan="3" class="mute" style="font-size:11px">暂无</td></tr>';
      $("#stepCost").textContent = ""; return;
    }
    const f = F();
    box.innerHTML = state.routes.map((r,i) => {
      const badge = r.exit ? "到出口" : (f.hasExit ? "未到出口" : "无固定出口");
      const risky = r.names.filter((n) => ["紧急作战","险路恶敌","误入奇境"].includes(n)).length;
      const gain = r.names.filter((n) => ["补给品","安全屋","应急助力","得偿所愿"].includes(n)).length;
      return `<div class="rt ${i===state.sel?"on":""}" data-i="${i}">
        <div class="h"><b>#${i+1} <span class="tag"
          style="${r.exit?"color:var(--cyan);border-color:rgba(63,224,200,.5)":""}">${badge}</span></b>
          <em>${r.score.toFixed(3)}</em></div>
        <div class="p">${r.names.join(" → ")}</div>
        <div class="m">步数 ${r.path.length}｜消耗 ${r.path.length-1}${
          gain?"｜收益 "+gain:""}${risky?"｜高危 "+risky:""}</div></div>`;
    }).join("");
    box.querySelectorAll(".rt").forEach((el) => {
      el.onclick = () => { state.sel = Number(el.dataset.i); renderRoutes(); draw(); };
    });

    const r = state.routes[state.sel], w = weightsOf();
    let acc = 0;
    $("#steps").innerHTML = r.path.map((k,i) => {
      const t = typeOf(k) || "空";
      const s = i === 0 ? 0 : scoreOf(typeOf(k), w);
      acc += s;
      return `<tr><td class="num">${i+1}</td><td>${t}</td><td class="num">${acc.toFixed(3)}</td></tr>`;
    }).join("");
    $("#stepCost").textContent = "消耗 " + (r.path.length-1);
  }

  function renderAll(){ renderTabs(); renderList(); renderPalette(); renderRoutes(); draw(); }

  /* ==========================================================================
   * 5.5 鼠标增强：悬停详情 + 右键菜单
   * --------------------------------------------------------------------------
   * 桌面版只有搜索框需要键盘，其余操作必须能用鼠标完成，所以：
   *   悬停 → 即时浮层（不看 title 的 1 秒延迟）
   *   右键 → 节点/格子的常用动作，省掉「先选笔再点」两步
   * ========================================================================*/

  let nodeMeta = {};        // 坐标 → 节点信息，draw() 每帧重建

  /* 两种「未知」占位符 → 候选池。
     官方机制「弥散虚雾」写明：受影响区域内作战节点显示为「未知的凶戾」，
     非作战节点显示为「未知的诡秘」，所以按作战/非作战二分是有依据的。 */
  const UNKNOWN_POOL = { "未知的凶戾": "combat", "未知的诡秘": "other" };

  function tipHTML(m){
    if (!m) return "";
    const slug = m.name ? (window.NODE_ICON || {})[m.name] : null;
    const isUnknown = !!UNKNOWN_POOL[m.name];
    const head = m.name || (m.blank ? "空格（可放置节点）" : "未标注");
    const badges = [m.isStart ? "起点" : "", m.isTerm ? "可能终点" : "",
                    m.visited ? "已探索" : "", m.pending ? "待核对" : ""]
                    .filter(Boolean).join(" · ");
    /* 五维用横条，比一串小数快得多：扫一眼就知道这格偏资源还是偏风险。
       但「未知」节点不显示——它的五维是占位符自己的，不是揭开后那个节点的，
       摆出来会让人误以为已经知道类型。 */
    const dims = ["资源","战力","风险","信息","目标"];
    const bars = (m.name && !m.isStart && !isUnknown)
      ? `<div style="margin:6px 0 2px">` + dims.map((d,i) =>
          `<div class="row"><span>${d}</span><span class="bar"><i style="width:${
            Math.max(0, Math.min(1, m.vv[i])) * 100}%;background:${i===2?"#E0847F":"#3FE0C8"}"></i></span>` +
          `<span class="val">${m.vv[i].toFixed(2)}</span></div>`).join("") + `</div>`
      : "";
    const score = (m.name && !m.isStart && !isUnknown)
      ? `<div class="foot">当前得分 <b style="color:${m.sc>=0?"#3FE0C8":"#E0847F"}">${
          m.sc>=0?"+":""}${m.sc.toFixed(3)}</b> · 右键可改</div>`
      : `<div class="foot">左键放置当前画笔 · 右键更多</div>`;

    /* 概率块：空格与「未知」占位符才需要推测。
       已知节点直接显示类型，再给一堆百分比是噪音。 */
    let prob = "";
    if (m.blank || isUnknown) {
      const pool = UNKNOWN_POOL[m.name] || "all";
      const res = probsFor(m.floorKey, m.dist, pool);
      const where = (m.floorKey && m.floorKey !== "树洞")
        ? `第 ${m.floorKey} 层${m.dist !== null ? ` · 距起点 ${m.dist} 步` : ""}`
        : (m.floorKey === "树洞" ? "树洞 · 无统计" : "未设起点");
      if (!res){
        prob = `<div class="pr"><div class="prh">可能是什么</div>
          <div class="prn">${m.floorKey === "树洞"
            ? "树洞没有样本数据，不做推测"
            : "先设起点，才能按距离估算"}</div></div>`;
      } else {
        const top = res.rows.slice(0, 4);
        const rest = res.rows.slice(4);
        const restPct = rest.reduce((a, b) => a + b.pct, 0);
        const row = (r) => `<div class="row"><span style="width:52px">${r.name}</span>` +
          `<span class="bar"><i style="width:${r.pct.toFixed(1)}%;background:${
            COMBAT_TYPES.has(r.name) ? "#E0847F" : "#3FE0C8"}"></i></span>` +
          `<span class="val" style="width:34px">${r.pct.toFixed(0)}%</span></div>`;
        // 口径要如实写：没设起点就没有距离约束，VI 层没有独立样本
        const foot = (m.dist === null)
          ? "未设起点，仅按该层节点数量估算"
          : "按该层节点数量 × 距离约束估算" +
            (res.distExact ? "" : "（距离不符统计，已放宽）") +
            (m.floorKey === "VI" ? "；VI 无独立样本，按 V 层近似" : "");
        prob = `<div class="pr">` +
          `<div class="prh">可能是什么 <em>${where}</em></div>` +
          top.map(row).join("") +
          (rest.length ? `<div class="prn">其余 ${rest.length} 类 ${restPct.toFixed(0)}%</div>` : "") +
          `<div class="prn">${foot}</div>` +
          `</div>`;
      }
    }

    return `<div class="h">${slug ? `<img src="assets/nodes/${slug}.png" alt="">` : ""}` +
      `<b style="color:${m.color}">${head}</b><em>(${m.c},${m.r})</em></div>` +
      (badges ? `<div style="font-size:10.5px;color:var(--dim);margin-bottom:2px">${badges}</div>` : "") +
      prob + bars + score;
  }

  function showTip(k, ev){
    if (!state.opt.hover) return;
    const box = $("#ntip");
    if (!box) return;
    box.innerHTML = tipHTML(nodeMeta[k]);
    box.hidden = false;
    placeTip(ev);
  }

  /* 浮层跟随鼠标，但不许超出画布右/下边缘，否则会被裁掉 */
  function placeTip(ev){
    const box = $("#ntip");
    if (!box || box.hidden) return;
    const stage = $("#stage").getBoundingClientRect();
    const w = box.offsetWidth, h = box.offsetHeight;
    let x = ev.clientX - stage.left + 16;
    let y = ev.clientY - stage.top + 14;
    if (x + w > stage.width - 8) x = ev.clientX - stage.left - w - 16;
    if (y + h > stage.height - 8) y = ev.clientY - stage.top - h - 12;
    box.style.left = Math.max(6, x) + "px";
    box.style.top = Math.max(6, y) + "px";
  }

  function hideTip(){
    const box = $("#ntip");
    if (box) box.hidden = true;
  }

  /* 通用右键菜单：items = [{t:文字, fn:函数, danger:true, cap:true} | {sep:true}] */
  let ctxClose = null;
  function openMenu(ev, items){
    ev.preventDefault();
    ev.stopPropagation();
    hideTip();
    const box = $("#ctx");
    if (!box) return;
    box.innerHTML = items.map((it, i) => {
      if (it.sep) return `<div class="sep"></div>`;
      if (it.cap) return `<div class="cap">${it.t}</div>`;
      return `<button data-i="${i}" class="${it.danger ? "danger" : ""}">${it.t}</button>`;
    }).join("");
    box.hidden = false;

    // 先量尺寸再定位，避免贴边时菜单跑出屏幕
    const w = box.offsetWidth, h = box.offsetHeight;
    const x = Math.min(ev.clientX, window.innerWidth - w - 8);
    const y = Math.min(ev.clientY, window.innerHeight - h - 8);
    box.style.left = x + "px";
    box.style.top = y + "px";

    box.querySelectorAll("button").forEach((b) => {
      b.onclick = () => {
        const it = items[Number(b.dataset.i)];
        closeMenu();
        if (it && it.fn) it.fn();
      };
    });

    // 点别处 / 滚轮 / Esc 关闭
    ctxClose = () => closeMenu();
    setTimeout(() => {
      window.addEventListener("click", ctxClose, { once: true });
      window.addEventListener("contextmenu", ctxClose, { once: true });
      window.addEventListener("wheel", ctxClose, { once: true, passive: true });
    }, 0);
  }

  function closeMenu(){
    const box = $("#ctx");
    if (box) box.hidden = true;
    if (ctxClose){
      window.removeEventListener("click", ctxClose);
      window.removeEventListener("contextmenu", ctxClose);
      window.removeEventListener("wheel", ctxClose);
      ctxClose = null;
    }
  }

  /* 节点右键：把「先选笔再点」的两步合成一步 */
  function nodeMenu(ev, k){
    if (GUEST) return;
    const m = nodeMeta[k] || {};
    const f = F();
    const items = [{ t: (m.name || "空格") + `  (${m.c},${m.r})`, cap: true }];

    items.push({ t: "设为起点", fn: () => setStart(k) });
    if (f.nodes[k]) {
      items.push({
        t: f.nodes[k].visited ? "取消「已探索」" : "标记「已探索」",
        fn: () => { f.nodes[k].visited = !f.nodes[k].visited; snapshot(); draw(); }
      });
    }
    if (state.brush.kind === "node" && state.brush.type && state.brush.type !== "空") {
      items.push({ t: `换成「${state.brush.type}」`, fn: () => onNode(k) });
    }
    if (state.brush.tool === "link") {
      items.push({ t: "从这里开始连线", fn: () => onNode(k) });
    }
    if (f.nodes[k] || f.start === k) {
      items.push({ sep: true });
      items.push({ t: "删除这个节点", danger: true, fn: () => eraseNode(k) });
    }
    openMenu(ev, items);
  }

  /* 格子右键：空格的入口，同样不用切画笔也能放当前选中的节点 */
  function cellMenu(ev, k){
    if (GUEST) return;
    const items = [{ t: "这一格", cap: true }];
    if (state.brush.kind === "node" && state.brush.type && state.brush.type !== "空") {
      items.push({ t: `放置「${state.brush.type}」`, fn: () => onCell(k) });
    }
    items.push({ t: "设为起点", fn: () => setStart(k) });
    items.push({ t: "清空这一格", danger: true, fn: () => eraseNode(k) });
    openMenu(ev, items);
  }

  /* ==========================================================================
   * 6. 历史（撤销 / 重做）
   * ========================================================================*/
  function snapshot(){
    hist.stack = hist.stack.slice(0, hist.idx + 1);
    hist.stack.push(JSON.stringify({ floors: state.floors, cur: state.cur, variant: state.variant }));
    if (hist.stack.length > 40) hist.stack.shift();
    hist.idx = hist.stack.length - 1;
  }
  function restore(str){
    const s = JSON.parse(str);
    state.floors = s.floors; state.cur = s.cur; state.variant = s.variant;
    state.routes = []; renderAll();
  }
  function undo(){ if (hist.idx > 0){ hist.idx--; restore(hist.stack[hist.idx]); plan(); } }
  function redo(){ if (hist.idx < hist.stack.length-1){ hist.idx++; restore(hist.stack[hist.idx]); plan(); } }

  /* ==========================================================================
   * 7. 编辑交互
   * ========================================================================*/


  /* 设起点。起点不写进 nodes（那是"用户加的节点"），只记在 start 字段，
     设完立刻重算 —— 构造对应的可能终点会同时出现。 */
  function setStart(k){
    const f = F();
    if (f.start === k) return;
    f.start = k;
    if (!f.slots[k]) f.slots[k] = 1;
    state.routes = []; snapshot(); renderRoutes(); plan();
  }

  /* 点底格：放节点。
     只有可通行格（slots）才是构造图的一部分；点到图外的格子会提示，
     但仍允许放 —— 玩家可能想在构造上追加一格。 */
  function onCell(k){
    if (GUEST || state.brush.kind === "tool") return;
    const f = F();
    if (!f.slots[k]){
      const box = $("#msg");
      box.className = "msg warn on";
      box.textContent = "该格不在本构造的可通行区域内；已按你的操作加入构造。";
      f.slots[k] = 1;
    }
    // 选的是「起点」笔：只设起点，不往网格里塞一个叫「起点」的节点
    if (state.brush.type === "起点"){ setStart(k); return; }
    // 选的是「空」笔：把这一格擦回空白
    if (state.brush.type === "空"){ eraseNode(k); return; }

    // 用户自己点的类型一定比识别结果可信，顺手清掉 pending 标记
    if (f.nodes[k]) { f.nodes[k].type = state.brush.type; delete f.nodes[k].pending; }
    else f.nodes[k] = { type: state.brush.type, visited:false };
    state.routes = []; snapshot(); plan();
  }

  /* 点已有节点（含未标注空格）：按当前画笔处理 */
  function onNode(k){
    if (GUEST) return;
    const f = F();

    if (state.brush.kind === "node"){
      f.nodes[k] = { type: state.brush.type, visited: (f.nodes[k] && f.nodes[k].visited) || false };
      state.routes = []; snapshot(); plan(); return;
    }
    if (state.brush.tool === "erase") return eraseNode(k);
    if (state.brush.tool === "start"){ setStart(k); return; }
    if (state.brush.tool === "visited"){
      if (!f.nodes[k]) return;
      f.nodes[k].visited = !f.nodes[k].visited;
      snapshot(); draw(); return;
    }
    if (state.brush.tool === "link"){
      if (!state.picked){ state.picked = k; draw(); return; }
      if (state.picked === k){ state.picked = null; draw(); return; }
      // 四向连通校验
      const [r1,c1] = parse(state.picked), [r2,c2] = parse(k);
      if (Math.abs(r1-r2) + Math.abs(c1-c2) !== 1){
        const box = $("#msg");
        box.className = "msg bad on";
        box.textContent = "只能连上下左右相邻格点（四向连通），斜向不允许。";
        state.picked = null; draw(); return;
      }
      const e = ekey(state.picked, k), i = f.edges.indexOf(e);
      if (i >= 0) f.edges.splice(i,1); else f.edges.push(e);
      state.picked = null; state.routes = []; snapshot(); plan();
    }
  }

  /* 删除节点：连带删掉边；删的是起点就清空起点 */
  function eraseNode(k){
    if (GUEST) return;
    const f = F();
    delete f.nodes[k];
    f.edges = f.edges.filter((e) => !e.split("|").includes(k));
    if (f.start === k) f.start = null;
    state.routes = []; snapshot(); plan();
  }

  /* 点连线：删除工具下才生效 */
  function onEdge(e){
    if (GUEST || state.brush.kind !== "tool" || state.brush.tool !== "erase") return;
    const f = F();
    f.edges = f.edges.filter((x) => x !== e);
    state.routes = []; snapshot(); draw();
  }

  /* ==========================================================================
   * 8. 节点表 / 导出 / 导入 / 保存
   * ========================================================================*/


  const SAVE_KEY = "heiliu-plan-v53";

  // 导出：当前所有层的编辑结果

  // 导入：只覆盖文件里出现的层

  /* 保存到本机（localStorage）。刷新后自动恢复，代替服务端提交。 */
  function saveLocal(){
    try {
      localStorage.setItem(SAVE_KEY, JSON.stringify({ floors: state.floors, cur: state.cur, variant: state.variant }));
      const box = $("#msg");
      box.className = "msg ok on";
      box.textContent = "已保存到本机，刷新后自动恢复。";
    } catch (e){
      const box = $("#msg");
      box.className = "msg bad on";
      box.textContent = "保存失败：" + e.message;
    }
  }
  function loadLocal(){
    try {
      const raw = localStorage.getItem(SAVE_KEY);
      if (!raw) return false;
      const s = JSON.parse(raw);
      if (!s.floors) return false;
      Object.keys(state.floors).forEach((k) => { if (s.floors[k]) state.floors[k] = s.floors[k]; });
      if (s.cur && floorOf(s.cur)) { state.cur = s.cur; state.variant = s.variant || 0; }
      return true;
    } catch (e){ return false; }
  }

  /* ==========================================================================
   * 8.5 截图识别 / 对照放置
   * ------------------------------------------------------------------------
   * 站点用的是它自己的云端识别模型，我们这边没有那个服务，所以做的是
   * **本地启发式识别**，只做初筛：
   *   ① 把截图按当前构造的行列切格，取每格内缩 18% 的区域
   *   ② 统计「最亮 10% 像素」的亮度与饱和度 —— 空格子是暗底，节点是有光晕的图标
   *   ③ 用中位数 + 分位差定阈值，超过阈值的格子判为「有节点」
   *   ④ 按色相粗分凶戾（红橙）/ 诡秘（蓝紫），其余归凶戾
   * 识别结果一律带 pending 标记（画布上多一圈虚线与问号），提醒用户核对；
   * 用节点栏的笔再点一次该格，就会换成用户选的类型并清掉 pending。
   * 另外提供「设为背景」：把截图垫在网格下面（半透明），对着原图手工描点也很快。
   * ========================================================================*/

  // 截图状态：url 用于垫底，opacity 是垫底透明度
  state.shot = { url: "", opacity: 0.42 };
  let shotImg = null;        // 当前载入的 Image
  let shotCand = [];         // 识别候选 [{k, type, lum, hue}]

  /* 取色相（0-360）。饱和度过低时返回 -1，表示「没有明显颜色」。 */
  function hueOf(r, g, b){
    const mx = Math.max(r,g,b), mn = Math.min(r,g,b), d = mx - mn;
    if (mx === 0 || d / mx < 0.18) return -1;
    let h;
    if (mx === r) h = ((g - b) / d) % 6;
    else if (mx === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h *= 60;
    return h < 0 ? h + 360 : h;
  }

  /* 把图片按 cols×rows 切格，返回每格的亮度分位与色相。
     采样步长取 2px，一张 1200px 宽的图大约 20 万次读取，浏览器扛得住。 */
  /* ==========================================================================
   * 9. 截图识别（v7.2 重写）
   * --------------------------------------------------------------------------
   * 旧做法：把整张截图按 cols×rows 均分，逐格算亮度分位，亮的当节点。
   *   为什么不行：游戏里地图只占中间一块，四周是 HUD、星云和按钮；均分的格子
   *   跟真实节点位置对不上，右上角的 HUD 图标还会被当成节点。
   *
   * 新做法三步，都不依赖截图分辨率：
   *   ① 找圆圈 —— 节点外环是画面里最亮的一圈。亮度阈值 → 膨胀 2px → 连通域取外接框
   *   ② 对齐   —— 节点中心天然落在等距网格上：用横/纵间距的中位数还原格子，
   *               再枚举平移量，取「落在可通行格最多、互不重叠」的偏移
   *   ③ 分类   —— 取圆环一圈里最亮的 1/3 算色相：
   *               青(150–215)=未知的诡秘，品红(255–30)=未知的凶戾，
   *               个头明显偏大的算特殊节点（作战 / 出口）；
   *               起点不靠认图标，直接用构造自带的 refStart 落位。
   * ========================================================================*/

  const SHOT_MAX_W = 920;     // 处理宽度上限：再大只是多算，精度不会涨
  let shotScan = null;
  let shotAlign = null;   // 最近一次对齐的偏移，预览和提示要用        // 最近一次扫描结果，预览要用

  function scanShot(img){
    const scale = Math.min(1, SHOT_MAX_W / img.naturalWidth);
    const w = Math.max(1, Math.round(img.naturalWidth * scale));
    const h = Math.max(1, Math.round(img.naturalHeight * scale));
    const cv = document.createElement("canvas");
    cv.width = w; cv.height = h;
    const ctx = cv.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(img, 0, 0, w, h);
    const data = ctx.getImageData(0, 0, w, h).data;

    /* ① 亮度掩码。阈值 82（≈0.32）是拿真实截图量出来的：
          圆环最亮，星云、连线、地面纹理都够不到。 */
    const mask = new Uint8Array(w * h);
    for (let p = 0, i = 0; p < w * h; p++, i += 4){
      if (Math.max(data[i], data[i + 1], data[i + 2]) > 82) mask[p] = 1;
    }

    /* 膨胀 2px：圆环经常断成几段，不接起来会被拆成好几个小框，
       统计出的「节点尺寸」随之偏小，后面就分不出大个头节点。 */
    const DIL = 2;
    const dil = new Uint8Array(w * h);
    for (let y = 0; y < h; y++){
      for (let x = 0; x < w; x++){
        if (!mask[y * w + x]) continue;
        for (let dy = -DIL; dy <= DIL; dy++){
          const yy = y + dy;
          if (yy < 0 || yy >= h) continue;
          for (let dx = -DIL; dx <= DIL; dx++){
            const xx = x + dx;
            if (xx < 0 || xx >= w) continue;
            dil[yy * w + xx] = 1;
          }
        }
      }
    }

    /* ② 连通域：8 邻接洪泛，顺手把中心、外接框、环上颜色一起算掉 */
    const seen = new Uint8Array(w * h);
    const stack = new Int32Array(w * h);
    const cands = [];
    const minSide = Math.max(8, Math.round(w * 0.010));
    const maxSide = Math.round(w * 0.105);

    for (let y = 0; y < h; y++){
      for (let x = 0; x < w; x++){
        const p0 = y * w + x;
        if (!dil[p0] || seen[p0]) continue;
        let sp = 0;
        stack[sp++] = p0;
        seen[p0] = 1;
        let x0 = x, x1 = x, y0 = y, y1 = y, n = 0, sxs = 0, sys = 0;
        while (sp){
          const p = stack[--sp];
          const px = p % w, py = (p - px) / w;
          n++; sxs += px; sys += py;
          if (px < x0) x0 = px;
          if (px > x1) x1 = px;
          if (py < y0) y0 = py;
          if (py > y1) y1 = py;
          for (let dy = -1; dy <= 1; dy++){
            const yy = py + dy;
            if (yy < 0 || yy >= h) continue;
            for (let dx = -1; dx <= 1; dx++){
              const xx = px + dx;
              if (xx < 0 || xx >= w) continue;
              const q = yy * w + xx;
              if (dil[q] && !seen[q]){ seen[q] = 1; stack[sp++] = q; }
            }
          }
        }
        const bw = x1 - x0 + 1, bh = y1 - y0 + 1;
        if (n < 60) continue;                                     // 星点、噪点
        if (bw < minSide || bh < minSide || bw > maxSide || bh > maxSide) continue;
        if (bw / bh < 0.5 || bw / bh > 2.2) continue;             // 细长的是连线/文字
        if (x0 < w * 0.015 || x1 > w * 0.985 || y0 < h * 0.015 || y1 > h * 0.985) continue;

        const cx0 = sxs / n, cy0 = sys / n;

        /* 环上取色：沿半径 0.36×尺寸采样一圈，只取最亮的 1/3。
           节点内部是暗的，最亮的那圈才是阵营色（青 / 品红 / 绿）。 */
        const rad = Math.max(4, Math.max(bw, bh) * 0.36);
        const ring = [];
        for (let a = 0; a < 360; a += 8){
          const xx = Math.round(cx0 + rad * Math.cos(a * Math.PI / 180));
          const yy = Math.round(cy0 + rad * Math.sin(a * Math.PI / 180));
          if (xx < 0 || yy < 0 || xx >= w || yy >= h) continue;
          const k = (yy * w + xx) * 4;
          const R = data[k], G = data[k + 1], B = data[k + 2];
          const mx = Math.max(R, G, B), mn = Math.min(R, G, B);
          ring.push({ v: mx / 255, s: mx ? (mx - mn) / mx : 0, h: hueOf(R, G, B) });
        }
        ring.sort((a, b) => b.v - a.v);
        const top = ring.slice(0, Math.max(3, Math.round(ring.length / 3)));
        const hue = top.reduce((a, b) => a + (b.h < 0 ? 0 : b.h), 0) / top.length;
        const sat = top.reduce((a, b) => a + b.s, 0) / top.length;
        const lum = top.reduce((a, b) => a + b.v, 0) / top.length;

        /* 内盘平均色：半径 0.5×尺寸的一圈里，取亮度 > 0.12 的像素求 RGB 均值。
           后面用「通道差」判断阵营，不用色相——色相对整体压暗/缩放很敏感。 */
        let ir = 0, ig = 0, ib = 0, iN = 0;
        const rad2 = Math.max(3, Math.max(bw, bh) * 0.5);
        for (let yy = Math.max(0, Math.round(cy0 - rad2)); yy <= Math.min(h - 1, Math.round(cy0 + rad2)); yy++){
          for (let xx = Math.max(0, Math.round(cx0 - rad2)); xx <= Math.min(w - 1, Math.round(cx0 + rad2)); xx++){
            const k3 = (yy * w + xx) * 4;
            const R3 = data[k3], G3 = data[k3 + 1], B3 = data[k3 + 2];
            if (Math.max(R3, G3, B3) < 31) continue;      // 太暗的算背景
            ir += R3; ig += G3; ib += B3; iN++;
          }
        }
        if (iN){ ir /= iN; ig /= iN; ib /= iN; }

        // 中心亮度：节点是空心环（中间暗），HUD 图标是实心亮块（中间亮）
        let core = 0, cn = 0;
        for (let yy = Math.round(cy0) - 1; yy <= Math.round(cy0) + 1; yy++){
          for (let xx = Math.round(cx0) - 1; xx <= Math.round(cx0) + 1; xx++){
            if (xx < 0 || yy < 0 || xx >= w || yy >= h) continue;
            const k2 = (yy * w + xx) * 4;
            core += Math.max(data[k2], data[k2 + 1], data[k2 + 2]) / 255;
            cn++;
          }
        }
        core = cn ? core / cn : 0;

        cands.push({ x: cx0, y: cy0, bw, bh, size: Math.max(bw, bh), n, hue, sat, lum, core,
                     ir, ig, ib });
      }
    }

    if (!cands.length) return { w, h, scale, cands: [], size: 0, s: 0, x0: 0, y0: 0 };

    // 尺寸中位数：用中位数不用均值，HUD 那几个大图标不能代表节点大小
    const sizes = cands.map((c) => c.size).sort((a, b) => a - b);
    const med = sizes[Math.floor(sizes.length * 0.5)] || 12;
    cands.forEach((c) => { c.big = c.size > med * 1.55; });

    /* 格距用「位移直方图」找：
       同一行（或同一列）的两个节点，横向间距一定是格距的整数倍；
       把所有这类位移按 1px 分箱统计，格距那一档会出现一个尖峰，
       而 HUD 图标、星云碎块的位置是随机的，只会摊成背景噪声。
       这比「按尺寸猜」「按最近邻猜」稳，因为不依赖任何单个点。 */
    const peakGap = (axis) => {
      const hist = new Map();
      cands.forEach((a) => {
        cands.forEach((b) => {
          if (b === a) return;
          const same = axis === "x"
            ? Math.abs(a.y - b.y) < med * 0.45
            : Math.abs(a.x - b.x) < med * 0.45;
          if (!same) return;
          const d = Math.abs(axis === "x" ? a.x - b.x : a.y - b.y);
          if (d < med * 1.2) return;               // 同一个节点的碎块，不算
          const bin = Math.round(d);
          hist.set(bin, (hist.get(bin) || 0) + 1);
        });
      });
      let bestGap = 0, bestScore = 0;
      hist.forEach((n, bin) => {
        // 相邻箱一起算，容忍 1~2px 的抖动
        const score = n + (hist.get(bin - 1) || 0) + (hist.get(bin + 1) || 0);
        if (score > bestScore){ bestScore = score; bestGap = bin; }
      });
      return bestGap;
    };
    const gx = peakGap("x"), gy = peakGap("y");
    // 某一轴节点排得稀时峰值可能翻倍，取较小值更接近真实格距
    const gap = gx && gy ? Math.min(gx, gy) : (gx || gy || med * 3.6);

    /* 反推原点：把坐标按「模格距」分箱，节点会堆成一个峰，HUD 噪声摊平。
       不能用最左/最上那个点当原点 —— 那个位置大概率是 HUD 图标。 */
    const phaseOf = (vals, g) => {
      const B = Math.max(6, Math.round(g));
      const hist = new Array(B).fill(0);
      vals.forEach((v) => {
        const b = ((Math.round(v) % B) + B) % B;
        hist[b]++;
      });
      let bestB = 0, bestScore = -1;
      for (let b = 0; b < B; b++){
        let sc = 0;
        for (let d = -2; d <= 2; d++) sc += hist[(b + d + B) % B];
        if (sc > bestScore){ bestScore = sc; bestB = b; }
      }
      return bestB;
    };
    const x0 = phaseOf(cands.map((c) => c.x), gap);
    const y0 = phaseOf(cands.map((c) => c.y), gap);

    // 只留落得到格点上的候选；大光晕节点（作战/出口）容差放宽到 0.45 格
    const kept = cands.filter((c) => {
      if (c.size < med * 0.7) return false;       // 比中位数小 30% 以上：星云碎块/噪点
      const lim = c.big ? 0.45 : 0.22;
      const rx = Math.abs((c.x - x0) / gap - Math.round((c.x - x0) / gap));
      const ry = Math.abs((c.y - y0) / gap - Math.round((c.y - y0) / gap));
      return rx < lim && ry < lim;
    });

    return { w, h, scale, cands: kept.length >= 3 ? kept : cands, size: med, s: gap, x0, y0 };
  }

  /* 把扫描结果对到当前构造上：
     节点中心是 (i,j) 的整数格，但不知道图里最左/最上那列对应构造的第几列，
     所以枚举平移量，挑「落在可通行格最多、重叠最少」的那个偏移。 */
  function pickNodes(S, f){
    if (!S || !S.cands.length) return [];
    const s = S.s || 1;
    const pts = S.cands.map((c) => ({
      c,
      i: Math.round((c.x - S.x0) / s),
      j: Math.round((c.y - S.y0) / s)
    }));

    /* 枚举平移量。范围取 -cols..cols：相位求出的原点是「任意相位」，
       识别到的第一行/第一列不一定是构造的第 0 行/第 0 列，允许负偏移才能对上。
       打分：落进可通行格 +1，落在不可通行格 -0.6，同格重复 -1.5，出界 -0.25。 */
    let best = null;
    for (let dx = -f.cols; dx <= f.cols; dx++){
      for (let dy = -f.rows; dy <= f.rows; dy++){
        let hit = 0, dead = 0, dup = 0, out = 0;
        const used = {};
        pts.forEach((p) => {
          const c = p.i + dx, r = p.j + dy;
          if (c < 0 || c >= f.cols || r < 0 || r >= f.rows){ out++; return; }
          const k = r + "," + c;
          if (used[k]){ dup++; return; }
          used[k] = 1;
          if (f.slots[k]) hit++; else dead++;
        });
        const score = hit - dead * 0.6 - dup * 1.5 - out * 0.25;
        if (!best || score > best.score) best = { dx, dy, score, hit, dead, dup, out };
      }
    }
    if (!best) return [];

    const startKey = f.refStart ? (f.refStart[0] + "," + f.refStart[1]) : null;
    const used = {};
    const out = [];

    pts.forEach((p) => {
      const c = p.i + best.dx, r = p.j + best.dy;
      if (c < 0 || c >= f.cols || r < 0 || r >= f.rows) return;
      const k = r + "," + c;
      if (used[k]) return;              // 同一格只认第一个，剩下的忽略
      used[k] = 1;
      if (!f.slots[k]) return;          // 构造里不可通行的格子不写（顺手滤掉星云碎块）

      // 起点：构造里本来就有 refStart，别去认那个白色罗盘图标
      if (k === startKey || k === f.start){
        out.push({ k, type: "起点", start: true, x: p.c.x, y: p.c.y });
        return;
      }

      /* 分类：大个头 → 特殊节点；小个头按色相分诡秘/凶戾。
         色相 -1 表示这一圈是灰白的，多半是发光过曝的普通节点，按诡秘处理。 */
      /* 分类用「通道差」而不是色相平均：
           青（诡秘）  G、B 都高、R 低 → (G+B)/2 - R 为正
           品红（凶戾）R、B 都高、G 低 → (R+B)/2 - G 为正
           绿（出口）  G 明显高，且 B 显著低于 G
           中性亮白（作战）三条通道接近
         两个差值都除以 RGB 之和，等于做了亮度归一 —— 压暗 15%、缩小 70% 都不会翻类。
         阈值 0.05 是拿同一张截图各类实测值定的（青 0.23 / 品红 0.24 / 作战 0.018）。 */
      const { ir, ig, ib } = p.c;
      const sum = (ir + ig + ib) || 1;
      const rr = ir / sum, gg = ig / sum, bb = ib / sum;
      const teal = (gg + bb) / 2 - rr;     // 青：G+B 高于 R
      const mag = (rr + bb) / 2 - gg;      // 品红：R+B 高于 G
      const greenLike = (gg > rr + 0.04) && (bb < gg * 0.75);

      let type;
      if (greenLike){
        type = "险路尽头";
      } else if (Math.max(teal, mag) < 0.05){
        /* 三条通道接近 = 亮白图案。这里面既有作战节点，也有纯白色的 UI 箭头。
           作战节点外面有一圈彩色光晕，纯箭头没有 —— 用外环饱和度再分一次。 */
        if (p.c.sat < 0.1) return;          // 无光晕的白图标，不是节点
        type = "作战";
      } else if (mag > teal){
        type = "未知的凶戾";
      } else {
        type = "未知的诡秘";
      }
      out.push({ k, type, x: p.c.x, y: p.c.y, big: !!p.c.big, hue: p.c.hue });
    });

    shotAlign = best;
    return out;
  }

  /* 在预览画布上盖一层网格 + 识别点，方便应用前核对 */
  function paintPreview(){
    const cv = $("#shotPrev");
    if (!cv || !shotImg) return;
    const box = cv.parentElement.getBoundingClientRect();
    const maxW = Math.max(220, box.width - 4), maxH = 320;
    const sc = Math.min(maxW / shotImg.naturalWidth, maxH / shotImg.naturalHeight);
    const w = Math.round(shotImg.naturalWidth * sc), hh = Math.round(shotImg.naturalHeight * sc);
    cv.width = w; cv.height = hh;
    const ctx = cv.getContext("2d");
    ctx.clearRect(0, 0, w, hh);
    ctx.drawImage(shotImg, 0, 0, w, hh);

    if (!shotScan || !shotScan.cands.length) return;
    const k = w / shotScan.w;               // 扫描图 → 预览图 的缩放

    /* 网格线画在「识别出来的格心」上，不是均分线 —— 这样一眼能看出对齐准不准，
       偏了会立刻发现（线与圆圈错开）。 */
    ctx.strokeStyle = "rgba(63,224,200,.26)";
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 4]);
    const cols = {}, rows = {};
    shotScan.cands.forEach((c) => {
      cols[Math.round((c.x - shotScan.x0) / shotScan.s)] = 1;
      rows[Math.round((c.y - shotScan.y0) / shotScan.s)] = 1;
    });
    Object.keys(cols).forEach((i) => {
      const x = (shotScan.x0 + Number(i) * shotScan.s) * k;
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, hh); ctx.stroke();
    });
    Object.keys(rows).forEach((j) => {
      const y = (shotScan.y0 + Number(j) * shotScan.s) * k;
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
    });
    ctx.setLineDash([]);

    // 识别点：颜色跟图例一致（红=凶戾 / 蓝=诡秘 / 琥珀=特殊 / 空心=起点）
    const base = Math.min(w, hh) * 0.022 + 2;
    shotCand.forEach((x) => {
      ctx.beginPath();
      if (x.start){
        ctx.arc(x.x * k, x.y * k, base + 2, 0, Math.PI * 2);
        ctx.strokeStyle = "rgba(232,163,61,.95)"; ctx.lineWidth = 2; ctx.stroke();
        return;
      }
      ctx.arc(x.x * k, x.y * k, base, 0, Math.PI * 2);
      ctx.fillStyle = x.type === "未知的凶戾" ? "rgba(224,132,127,.82)"
        : (x.type === "作战" || x.type === "险路尽头") ? "rgba(232,179,102,.82)"
        : "rgba(143,185,203,.82)";
      ctx.fill();
      ctx.strokeStyle = "rgba(4,18,14,.9)"; ctx.lineWidth = 1.5; ctx.stroke();
    });
  }

  /* 打开识别面板。没有服务端，所有处理都在页面里跑。 */
  function openShot(){
    const f = F();
    $("#modalBox").innerHTML = `
      <button class="x" id="shotClose" style="position:absolute;right:12px;top:8px;background:none;
        border:0;color:var(--faint);font-size:20px;cursor:pointer">×</button>
      <div class="kicker">SCREENSHOT</div>
      <h3 style="margin:6px 0 4px;font-size:17px">截图识别 · 对照放置</h3>
      <p class="hint" style="margin:0 0 10px">
        识别在本地完成：先找节点圆环，再按真实格距对齐，最后按环上颜色分凶戾 / 诡秘。
        结果仍需你核对。
        当前构造 <b style="color:var(--cyan)">${f.code}</b> · ${f.cols}×${f.rows}。
      </p>

      <div style="display:grid;grid-template-columns:minmax(0,1fr) 200px;gap:14px">
        <div>
          <div id="shotDrop" style="border:1px dashed var(--line2);border-radius:10px;min-height:180px;
            display:grid;place-items:center;background:#07110D;cursor:pointer;padding:8px">
            <canvas id="shotPrev" style="max-width:100%;display:block"></canvas>
            <div id="shotEmpty" style="text-align:center;color:var(--faint);font-size:12px;line-height:1.9">
              把游戏截图拖到这里，或点击选择<br>
              <span style="font-size:11px">也可以直接 Ctrl+V 粘贴</span>
            </div>
          </div>
          <input type="file" id="shotFile" accept="image/*" style="display:none">
        </div>

        <div>
          <div class="field">
            <label>背景透明度 <span id="shotOpVal" class="mono" style="color:var(--cyan)">42%</span></label>
            <input type="range" id="shotOp" min="0" max="100" value="42">
          </div>
          <button class="btn primary" id="shotRun" style="width:100%;margin-bottom:6px">开始识别</button>
          <button class="btn" id="shotApply" style="width:100%;margin-bottom:6px">应用识别结果</button>
          <button class="btn" id="shotBg" style="width:100%;margin-bottom:6px">垫在画布下面</button>
          <button class="btn" id="shotClear" style="width:100%">清除背景</button>
          <p class="hint" id="shotInfo" style="margin:8px 0 0">尚未载入截图。</p>
        </div>
      </div>`;

    $("#modal").classList.add("on");
    $("#modal").onclick = (e) => { if (e.target.id === "modal") closeShot(); };
    $("#shotClose").onclick = closeShot;

    const drop = $("#shotDrop"), file = $("#shotFile");
    drop.onclick = () => file.click();
    file.onchange = (e) => { if (e.target.files[0]) loadShotFile(e.target.files[0]); };
    drop.ondragover = (e) => { e.preventDefault(); drop.style.borderColor = "var(--cyan)"; };
    drop.ondragleave = () => { drop.style.borderColor = "var(--line2)"; };
    drop.ondrop = (e) => {
      e.preventDefault(); drop.style.borderColor = "var(--line2)";
      const it = [...(e.dataTransfer.items || [])].find(x => x.type.startsWith("image/"));
      if (it) loadShotFile(it.getAsFile());
    };
    // 粘贴：面板开着时 Ctrl+V 直接贴图
    document.addEventListener("paste", onPaste);

    $("#shotOp").oninput = (e) => {
      state.shot.opacity = Number(e.target.value) / 100;
      $("#shotOpVal").textContent = e.target.value + "%";
      draw();
    };
    $("#shotRun").onclick = () => {
      if (!shotImg){ $("#shotInfo").textContent = "先载入一张截图。"; return; }
      shotScan = scanShot(shotImg);
      shotCand = pickNodes(shotScan, F());
      paintPreview();
      if (!shotCand.length){
        $("#shotInfo").innerHTML = "没找到节点：可能截图裁得太紧、或亮度太低。" +
          "<br><span style=\"color:var(--faint)\">也可以直接「垫在画布下面」手工描点。</span>";
        return;
      }
      const nH = shotCand.filter((x) => x.type === "未知的凶戾").length;
      const nM = shotCand.filter((x) => x.type === "未知的诡秘").length;
      const nS = shotCand.length - nH - nM;
      const hasStart = shotCand.some((x) => x.start);
      $("#shotInfo").innerHTML =
        `找到 <b style="color:var(--cyan)">${shotCand.length}</b> 个节点：` +
        `凶戾 ${nH} · 诡秘 ${nM}` + (nS ? ` · 特殊/起点 ${nS}` : "") +
        (hasStart ? "（起点已定位）" : "") +
        `<br><span style="color:var(--faint)">格距 ${Math.round(shotScan.s)}px` +
        (shotAlign ? ` · 对齐偏移 (${shotAlign.dx},${shotAlign.dy})` : "") +
        `；应用后还需逐格核对。</span>`;
    };
    $("#shotApply").onclick = () => {
      if (!shotCand.length){ $("#shotInfo").textContent = "没有可应用的结果，先点「开始识别」。"; return; }
      const f2 = F();
      let n = 0, skip = 0, startKey = null;
      shotCand.forEach((x) => {
        if (x.start){ startKey = x.k; return; }     // 起点最后再设，见下
        if (!f2.slots[x.k]) return;                 // 构造外的格子不写
        // 已有节点（构造固定节点 / 用户手放的）不覆盖 —— 截图可能有遮挡或误判，
        // 覆盖掉「诡意行商」这类已知信息反而更糟
        if (f2.nodes[x.k]) { skip++; return; }
        f2.nodes[x.k] = { type: x.type, visited: false, pending: true };
        n++;
      });
      // 起点要在节点放完之后设：setStart 内部会重算「可能终点」
      if (startKey && f2.start !== startKey) setStart(startKey);
      snapshot(); renderAll(); plan();
      const box = $("#msg");
      box.className = "msg ok on";
      box.textContent = `已按截图放入 ${n} 个节点` +
        (skip ? `，跳过 ${skip} 个已有节点` : "") +
        "；带问号的是待确认项，用节点栏的笔点一下就能改成实际类型。";
      closeShot();
    };
    $("#shotBg").onclick = () => {
      if (!shotImg){ $("#shotInfo").textContent = "先载入一张截图。"; return; }
      state.shot.url = shotImg.src;
      draw();
      const box = $("#msg");
      box.className = "msg msg on";
      box.textContent = "截图已垫在网格下面，透明度可在识别面板里调。";
      closeShot();
    };
    $("#shotClear").onclick = () => {
      state.shot.url = "";
      draw();
      $("#shotInfo").textContent = "已清除背景。";
    };
  }

  /* 读文件 → Image → 画预览 */
  function loadShotFile(file){
    if (!file || !file.type.startsWith("image/")) return;
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      shotImg = img;
      shotCand = [];
      shotScan = null;
      shotAlign = null;
      $("#shotEmpty").style.display = "none";
      $("#shotPrev").style.display = "block";
      paintPreview();
      $("#shotInfo").innerHTML = `已载入 ${img.naturalWidth}×${img.naturalHeight}。` +
        `<br><span style="color:var(--faint)">先点「开始识别」，或直接「垫在画布下面」手工描点。</span>`;
    };
    img.onerror = () => { $("#shotInfo").textContent = "这张图读不出来，换一张试试。"; };
    img.src = url;
  }

  function onPaste(e){
    if (!$("#modal").classList.contains("on")) return;
    const item = [...(e.clipboardData?.items || [])].find(x => x.type.startsWith("image/"));
    if (item) loadShotFile(item.getAsFile());
  }

  function closeShot(){
    $("#modal").classList.remove("on");
    document.removeEventListener("paste", onPaste);
  }

  /* ==========================================================================
   * 9. 初始化
   * ========================================================================*/
  /* ==========================================================================
   * 9.5 触屏手势
   * --------------------------------------------------------------------------
   * 桌面有鼠标，手机上缺三件事：
   *   ① 双指捏合缩放 —— 改 SVG 的 viewBox，不动 DOM，所以不会重排、不糊
   *   ② 放大之后单指拖动平移
   *   ③ 长按 500ms 当作右键（手机没有右键，而放节点/设起点都藏在右键菜单里）
   *
   * 关键点：draw() 每次都会把 viewBox 重设成「整张图」，所以缩放状态存在 tv 里，
   * 由 applyTouchView() 在每帧末尾盖回去 —— 否则一放节点缩放就弹回原样。
   * ========================================================================*/
  const tv = { z: 1, x: 0, y: 0 };     // 缩放倍数 + 视口中心（viewBox 坐标）

  function applyTouchView(){
    const svg = $("#map");
    if (!svg) return;
    const v = view();
    if (tv.z <= 1.001){
      tv.z = 1;
      svg.style.touchAction = "";                 // 未放大时把滚动交还给页面
      svg.setAttribute("viewBox", `0 0 ${v.w} ${v.h}`);
      return;
    }
    // 放大后自己接管手势，避免浏览器把拖动当成页面滚动
    svg.style.touchAction = "none";

    const w = v.w / tv.z, h = v.h / tv.z;
    // 夹住中心点，别让画面被拖出画布外
    tv.x = Math.min(v.w - w / 2, Math.max(w / 2, tv.x));
    tv.y = Math.min(v.h - h / 2, Math.max(h / 2, tv.y));
    svg.setAttribute("viewBox", `${tv.x - w / 2} ${tv.y - h / 2} ${w} ${h}`);
  }

  function setupTouch(){
    const svg = $("#map"), stage = $("#stage");
    if (!svg || !stage) return;

    let mode = null;          // "pinch" | "pan" | null
    let start = null;         // 手势起点
    let pressTimer = 0;       // 长按计时
    let moved = 0;            // 本次触摸的累计位移，用来区分「点」和「拖」
    let swallowClick = false; // 长按/拖动之后，把紧跟的 click 吃掉
    let lastTap = 0, lastX = 0, lastY = 0;

    const dist = (a, b) => Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
    const midOf = (a, b) => ({ x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 });
    // 屏幕像素 → viewBox 单位。放大后 1px 屏幕对应的图内距离更小，必须按当前缩放换算
    const unitPerPx = () => {
      const v = view(), r = svg.getBoundingClientRect();
      return (v.w / tv.z) / Math.max(1, r.width);
    };

    svg.addEventListener("touchstart", (e) => {
      clearTimeout(pressTimer);
      moved = 0;

      if (e.touches.length === 2){
        mode = "pinch";
        if (tv.z <= 1.001) { const v0 = view(); tv.x = v0.w / 2; tv.y = v0.h / 2; }
        const m = midOf(e.touches[0], e.touches[1]);
        start = { d: dist(e.touches[0], e.touches[1]) || 1, z: tv.z,
                  cx: tv.x, cy: tv.y, mx: m.x, my: m.y };
        return;
      }
      if (e.touches.length !== 1) return;

      const t = e.touches[0];
      mode = tv.z > 1.001 ? "pan" : null;
      start = { x: t.clientX, y: t.clientY, cx: tv.x, cy: tv.y };

      // 双击复位：先判断再排长按，避免复位时又弹出菜单
      const now = Date.now();
      if (now - lastTap < 320 && Math.hypot(t.clientX - lastX, t.clientY - lastY) < 30){
        tv.z = 1; tv.x = 0; tv.y = 0;
        applyTouchView();
        swallowClick = true;
        lastTap = 0;
        return;
      }
      lastTap = now; lastX = t.clientX; lastY = t.clientY;

      /* 长按 = 右键。500ms 内位移超过 10px 就当作拖动，不弹菜单。
         命中判断用 elementFromPoint，因为 node-c 上有自己的 onclick，
         在 touchstart 里拿 e.target 拿到的是 <img>/<circle> 这些子元素。 */
      pressTimer = setTimeout(() => {
        if (moved > 10) return;
        const el = document.elementFromPoint(t.clientX, t.clientY);
        const node = el && el.closest ? el.closest(".node-c") : null;
        const cell = el && el.closest ? el.closest(".cell") : null;
        if (!node && !cell) return;
        const fake = { clientX: t.clientX, clientY: t.clientY,
                       preventDefault(){}, stopPropagation(){} };
        if (node && node.dataset.k) nodeMenu(fake, node.dataset.k);
        else cellMenu(fake, cell.dataset.k);
        swallowClick = true;
        if (navigator.vibrate) navigator.vibrate(12);
      }, 500);
    }, { passive: true });

    svg.addEventListener("touchmove", (e) => {
      const t = e.touches[0];
      if (start && mode !== "pinch"){
        moved = Math.max(moved, Math.hypot(t.clientX - start.x, t.clientY - start.y));
        if (moved > 10) clearTimeout(pressTimer);   // 已经在拖了，不再算长按
      }

      if (mode === "pinch" && e.touches.length === 2){
        e.preventDefault();
        const m = midOf(e.touches[0], e.touches[1]);
        const d = dist(e.touches[0], e.touches[1]) || 1;
        tv.z = Math.min(4, Math.max(1, start.z * (d / start.d)));
        const k = unitPerPx();
        tv.x = start.cx - (m.x - start.mx) * k;     // 双指整体拖动 = 平移
        tv.y = start.cy - (m.y - start.my) * k;
        applyTouchView();
        return;
      }

      if (mode === "pan" && e.touches.length === 1){
        e.preventDefault();
        const k = unitPerPx();
        tv.x = start.cx - (t.clientX - start.x) * k;
        tv.y = start.cy - (t.clientY - start.y) * k;
        applyTouchView();
      }
    }, { passive: false });

    const end = () => {
      clearTimeout(pressTimer);
      mode = null;
    };
    svg.addEventListener("touchend", end, { passive: true });
    svg.addEventListener("touchcancel", end, { passive: true });

    /* 桌面端：滚轮缩放 + 按住拖动平移。
       touch 那一套在鼠标上不触发，所以单开 pointer（只认鼠标/笔），两边共用一个 tv 状态。 */
    let mDown = null, mMoved = 0;

    // 屏幕坐标 → 图内坐标（要考虑当前缩放，否则缩放中心会偏）
    const toView = (clientX, clientY) => {
      const r = svg.getBoundingClientRect(), k = unitPerPx();
      return { mx: tv.x + (clientX - r.left - r.width / 2) * k,
               my: tv.y + (clientY - r.top - r.height / 2) * k };
    };

    svg.addEventListener("wheel", (e) => {
      if (e.ctrlKey) return;                 // Ctrl+滚轮是浏览器自己的缩放，不抢
      e.preventDefault();
      if (tv.z <= 1.001) {                       // 第一次放大：从「整图居中」开始
        const v0 = view();
        tv.x = v0.w / 2; tv.y = v0.h / 2;
      }
      const p0 = toView(e.clientX, e.clientY);
      const step = e.deltaY < 0 ? 1.14 : 1 / 1.14;
      const nz = Math.min(4, Math.max(1, tv.z * step));
      if (Math.abs(nz - tv.z) < 1e-3) return;
      tv.z = nz;
      const r = svg.getBoundingClientRect(), k2 = unitPerPx();
      // 鼠标底下那个点在缩放前后停在同一处，才是「对着这里放大」
      tv.x = p0.mx - (e.clientX - r.left - r.width / 2) * k2;
      tv.y = p0.my - (e.clientY - r.top - r.height / 2) * k2;
      applyTouchView();
    }, { passive: false });

    svg.addEventListener("pointerdown", (e) => {
      if (e.pointerType === "touch") return;  // 触屏走上面那套
      if (e.button !== 0) return;
      if (tv.z > 1.001 && tv.x === 0 && tv.y === 0) {
        const v0 = view();
        tv.x = v0.w / 2; tv.y = v0.h / 2;
      }
      mDown = { x: e.clientX, y: e.clientY, cx: tv.x, cy: tv.y };
      mMoved = 0;
    });

    svg.addEventListener("pointermove", (e) => {
      if (!mDown) return;
      const dx = e.clientX - mDown.x, dy = e.clientY - mDown.y;
      mMoved = Math.max(mMoved, Math.hypot(dx, dy));
      if (mMoved < 4) return;                 // 小抖动不算拖动，别把点击吃掉
      if (tv.z <= 1.001) return;              // 没放大时没有可拖的余量
      e.preventDefault();
      if (svg.setPointerCapture) { try { svg.setPointerCapture(e.pointerId); } catch (err) {} }
      const k = unitPerPx();
      tv.x = mDown.cx - dx * k;
      tv.y = mDown.cy - dy * k;
      applyTouchView();
    });

    const mEnd = () => {
      // 拖过画面之后浏览器还会补一个 click，不吞掉就会顺手放个节点
      if (mDown && mMoved > 4) swallowClick = true;
      mDown = null;
    };
    svg.addEventListener("pointerup", mEnd);
    svg.addEventListener("pointercancel", mEnd);

    /* 长按弹过菜单、或拖动过画面之后，浏览器还会补一个 click。
       不拦的话会顺手在当前格放一个节点，很莫名其妙。 */
    stage.addEventListener("click", (e) => {
      if (!swallowClick) return;
      swallowClick = false;
      e.stopPropagation();
      e.preventDefault();
    }, true);

    // 焦点离开网格就不再抢回焦点（否则点去搜索框会被弹回来）
    svg.addEventListener("focusout", (e) => {
      if (e.relatedTarget && svg.contains(e.relatedTarget)) return;
      kbActive = false;
    });
  }

  /* ==========================================================================
   * 9.6 键盘可达
   * --------------------------------------------------------------------------
   * 网格是 SVG，默认完全不可聚焦，键盘用户进不去、也发不出任何编辑动作。
   * 做法：
   *   · 整个网格只留一个 tabindex=0 的「当前格」，进网格后靠方向键移动；
   *   · Enter/空格 = 放置当前画笔，S = 设为起点，Delete = 清空这一格；
   *   · 每格带 aria-label（第几行第几列 + 节点名），读屏能念出来。
   * 重绘后 tabindex 会丢，所以焦点位置存在 kbCursor 里，每帧重建时补回去。
   * ========================================================================*/
  let kbCursor = null;      // 当前键盘停在哪一格
  let kbActive = false;     // 焦点是否在网格里（重绘后要主动还原）

  function bindGridKeys(svg, meta){
    const cells = [...svg.querySelectorAll(".cell")];
    if (!cells.length) return;
    if (!kbCursor || !cells.some((c) => c.dataset.k === kbCursor)){
      kbCursor = cells[0].dataset.k;
    }

    const label = (k) => {
      const [r, c] = k.split(",").map(Number);
      const nm = meta[k] && meta[k].name;
      return `第 ${r + 1} 行第 ${c + 1} 列` + (nm ? "，" + nm : "，空格");
    };

    cells.forEach((el) => {
      el.setAttribute("role", "button");
      el.setAttribute("tabindex", el.dataset.k === kbCursor ? "0" : "-1");
      el.setAttribute("aria-label", label(el.dataset.k));
      if (el.dataset.k === F().start) el.setAttribute("aria-pressed", "true");
      el.addEventListener("focus", () => { kbCursor = el.dataset.k; kbActive = true; });
    });

    const focusTo = (k) => {
      const el = cells.find((c) => c.dataset.k === k);
      if (!el) return;
      cells.forEach((c) => c.setAttribute("tabindex", c === el ? "0" : "-1"));
      kbCursor = k;
      el.focus();
    };

    svg.onkeydown = (ev) => {
      const el = ev.target.closest ? ev.target.closest(".cell") : null;
      if (!el || !el.dataset.k) return;
      const [r, c] = el.dataset.k.split(",").map(Number);
      const key = `${r},${c}`;
      let handled = true;
      switch (ev.key){
        case "ArrowUp":    focusTo(`${r - 1},${c}`); break;
        case "ArrowDown":  focusTo(`${r + 1},${c}`); break;
        case "ArrowLeft":  focusTo(`${r},${c - 1}`); break;
        case "ArrowRight": focusTo(`${r},${c + 1}`); break;
        case "Enter":
        case " ":          onCell(el.dataset.k); break;
        case "s": case "S": setStart(el.dataset.k); break;
        case "Delete":
        case "Backspace":  eraseNode(el.dataset.k); break;
        default: handled = false;
      }
      if (handled) ev.preventDefault();
    };

    // 焦点原本在网格里 → 重绘后还原，否则用户按一下 Enter 焦点就丢了
    if (kbActive){
      const el = cells.find((c) => c.dataset.k === kbCursor);
      if (el) el.focus({ preventScroll: true });
    }
  }

  /* ==========================================================================
   * 9.7 导出图片
   * --------------------------------------------------------------------------
   * 把当前画布（含路线、角标、图例颜色）导成 2 倍 PNG。
   * 三个坑，踩过才知道：
   *   ① 序列化后的 SVG 不认页面里的 class，样式全丢 → 必须把 getComputedStyle
   *      算出来的值逐个写回属性；
   *   ② 节点图标是 <image href="assets/...">，进 blob 后相对路径失效 → 先 fetch
   *      成 data URL 内联；
   *   ③ SVG 本身透明，PNG 会是白底 → 先铺一层页面底色。
   * ========================================================================*/
  const EXPORT_PROPS = ["fill", "fill-opacity", "stroke", "stroke-width", "stroke-opacity",
    "stroke-dasharray", "opacity", "font-family", "font-size", "font-weight", "text-anchor",
    "dominant-baseline", "letter-spacing", "paint-order", "display"];

  function blobToDataURL(b){
    return new Promise((res, rej) => {
      const fr = new FileReader();
      fr.onload = () => res(fr.result);
      fr.onerror = rej;
      fr.readAsDataURL(b);
    });
  }

  async function exportPNG(){
    const svg = $("#map"), box = $("#msg");
    if (!svg || !svg.viewBox || !svg.viewBox.baseVal) return;
    const vb = svg.viewBox.baseVal;
    const W = Math.round(vb.width), H = Math.round(vb.height), SCALE = 2;

    box.className = "msg warn on";
    box.textContent = "正在生成图片…";

    const clone = svg.cloneNode(true);
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("width", W);
    clone.setAttribute("height", H);
    clone.removeAttribute("style");
    clone.removeAttribute("class");

    // ① 把算好的样式写回属性（不影响原 DOM，只在克隆体上操作）
    const srcEls = [svg, ...svg.querySelectorAll("*")];
    const dstEls = [clone, ...clone.querySelectorAll("*")];
    srcEls.forEach((el, i) => {
      const cs = getComputedStyle(el);
      let st = "";
      EXPORT_PROPS.forEach((p) => {
        const v = cs.getPropertyValue(p);
        if (v && v !== "none" || p === "fill" || p === "stroke") st += `${p}:${v};`;
      });
      if (dstEls[i]) dstEls[i].setAttribute("style", st);
    });

    // ② 图标内联成 data URL，否则 blob 里取不到图
    await Promise.all([...clone.querySelectorAll("image")].map(async (el) => {
      const href = el.getAttribute("href") || el.getAttribute("xlink:href");
      if (!href || href.startsWith("data:")) return;
      try {
        const r = await fetch(new URL(href, document.baseURI));
        el.setAttribute("href", await blobToDataURL(await r.blob()));
        el.removeAttribute("xlink:href");
      } catch (e) {
        el.removeAttribute("href");     // 拿不到就只留外圈，总比整张失败好
      }
    }));

    // ③ 底色
    const bgColor = getComputedStyle(document.documentElement).backgroundColor || "#060A09";
    const bg = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    bg.setAttribute("x", vb.x); bg.setAttribute("y", vb.y);
    bg.setAttribute("width", vb.width); bg.setAttribute("height", vb.height);
    bg.setAttribute("fill", bgColor);
    clone.insertBefore(bg, clone.firstChild);

    const xml = new XMLSerializer().serializeToString(clone);
    const url = URL.createObjectURL(new Blob([xml], { type: "image/svg+xml;charset=utf-8" }));
    const img = new Image();

    img.onload = () => {
      const cv = document.createElement("canvas");
      cv.width = W * SCALE; cv.height = H * SCALE;
      const ctx = cv.getContext("2d");
      ctx.fillStyle = bgColor;
      ctx.fillRect(0, 0, cv.width, cv.height);
      ctx.drawImage(img, 0, 0, cv.width, cv.height);
      URL.revokeObjectURL(url);

      const done = (href, name) => {
        const a = document.createElement("a");
        a.href = href; a.download = name;
        document.body.appendChild(a); a.click(); a.remove();
        box.className = "msg ok on";
        box.textContent = `已导出 ${name}`;
      };

      try {
        cv.toBlob((b) => {
          if (!b) throw new Error("toBlob 返回空");
          const href = URL.createObjectURL(b);
          done(href, `黑流领航-${F().code}-${W}x${H}.png`);
          setTimeout(() => URL.revokeObjectURL(href), 5000);
        }, "image/png");
      } catch (e) {
        /* file:// 下画布会被判定为跨域污染，toBlob 抛 SecurityError。
           退化成「下载 SVG」：矢量图，清晰度一样，只是不能直接发朋友圈。 */
        const svgHref = URL.createObjectURL(new Blob([xml], { type: "image/svg+xml" }));
        done(svgHref, `黑流领航-${F().code}.svg`);
        setTimeout(() => URL.revokeObjectURL(svgHref), 5000);
      }
    };
    img.onerror = () => {
      box.className = "msg bad on";
      box.textContent = "生成失败：当前环境不让导出图片（建议用桌面版或本地服务打开）";
      URL.revokeObjectURL(url);
    };
    img.src = url;
  }

  function init(){
    // 模式下拉
    $("#modeSel").innerHTML = Object.entries(MODES)
      .map(([k,v]) => `<option value="${k}">${v.name}</option>`).join("") +
      (CAN_CUSTOM ? '<option value="custom">自定义权重</option>' : "");
    $("#modeSel").onchange = (e) => { state.mode = e.target.value; plan(); };

    // 行动力滑条
    $("#budget").oninput = (e) => {
      state.budget = Number(e.target.value);
      $("#budgetVal").textContent = state.budget;
      if (state.routes.length) plan();
    };

    // 自定义权重（pro/admin）
    if (CAN_CUSTOM){
      $("#wpanel").style.display = "block";
      $("#wsliders").innerHTML = W_LABELS.map((label,i) => `
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:5px">
          <span style="width:32px;font-size:11px;color:var(--dim)">${label}</span>
          <input type="range" min="0" max="60" value="${Math.round(customW[i]*100)}" data-i="${i}"
            style="flex:1;accent-color:var(--cyan)">
          <span style="width:26px;text-align:right;font-family:var(--mono);font-size:10.5px;
            color:var(--cyan)" id="wv${i}">${Math.round(customW[i]*100)}</span>
        </div>`).join("");
      $("#wsliders").oninput = (e) => {
        const i = Number(e.target.dataset.i);
        if (Number.isNaN(i)) return;
        customW[i] = Number(e.target.value) / 100;
        $("#wv"+i).textContent = e.target.value;
        if (state.mode === "custom") plan();
      };
    }

    // 维护向按钮只给管理员
    if (ROLE !== "admin"){
      const el = $("#clearAll"); if (el) el.style.display = "none";
    }

    // 工具条按钮
    $("#undo").onclick = undo;
    $("#redo").onclick = redo;
    $("#clearLayer").onclick = () => {
      const f = F();
      f.nodes = {}; f.edges = []; f.start = null; f.terminals = [];
      state.routes = []; snapshot(); plan();
    };
    $("#clearAll").onclick = () => {
      if (!confirm("清空所有楼层的节点与连线？")) return;
      Object.values(state.floors).forEach((f) => {
        f.nodes = {}; f.edges = []; f.start = null; f.terminals = [];
      });
      state.routes = []; snapshot(); plan();
    };
    $("#saveBtn").onclick = saveLocal;
    $("#exportPng").onclick = exportPNG;

    $("#planBtn").onclick = () => plan(true);

    // 四个开关：动态效果（过渡）、双击删除、悬停详情、闪烁
    const toggle = (sel, keyName, after) => {
      const btn = $(sel);
      btn.classList.toggle("on", !!state.opt[keyName]);
      btn.onclick = () => {
        state.opt[keyName] = !state.opt[keyName];
        btn.classList.toggle("on", !!state.opt[keyName]);
        if (after) after();
      };
    };
    toggle("#tglBlink", "anim", () => {
      document.documentElement.style.setProperty("--anim", state.opt.anim ? "1" : "0");
    });
    toggle("#tglDbl", "dblDelete", draw);
    toggle("#tglHover", "hover", draw);
    toggle("#tglFlash", "flash", draw);
    // 截图识别：打开面板（本地识别 + 对照垫底）
    const sb = $("#shotBtn");
    if (sb) sb.onclick = openShot;

    // 节点栏：节点选择 + 工具笔 + ALL 多选
    $("#nbarBody").addEventListener("click", (e) => {
      const all = e.target.closest(".all");
      if (all){
        const g = all.dataset.g;
        const list = GROUPS[g] || [];
        // ALL 的语义：把这组第一个设为当前画笔，并把按钮标成已选（提示整组可用）
        all.classList.toggle("on");
        if (all.classList.contains("on") && list.length){
          state.brush = { kind:"node", type:list[0] };
          renderPalette(); draw();
        }
        return;
      }
      const t = e.target.closest(".tile");
      if (!t) return;
      if (t.dataset.type){
        state.brush = { kind:"node", type:t.dataset.type };
        state.picked = null;
      } else if (t.dataset.tool){
        state.brush = { kind:"tool", tool:t.dataset.tool };
        state.picked = null;
      }
      renderPalette(); draw();
    });

    // 节点栏收起/展开：整列宽度归 0，画布吃满；侧边把手随时能点开
    const layout = document.querySelector(".tool-layout");
    // 折叠状态变了（手动或全屏自动），按钮与把手文案要跟着走
    function syncNbarLabels() {
      const off = layout.classList.contains("nbar-off");
      const t = $("#nbarToggle");
      if (t) t.textContent = off ? "展开" : "收起";
      const h = $("#nbarHandle");
      if (h) h.title = off ? "展开节点栏" : "收起节点栏";
    }
    function toggleNbar() {
      const off = layout.classList.toggle("nbar-off");
      syncNbarLabels();
      // 容器宽度变了，地图要按新空间重算（否则还是旧的 maxWidth）
      setTimeout(() => { try { draw(); } catch (e) {} }, 250);
    }
    const nbarBtn = $("#nbarToggle");
    if (nbarBtn) nbarBtn.onclick = toggleNbar;
    const handle = $("#nbarHandle");
    if (handle) handle.onclick = toggleNbar;

    // 导航栏同样可收：整列归 0，画布再宽 224px，把手贴到屏幕最左
    function toggleNav() {
      const off = layout.classList.toggle("nav-off");
      const h = $("#navHandle");
      if (h) h.title = off ? "展开导航" : "收起导航";
      setTimeout(() => { try { draw(); } catch (e) {} }, 250);
    }
    const navHandle = $("#navHandle");
    if (navHandle) navHandle.onclick = toggleNav;

    // 收起路线卡片：把底部 190px 让给地图，想看结果再点回来
    const routesBtn = $("#routesToggle");
    const resultBox = document.querySelector(".result");

    /* 收起/展开结果条的唯一入口。
       必须同时处理手动拖动留下的 inline height —— 只加 routes-off 类而不清高度，
       收起来就是「一块空白」：内容藏了，200px 的高度还占着。
       （全屏后底部空一片、要拖一下才出内容，就是这个原因） */
    let parkedH = null;                       // 收起期间寄存的手动高度
    function setRoutesOpen(off, keepHeight) {
      resultBox.classList.toggle("routes-off", off);
      if (off) {
        if (resultBox.style.height) parkedH = resultBox.style.height;
        resultBox.style.height = "";
        resultBox.style.maxHeight = "";
      } else if (parkedH && !keepHeight) {
        resultBox.style.height = parkedH;
        resultBox.style.maxHeight = "none";
        parkedH = null;
      }
      if (routesBtn) routesBtn.textContent = off ? "结果 ▾" : "结果 ▴";
    }

    if (routesBtn && resultBox) {
      routesBtn.onclick = () => {
        setRoutesOpen(!resultBox.classList.contains("routes-off"));
        // 高度变了，地图能再放大一档，必须重算一次
        setTimeout(() => { try { draw(); } catch (e) {} }, 250);
      };
    }

    /* ------------- 底部结果条：拖动改高度 -------------
       内容多少交给用户自己定：想多看两条路线就往上拖，想专心看图就往下压。
       收起状态（routes-off）下按下即先展开，不然拖了个空盒子。 */
    const grip = $("#resultGrip");
    if (grip && resultBox) {
      const HKEY = "bf_planner_result_h";
      let drag = null, raf = 0;

      // 上次拖出来的高度，刷新后还在。
      // 但如果当前是收起态，只寄存不落地 —— 否则一进页面底部就是一块空白。
      try {
        const saved = parseInt(localStorage.getItem(HKEY) || "", 10);
        if (saved >= 56) {
          if (resultBox.classList.contains("routes-off")) parkedH = saved + "px";
          else { resultBox.style.height = saved + "px"; resultBox.style.maxHeight = "none"; }
        }
      } catch (e) {}

      grip.addEventListener("pointerdown", (ev) => {
        if (ev.button !== undefined && ev.button !== 0) return;
        ev.preventDefault();
        // 收起状态下按下：先展开，但把高度锁在原地，
        // 否则一按就被内容顶到自然高度，拖动起点会跳一下
        const h0 = resultBox.getBoundingClientRect().height;
        if (resultBox.classList.contains("routes-off")) {
          setRoutesOpen(false, true);      // 展开但不动高度，下面马上锁回 h0
          resultBox.style.maxHeight = "none";
          resultBox.style.height = h0 + "px";
        }
        drag = { y: ev.clientY, h: h0 };
        resultBox.style.maxHeight = "none";
        grip.classList.add("on");
        document.body.style.userSelect = "none";
        try { grip.setPointerCapture(ev.pointerId); } catch (e) {}
      });

      grip.addEventListener("pointermove", (ev) => {
        if (!drag) return;
        const maxH = Math.round(window.innerHeight * 0.72);
        const h = Math.max(52, Math.min(maxH, drag.h + (drag.y - ev.clientY)));
        resultBox.style.height = h + "px";
        // 拖动过程中不断重算地图，大小跟着走，松手不会再跳一下
        if (!raf) raf = requestAnimationFrame(() => { raf = 0; try { draw(); } catch (e) {} });
      });

      const endDrag = () => {
        if (!drag) return;
        drag = null;
        grip.classList.remove("on");
        document.body.style.userSelect = "";
        try { localStorage.setItem(HKEY, String(Math.round(resultBox.getBoundingClientRect().height))); } catch (e) {}
        try { draw(); } catch (e) {}
      };
      grip.addEventListener("pointerup", endDrag);
      grip.addEventListener("pointercancel", endDrag);

      // 双击 = 忘掉手动高度，回到「按内容自适应」
      grip.addEventListener("dblclick", () => {
        resultBox.style.height = "";
        resultBox.style.maxHeight = "";
        parkedH = null;                     // 忘记手动高度，之后收放都按内容自适应
        try { localStorage.removeItem(HKEY); } catch (e) {}
        try { draw(); } catch (e) {}
      });
    }

    /* ---------------- 全屏沉浸 ----------------
       只把 .tool-layout 送进全屏：站点顶栏、左侧导航自然不在画面里。
       进全屏时节点栏与结果条一起收起，左边缘只留一把「节点」把手，
       想放节点就点它，想看图就什么都不点 —— 这就是沉浸。
       退出时把进全屏前的折叠状态原样还回去，不擅自改用户的布局。 */
    const fsBtn = $("#fsToggle");
    let fsBackup = null;

    function applyImmersive(on) {
      if (on) {
        if (!fsBackup) {
          fsBackup = {
            nav: layout.classList.contains("nav-off"),
            nbar: layout.classList.contains("nbar-off"),
          };
        }
        layout.classList.add("immersive", "nav-off", "nbar-off");
      } else {
        layout.classList.remove("immersive");
        layout.classList.remove("pseudo-fs");
        document.body.classList.remove("pseudo-fs-on");
        if (fsBackup) {
          layout.classList.toggle("nav-off", fsBackup.nav);
          layout.classList.toggle("nbar-off", fsBackup.nbar);
          fsBackup = null;
        }
      }
      // 浮层从「工具条 + 标签页」下方开始，保住最上面那排按钮能点
      const nb = document.querySelector(".nbar");
      if (nb) {
        if (on) {
          const tb = document.querySelector(".tbar");
          const mt = document.querySelector(".mtabs");
          nb.style.top = ((tb ? tb.offsetHeight : 0) + (mt ? mt.offsetHeight : 0)) + "px";
        } else {
          nb.style.top = "";
        }
      }
      syncNbarLabels();
      if (fsBtn) {
        fsBtn.textContent = on ? "退出全屏" : "全屏";
        fsBtn.classList.toggle("on", on);
      }
      // 全屏切换后可用高度变了：先算一次，等浏览器完成布局再补一次
      setTimeout(() => { try { draw(); } catch (e) {} }, 60);
      setTimeout(() => { try { draw(); } catch (e) {} }, 380);
    }

    async function toggleFs() {
      if (layout.classList.contains("immersive")) {
        applyImmersive(false);
        try {
          if (document.fullscreenElement) await document.exitFullscreen();
          else if (document.webkitFullscreenElement) document.webkitExitFullscreen();
        } catch (e) {}
        return;
      }
      applyImmersive(true);
      try {
        if (layout.requestFullscreen) await layout.requestFullscreen({ navigationUI: "hide" });
        else if (layout.webkitRequestFullscreen) layout.webkitRequestFullscreen();
        else throw new Error("no-fullscreen-api");
      } catch (e) {
        // 浏览器不支持（或用户禁用）时用固定定位兜底，功能不受影响
        layout.classList.add("pseudo-fs");
        document.body.classList.add("pseudo-fs-on");
        setTimeout(() => { try { draw(); } catch (e2) {} }, 200);
      }
    }

    if (fsBtn) fsBtn.onclick = toggleFs;

    // 按 Esc / 浏览器自身退出全屏时，把布局状态同步回来
    document.addEventListener("fullscreenchange", () => {
      const on = document.fullscreenElement === layout;
      if (!on && layout.classList.contains("immersive")) applyImmersive(false);
    });

    // 键盘：F 切换全屏（焦点在输入框里时不抢，免得打不出字母 F）
    document.addEventListener("keydown", (ev) => {
      if (ev.key !== "f" && ev.key !== "F") return;
      if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
      const t = ev.target;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" ||
                t.tagName === "SELECT" || t.isContentEditable)) return;
      ev.preventDefault();
      toggleFs();
    });

    // 伪全屏兜底时没有 fullscreenchange，Esc 得自己接
    document.addEventListener("keydown", (ev) => {
      if (ev.key !== "Escape") return;
      if (layout.classList.contains("pseudo-fs")) applyImmersive(false);
    });

    // 弹窗点遮罩关闭
    $("#modal").onclick = (e) => { if (e.target.id === "modal") e.currentTarget.classList.remove("on"); };

    // 先看本机是否存过编辑结果，没有就用构造原始数据
    loadLocal();

    /* 支持用地址栏参数直接定位到某张构造，便于分享与排查：
         planner.html?f=III&i=4    → 直接打开层 III 第 4 张
         planner.html?tab=tree     → 打开树洞标签页 */
    try {
      const q = new URLSearchParams(location.search);
      const tab = q.get("tab");
      if (tab === "tree" || tab === "main") switchTab(tab);
      const fk = q.get("f");
      if (fk && floorOf(fk)) {
        state.cur = fk;
        state.tab = floorOf(fk).tab;
        loadVariant(fk, Number(q.get("i") || 0));
      }
      // ?start=行,列 → 直接在指定格设起点（分享给别人时省一步点击）
      const st = q.get("start");
      if (st && /^\d+,\d+$/.test(st)) state.floors[state.cur].start = st;
    } catch (e) { /* 参数非法就忽略 */ }

    state.budget = state.floors[state.cur].action;
    $("#budget").value = state.budget;
    $("#budgetVal").textContent = state.budget;

    snapshot();
    renderAll();
    plan();

    // 打开就告诉用户下一步该做什么（这是本页唯一需要"教"的动作）
    if (!state.floors[state.cur].start){
      const box = $("#msg");
      box.className = "msg warn on";
      const ref = state.floors[state.cur].refStart || [];
      box.textContent = "先在左侧节点栏选「起点」，再点网格上任意一格；"
        + "系统会按当前构造自动标出可能的终点。"
        + (ref.length ? `（该构造参考起点在 (${ref[1]},${ref[0]})）` : "");
    }

    /* 窗口尺寸变化要重算画布上限：桌面版用户可以随意拉伸窗口，
       不重算的话地图要么被裁掉，要么留一大块空白。 */
    let rt = null;
    window.addEventListener("resize", () => {
      clearTimeout(rt);
      rt = setTimeout(() => { draw(); }, 160);
    });

    // 触屏手势：捏合缩放 / 拖动平移 / 长按出菜单（桌面端不受影响）
    setupTouch();
  }
  init();
})();
