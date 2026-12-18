/* ============================================================================
   黑流领航 · AI 客服「米格鲁」浮窗
   ----------------------------------------------------------------------------
   - 右下角悬浮按钮 → 打开对话面板（手机端全屏）
   - 对话走后端 /api/support/chat（DeepSeek 流式纯文本），逐字显示
   - 历史存 sessionStorage（同标签页翻页不丢，关标签页即清）
   - 安全：模型返回先转义再渲染，只允许 http(s) 与站内 .html 链接
   ========================================================================= */
(function () {
  "use strict";
  if (window.__bfsLoaded) return;
  window.__bfsLoaded = true;

  var API = "/api/support/chat";
  var STORE = "bf_support_v1";
  var POS_KEY = "bf_support_pos_v1";
  var CFG_KEY = "bf_support_cfg_v1";   // 静默透明度 / 自动靠边
  var FAB_SIZE = 44;   // 圆球直径（和 support.css 保持一致，用于边界钳制/面板定位）
  var EDGE = 8;        // 拖动时离视口边缘的最小距离

  /* 桌面版 / 手机 App 的页面不是从后端同源加载的：auth.js 探针会给出真实后端地址。
     拿不到 Auth 时退回同源相对路径（普通网页版）。 */
  function chatUrl() {
    try {
      if (window.Auth && typeof Auth.apiUrl === "function") return Auth.apiUrl("/support/chat");
    } catch (e) { /* ignore */ }
    return API;
  }
  var MAX_SEND = 12;
  var MAX_LEN = 500;
  var WELCOME = "博士你好，我是米格鲁，黑流领航的 AI 客服。规划路线、截图识别、节点数据、赞助或账号问题，都可以问我。";
  var CHIPS = ["怎么规划路线？", "截图识别怎么用？", "VIP 自定义权重怎么开？", "忘记密码怎么办？"];

  var SVG_REFRESH = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 0 0-14.9-3M4 4v4h4"/><path d="M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4"/></svg>';
  var SVG_CLOSE = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  var SVG_SEND = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 3L10 14"/><path d="M21 3l-7 18-4-7-7-4z"/></svg>';
  var SVG_PIN = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2.2"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>';
  var SVG_CFG = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/></svg>';

  /* ---------------------------------------------------------------- 建 DOM */
  var root = document.createElement("div");
  root.id = "bfsRoot";
  root.innerHTML =
    '<button type="button" class="bfs-fab" id="bfsFab" aria-label="打开 AI 客服米格鲁（可拖动）" aria-expanded="false" title="AI 客服 · 按住拖动可换位置">AI</button>' +
    '<section class="bfs-panel" id="bfsPanel" role="dialog" aria-label="AI 客服 米格鲁" hidden>' +
      '<header class="bfs-head">' +
        '<span class="bfs-ava" aria-hidden="true">米</span>' +
        '<span class="bfs-id"><b>米格鲁</b><small><i class="bfs-dot" aria-hidden="true"></i>AI 客服 · 在线</small></span>' +
        '<button type="button" class="bfs-icon" id="bfsCfg" title="浮窗设置" aria-label="浮窗设置">' + SVG_CFG + '</button>' +
        '<button type="button" class="bfs-icon" id="bfsResetPos" title="复位客服按钮位置" aria-label="复位客服按钮位置" hidden>' + SVG_PIN + '</button>' +
        '<button type="button" class="bfs-icon" id="bfsClear" title="新对话" aria-label="开始新对话">' + SVG_REFRESH + '</button>' +
        '<button type="button" class="bfs-icon" id="bfsClose" title="关闭" aria-label="关闭客服窗口">' + SVG_CLOSE + '</button>' +
      '</header>' +
      '<div class="bfs-cfgbox" id="bfsCfgBox" hidden>' +
        '<label class="bfs-cfgr"><span>静默透明度</span>' +
          '<input type="range" id="bfsOpacity" min="25" max="100" step="5" aria-label="静默透明度">' +
          '<b id="bfsOpacityVal">70%</b></label>' +
        '<label class="bfs-cfgt"><input type="checkbox" id="bfsDock"><span>自动靠边</span></label>' +
      '</div>' +
      '<div class="bfs-msgs" id="bfsMsgs" role="log" aria-live="polite"></div>' +
      '<div class="bfs-chips" id="bfsChips"></div>' +
      '<form class="bfs-form" id="bfsForm" autocomplete="off">' +
        '<textarea id="bfsInput" rows="1" maxlength="' + MAX_LEN + '" placeholder="问米格鲁：怎么规划路线？" aria-label="输入消息"></textarea>' +
        '<button type="submit" class="bfs-send" id="bfsSend" aria-label="发送">' + SVG_SEND + '</button>' +
      '</form>' +
      '<div class="bfs-foot">AI 生成内容仅供参考 · 由 DeepSeek 提供支持</div>' +
    '</section>';
  document.body.appendChild(root);

  var fab = root.querySelector("#bfsFab");
  var panel = root.querySelector("#bfsPanel");
  var msgsEl = root.querySelector("#bfsMsgs");
  var chipsEl = root.querySelector("#bfsChips");
  var form = root.querySelector("#bfsForm");
  var input = root.querySelector("#bfsInput");
  var sendBtn = root.querySelector("#bfsSend");
  var clearBtn = root.querySelector("#bfsClear");
  var closeBtn = root.querySelector("#bfsClose");
  var resetPosBtn = root.querySelector("#bfsResetPos");
  var cfgBtn = root.querySelector("#bfsCfg");
  var cfgBox = root.querySelector("#bfsCfgBox");
  var opacityEl = root.querySelector("#bfsOpacity");
  var opacityVal = root.querySelector("#bfsOpacityVal");
  var dockEl = root.querySelector("#bfsDock");

  var msgs = [];
  var busy = false;
  var panelOpen = false;
  var pos = null;          // { x, y }：圆球左上角（视口坐标，px）；null = 默认右下角
  var drag = null;         // 拖动中的临时状态
  var suppressClick = false;
  var cfg = { opacity: 0.7, autoDock: true };   // 浮窗设置（本地记忆）

  /* ---------------------------------------------------------------- 状态存取 */
  function welcomeMsg() {
    return { role: "assistant", content: WELCOME, welcome: true };
  }

  function load() {
    msgs = [welcomeMsg()];
    try {
      var raw = sessionStorage.getItem(STORE);
      if (!raw) return;
      var arr = JSON.parse(raw);
      if (!Array.isArray(arr)) return;
      var stored = [];
      arr.forEach(function (m) {
        if (m && (m.role === "user" || m.role === "assistant") && typeof m.content === "string" && m.content.trim()) {
          stored.push({ role: m.role, content: m.content });
        }
      });
      msgs = [welcomeMsg()].concat(stored.slice(-24));
    } catch (e) { /* 隐私模式等：只用内存态 */ }
  }

  function save() {
    try {
      var out = msgs.filter(function (m) { return !m.welcome; }).slice(-24);
      sessionStorage.setItem(STORE, JSON.stringify(out));
    } catch (e) { /* ignore */ }
  }

  /* ---------------------------------------------------------------- 渲染 */
  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function fmt(s) {
    var t = esc(s || "");
    t = t.replace(/`([^`\n]+)`/g, "<code>$1</code>");
    t = t.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
    t = t.replace(/\[([^\]\n]+)\]\(((?:https?:\/\/|[a-z0-9_-]+\.html)[a-z0-9_\-.\/?#=%&;]*)\)/gi, function (m, label, url) {
      var ext = /^https?:\/\//i.test(url) ? ' target="_blank" rel="noopener noreferrer"' : "";
      return '<a href="' + url + '"' + ext + ">" + label + "</a>";
    });
    t = t.replace(/\r\n?/g, "\n").replace(/\n{3,}/g, "\n\n");
    t = t.replace(/^[ \t]*[-*][ \t]+/gm, "• ");
    return t.replace(/\n/g, "<br>");
  }

  function dotsHtml() {
    return '<span class="bfs-dots" aria-label="米格鲁正在输入"><i></i><i></i><i></i></span>';
  }

  function makeRow(m, pending) {
    var row = document.createElement("div");
    row.className = "bfs-msg " + (m.role === "user" ? "user" : "bot");
    if (m.role !== "user") {
      var av = document.createElement("span");
      av.className = "bfs-mini";
      av.textContent = "米";
      av.setAttribute("aria-hidden", "true");
      row.appendChild(av);
    }
    var b = document.createElement("div");
    b.className = "bfs-bubble";
    if (pending) b.innerHTML = dotsHtml();
    else b.innerHTML = fmt(m.content);
    row.appendChild(b);
    return row;
  }

  function scrollBottom() {
    msgsEl.scrollTop = msgsEl.scrollHeight;
  }

  function hasUserMsg() {
    return msgs.some(function (m) { return m.role === "user"; });
  }

  function renderChips() {
    if (hasUserMsg() || busy) {
      chipsEl.hidden = true;
      return;
    }
    chipsEl.hidden = false;
    if (chipsEl.childElementCount) return;
    CHIPS.forEach(function (q) {
      var c = document.createElement("button");
      c.type = "button";
      c.className = "bfs-chip";
      c.textContent = q;
      c.addEventListener("click", function () { sendText(q); });
      chipsEl.appendChild(c);
    });
  }

  function renderAll() {
    msgsEl.innerHTML = "";
    msgs.forEach(function (m) {
      // 最后一条是空的 assistant = 正在等回答：显示「正在输入」三点
      var pending = m.role === "assistant" && !m.content;
      msgsEl.appendChild(makeRow(m, pending));
    });
    chipsEl.innerHTML = "";
    renderChips();
    scrollBottom();
  }

  function syncBusy() {
    sendBtn.disabled = busy;
    clearBtn.disabled = busy;
  }

  /* ---------------------------------------------------------------- 发送 */
  function readErr(res) {
    return res.json().then(function (j) {
      var d = j && j.detail;
      if (d && typeof d === "object" && !Array.isArray(d) && d.message) return d.message;
      if (typeof d === "string") return d;
      if (Array.isArray(d) && d[0] && d[0].msg) return "消息格式不太对，刷新页面再试试";
      return "";
    }).catch(function () { return ""; }).then(function (m) {
      if (m) return m;
      if (res.status === 429) return "问得有点快，稍等一会再问米格鲁吧";
      if (res.status === 503) return "米格鲁还没接入好，请稍后再试或联系管理员";
      return "米格鲁暂时回答不了，请稍后再试";
    });
  }

  function sendText(raw) {
    if (busy) return;
    var text = String(raw == null ? "" : raw).trim();
    if (!text) return;
    if (text.length > MAX_LEN) text = text.slice(0, MAX_LEN);
    if (!panelOpen) openPanel();

    var userMsg = { role: "user", content: text };
    msgs.push(userMsg);
    msgsEl.appendChild(makeRow(userMsg));
    save();
    renderChips();
    scrollBottom();

    var botMsg = { role: "assistant", content: "" };
    msgs.push(botMsg);
    var botRow = makeRow(botMsg, true);
    var bubble = botRow.querySelector(".bfs-bubble");
    msgsEl.appendChild(botRow);
    scrollBottom();

    busy = true;
    syncBusy();

    var history = msgs.filter(function (m) {
      return !m.welcome && m !== botMsg;
    }).slice(-MAX_SEND).map(function (m) {
      return { role: m.role, content: m.content };
    });
    var pageName = (location.pathname.split("/").pop() || "index.html").toLowerCase();

    function apply(chunk) {
      if (!chunk) return;
      botMsg.content += chunk;
      bubble.classList.add("streaming");
      bubble.innerHTML = fmt(botMsg.content);
      scrollBottom();
    }

    function finish(err) {
      busy = false;
      syncBusy();
      bubble.classList.remove("streaming");
      if (err) {
        if (!botMsg.content) {
          msgs.pop();
          bubble.classList.add("err");
          bubble.textContent = err;
        } else {
          botMsg.content += "\n\n（" + err + "）";
          bubble.innerHTML = fmt(botMsg.content);
        }
      }
      save();
      scrollBottom();
    }

    var opts = {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: history, page: pageName })
    };

    function ready() {
      try {
        if (window.Auth && typeof Auth.probe === "function") return Promise.resolve(Auth.probe());
      } catch (e) { /* ignore */ }
      return Promise.resolve();
    }

    ready().then(function () {
      if (window.Auth && typeof Auth.offline === "function" && Auth.offline()) {
        throw new Error("连不上服务器，米格鲁暂时没法回答。桌面版请先启动本地后端，或在登录页填写服务器地址；网页版请检查网络后再试。");
      }
      return fetch(chatUrl(), opts);
    }).then(function (res) {
      if (!res.ok) {
        return readErr(res).then(function (m) { throw new Error(m); });
      }
      if (!res.body || !res.body.getReader) {
        return res.text().then(function (t) { apply(t); });
      }
      var reader = res.body.getReader();
      var dec = new TextDecoder("utf-8");
      function pump() {
        return reader.read().then(function (r) {
          if (r.done) {
            var tail = dec.decode();
            if (tail) apply(tail);
            return;
          }
          apply(dec.decode(r.value, { stream: true }));
          return pump();
        });
      }
      return pump();
    }).then(function () {
      finish(null);
    }).catch(function (e) {
      var m = e && e.message ? e.message : "";
      if (!m || /Failed to fetch|NetworkError|Load failed/i.test(m)) {
        m = "网络好像断了，检查一下连接再试试";
      }
      finish(m);
    });
  }

  /* ---------------------------------------------------------------- 圆球位置：拖动 / 记忆 / 面板跟随 */
  function clampPos(x, y) {
    var vw = window.innerWidth || 1024, vh = window.innerHeight || 768;
    return {
      x: Math.round(Math.min(Math.max(EDGE, x), Math.max(EDGE, vw - FAB_SIZE - EDGE))),
      y: Math.round(Math.min(Math.max(EDGE, y), Math.max(EDGE, vh - FAB_SIZE - EDGE)))
    };
  }

  function applyPos() {
    if (!pos) return;
    pos = clampPos(pos.x, pos.y);
    fab.style.left = pos.x + "px";
    fab.style.top = pos.y + "px";
    fab.style.right = "auto";
    fab.style.bottom = "auto";
  }

  function savePos() {
    if (!pos) return;
    try { localStorage.setItem(POS_KEY, JSON.stringify(pos)); } catch (e) { /* ignore */ }
  }

  function loadPos() {
    try {
      var p = JSON.parse(localStorage.getItem(POS_KEY) || "null");
      if (p && typeof p.x === "number" && typeof p.y === "number" &&
          isFinite(p.x) && isFinite(p.y)) {
        pos = { x: p.x, y: p.y };
      }
    } catch (e) { pos = null; }
    if (pos) applyPos();
    resetPosBtn.hidden = !pos;
  }

  function resetFabPos() {
    pos = null;
    try { localStorage.removeItem(POS_KEY); } catch (e) { /* ignore */ }
    fab.style.left = "";
    fab.style.top = "";
    fab.style.right = "";
    fab.style.bottom = "";
    resetPosBtn.hidden = true;
    if (panelOpen) positionPanel();
  }

  /* ---------------------------------------------------------------- 设置：静默透明度 / 自动靠边 */
  function loadCfg() {
    try {
      var c = JSON.parse(localStorage.getItem(CFG_KEY) || "null");
      if (c && typeof c === "object") {
        if (typeof c.opacity === "number" && isFinite(c.opacity)) {
          cfg.opacity = Math.min(1, Math.max(0.25, c.opacity));
        }
        if (typeof c.autoDock === "boolean") cfg.autoDock = c.autoDock;
      }
    } catch (e) { /* 用默认 */ }
  }

  function saveCfg() {
    try { localStorage.setItem(CFG_KEY, JSON.stringify(cfg)); } catch (e) { /* ignore */ }
  }

  function applyIdleOpacity() {
    // 悬停/拖动时由事件临时置 1；平时用「静默透明度」
    if (drag || panelOpen) return;
    fab.style.opacity = String(cfg.opacity);
  }

  function applyCfg() {
    opacityEl.value = String(Math.round(cfg.opacity * 100));
    opacityVal.textContent = opacityEl.value + "%";
    dockEl.checked = cfg.autoDock;
    applyIdleOpacity();
  }

  function snapToEdge() {
    if (!pos) return;
    var vw = window.innerWidth, vh = window.innerHeight;
    var toLeft = pos.x + FAB_SIZE / 2 < vw / 2;
    pos = clampPos(toLeft ? EDGE : vw - FAB_SIZE - EDGE, pos.y);
    applyPos();
    savePos();
  }

  /* ---------------------------------------------------------------- 全屏时隐藏 */
  function fsActive() {
    try {
      if (document.fullscreenElement || document.webkitFullscreenElement) return true;
    } catch (e) { /* ignore */ }
    return document.body.classList.contains("pseudo-fs-on");
  }

  function syncFs() {
    var on = fsActive();
    root.classList.toggle("bfs-fs", on);
    if (on && panelOpen) closePanel();
  }

  /* 圆球打开面板时自身是 display:none，量不到 rect；按保存的位置或默认右下角推算 */
  function anchorRect() {
    var r = fab.getBoundingClientRect();
    if (r.width > 0 && r.height > 0) return r;
    var vw = window.innerWidth, vh = window.innerHeight;
    var p = pos ? clampPos(pos.x, pos.y) : { x: vw - 18 - FAB_SIZE, y: vh - 18 - FAB_SIZE };
    return { left: p.x, top: p.y, right: p.x + FAB_SIZE, bottom: p.y + FAB_SIZE };
  }

  /* 面板跟着圆球走：优先在球的上方（或下方），左右按球的半边展开，永远留在视口内 */
  function positionPanel() {
    if (!panelOpen) return;
    var mobile = false;
    try { mobile = window.matchMedia("(max-width:640px)").matches; } catch (e) { /* ignore */ }
    if (mobile) {                       // 手机全屏由 CSS !important 接管
      panel.style.left = "";
      panel.style.top = "";
      panel.style.right = "";
      panel.style.bottom = "";
      return;
    }
    var vw = window.innerWidth, vh = window.innerHeight;
    var margin = 12, gap = 10;
    var a = anchorRect();
    var pw = panel.offsetWidth || 376;
    var ph = panel.offsetHeight || Math.min(600, vh - 40);

    var left;
    if (a.left + pw <= vw - margin) left = a.left;            // 球偏左 → 面板向右展开
    else if (a.right - pw >= margin) left = a.right - pw;     // 球偏右 → 面板向左展开（右缘对齐）
    else left = (vw - pw) / 2;
    left = Math.max(margin, Math.min(vw - pw - margin, left));

    var top;
    if (a.top - gap - ph >= margin) top = a.top - gap - ph;               // 优先在球上方
    else if (a.bottom + gap + ph <= vh - margin) top = a.bottom + gap;    // 上方不够 → 球下方
    else top = Math.max(margin, vh - ph - margin);                        // 哪边都不够 → 贴在视口内

    panel.style.left = Math.round(left) + "px";
    panel.style.top = Math.round(top) + "px";
    panel.style.right = "auto";
    panel.style.bottom = "auto";
  }

  /* 拖动圆球（鼠标/触屏通用 Pointer Events）；没超过 6px 算点击，不触发拖动 */
  function onFabDown(e) {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    var r = fab.getBoundingClientRect();
    drag = { id: e.pointerId, sx: e.clientX, sy: e.clientY, ox: r.left, oy: r.top, moved: false };
    try { fab.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
  }

  function onFabMove(e) {
    if (!drag || e.pointerId !== drag.id) return;
    var dx = e.clientX - drag.sx, dy = e.clientY - drag.sy;
    if (!drag.moved) {
      if (Math.abs(dx) + Math.abs(dy) < 6) return;
      drag.moved = true;
      fab.classList.add("dragging");
    }
    if (e.cancelable) e.preventDefault();
    fab.style.opacity = "1";
    pos = clampPos(drag.ox + dx, drag.oy + dy);
    fab.style.left = pos.x + "px";
    fab.style.top = pos.y + "px";
    fab.style.right = "auto";
    fab.style.bottom = "auto";
  }

  function onFabUp(e) {
    if (!drag || (e && e.pointerId !== undefined && e.pointerId !== drag.id)) return;
    var moved = drag.moved;
    drag = null;
    fab.classList.remove("dragging");
    if (!moved) return;
    suppressClick = true;                 // 拖完手抬起时浏览器还会补一个 click，别让它顺手打开面板
    setTimeout(function () { suppressClick = false; }, 80);
    resetPosBtn.hidden = false;
    if (cfg.autoDock) snapToEdge();
    else { applyPos(); savePos(); }
    applyIdleOpacity();
  }

  /* ---------------------------------------------------------------- 开关 */
  function openPanel() {
    if (panelOpen) return;
    panelOpen = true;
    panel.hidden = false;
    root.classList.add("bfs-open");
    fab.setAttribute("aria-expanded", "true");
    if (!busy) renderAll();
    positionPanel();
    scrollBottom();
    try {
      if (window.matchMedia && window.matchMedia("(pointer:fine)").matches) input.focus();
    } catch (e) { /* ignore */ }
  }

  function closePanel() {
    if (!panelOpen) return;
    panelOpen = false;
    panel.hidden = true;
    cfgBox.hidden = true;
    root.classList.remove("bfs-open");
    fab.setAttribute("aria-expanded", "false");
    applyIdleOpacity();
    try { fab.focus(); } catch (e) { /* ignore */ }
  }

  fab.addEventListener("pointerdown", onFabDown);
  fab.addEventListener("pointermove", onFabMove);
  fab.addEventListener("pointerup", onFabUp);
  fab.addEventListener("pointercancel", onFabUp);
  fab.addEventListener("dragstart", function (e) { e.preventDefault(); });
  fab.addEventListener("pointerenter", function () { if (!drag && !panelOpen) fab.style.opacity = "1"; });
  fab.addEventListener("pointerleave", applyIdleOpacity);
  fab.addEventListener("click", function () {
    if (suppressClick) return;
    openPanel();
  });
  resetPosBtn.addEventListener("click", resetFabPos);
  closeBtn.addEventListener("click", closePanel);
  cfgBtn.addEventListener("click", function () { cfgBox.hidden = !cfgBox.hidden; });
  opacityEl.addEventListener("input", function () {
    cfg.opacity = Number(opacityEl.value) / 100;
    opacityVal.textContent = opacityEl.value + "%";
    saveCfg();
    applyIdleOpacity();
  });
  dockEl.addEventListener("change", function () {
    cfg.autoDock = dockEl.checked;
    saveCfg();
    if (cfg.autoDock) snapToEdge();
  });
  window.addEventListener("resize", function () {
    applyPos();
    if (panelOpen) positionPanel();
  });
  document.addEventListener("fullscreenchange", syncFs);
  document.addEventListener("webkitfullscreenchange", syncFs);
  if (window.MutationObserver) {
    var fsObs = new MutationObserver(syncFs);
    fsObs.observe(document.body, { attributes: true, attributeFilter: ["class"] });
  }
  clearBtn.addEventListener("click", function () {
    if (busy) return;
    msgs = [welcomeMsg()];
    save();
    renderAll();
    try { input.focus(); } catch (e) { /* ignore */ }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && panelOpen) closePanel();
  });

  /* ---------------------------------------------------------------- 输入 */
  input.addEventListener("input", function () {
    input.style.height = "auto";
    input.style.height = Math.min(120, input.scrollHeight) + "px";
  });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
      e.preventDefault();
      if (form.requestSubmit) form.requestSubmit();
      else form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    }
  });
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (busy) return;
    var v = input.value.trim();
    if (!v) return;
    input.value = "";
    input.style.height = "auto";
    sendText(v);
  });

  /* ---------------------------------------------------------------- 启动 */
  load();
  renderAll();
  syncBusy();
  loadPos();
  loadCfg();
  applyCfg();
  syncFs();
})();
