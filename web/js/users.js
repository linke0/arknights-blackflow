/* ============================================================================
   用户管理  users.js
   ----------------------------------------------------------------------------
   所有数据来自 /api/admin/users*，前端不做本地状态推断：
   每次操作成功后重新拉列表，保证看到的就是库里的真实状态。

   为什么不用全局变量缓存用户对象：管理员改完角色后，行内的 select 还停在新值，
   但如果后端因为「最后一个管理员」拒绝，页面就会说谎。统一以服务端返回为准。
   ========================================================================= */
(function () {
  "use strict";

  const $ = (s, r) => (r || document).querySelector(s);
  const api = (p, o) => Auth.request(p, o);

  const state = { q: "", role: "", active: "", reg: "", offset: 0, limit: 20, total: 0, me: 0,
                  rows: [], selected: new Set() };

  const ROLE_TEXT = { player: "普通玩家", pro: "VIP", admin: "管理员" };

  /* ---------------- 小工具 ---------------- */
  function fmt(iso) {
    if (!iso) return "从未登录";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }

  let toastTimer = null;
  function toast(msg, isErr) {
    const el = $("#toast");
    el.textContent = msg;
    el.className = "toast on" + (isErr ? " err" : "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.className = "toast" + (isErr ? " err" : ""); }, 2600);
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  /* 复制文本。站点还跑在 http 上，navigator.clipboard 只在 https/localhost 可用，
     所以要留一条 execCommand 的退路，否则点了只会「复制失败」。 */
  function copyText(text, okMsg) {
    const ok = () => toast(okMsg || "已复制");
    const fallback = () => {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.cssText = "position:fixed;top:-1000px";
      document.body.appendChild(ta);
      ta.select();
      let done = false;
      try { done = document.execCommand("copy"); } catch (e) {}
      document.body.removeChild(ta);
      done ? ok() : toast("复制失败，手动选中吧", true);
    };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(ok, fallback);
    } else {
      fallback();
    }
  }

  function openModal(id) { $(id).classList.add("on"); }
  function closeModal(id) { $(id).classList.remove("on"); }

  /* ---------------- 数据加载 ---------------- */
  async function loadStats() {
    try {
      const s = await api("/admin/users/summary");
      $("#s-total").textContent = s.total;
      $("#s-admin").textContent = s.admin;
      $("#s-pro").textContent = s.pro;
      $("#s-off").textContent = s.disabled;
    } catch (e) { /* 统计失败不挡列表 */ }
  }

  async function loadList() {
    const qs = new URLSearchParams({
      q: state.q, role: state.role, active: state.active, reg: state.reg,
      limit: state.limit, offset: state.offset
    });
    const d = await api("/admin/users?" + qs.toString());
    state.total = d.total;
    state.me = d.me;
    state.rows = d.items;
    renderRows();
    renderPager();
  }

  async function loadAudit() {
    try {
      const rows = await api("/admin/users/audit?limit=8");
      const tb = $("#audit");
      if (!rows.length) {
        tb.innerHTML = '<tr><td colspan="4" class="empty">还没有管理操作</td></tr>';
        return;
      }
      tb.innerHTML = rows.map((r) => `
        <tr>
          <td class="mono">${esc(fmt(r.time))}</td>
          <td>${esc(r.admin)}</td>
          <td><span class="tag">${esc(r.action_label)}</span></td>
          <td style="color:var(--dim);font-size:12.5px">#${esc(r.target_id)} ${esc(r.detail || "")}</td>
        </tr>`).join("");
    } catch (e) {
      $("#audit").innerHTML = '<tr><td colspan="4" class="empty">读取失败</td></tr>';
    }
  }

  /* ---------------- 渲染 ---------------- */
  function renderRows() {
    const tb = $("#rows");
    if (!state.rows.length) {
      tb.innerHTML = '<tr><td colspan="9" class="empty">没有匹配的用户</td></tr>';
      return;
    }
    const sup = Auth.isSuper();
    tb.innerHTML = state.rows.map((u) => {
      const self = u.user_id === state.me;
      const active = u.is_active === 1;
      // 普通管理员碰不了管理员账号：下拉、重置、启停、删除全部锁死
      const locked = !sup && u.role === "admin";
      const roleOpts = sup ? ["player", "pro", "admin"] : ["player", "pro"];
      const roleSel = `
        <select data-act="role" data-id="${u.user_id}"
          ${self ? 'disabled title="不能改自己的角色"' : (locked ? 'disabled title="只有超级管理员能改管理员"' : "")}>
          ${(roleOpts.includes(u.role) ? roleOpts : [u.role, ...roleOpts]).map((r) =>
            `<option value="${r}" ${u.role === r ? "selected" : ""}>${ROLE_TEXT[r] || r}</option>`).join("")}
        </select>`;
      const picked = state.selected.has(u.user_id) ? "checked" : "";
      return `
        <tr>
          <td><input type="checkbox" class="pick" data-id="${u.user_id}" ${picked}></td>
          <td class="mono">${u.user_id}</td>
          <td><span class="nick" data-act="detail" data-id="${u.user_id}">${esc(u.nickname)}</span>
              ${self ? '<span class="tag" style="margin-left:6px">我</span>' : ""}
              ${u.is_super ? '<span class="tag super" style="margin-left:6px">超管</span>' : ""}</td>
          <td>${roleSel}</td>
          <td class="sp-cell">${u.sponsored
            ? (sup ? `<button class="mini sp" data-act="unsponsor" data-id="${u.user_id}"
                       title="赞赏于 ${esc(fmt(u.sponsored_at))}，点击撤销">已赞赏</button>`
                   : `<span class="tag sp" title="赞赏于 ${esc(fmt(u.sponsored_at))}">已赞赏</span>`)
            : (sup && u.role !== "admin" && !u.is_super
                ? `<button class="mini" data-act="sponsor" data-id="${u.user_id}"
                     title="确认收到钱后点这里：标记赞赏并升为 VIP">标记</button>`
                : '<span style="color:var(--faint)">—</span>')}</td>
          <td><span class="tag ${active ? "on" : "off"}">${active ? "启用" : "已禁用"}</span></td>
          <td class="mono">${esc(fmt(u.create_time))}</td>
          <td class="mono">${esc(fmt(u.last_login_at))}</td>
          <td>
            <div class="row-act">
              <button class="mini" data-act="reset" data-id="${u.user_id}"
                ${locked ? 'disabled title="只有超级管理员能重置管理员密码"' : ""}>重置密码</button>
              <button class="mini" data-act="revoke" data-id="${u.user_id}">强制下线</button>
              <button class="mini" data-act="toggle" data-id="${u.user_id}"
                ${self ? 'disabled title="不能禁用自己"' : (locked ? 'disabled title="只有超级管理员能停用管理员"' : "")}>${active ? "禁用" : "启用"}</button>
              ${sup ? `<button class="mini danger" data-act="del" data-id="${u.user_id}"
                ${self ? 'disabled title="不能删除自己"' : ""}>删除</button>` : ""}
            </div>
          </td>
        </tr>`;
    }).join("");
    updateBatchBar();
  }

  function updateBatchBar() {
    const n = state.selected.size;
    $("#batchbar").hidden = n === 0;
    $("#batch-count").textContent = `已选 ${n} 人`;
  }

  function clearSelection() {
    state.selected.clear();
    document.querySelectorAll(".pick").forEach((c) => { c.checked = false; });
    const all = $("#check-all"); if (all) all.checked = false;
    updateBatchBar();
  }

  function renderPager() {
    const from = state.total === 0 ? 0 : state.offset + 1;
    const to = Math.min(state.offset + state.limit, state.total);
    $("#page-info").textContent = `第 ${from}–${to} 条 / 共 ${state.total} 条`;
    $("#prev").disabled = state.offset <= 0;
    $("#next").disabled = state.offset + state.limit >= state.total;
  }

  /* ---------------- 操作 ---------------- */
  async function changeRole(id, role) {
    const u = state.rows.find((x) => x.user_id === id);
    if (!u || u.role === role) return;
    try {
      await api(`/admin/users/${id}`, { method: "PATCH", body: { role } });
      toast(`已改为${ROLE_TEXT[role]}，旧令牌已失效`);
      await refresh();
    } catch (e) {
      toast(e.message, true);
      await refresh();     // 失败也要回滚下拉框到真实值
    }
  }

  /* 赞赏：确认收到钱之后，标记 + 升 VIP 一步完成。
     后台用 sponsorship 记录作为「付过款」的凭证，避免同一个人被重复收钱。 */
  async function markSponsored(id) {
    const row = state.rows.find((x) => x.user_id === id);
    const nick = row ? row.nickname : id;
    const note = prompt(`确认收到 ${nick} 的赞赏？\n\n可填备注（微信昵称 / 金额 / 日期），留空也行：`);
    if (note === null) return;                 // 点了取消
    try {
      await api(`/admin/users/${id}/sponsorship`, { method: "POST", body: { note: note || null } });
      toast(`${nick} 已标记赞赏，并升为 VIP`);
      await refresh();
    } catch (e) { toast(e.message, true); }
  }

  async function revokeSponsored(id) {
    const row = state.rows.find((x) => x.user_id === id);
    const nick = row ? row.nickname : id;
    if (!confirm(`撤销 ${nick} 的赞赏？\n\n用于退款或记错人：撤销后 TA 会降回玩家，自定义权重立刻不可用。`)) return;
    try {
      await api(`/admin/users/${id}/sponsorship`, { method: "DELETE" });
      toast(`${nick} 的赞赏已撤销，角色降回玩家`);
      await refresh();
    } catch (e) { toast(e.message, true); }
  }

  async function toggleActive(id) {
    const u = state.rows.find((x) => x.user_id === id);
    if (!u) return;
    const next = u.is_active === 1 ? 0 : 1;
    if (next === 0 && !confirm(`确定禁用「${u.nickname}」？\n禁用后该账号无法登录，已登录的会话会立刻失效，数据保留。`)) return;
    try {
      await api(`/admin/users/${id}`, { method: "PATCH", body: { is_active: next } });
      toast(next ? "已启用" : "已禁用");
      await refresh();
    } catch (e) { toast(e.message, true); }
  }

  async function resetPwd(id) {
    const u = state.rows.find((x) => x.user_id === id);
    if (!u) return;
    if (!confirm(`重置「${u.nickname}」的密码？\n对方所有会话会立即掉线，新密码只显示一次。`)) return;
    try {
      const r = await api(`/admin/users/${id}/reset-password`, { method: "POST", body: {} });
      $("#pwd-text").textContent = r.password;
      openModal("#m-pwd");
      await refresh();
    } catch (e) { toast(e.message, true); }
  }

  /* ---------------- 密码重置待办 ----------------
     登录页「忘记密码」提交的申请。只有超管能处理 —— 改别人的密码权限太大。 */
  async function loadPwdRequests() {
    const panel = $("#pwPanel");
    if (!panel) return;
    let d;
    try { d = await api("/admin/users/password-requests"); }
    catch (e) { panel.hidden = true; return; }        // 演示模式/无权限：整块不出现
    const items = (d && d.items) || [];
    $("#pwCount").textContent = (d && d.total) || 0;
    panel.hidden = items.length === 0;
    if (!items.length) return;
    const can = Auth.isSuper();
    $("#pwList").innerHTML = items.map((r) => {
      const meta = [r.contact ? "联系方式：" + r.contact : "",
                    r.note ? "说明：" + r.note : ""].filter(Boolean).join(" · ");
      return `
      <div class="pw-row" data-id="${r.request_id}">
        <div class="pw-main">
          <b>${esc(r.nickname)}</b>
          ${r.exists
            ? `<span class="tag">${esc(ROLE_TEXT[r.role] || r.role || "未知")}</span>`
            : '<span class="tag off">查无此账号</span>'}
          ${r.is_active === 0 ? '<span class="tag off">已禁用</span>' : ""}
          <span class="pw-time">${esc(fmt(r.create_time))}</span>
        </div>
        <div class="pw-note">${esc(meta || "未填联系方式与说明")}</div>
        <div class="pw-act">${can
          ? `<button class="mini" data-act="reset" data-id="${r.request_id}">重置密码</button>
             <button class="mini" data-act="ignore" data-id="${r.request_id}">忽略</button>`
          : '<span class="hint">等超管处理</span>'}</div>
      </div>`;
    }).join("");
  }

  async function handlePwdRequest(id, action) {
    const row = $("#pwList").querySelector(`.pw-row[data-id="${id}"]`);
    const nick = row ? row.querySelector("b").textContent : "";
    if (action === "reset") {
      if (!confirm(`重置「${nick}」的密码？\n新密码只显示一次，对方所有会话会立即掉线。`)) return;
    } else if (!confirm(`忽略「${nick}」的申请？`)) return;
    try {
      const r = await api(`/admin/users/password-requests/${id}/handle`,
                          { method: "POST", body: { action } });
      if (r.temp_password) {
        // 复用已有的「密码已重置」弹窗，复制按钮现成的
        $("#pwd-text").textContent = r.temp_password;
        openModal("#m-pwd");
      } else {
        toast(`已忽略 ${r.nickname} 的申请`);
      }
      await loadPwdRequests();
    } catch (e) { toast(e.message, true); }
  }

  async function revoke(id) {
    const u = state.rows.find((x) => x.user_id === id);
    if (!u) return;
    if (!confirm(`让「${u.nickname}」全部下线？\n密码不变，只是已签发的令牌作废。`)) return;
    try {
      await api(`/admin/users/${id}/revoke-tokens`, { method: "POST", body: {} });
      toast("已强制下线");
      await refresh();
    } catch (e) { toast(e.message, true); }
  }

  async function removeUser(id) {
    const u = state.rows.find((x) => x.user_id === id);
    if (!u) return;
    if (!confirm(`删除「${u.nickname}」？此操作不可恢复。\n如果对方还有局面/对局等数据，系统会拒绝删除。`)) return;
    try {
      const r = await api(`/admin/users/${id}`, { method: "DELETE" });
      if (r && r.snapshot === null) {
        toast("已删除，但快照失败——请检查服务器磁盘", true);
      }
      toast("已删除");
      await refresh();
    } catch (e) {
      // 有数据时后端会返回各表条数，直接把明细摊开
      const refs = e.data && e.data.detail && e.data.detail.refs;
      if (refs) {
        const rows = Object.entries(refs).map(([k, v]) => `${k} ${v} 条`).join("、");
        alert(`不能删除：${e.message}\n\n${rows}`);
      } else {
        toast(e.message, true);
      }
    }
  }

  async function showDetail(id) {
    try {
      const d = await api(`/admin/users/${id}`);
      $("#d-title").textContent = d.nickname;
      const tags = [ROLE_TEXT[d.role] || d.role, d.is_active === 1 ? "启用" : "已禁用"];
      $("#d-sub").textContent = `#${d.user_id} · ${tags.join(" · ")} · 注册 ${fmt(d.create_time)} · 最后登录 ${fmt(d.last_login_at)}`;
      const refs = d.refs || {};
      const keys = Object.keys(refs);
      $("#d-refs").innerHTML = keys.length
        ? `名下数据：<br>` + keys.map((k) => `· ${esc(k)}：<b style="color:var(--fg)">${refs[k]}</b> 条`).join("<br>")
        : "名下没有业务数据，可以安全删除。";
      openModal("#m-detail");
    } catch (e) { toast(e.message, true); }
  }

  async function createUser() {
    const nickname = $("#n-nick").value.trim();
    const pwd = $("#n-pwd").value.trim();
    const pwd2 = $("#n-pwd2").value.trim();
    const role = $("#n-role").value;
    if (!nickname) { toast("请填昵称", true); return; }
    if (pwd && pwd !== pwd2) { toast("两次输入的密码不一致", true); return; }
    try {
      const body = { nickname, role };
      if (pwd) body.password = pwd;
      // 密码留空时由前端先生成一串，避免后端要求必填
      if (!pwd) body.password = genPwd();
      const u = await api("/admin/users", { method: "POST", body });
      closeModal("#m-new");
      $("#n-nick").value = ""; $("#n-pwd").value = ""; $("#n-pwd2").value = ""; $("#n-role").value = "player";
      toast(`已创建 ${u.nickname}（${ROLE_TEXT[u.role]}）`);
      await refresh();
    } catch (e) { toast(e.message, true); }
  }

  function genPwd(n) {
    const s = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    let out = "";
    const buf = new Uint32Array(n || 10);
    crypto.getRandomValues(buf);
    for (let i = 0; i < (n || 10); i++) out += s[buf[i] % s.length];
    return out;
  }

  async function exportCsv() {
    try {
      const s = Auth.user();
      const r = await fetch((location.origin || "") + "/api/admin/users/export.csv", {
        headers: { Authorization: "Bearer " + s.token }
      });
      if (!r.ok) throw new Error("导出失败：" + r.status);
      const blob = await r.blob();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "blackflow-users.csv";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 3000);
      toast("已导出 CSV");
    } catch (e) { toast(e.message, true); }
  }

  async function batchAction(action, extra) {
    const ids = [...state.selected];
    if (!ids.length) return;
    if (action === "delete" && !confirm(`批量删除 ${ids.length} 个账号？\n有业务数据的会自动跳过，删除不可恢复。`)) return;
    try {
      const body = Object.assign({ user_ids: ids, action }, extra || {});
      const r = await api("/admin/users/batch", { method: "POST", body });
      toast(`成功 ${r.ok_count} 个` + (r.failed_count ? `，失败 ${r.failed_count} 个` : ""));
      if (r.failed_count) {
        alert("以下账号未处理：\n" +
          r.failed.map((f) => `${f.nickname || f.user_id}：${f.reason}`).join("\n"));
      }
      clearSelection();
      await refresh();
    } catch (e) { toast(e.message, true); }
  }

  /* ---------------- 刷新 ---------------- */
  async function refresh() {
    await Promise.all([loadStats(), loadList(), loadAudit()]);
  }

  /* ---------------- 事件 ---------------- */
  /* ==========================================================================
     长期未登录清理（原「账号清理」页并入这里）
     --------------------------------------------------------------------------
     两步确认：扫描 → 勾选 → 点删除 → prompt 手打 DELETE，后端还要 confirm=DELETE。
     任何一步没对上都不会删，避免「一下就清空一批账号」。
     ========================================================================== */
  const REASON_LABEL = {
    manual: "手动备份",
    daily: "每日定时",
    "before-delete-user": "删除用户前",
    "before-batch-delete-users": "批量删用户前",
    "before-purge-users": "批量清理前",
    "before-delete-post": "删除帖子前",
    "before-delete-comment": "删除评论前",
    "before-hard-delete-post": "彻底删帖前",
  };
  let cRows = [];
  const cPicked = new Set();

  function sizeof(n) {
    if (!n) return "–";
    return n > 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB";
  }

  function switchTab(tab) {
    const isList = tab !== "clean";
    $("#view-list").hidden = !isList;
    $("#view-clean").hidden = isList;
    document.querySelectorAll("#tabs button").forEach((b) => {
      b.classList.toggle("on", b.dataset.tab === tab);
    });
    try { history.replaceState(null, "", isList ? location.pathname : "?tab=clean"); } catch (e) {}
    if (!isList) {
      cScan().catch(() => {});
      cLoadBackups();
    }
  }

  async function cScan() {
    const days = Number($("#c-days").value) || 30;
    $("#c-rows").innerHTML = '<tr><td colspan="6" class="empty">扫描中…</td></tr>';
    try {
      const d = await api(`/admin/users/stale?days=${days}`);
      cRows = d.items || [];
      cPicked.clear();
      $("#c-total").textContent = d.total ?? 0;
      $("#c-del").textContent = cRows.filter((x) => x.deletable).length;
      $("#c-skip").textContent = cRows.filter((x) => !x.deletable).length;
      renderC();
    } catch (e) {
      $("#c-rows").innerHTML = `<tr><td colspan="6" class="empty">扫描失败：${esc(e.message)}</td></tr>`;
    }
  }

  function renderC() {
    const tb = $("#c-rows");
    if (!cRows.length) {
      tb.innerHTML = '<tr><td colspan="6" class="empty">没有符合条件的账号</td></tr>';
      $("#c-picked").textContent = "已选 0 个";
      return;
    }
    tb.innerHTML = cRows.map((u) => {
      const ok = u.deletable;
      return `<tr>
        <td>${ok ? `<input type="checkbox" class="c-pick" data-id="${u.user_id}">` : ""}</td>
        <td class="mono">${u.user_id}</td>
        <td>${esc(u.nickname)}</td>
        <td class="mono">${fmt(u.create_time)}</td>
        <td class="mono">${u.last_login_at ? fmt(u.last_login_at) : "从未登录"}</td>
        <td>${ok
          ? '<span class="tag on">可删除</span>'
          : `<span class="tag skip">跳过</span> <span class="hint">${esc(u.reason || "有业务数据")}</span>`}</td>
      </tr>`;
    }).join("");
    $("#c-picked").textContent = `已选 ${cPicked.size} 个`;
  }

  async function cPurge() {
    const ids = [...cPicked];
    if (!ids.length) return toast("先勾选要删的账号", true);
    const days = Number($("#c-days").value) || 30;
    const typed = prompt(
      `将删除 ${ids.length} 个账号，删除前会自动留一份整库快照。\n` +
      `确认请输入 DELETE（全大写）：`);
    if (typed !== "DELETE") return toast("已取消", true);
    try {
      const r = await api("/admin/users/purge-inactive", {
        method: "POST",
        body: { days, user_ids: ids, dry_run: false, confirm: "DELETE" },
      });
      toast(`已删除 ${r.deleted} 个账号` + (r.snapshot ? `，快照 ${r.snapshot}` : ""));
      cPicked.clear();
      await cScan();
      await cLoadBackups();
      refresh().catch(() => {});
    } catch (e) { toast(e.message, true); }
  }

  async function cLoadBackups() {
    try {
      const d = await api("/admin/users/backups");
      $("#c-bk-note").textContent = d.items && d.items.length
        ? `共 ${d.items.length} 份 · 自动保留最近 40 份`
        : "还没有快照";
      const tb = $("#c-bk-rows");
      if (!d.items || !d.items.length) {
        tb.innerHTML = '<tr><td colspan="4" class="empty">还没有快照，点「立即备份」生成一份</td></tr>';
        return;
      }
      tb.innerHTML = d.items.map((b) => {
        const key = Object.keys(REASON_LABEL).find((k) => b.name.startsWith(k)) || "";
        return `<tr>
          <td class="mono">${esc(b.time)}</td>
          <td>${esc(REASON_LABEL[key] || "自动备份")}</td>
          <td class="num">${sizeof(b.size)}</td>
          <td class="mono" style="font-size:11.5px;color:var(--dim)">${esc(b.name)}</td>
        </tr>`;
      }).join("");
    } catch (e) {
      $("#c-bk-rows").innerHTML = `<tr><td colspan="4" class="empty">读取失败：${esc(e.message)}</td></tr>`;
    }
  }

  async function cMakeBackup() {
    const b = $("#c-backup");
    b.disabled = true; b.textContent = "备份中…";
    try {
      const r = await api("/admin/users/backups", { method: "POST" });
      toast("已生成 " + r.name);
      await cLoadBackups();
    } catch (e) { toast(e.message, true); }
    finally { b.disabled = false; b.textContent = "立即备份"; }
  }

  function bindClean() {
    $("#tabs").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-tab]");
      if (b) switchTab(b.dataset.tab);
    });
    $("#btn-goto-clean").addEventListener("click", () => switchTab("clean"));
    $("#c-scan").addEventListener("click", () => cScan());
    $("#c-purge").addEventListener("click", cPurge);
    $("#c-backup").addEventListener("click", cMakeBackup);
    $("#c-rows").addEventListener("change", (e) => {
      const box = e.target.closest("input.c-pick");
      if (!box) return;
      const id = Number(box.dataset.id);
      if (box.checked) cPicked.add(id); else cPicked.delete(id);
      $("#c-picked").textContent = `已选 ${cPicked.size} 个`;
    });
    $("#c-check-all").addEventListener("change", (e) => {
      const on = e.target.checked;
      document.querySelectorAll(".c-pick").forEach((c) => {
        c.checked = on;
        const id = Number(c.dataset.id);
        if (on) cPicked.add(id); else cPicked.delete(id);
      });
      $("#c-picked").textContent = `已选 ${cPicked.size} 个`;
    });
  }

  function bind() {
    const pwList = $("#pwList");
    if (pwList) pwList.addEventListener("click", (e) => {
      const b = e.target.closest("[data-act]");
      if (!b) return;
      handlePwdRequest(Number(b.dataset.id), b.dataset.act);
    });

    // 行内操作（事件委托，行是重渲染出来的，不能逐个绑定）
    $("#rows").addEventListener("click", (e) => {
      const t = e.target.closest("[data-act]");
      if (!t) return;
      const id = Number(t.dataset.id);
      switch (t.dataset.act) {
        case "detail": showDetail(id); break;
        case "reset": resetPwd(id); break;
        case "revoke": revoke(id); break;
        case "toggle": toggleActive(id); break;
        case "sponsor": markSponsored(id); break;
        case "unsponsor": revokeSponsored(id); break;
        case "del": removeUser(id); break;
      }
    });

    $("#rows").addEventListener("change", (e) => {
      const sel = e.target.closest('select[data-act="role"]');
      if (sel) changeRole(Number(sel.dataset.id), sel.value);
    });

    let timer = null;
    $("#q").addEventListener("input", (e) => {
      clearTimeout(timer);
      const v = e.target.value;
      timer = setTimeout(() => { state.q = v; state.offset = 0; loadList().catch((x) => toast(x.message, true)); }, 250);
    });
    $("#f-role").addEventListener("change", (e) => { state.role = e.target.value; state.offset = 0; loadList(); });
    $("#f-active").addEventListener("change", (e) => { state.active = e.target.value; state.offset = 0; loadList(); });
    $("#f-reg").addEventListener("change", (e) => { state.reg = e.target.value; state.offset = 0; clearSelection(); loadList(); });

    // 勾选：单行 + 全选本页（跨页保留已选，避免翻页丢失）
    $("#rows").addEventListener("change", (e) => {
      const box = e.target.closest("input.pick");
      if (!box) return;
      const id = Number(box.dataset.id);
      if (box.checked) state.selected.add(id); else state.selected.delete(id);
      updateBatchBar();
    });
    $("#check-all").addEventListener("change", (e) => {
      const on = e.target.checked;
      document.querySelectorAll(".pick").forEach((c) => {
        c.checked = on;
        const id = Number(c.dataset.id);
        if (on) state.selected.add(id); else state.selected.delete(id);
      });
      updateBatchBar();
    });
    $("#batch-clear").addEventListener("click", clearSelection);
    $("#batch-role").addEventListener("change", (e) => {
      const role = e.target.value;
      if (!role) return;
      e.target.value = "";
      batchAction("role", { role });
    });
    document.querySelectorAll("[data-batch]").forEach((b) => {
      b.addEventListener("click", () => {
        const act = b.dataset.batch;
        if (act === "active") batchAction("active", { is_active: Number(b.dataset.v) });
        else batchAction("delete");
      });
    });

    $("#prev").addEventListener("click", () => {
      state.offset = Math.max(0, state.offset - state.limit); loadList();
    });
    $("#next").addEventListener("click", () => {
      state.offset += state.limit; loadList();
    });

    $("#btn-reload").addEventListener("click", () => refresh().then(() => toast("已刷新")));
    $("#btn-new").addEventListener("click", () => openModal("#m-new"));

    // 赞助码：一个弹窗管三件事（列出 / 生成 / 作废），
    // 早先只能「生成后弹一串文本」，发出去才发现打错码也没法作废。
    $("#btn-code").addEventListener("click", () => {
      openModal("#m-code");
      loadCodes();
    });

    $("#code-gen").addEventListener("click", async () => {
      const n = Math.max(1, Math.min(20, Number($("#code-count").value) || 1));
      const btn = $("#code-gen");
      btn.disabled = true;
      try {
        const r = await api("/admin/users/pro-codes", {
          method: "POST", body: { count: n, note: "手动生成" },
        });
        toast(`已生成 ${r.count} 个`);
        await loadCodes(r.codes);
      } catch (e) { toast(e.message, true); }
      finally { btn.disabled = false; }
    });

    $("#code-rows").addEventListener("click", async (e) => {
      const cp = e.target.closest("[data-copy]");
      if (cp) { copyText(cp.dataset.copy, "码已复制"); return; }
      const rv = e.target.closest("[data-revoke]");
      if (!rv) return;
      if (!confirm(`作废 ${rv.dataset.revoke}？这个码就不能再兑换了。`)) return;
      try {
        await api(`/admin/users/pro-codes/${encodeURIComponent(rv.dataset.revoke)}`,
                  { method: "DELETE" });
        toast("已作废");
        await loadCodes();
      } catch (err) { toast(err.message, true); }
    });

    async function loadCodes(fresh) {
      const tb = $("#code-rows");
      try {
        const list = await api("/admin/users/pro-codes?limit=50");
        if (!list.length) {
          tb.innerHTML = '<tr><td colspan="3" class="empty">还没有生成过</td></tr>';
          $("#code-note").textContent = "";
          return;
        }
        const freshSet = new Set(fresh || []);
        tb.innerHTML = list.map((c) => {
          const used = c.used_by;
          const mark = freshSet.has(c.code) ? ' <span class="tag super">新</span>' : "";
          return `
          <tr>
            <td class="mono"><span data-copy="${esc(c.code)}" title="点击复制"
              style="cursor:pointer;border-bottom:1px dashed var(--line2)">${esc(c.code)}</span>${mark}</td>
            <td>${used
              ? `<span class="tag off" title="使用时间 ${esc(fmt(c.used_at))}">${esc(used)}</span>`
              : '<span class="tag" title="生成于 ' + esc(fmt(c.create_time)) + '">未使用</span>'}</td>
            <td>${used ? "—"
              : `<button class="mini danger" data-revoke="${esc(c.code)}">作废</button>`}</td>
          </tr>`;
        }).join("");
        const unused = list.filter((c) => !c.used_by).length;
        $("#code-note").textContent = `共 ${list.length} 个，未用 ${unused} 个`;
      } catch (e) {
        tb.innerHTML = `<tr><td colspan="3" class="empty">${esc(e.message)}</td></tr>`;
      }
    }


    $("#pwd-copy").addEventListener("click", () => {
      const txt = $("#pwd-text").textContent;
      navigator.clipboard.writeText(txt).then(() => toast("已复制"), () => toast("复制失败，请手动选中", true));
    });

    document.querySelectorAll("[data-close]").forEach((b) => {
      b.addEventListener("click", () => b.closest(".mask").classList.remove("on"));
    });
    document.querySelectorAll(".mask").forEach((m) => {
      m.addEventListener("click", (e) => { if (e.target === m) m.classList.remove("on"); });
    });
  }

  /* ---------------- 启动 ---------------- */
  async function start() {
    // 先等后端探测结束：Auth.mode() 在 probe 返回前一直是 demo，
    // 直接判断会把「后端明明在」误判成演示模式。
    try { await Auth.probe(); } catch (e) {}
    if (Auth.mode() === "demo") {
      $("#rows").innerHTML = '<tr><td colspan="7" class="empty">演示模式下没有真实账号数据，请用后端模式打开（需要 /api 可用）</td></tr>';
      $("#audit").innerHTML = '<tr><td colspan="4" class="empty">—</td></tr>';
      return;
    }
    bind();
    bindClean();
    applyPermissions();
    refresh().catch((e) => toast(e.message, true));
    loadPwdRequests().catch(() => {});
    // purge.html 会带 ?tab=clean 跳过来，直接落在清理视图
    if (new URLSearchParams(location.search).get("tab") === "clean" && Auth.isSuper()) switchTab("clean");
  }

  /* 普通管理员：能看用户列表、能管玩家和 VIP，但不能建号、删号、任命管理员。
     这里把不该出现的入口直接拿掉——后端还有一道校验，前端只是别让人白点。 */
  function applyPermissions() {
    if (Auth.isSuper()) return;
    const hide = (sel) => { const el = $(sel); if (el) el.hidden = true; };
    hide("#btn-new");                         // 新建用户
    hide("#btn-goto-clean");                  // 工具栏的「清理不活跃」
    hide("#btn-csv");                         // 导出全部用户清单
    hide("#btn-code");                        // 生成赞助码
    hide('[data-tab="clean"]');               // 长期未登录清理（需要超管）
    document.querySelectorAll('[data-batch="delete"]').forEach((b) => { b.hidden = true; });
    const r = $("#m-new");
    if (r) {
      const adminOpt = r.querySelector('option[value="admin"]');
      if (adminOpt) adminOpt.remove();
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
