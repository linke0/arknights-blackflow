/* ============================================================================
 * 登录与角色权限  auth.js
 * ----------------------------------------------------------------------------
 * 每个页面都在 <body> 末尾引入本文件，它负责三件事：
 *   1. 拦截    —— 打开页面前先查权限表，没登录就跳登录页，权限不够就显示 403
 *   2. 裁剪    —— 按角色删掉不该看到的导航项（管理端入口）
 *   3. 装饰    —— 在顶栏加上「当前用户 + 角色标签 + 退出」
 *
 * 角色矩阵（guest = 未登录）：
 *   guest  : 什么都进不去，一律跳登录页
 *   player : 工作台、地图规划（可编辑导出）、节点速查、机制/统计/关于
 *   pro    : player + 规划器里的自定义五维权重
 *   admin  : 全部 + 表浏览器 + 文档中心（PRD / 重构 / 改表 / 评审 / 代码）
 *
 * ---------------------------------------------------------------------------
 * v7.3：双模式鉴权
 * ---------------------------------------------------------------------------
 * 同一个 auth.js 要同时服务两种运行形态，区别只在「后端在不在」：
 *
 *   ① 真后端模式（api）  —— 页面由 FastAPI 托管（http://127.0.0.1:8000/）。
 *      账号存在 SQLite，密码 PBKDF2 加盐哈希，登录拿 HMAC 签名令牌，
 *      角色由服务端返回，改 localStorage 伪造不了。这是真正的权限。
 *
 *   ② 演示模式（demo）   —— 作业 zip 解压双击（file://）或没有后端时。
 *      账号写死在 DEMO 里、会话存 localStorage。它只够演示「不同角色看到
 *      不同东西」，**不是安全机制**。
 *
 * 判定方式不是猜 URL，而是启动时请求一次 `/api/health`：
 * 通了就是 api 模式，超时/404/跨域失败就是 demo。探针结果记在
 * `<html data-auth="api|demo">` 上，方便排查当前到底跑在哪种模式。
 *
 * 关键约束：enforce() 必须**同步**跑完，否则页面会先闪出一帧内容再跳走。
 * 所以角色读的是本地缓存的会话，服务端校验放在 init 之后异步做
 * （validate），令牌失效就地清会话并回登录页。
 * ==========================================================================*/
