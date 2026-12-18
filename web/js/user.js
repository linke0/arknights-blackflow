/* 用户主页：看别人的资料与他发过的帖子；看自己时多出「我删除的」。
   刻意做成列表而不是卡片流 —— 这里的目标是「快速扫一眼这个人发过什么」。 */
(function () {
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  const ROLE_TEXT = { player: "玩家", pro: "VIP", admin: "管理员" };

  let targetId = Number(new URLSearchParams(location.search).get("id")) || 0;
  let meId = 0;
  let blockedByMe = false;
  let acting = false;       // 拉黑/解除/回收站操作进行中：防连点
  let emailBusy = false;    // 绑定邮箱发码/验码进行中

  function fmt(ts) {
    if (!ts) return "";
    const d = new Date(ts);
    if (isNaN(d)) return "";
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }

  function toast(msg, isErr) {
    let el = document.getElementById("toast");
    if (!el) {
      el = document.createElement("div");
      el.id = "toast";
      el.style.cssText = "position:fixed;left:50%;bottom:26px;transform:translateX(-50%);" +
        "background:#0E1620;border:1px solid #243447;color:#DCE6E1;padding:8px 14px;" +
        "border-radius:8px;font-size:12.5px;z-index:200;opacity:0;transition:opacity .2s";
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.style.borderColor = isErr ? "rgba(192,69,63,.6)" : "#243447";
    el.style.opacity = "1";
    clearTimeout(el._t);
    el._t = setTimeout(() => { el.style.opacity = "0"; }, 2400);
  }

  async function api(path, opt) {
    return Auth.request(path, opt);
  }

  /* ---------------- 用户卡 ---------------- */
  function renderCard(d) {
    const u = d.user, rel = d.relation;
    const initial = (u.nickname || "?").slice(0, 1);
    const badge = u.pro
      ? '<span class="badge">VIP</span>'
      : (u.role === "admin" ? '<span class="badge">管理员</span>' : "");

    const ms = (window.Auth && Auth.user) ? (Auth.user() || {}) : {};
    const emailOK = !!(ms.email && ms.email_verified);

    let acts = "";
    if (rel.is_me) {
      acts = '<a class="btn sm" href="community.html">去广场</a>'
           + `<button class="btn sm" id="bindEmail">${emailOK ? "换绑邮箱" : "绑定邮箱"}</button>`
           + '<button class="btn sm" id="delAcc" style="border-color:rgba(192,69,63,.4);color:#E8A0A0">注销账号</button>';
    } else if (blockedByMe) {
      acts = '<button class="btn sm" id="unblock">解除拉黑</button>';
    } else {
      acts = rel.is_friend
        ? `<a class="btn sm" href="friends.html?to=${u.user_id}">私聊</a>`
        : `<button class="btn sm" id="addFriend">加好友</button>`;
      acts += '<button class="btn sm" id="block" style="border-color:rgba(192,69,63,.45);color:#E8A0A0">拉黑</button>';
    }

    $("#ucard").innerHTML = `
      <div class="ava">${esc(initial)}</div>
      <div>
        <div class="nm">${esc(u.nickname)}${badge}</div>
        <div class="meta">
          <span>${esc(u.pro ? "VIP" : (ROLE_TEXT[u.role] || u.role))}</span>
          <span>加入于 ${esc(fmt(u.create_time))}</span>
          <span>${u.post_count} 条帖子 · ${u.comment_count} 条评论</span>
          ${rel.is_me ? `<span>${emailOK ? "邮箱 " + esc(ms.email) : "未绑定邮箱（绑定后可自助找回密码）"}</span>` : ""}
        </div>
      </div>
      <div class="acts">${acts}</div>`;

    $("#listTitle").textContent = rel.is_me ? "我发的帖子" : `${u.nickname} 的帖子`;
    bindCard(u, rel);
  }

  function bindCard(u, rel) {
    const add = $("#addFriend");
    if (add) add.onclick = async () => {
      add.disabled = true;
      try {
        await api("/social/requests", { method: "POST", body: { nickname: u.nickname } });
        toast("申请已发出，等对方通过");
        add.textContent = "已申请";
      } catch (e) {
        toast(e.message, true);
        add.disabled = false;
      }
    };

    const blk = $("#block");
    if (blk) blk.onclick = async () => {
      if (!confirm(`拉黑 ${u.nickname}？\n拉黑后你看不到对方的帖子和评论，对方也发不了好友申请和私聊。`)) return;
      if (acting) return;
      acting = true;
      try {
        await api(`/users/${u.user_id}/block`, { method: "POST" });
        toast("已拉黑");
        location.reload();
      } catch (e) { toast(e.message, true); } finally { acting = false; }
    };

    const be = $("#bindEmail");
    if (be) be.onclick = () => bindEmailFlow();

    const dc = $("#delAcc");
    if (dc) dc.onclick = () => Auth.openDeleteModal();

    const un = $("#unblock");
    if (un) un.onclick = async () => {
      if (acting) return;
      acting = true;
      try {
        await api(`/users/${u.user_id}/block`, { method: "DELETE" });
        toast("已解除");
        location.reload();
      } catch (e) { toast(e.message, true); } finally { acting = false; }
    };
  }

  /* 绑定邮箱：验证码走邮件（后端 /me/email + /me/email/verify）。
     绑定后忘记密码就能自助收重置链接，不用等管理员手动重置。 */
  async function bindEmailFlow() {
    if (emailBusy) return;
    const email = prompt("输入要绑定的邮箱（用于自助找回密码）：\n例如 name@qq.com", "");
    if (email === null) return;
    const em = email.trim();
    if (!em) return;
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(em)) { toast("邮箱格式不正确，例如 name@qq.com", true); return; }
    let r;
    emailBusy = true;
    try {
      r = await api("/me/email", { method: "POST", body: { email: em } });
    } catch (e) {
      toast(e.message, true);
      return;
    } finally {
      emailBusy = false;
    }
    toast(r.message || "验证码已发送，请查收邮件");
    const codeRaw = prompt(`验证码已发到 ${em}（15 分钟内有效），请输入邮件里的 6 位验证码：`, "");
    if (codeRaw === null) return;
    const code = codeRaw.trim();
    if (!/^\d{6}$/.test(code)) { toast("验证码是邮件里的 6 位数字，请核对后再试", true); return; }
    if (emailBusy) return;
    emailBusy = true;
    try {
      const v = await api("/me/email/verify", { method: "POST", body: { email: em, code } });
      toast(v.message || "邮箱已绑定");
      if (window.Auth && Auth.refreshMe) await Auth.refreshMe();
      setTimeout(() => location.reload(), 700);
    } catch (e) {
      toast(e.message, true);
    } finally {
      emailBusy = false;
    }
  }

  /* ---------------- 帖子列表 ---------------- */
  function postRow(p, mine) {
    return `
      <div class="pitem">
        <div class="ptxt">${esc(p.content)}</div>
        <div class="pmeta">
          <span>${esc(fmt(p.create_time))}</span>
          <span>${p.comment_count || 0} 评论</span>
          ${p.edited ? '<span>已编辑</span>' : ""}
          <span class="sp"></span>
          <span class="pact">
            <a href="post.html?id=${p.post_id}" style="color:var(--cyan)">打开</a>
          </span>
        </div>
      </div>`;
  }

  function renderPosts(list) {
    $("#posts").innerHTML = list.length
      ? list.map((p) => postRow(p, true)).join("")
      : '<div class="empty">还没有发过帖子</div>';
  }

  /* 自己的已删内容（帖子 + 评论）：在这一页就能恢复/申诉，不用再单开回收站。
     - 自己删的帖子：恢复 / 彻底删除
     - 管理员删的帖子：申诉（不能自行恢复、不能彻底删除）
     - 评论：只能恢复（管理员删的评论由管理员恢复） */
  function trashPostRow(p) {
    const own = !!p.deleted_by_self;
    const ap = p.appeal_status || "none";
    let ops;
    if (own) {
      ops = `<button class="mini ok" data-restore="${p.post_id}">恢复</button>
             <button class="mini danger" data-hard="${p.post_id}">彻底删除</button>`;
    } else if (ap === "pending") {
      ops = '<span style="color:var(--amber)">申诉处理中</span>';
    } else {
      ops = `<button class="mini ok" data-appeal="${p.post_id}">${ap === "rejected" ? "再次申诉" : "申诉"}</button>`;
    }
    const note = own ? "自己删除" : (ap === "rejected" ? "管理员删除 · 申诉被驳回" : "管理员删除");
    return `
      <div class="pitem dead" data-del-post="${p.post_id}">
        <div class="ptxt">${esc(p.content)}</div>
        <div class="pmeta">
          <span>${esc(note)}</span>
          <span>删除于 ${esc(fmt(p.deleted_at))}</span>
          <span class="sp"></span>
          <span class="pact">${ops}</span>
        </div>
      </div>`;
  }

  function trashCmtRow(c) {
    const post = c.post || {};
    const op = c.can_restore
      ? `<button class="mini ok" data-restore-cmt="${c.comment_id}">恢复</button>`
      : '<span style="color:var(--faint)">管理员删除</span>';
    return `
      <div class="pitem dead">
        <div class="ptxt">${esc(c.content)}</div>
        <div class="pmeta">
          <span>评论 · 帖子：${esc(post.preview || "（已删除）")}</span>
          <span>删除于 ${esc(fmt(c.deleted_at))}</span>
          <span class="sp"></span>
          <span class="pact">${op}</span>
        </div>
      </div>`;
  }

  async function loadDeleted() {
    try {
      const d = await api("/community/trash?scope=mine&limit=50");
      const posts = (d.posts && d.posts.items) || [];
      const comments = (d.comments && d.comments.items) || [];
      const wrap = $("#deletedWrap");
      if (!posts.length && !comments.length) { wrap.hidden = true; return; }
      wrap.hidden = false;
      $("#deleted").innerHTML = posts.length ? posts.map(trashPostRow).join("")
        : '<div class="empty">没有删除的帖子</div>';
      const cw = $("#deletedCmtWrap"), cbox = $("#deletedCmt");
      if (cw && cbox) {
        cw.hidden = !comments.length;
        cbox.innerHTML = comments.map(trashCmtRow).join("");
      }
    } catch (e) { /* 回收站拉不到不影响主页 */ }
  }

  function bindDeleted() {
    $("#deleted").addEventListener("click", async (e) => {
      const r = e.target.closest("[data-restore]");
      if (r) {
        if (acting) return;
        acting = true;
        try {
          await api(`/community/posts/${r.dataset.restore}/restore`, { method: "POST" });
          toast("已恢复");
          location.reload();
        } catch (err) { toast(err.message, true); } finally { acting = false; }
        return;
      }
      const h = e.target.closest("[data-hard]");
      if (h) {
        if (!confirm("彻底删除后无法恢复（系统会先留一份整库快照）。确定？")) return;
        if (acting) return;
        acting = true;
        try {
          await api(`/community/posts/${h.dataset.hard}/hard`, { method: "DELETE" });
          toast("已彻底删除");
          h.closest(".pitem").remove();
        } catch (err) { toast(err.message, true); } finally { acting = false; }
        return;
      }
      const a = e.target.closest("[data-appeal]");
      if (a) {
        const reason = prompt("申诉理由（管理员会看到）：", "");
        if (reason === null) return;
        if (reason.trim().length < 2) return toast("理由太短了，写两句", true);
        if (acting) return;
        acting = true;
        try {
          await api(`/community/posts/${a.dataset.appeal}/appeal`, {
            method: "POST", body: { reason: reason.trim() }
          });
          toast("已提交申诉，等管理员处理");
          loadDeleted();
        } catch (err) { toast(err.message, true); } finally { acting = false; }
      }
    });
    const cbox = $("#deletedCmt");
    if (cbox) cbox.addEventListener("click", async (e) => {
      const r = e.target.closest("[data-restore-cmt]");
      if (!r) return;
      if (acting) return;
      acting = true;
      try {
        await api(`/community/comments/${r.dataset.restoreCmt}/restore`,
                  { method: "POST", body: {} });
        toast("评论已恢复");
        loadDeleted();
      } catch (err) { toast(err.message, true); } finally { acting = false; }
    });
  }

  async function start() {
    try { await Auth.probe(); } catch (e) {}
    if (Auth.mode() === "demo") {
      $("#ucard").innerHTML = '<span style="color:var(--faint)">演示模式下没有真实用户数据</span>';
      return;
    }
    const me = (Auth.user() || {}).userId || 0;
    meId = me;
    if (!targetId) targetId = me;
    if (!targetId) { location.replace("login.html"); return; }
    bindDeleted();

    try {
      const d = await api(`/users/${targetId}`);
      blockedByMe = !!d.relation.blocked_by_me;
      renderCard(d);
      renderPosts(d.posts || []);
      if (d.relation.is_me) loadDeleted();
      document.title = `${d.user.nickname} · 黑流领航`;
    } catch (e) {
      $("#ucard").innerHTML = `<span style="color:#E8A0A0">${esc(e.message)}</span>`;
      $("#posts").innerHTML = "";
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