(function () {
  // localStorage 的键名，读写会话都靠它
  const KEY = "heiliu-session";

  /* 上次探测到的运行模式。存下来是为了让「同步的权限判定」也能知道
     现在跑在 api 还是 demo —— 探针本身是异步的，赶不上首帧。 */
  const MODE_KEY = "heiliu-mode";

  /* 后端地址。分三种情况：
       ① 网页版：前端和后端同源，用相对路径 "/api" 最省事，也不会被 CORS 拦；
       ② 手机 App（Capacitor，页面来自 capacitor://localhost）：没有同源概念，
          必须知道服务器的绝对地址，默认试安卓模拟器的 10.0.2.2 和本机 127.0.0.1；
       ③ 任何情况都可以用 localStorage 里的 heiliu-api 手动指定，
          登录页有「服务器地址」入口，改完刷新即生效。
     探测时按顺序试，谁先回 /api/health 就用谁。 */
  const API_KEY = "heiliu-api";
  let apiBase = "";                     // "" = 同源

  function apiCandidates() {
    const out = [];
    try {
      const manual = (localStorage.getItem(API_KEY) || "").trim();
      if (manual) out.push(manual.replace(/\/+$/, ""));
    } catch (e) {}
    if (/^https?:$/.test(location.protocol)) {
      out.push("");                     // 同源优先
    } else {
      // 10.0.2.2 是安卓模拟器里指向宿主机的固定地址；127.0.0.1 兜同机部署
      out.push("http://10.0.2.2:8000", "http://127.0.0.1:8000");
    }
    return out;
  }

  const api = (path) => (apiBase || "") + "/api" + path;

  // 给登录页用：记住服务器地址并刷新，探针会重新跑
  function setApiBase(url) {
    const v = String(url || "").trim().replace(/\/+$/, "");
    try {
      if (v) localStorage.setItem(API_KEY, v);
      else localStorage.removeItem(API_KEY);
    } catch (e) {}
    location.reload();
  }

  // 演示账号表（只在 demo 模式下生效）
  const DEMO = [
    { u: "player", p: "123456", role: "player", name: "普通玩家" },
    { u: "pro", p: "123456", role: "pro", name: "赞助玩家" },
    { u: "admin", p: "123456", role: "admin", name: "管理员", isSuper: 1 }
  ];

  const APP_PAGES = ["player", "pro", "admin"];

  /* 演示模式的赞助码（仅演示用）。api 模式下调后端 /auth/upgrade，
     由服务端校验 pro_code 表并写入 sponsorship 记录（不改 user.role）。 */
  const PRO_CODES = {
    "HEILIU-PRO": "赞助体验码",
    "ROGUE6-PRO": "活动兑换码"
  };

  const POLICY = {
    "index.html": APP_PAGES,
    "planner.html": APP_PAGES,
    "nodes.html": APP_PAGES,
    "mechanics.html": APP_PAGES,
    "relics.html": APP_PAGES,
    "nodetable.html": APP_PAGES,
    "stats.html": APP_PAGES,
    "about.html": APP_PAGES,
    "community.html": APP_PAGES,
    "post.html": APP_PAGES,
    "friends.html": APP_PAGES,
    "user.html": APP_PAGES,
    "trash.html": APP_PAGES,
    "sponsor.html": APP_PAGES,
    "database.html": ["admin"],
    "users.html": ["admin"],
    "moderation.html": ["admin"],
    "docs.html": ["admin"],
    "prd.html": ["admin"],
    "refactor.html": ["admin"],
    "migration.html": ["admin"],
    "review.html": ["admin"],
    "code.html": ["admin"]
  };

  const ROLE_LABEL = { guest: "游客", player: "普通玩家", pro: "赞助玩家", admin: "管理员" };

  /* ---------- 模式探测 ---------- */

  let useApi = false;          // 探针结果
  let probeFailed = false;     // 连不上后端（仅线上会出现）
  let probePromise = null;     // 只探一次，后续复用同一个 Promise

  // 本地双击打开 html（file://）时没有后端，这时候才该走演示模式。
  // 线上是 http(s)，永远不走演示 —— 见下面 probe 的兜底。
  const IS_FILE = location.protocol === "file:";

  async function tryHealth(base) {
    try {
      const ctl = new AbortController();
      const timer = setTimeout(() => ctl.abort(), 2500);
      const r = await fetch((base || "") + "/api/health", { signal: ctl.signal, cache: "no-store" });
      clearTimeout(timer);
      return r.ok;
    } catch (e) {
      return false;
    }
  }

  function probe() {
    if (probePromise) return probePromise;
    probePromise = (async () => {
      const list = apiCandidates();
      let ok = false;
      for (const base of list) {
        if (await tryHealth(base)) { apiBase = base; ok = true; break; }
      }
      // 部署重启通常十几秒，失败先等一下再试一次，别急着下结论
      if (!ok && navigator.onLine !== false) {
        await new Promise((r) => setTimeout(r, 1000));
        for (const base of list) {
          if (await tryHealth(base)) { apiBase = base; ok = true; break; }
        }
      }

      if (ok) {
        useApi = true;
      } else if (IS_FILE) {
        useApi = false;          // 作业演示：双击打开，没有后端
      } else {
        /* 线上连不上后端时**绝不回落演示模式**。
           一旦切成 demo，用户看到的是假帖子、登录用 123456，
           比直接说「暂时连不上」糟糕得多，还会让人以为数据丢了。
           这里保持 api 模式，让请求如实报错，并挂一条提示条。 */
        useApi = true;
        probeFailed = true;
      }

      try { localStorage.setItem(MODE_KEY, useApi ? "api" : "demo"); } catch (e) {}
      document.documentElement.setAttribute("data-auth", useApi ? "api" : "demo");
      if (probeFailed) showOfflineBar();
      return useApi;
    })();
    return probePromise;
  }

  /* 连不上时的顶部提示条：不挡内容，可点重试 */
  function showOfflineBar() {
    if (document.getElementById("offlineBar")) return;
    const b = document.createElement("div");
    b.id = "offlineBar";
    b.textContent = "暂时连不上服务器，页面上的数据可能不是最新的 · 点这里重试";
    b.style.cssText = "position:fixed;left:0;right:0;top:0;z-index:200;padding:7px 14px;" +
      "background:#3A2A12;color:#F0C878;font-size:12.5px;text-align:center;cursor:pointer;" +
      "border-bottom:1px solid rgba(232,163,61,.4);font-family:inherit";
    b.onclick = () => location.reload();
    document.body.appendChild(b);
  }

  // 启动即开探，和后面的同步渲染并行，不阻塞首屏
  probe();

  /* ---------- 会话读写 ---------- */

  function session() {
    let s = null;
    try { s = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) { return null; }
    if (!s) return null;

    /* 已确认跑在 api 模式时，会话必须带服务端令牌。
       否则随便在控制台写一条 {role:"admin"} 就能看管理页 ——
       那正好把「真鉴权」又退回成演示鉴权了。
       首次访问还不知道模式（MODE_KEY 为空），先放行，随后 validate() 会复核。 */
    let mode = null;
    try { mode = localStorage.getItem(MODE_KEY); } catch (e) {}
    if (mode === "api" && !s.token) return null;

    return s;
  }
  function save(s) {
    try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) {}
  }
  function role() { const s = session(); return s ? s.role : "guest"; }
  /* pro 权益：来自后端 /auth/me 的 pro（role 授予 OR 有效赞助记录），
     不再用 role === "pro" 推断——赞助者 role 保持 player。 */
  function pro() {
    const s = session();
    if (!s) return false;
    return !!(s.pro || s.role === "pro" || s.role === "admin");
  }
  /* 超级管理员：能建号、删号、任免管理员。普通 admin 只能管内容和玩家。 */
  function isSuper() { const s = session(); return !!(s && s.isSuper); }
  function user() { return session(); }

  /* 后端错误体有几种形状：{detail:{code,message}}、{detail:"..."}、
     pydantic 的 422 数组。统一抽成一句能给人看的话。 */
  function errText(data, fallback) {
    const d = data && data.detail;
    if (!d) return (data && data.message) || fallback;
    if (typeof d === "string") return d;
    if (Array.isArray(d)) {
      const first = d[0] || {};
      return first.msg ? `${first.loc ? first.loc.slice(-1)[0] + " " : ""}${first.msg}` : fallback;
    }
    return d.message || d.code || fallback;
  }

  /* 通用请求：自动带令牌、自动解析错误。
     后面要接存档/路线这些接口时直接用它，不必各写一份 fetch。 */
  async function request(path, opts) {
    const o = Object.assign({ method: "GET" }, opts || {});
    const h = Object.assign({}, o.headers || {});
    const s = session();
    if (s && s.token) h.Authorization = "Bearer " + s.token;
    if (o.body && typeof o.body !== "string") {
      h["Content-Type"] = "application/json";
      o.body = JSON.stringify(o.body);
    }
    o.headers = h;
    const r = await fetch(api(path), o);
    let data = null;
    try { data = await r.json(); } catch (e) {}
    if (!r.ok) {
      const err = new Error(errText(data, "请求失败（" + r.status + "）"));
      err.status = r.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  /* ---------- 登录 / 注册 / 退出 / 升级 ---------- */

  /* 这两个函数是 async 的：api 模式要等网络，demo 模式立刻 resolve。
     调用方统一 await，两种模式写法一致。 */
  async function login(u, p) {
    await probe();
    if (!useApi) {
      const hit = DEMO.find(x => x.u === u && x.p === p);
      if (!hit) return { ok: false, msg: "账号或密码错误" };
      save({ u: hit.u, role: hit.role, name: hit.name, isSuper: hit.isSuper || 0,
             pro: (hit.role === "pro" || hit.role === "admin") ? 1 : 0 });
      return { ok: true, role: hit.role };
    }
    try {
      const d = await request("/auth/login", { method: "POST", body: { nickname: u, password: p } });
      save({ u: d.nickname, name: d.nickname, role: d.role, isSuper: d.is_super ? 1 : 0,
           userId: d.user_id, token: d.token, pro: d.pro ? 1 : 0,
           email: d.email || "", email_verified: !!d.email_verified });
      return { ok: true, role: d.role };
    } catch (e) {
      return { ok: false, msg: e.status === 401 ? "账号或密码错误" : e.message };
    }
  }

  async function register(u, p) {
    if (!u || !p) return { ok: false, msg: "账号与密码都要填" };
    await probe();
    if (!useApi) {
      if (DEMO.some(x => x.u === u)) return { ok: false, msg: "账号已存在（试 player / pro / admin）" };
      DEMO.push({ u, p, role: "player", name: u });
      save({ u, role: "player", name: u, pro: 0 });
      return { ok: true, role: "player" };
    }
    try {
      const d = await request("/auth/register", { method: "POST", body: { nickname: u, password: p } });
      save({ u: d.nickname, name: d.nickname, role: d.role, isSuper: d.is_super ? 1 : 0,
           userId: d.user_id, token: d.token, pro: d.pro ? 1 : 0,
           email: d.email || "", email_verified: !!d.email_verified });
      return { ok: true, role: d.role };
    } catch (e) {
      return { ok: false, msg: e.message };
    }
  }

  /* 只清本地会话，不跳转。admin.html 校验角色失败时用：
     logout() 会把页面带去 login.html，那样错误提示就看不见了。 */
  function clearSession() {
    try { localStorage.removeItem(KEY); } catch (e) {}
  }

  function logout() {
    const s = session();
    try { localStorage.removeItem(KEY); } catch (e) {}
    // 令牌在服务端作废（token_version 递增），失败也无所谓，本地已经清了
    if (s && s.token) {
      fetch(api("/auth/logout"), {
        method: "POST", headers: { Authorization: "Bearer " + s.token }
      }).catch(() => {});
    }
    location.href = "login.html";
  }

  async function upgrade(code) {
    const s = session();
    if (!s) return { ok: false, msg: "请先登录再兑换" };
    const key = String(code || "").trim().toUpperCase();
    if (!key) return { ok: false, msg: "请输入兑换码" };

    await probe();
    if (useApi) {
      try {
        const d = await request("/auth/upgrade", { method: "POST", body: { code: key } });
        save(Object.assign({}, s, { role: d.role, pro: d.pro === false ? 0 : 1 }));
        return { ok: true, msg: d.message || "已解锁赞助档位" };
      } catch (e) {
        return { ok: false, msg: e.message };
      }
    }

    if (!PRO_CODES[key]) return { ok: false, msg: "兑换码无效或已过期" };
    if (pro()) {
      return { ok: false, msg: "当前账号已是赞助档位，无需重复兑换" };
    }
    save(Object.assign({}, s, { pro: 1 }));
    return { ok: true, msg: "已解锁赞助档位：" + PRO_CODES[key] };
  }

  /* ---------- 权限 ---------- */

  function pageName() {
    const p = location.pathname.split("/").pop();
    return p || "index.html";
  }

  function enforce() {
    const page = pageName();
    const allow = POLICY[page];
    if (!allow) return true;

    const r = role();
    const needSuper = allow.includes("super");

    if (r === "guest") {
      location.replace("login.html?next=" + encodeURIComponent(page));
      return false;
    }
    if (needSuper ? isSuper() : allow.includes(r)) return true;

    document.body.innerHTML = `
      <div style="max-width:560px;margin:14vh auto;padding:0 20px;font-family:var(--sans,sans-serif);
        color:#DCE6E1;text-align:center">
        <div style="font-family:ui-monospace,monospace;font-size:11px;letter-spacing:.2em;color:#3E6B52">
          403 / FORBIDDEN</div>
        <h1 style="font-size:24px;margin:12px 0 8px">当前角色无权访问</h1>
        <p style="color:#7E9188;font-size:14px;line-height:1.8">
          该页面需要更高的权限。<br>
          你当前的角色是：<b style="color:#E8A33D">${ROLE_LABEL[r] || r}</b>
          ${r === "admin" ? "（该页仅超级管理员可进）" : ""}
        </p>
        <p style="margin-top:18px">
          <a href="index.html" style="color:#3FE0C8">返回工作台</a>
          <span style="color:#54655C"> · </span>
          <a href="login.html" style="color:#3FE0C8">切换账号</a>
        </p>
      </div>`;
    return false;
  }

  /* 服务端复核：本地缓存的角色可能已经过期（管理员改了权限、令牌被吊销）。
     拿到 /auth/me 就以服务端为准更新；401 说明令牌作废，清会话回登录页。 */
  async function validate() {
    if (!(await probe())) return;
    const s = session();
    if (!s) {
      /* api 模式 + 一条没有令牌的会话 = 伪造的，清掉并回登录页 */
      let raw = null;
      try { raw = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) {}
      if (raw && !raw.token) {
        try { localStorage.removeItem(KEY); } catch (e2) {}
        if (POLICY[pageName()]) {
          location.replace("login.html?next=" + encodeURIComponent(pageName()));
        }
      }
      return;
    }
    try {
      const d = await request("/auth/me");
      const sup = d.is_super ? 1 : 0;
      const proFlag = d.pro ? 1 : 0;
      const email = d.email || "";
      const ev = !!d.email_verified;
      if (d.role !== s.role || d.nickname !== s.u || sup !== (s.isSuper || 0)
          || proFlag !== (s.pro ? 1 : 0) || email !== (s.email || "")
          || ev !== !!s.email_verified) {
        save(Object.assign({}, s, { role: d.role, u: d.nickname, name: d.nickname,
          isSuper: sup, pro: proFlag, email: email, email_verified: ev,
          userId: s.userId || d.user_id }));
        document.documentElement.setAttribute("data-role", d.role);
        document.documentElement.setAttribute("data-super", sup ? "1" : "0");
      }
    } catch (e) {
      if (e.status === 401 || e.status === 403) {
        try { localStorage.removeItem(KEY); } catch (e2) {}
        location.replace("login.html?next=" + encodeURIComponent(pageName()));
      }
    }
  }

  /* 主动刷新当前会话（绑定邮箱/管理员改权益后，同步本地缓存） */
  async function refreshMe() {
    if (!useApi) return null;
    const s = session();
    if (!s || !s.token) return null;
    try {
      const d = await request("/auth/me");
      save(Object.assign({}, s, {
        role: d.role, u: d.nickname, name: d.nickname, isSuper: d.is_super ? 1 : 0,
        pro: d.pro ? 1 : 0, email: d.email || "", email_verified: !!d.email_verified,
        userId: s.userId || d.user_id,
      }));
      return d;
    } catch (e) { return null; }
  }

  /* ---------- 界面装饰 ---------- */

  /* ---------- 改密码 ----------
     任何登录用户都能改自己的密码。之前只有管理员能在后台重置，
     普通用户想换密码没有任何入口。用内联样式是刻意的：
     这段要能挂到任意页面上，不依赖各页的 CSS 变量。 */
  function openPwdModal() {
    // 早先这里写的是 mode()，但 mode 只是 Auth 对外导出的一个键，
    // 模块内部并没有这个函数 —— 点「改密码」直接 ReferenceError，
    // 表现就是「点了没反应」。内部判断一律用 useApi。
    if (!useApi) { alert("演示模式下没有真实账号，改密码请用后端模式"); return; }
    if (document.getElementById("pwdModal")) {
      document.getElementById("pwdModal").style.display = "flex";
      return;
    }
    const m = document.createElement("div");
    m.id = "pwdModal";
    m.style.cssText = "position:fixed;inset:0;background:rgba(4,8,7,.72);display:flex;" +
      "align-items:center;justify-content:center;z-index:120;padding:20px";
    m.innerHTML = `
      <div style="background:#0E1620;border:1px solid #243447;border-radius:12px;width:100%;
        max-width:360px;padding:20px 22px;color:#DCE6E1;font-family:inherit">
        <h3 style="margin:0 0 4px;font-size:16px">修改密码</h3>
        <p style="margin:0 0 12px;font-size:12px;color:#7E9188">改完所有设备都会退出，需要用新密码重新登录。</p>
        <label style="display:block;font-size:12px;color:#8FA3B0;margin:10px 0 4px">当前密码</label>
        <input id="pwdOld" type="password" autocomplete="current-password"
          style="width:100%;box-sizing:border-box;background:#121D27;border:1px solid #1E2C3A;
            color:#DCE6E1;border-radius:8px;padding:9px 11px;font-size:13px">
        <label style="display:block;font-size:12px;color:#8FA3B0;margin:10px 0 4px">新密码（至少 8 位，含字母和数字）</label>
        <input id="pwdNew" type="password" autocomplete="new-password"
          style="width:100%;box-sizing:border-box;background:#121D27;border:1px solid #1E2C3A;
            color:#DCE6E1;border-radius:8px;padding:9px 11px;font-size:13px">
        <label style="display:block;font-size:12px;color:#8FA3B0;margin:10px 0 4px">再输一次新密码</label>
        <input id="pwdNew2" type="password" autocomplete="new-password"
          style="width:100%;box-sizing:border-box;background:#121D27;border:1px solid #1E2C3A;
            color:#DCE6E1;border-radius:8px;padding:9px 11px;font-size:13px">
        <div id="pwdErr" style="color:#E8A0A0;font-size:12px;margin-top:8px;min-height:16px"></div>
        <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:10px">
          <button id="pwdCancel" style="background:#121D27;border:1px solid #1E2C3A;color:#8FA3B0;
            border-radius:8px;padding:7px 14px;font-size:13px;cursor:pointer">取消</button>
          <button id="pwdOk" style="background:#3FE0C8;border:1px solid #3FE0C8;color:#04140F;
            border-radius:8px;padding:7px 14px;font-size:13px;font-weight:600;cursor:pointer">确定</button>
        </div>
      </div>`;
    document.body.appendChild(m);

    const close = () => { m.style.display = "none"; };
    m.querySelector("#pwdCancel").onclick = close;
    m.onclick = (e) => { if (e.target === m) close(); };
    m.querySelector("#pwdOk").onclick = async () => {
      const oldP = m.querySelector("#pwdOld").value;
      const newP = m.querySelector("#pwdNew").value;
      const newP2 = m.querySelector("#pwdNew2").value;
      const err = m.querySelector("#pwdErr");
      err.textContent = "";
      if (!oldP || !newP) { err.textContent = "两个密码都要填"; return; }
      if (newP !== newP2) { err.textContent = "两次输入的新密码不一致，请重新输入"; return; }
      if (newP.length < 8) { err.textContent = "新密码至少 8 位"; return; }
      if (!/[A-Za-z]/.test(newP) || !/\d/.test(newP)) { err.textContent = "新密码要同时包含字母和数字"; return; }
      const btn = m.querySelector("#pwdOk");
      btn.disabled = true; btn.textContent = "提交中…";
      try {
        await request("/auth/change-password", {
          method: "POST", body: { old_password: oldP, new_password: newP },
        });
        try { localStorage.removeItem(KEY); } catch (e2) {}
        alert("密码已修改，请用新密码重新登录");
        location.replace("login.html");
      } catch (e) {
        err.textContent = e.message || "修改失败";
        btn.disabled = false; btn.textContent = "确定";
      }
    };
    m.querySelector("#pwdOld").focus();
  }

  /* ---------- 注销账号 ----------
     自己的账号自己删，不用再找管理员。两道确认：
     密码 + 手输「注销」，避免误点。 */
  function openDeleteModal() {
    if (!useApi) { alert("演示模式下没有真实账号"); return; }
    const old = document.getElementById("delModal");
    if (old) { old.style.display = "flex"; return; }

    const m = document.createElement("div");
    m.id = "delModal";
    m.style.cssText = "position:fixed;inset:0;background:rgba(4,8,7,.78);display:flex;" +
      "align-items:center;justify-content:center;z-index:120;padding:20px";
    m.innerHTML = `
      <div style="background:#0E1620;border:1px solid rgba(192,69,63,.45);border-radius:12px;
        width:100%;max-width:380px;padding:20px 22px;color:#DCE6E1;font-family:inherit">
        <h3 style="margin:0 0 6px;font-size:16px;color:#F0B0B0">注销账号</h3>
        <p style="margin:0 0 4px;font-size:12px;color:#8FA3B0;line-height:1.7">
          注销后你的帖子、评论、好友、私聊都会一起删除，无法登录也无法恢复。<br>
          系统会先留一份整库快照，但那属于最后手段，不是「撤销」。
        </p>
        <label style="display:block;font-size:12px;color:#8FA3B0;margin:12px 0 4px">当前密码</label>
        <input id="delPwd" type="password" autocomplete="current-password"
          style="width:100%;box-sizing:border-box;background:#121D27;border:1px solid #1E2C3A;
            color:#DCE6E1;border-radius:8px;padding:9px 11px;font-size:13px">
        <label style="display:block;font-size:12px;color:#8FA3B0;margin:10px 0 4px">输入「注销」确认</label>
        <input id="delWord" type="text" placeholder="注销"
          style="width:100%;box-sizing:border-box;background:#121D27;border:1px solid #1E2C3A;
            color:#DCE6E1;border-radius:8px;padding:9px 11px;font-size:13px">
        <div id="delErr" style="color:#E8A0A0;font-size:12px;margin-top:8px;min-height:16px"></div>
        <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:10px">
          <button id="delCancel" style="background:#121D27;border:1px solid #1E2C3A;color:#8FA3B0;
            border-radius:8px;padding:7px 14px;font-size:13px;cursor:pointer">取消</button>
          <button id="delOk" style="background:#B23A3A;border:1px solid #B23A3A;color:#fff;
            border-radius:8px;padding:7px 14px;font-size:13px;font-weight:600;cursor:pointer">确认注销</button>
        </div>
      </div>`;
    document.body.appendChild(m);

    const close = () => { m.style.display = "none"; };
    m.querySelector("#delCancel").onclick = close;
    m.onclick = (e) => { if (e.target === m) close(); };
    m.querySelector("#delOk").onclick = async () => {
      const pwd = m.querySelector("#delPwd").value;
      const word = m.querySelector("#delWord").value.trim();
      const err = m.querySelector("#delErr");
      err.textContent = "";
      if (!pwd) { err.textContent = "请输入当前密码"; return; }
      if (word !== "注销") { err.textContent = "确认词不对，请输入「注销」两个字"; return; }
      const btn = m.querySelector("#delOk");
      btn.disabled = true; btn.textContent = "处理中…";
      try {
        await request("/auth/delete-account", { method: "POST", body: { password: pwd, confirm: word } });
        try { localStorage.removeItem(KEY); } catch (e2) {}
        alert("账号已注销。");
        location.replace("login.html");
      } catch (e) {
        err.textContent = e.message || "注销失败";
        btn.disabled = false; btn.textContent = "确认注销";
      }
    };
    m.querySelector("#delPwd").focus();
  }

  function decorate() {
    const r = role(), s = user();

    /* 无障碍：导航和顶栏补语义。
       这些属性 JS 已经能加，就没必要去改 18 个页面的 HTML（还容易漏）。 */
    const side = document.querySelector("aside.side");
    if (side) {
      side.setAttribute("role", "navigation");
      side.setAttribute("aria-label", "主导航");
      side.querySelectorAll("a.on").forEach((a) => a.setAttribute("aria-current", "page"));
    }
    const top = document.querySelector(".topbar");
    if (top) top.setAttribute("role", "banner");

    const hideForNonAdmin = ["database.html", "docs.html", "prd.html", "refactor.html",
                             "migration.html", "review.html", "code.html"];
    if (r !== "admin") {
      document.querySelectorAll("aside.side a").forEach(a => {
        const href = (a.getAttribute("href") || "").split("#")[0];
        if (hideForNonAdmin.includes(href)) a.remove();
      });
      document.querySelectorAll("aside.side .grp").forEach(g => {
        const next = g.nextElementSibling;
        if (!next || !next.matches("a")) g.remove();
      });
    }

    const bar = document.querySelector(".topbar");
    if (bar && !bar.querySelector(".who")) {
      const box = document.createElement("span");
      box.className = "who";
      box.style.cssText = "font-size:12px;color:#7E9188;display:flex;gap:8px;align-items:center;margin-left:10px";
      box.innerHTML = s
        ? `<span style="color:#3FE0C8">${s.name}</span>
           <span style="font-family:ui-monospace,monospace;font-size:10.5px;border:1px solid rgba(62,107,82,.5);
             border-radius:999px;padding:2px 7px">${ROLE_LABEL[s.role === "player" && s.pro ? "pro" : s.role]}</span>
           <a href="#" id="notifyLink" style="color:#7E9188;position:relative">通知<span id="notifyBadge"
             style="display:none;margin-left:3px;background:#B23A3A;color:#fff;border-radius:9px;
             padding:0 5px;font-size:10px;line-height:15px;vertical-align:1px"></span></a>
           <a href="user.html?id=${s.userId}" style="color:#7E9188">我的</a>
           <a href="#" id="pwdLink" style="color:#7E9188">改密码</a>
           <a href="#" id="logoutLink" style="color:#7E9188">退出</a>`
        : `<a href="login.html" style="color:#3FE0C8">登录</a>`;
      bar.appendChild(box);
      const out = box.querySelector("#logoutLink");
      if (out) out.onclick = (e) => { e.preventDefault(); logout(); };
      const pw = box.querySelector("#pwdLink");
      if (pw) pw.onclick = (e) => { e.preventDefault(); openPwdModal(); };
      const nf = box.querySelector("#notifyLink");
      if (nf) nf.onclick = (e) => { e.preventDefault(); toggleNotify(); };
      loadNotifyBadge();
    }

    document.documentElement.setAttribute("data-role", r);
  }

  /* ---------- 站内通知 ----------
     顶栏一个「通知」入口 + 未读小红点，点开是绝对定位的下拉面板。
     不做独立页面：通知是「顺手看一眼」的东西，跳走反而增加操作。 */
  const NOTIFY_TYPE = {
    comment: "评论", friend_request: "好友申请", friend_accept: "好友",
    appeal: "申诉", post_removed: "管理",
  };

  async function loadNotifyBadge() {
    try {
      const d = await request("/notifications?limit=1");
      const b = document.getElementById("notifyBadge");
      if (!b) return;
      if (d.unread > 0) {
        b.textContent = d.unread > 99 ? "99+" : String(d.unread);
        b.style.display = "inline-block";
      } else {
        b.style.display = "none";
      }
    } catch (e) { /* 通知拿不到不该影响页面 */ }
  }

  function notifyTarget(n) {
    if (n.type === "friend_request" || n.type === "friend_accept") return "friends.html";
    if (n.ref_id && (n.type === "comment" || n.type === "appeal" || n.type === "post_removed")) {
      return "post.html?id=" + n.ref_id;
    }
    return null;
  }

  async function toggleNotify() {
    const old = document.getElementById("notifyPanel");
    if (old) { old.remove(); return; }

    const p = document.createElement("div");
    p.id = "notifyPanel";
    p.style.cssText = "position:fixed;right:16px;top:46px;width:300px;max-height:60vh;overflow:auto;" +
      "background:#0E1620;border:1px solid #243447;border-radius:10px;z-index:150;" +
      "box-shadow:0 12px 30px rgba(0,0,0,.45);font-family:inherit";
    p.innerHTML = '<div style="padding:10px 12px;border-bottom:1px solid #1B2735;color:#8FA3B0;font-size:12px">通知</div>';
    document.body.appendChild(p);

    const closeOnOut = (e) => {
      if (!p.contains(e.target) && e.target.id !== "notifyLink") {
        p.remove(); document.removeEventListener("click", closeOnOut);
      }
    };
    setTimeout(() => document.addEventListener("click", closeOnOut), 0);

    try {
      const d = await request("/notifications?limit=15");
      if (!d.items.length) {
        p.innerHTML += '<div style="padding:16px 12px;color:#6F827A;font-size:12.5px">还没有通知</div>';
        return;
      }
      p.innerHTML += d.items.map((n) => `
        <div data-nid="${n.notification_id}" data-go="${notifyTarget(n) || ""}"
          style="padding:9px 12px;border-bottom:1px solid #151F2A;cursor:${notifyTarget(n) ? "pointer" : "default"};${n.read ? "" : "background:rgba(63,224,200,.05);"}">
          <div style="font-size:10px;color:#3E6B52">${NOTIFY_TYPE[n.type] || n.type}</div>
          <div style="font-size:12.5px;color:#DCE6E1;line-height:1.6;margin-top:2px">${escapeHTML(n.text)}</div>
        </div>`).join("")
        + '<div id="notifyAllRead" style="padding:9px 12px;color:#3FE0C8;font-size:12px;cursor:pointer">全部标为已读</div>';

      p.querySelectorAll("[data-nid]").forEach((el) => {
        el.onclick = () => {
          const go = el.dataset.go;
          request("/notifications/read", { method: "POST", body: { ids: [Number(el.dataset.nid)] } })
            .catch(() => {});
          if (go) location.href = go;
        };
      });
      const all = p.querySelector("#notifyAllRead");
      if (all) all.onclick = async () => {
        await request("/notifications/read", { method: "POST", body: {} }).catch(() => {});
        p.remove(); loadNotifyBadge();
      };
    } catch (e) {
      p.innerHTML += '<div style="padding:16px 12px;color:#E8A0A0;font-size:12.5px">加载失败</div>';
    }
  }

  function escapeHTML(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function init() {
    if (!enforce()) return;
    decorate();
    validate();     // 异步复核，不挡首屏
  }

  window.Auth = {
    login, register, logout, upgrade, setApiBase,
    role, pro, user, request, isSuper, clearSession, refreshMe,
    openPwdModal, openDeleteModal,
    probe,          // 页面需要在首屏前判断 api/demo 时可以显式 await 它
    mode: () => (useApi ? "api" : "demo"),
    is: (r) => role() === r,
    atLeast: (rs) => rs.includes(role()),
    // "/support/chat" → 带后端前缀的路径（桌面 app:// / 手机 App 连远端后端时靠它）
    apiUrl: (path) => api(path),
    // 探针跑完却连不上后端（避免把 app:// 的页面兜底当接口结果）
    offline: () => probeFailed,
    ROLE_LABEL
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
