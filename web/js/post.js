/* ============================================================================
   帖子详情  post.js
   ----------------------------------------------------------------------------
   从 ?id= 取帖子号。评论发送后直接插入 DOM，不整页重拉（体感更快）。
   ========================================================================= */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const api = (p, o) => Auth.request(p, o);
  const postId = Number(new URLSearchParams(location.search).get("id"));

  const state = { post: null, me: null };
  let sending = false;      // 评论发送中：防双击/长按回车发出一堆重复评论
  let acting = false;       // 举报/申诉/删除/恢复/编辑进行中：同一时间只允许一个操作

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function fmt(iso) {
    if (!iso) return "";
    const d = new Date(iso), p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }
  let tt = null;
  function toast(msg, err, action) {
    const el = $("#toast");
    el.innerHTML = "";
    const span = document.createElement("span");
    span.textContent = msg;
    el.appendChild(span);
    if (action) {
      const b = document.createElement("button");
      b.className = "toast-act";
      b.textContent = action.label;
      b.addEventListener("click", () => {
        el.className = "toast" + (err ? " err" : "");
        action.onClick();
      });
      el.appendChild(b);
    }
    el.className = "toast on" + (err ? " err" : "");
    clearTimeout(tt);
    tt = setTimeout(() => { el.className = "toast" + (err ? " err" : ""); }, action ? 7000 : 2600);
  }

  function renderPost() {
    const p = state.post;
    const isAdmin = Auth.role() === "admin";
    const isDeleted = !!p.deleted_at;
    const mine = !!p.mine;
    const apStatus = p.appeal_status || "none";
    // 申诉状态要让人看得见，不然提交完不知道有没有生效，会反复点
    const apLine = p.deleted_by_self
      ? "是你自己删的，点右边可以恢复。"
      : apStatus === "pending" ? "已提交申诉，等管理员处理。"
      : apStatus === "rejected" ? "申诉被驳回。如果还想争取，可以补一句理由再提交。"
      : "被管理员删除，觉得是误删可以申诉。";
    const banner = isDeleted ? `
      <div class="del-banner">
        <b>这条帖子已删除</b>
        <span class="hint">${apLine}</span>
        <span style="flex:1"></span>
        ${(p.deleted_by_self || isAdmin)
          ? `<button class="btn sm primary" id="restore-post">恢复</button>` : ""}
        ${(!p.deleted_by_self && !isAdmin && apStatus !== "pending")
          ? `<button class="btn sm primary" id="appeal-post">${apStatus === "rejected" ? "再次申诉" : "申诉"}</button>` : ""}
      </div>` : "";

    $("#post").innerHTML = banner + `
      <div class="head">
        <a class="nick" href="user.html?id=${p.author.user_id}">${esc(p.author.nickname)}</a>
        ${p.author.role === "admin" ? '<span class="badge">管理员</span>' : ""}
        ${p.author.pro ? '<span class="badge">VIP</span>' : ""}
        <span>·</span><span>${esc(fmt(p.create_time))}</span>
        ${p.edited ? '<span class="edited" title="作者修改过内容">已编辑</span>' : ""}
        ${p.status !== "published" && !isDeleted ? '<span class="badge hidden">已被隐藏</span>' : ""}
        <span style="flex:1"></span>
        <span class="ops-mine">
        ${mine && !isDeleted ? '<button class="mini" id="edit-post">编辑</button>' : ""}
        ${(mine || isAdmin) && !isDeleted ? '<button class="mini danger" id="del-post">删除帖子</button>' : ""}
        ${(!mine && !isAdmin && !isDeleted) ? '<button class="mini" id="report-post">举报</button>' : ""}
        </span>
      </div>
      <div class="body">${RichText.rich(p.content)}</div>
      ${p.image_url ? `<img src="${esc(p.image_url)}" alt="" loading="lazy" decoding="async">` : ""}
      ${p.reject_reason ? `<div class="reject">审核意见：${esc(p.reject_reason)}</div>` : ""}`;

    // 已删除的帖子不能再评论（后端也会 404），把输入框藏掉别让人白打字
    const form = document.querySelector(".cmt-form");
    if (form) form.hidden = isDeleted;

    const del = $("#del-post");
    if (del) del.addEventListener("click", removePost);
    const rep = $("#report-post");
    if (rep) rep.addEventListener("click", reportPost);
    const ed = $("#edit-post");
    if (ed) ed.addEventListener("click", editPost);
    const rs = $("#restore-post");
    if (rs) rs.addEventListener("click", restorePost);
    const ap = $("#appeal-post");
    if (ap) ap.addEventListener("click", appealPost);
  }

  async function reportPost() {
    const reason = prompt("举报理由（管理员会看到）：");
    if (reason === null) return;
    if (reason.trim().length < 2) return toast("理由太短了，写两句", true);
    if (acting) return;
    acting = true;
    try {
      const r = await api(`/community/posts/${postId}/report`, {
        method: "POST", body: { reason: reason.trim() },
      });
      toast(r.already ? "已经举报过了" : "已举报，谢谢");
    } catch (e) { toast(e.message, true); } finally { acting = false; }
  }

  async function editPost() {
    const cur = state.post ? state.post.content : "";
    const next = prompt("修改帖子内容：", cur);
    if (next === null) return;
    if (!next.trim()) return toast("内容不能为空", true);
    if (next.trim() === cur.trim()) return;
    if (acting) return;
    acting = true;
    try {
      await api(`/community/posts/${postId}`, { method: "PATCH", body: { content: next.trim() } });
      toast("已保存");
      await loadAll();
    } catch (e) {
      if (e.status === 409) {
        toast("帖子已不是可编辑状态，正在刷新…", true);
        setTimeout(() => location.reload(), 900);
        return;
      }
      toast(e.message, true);
    } finally { acting = false; }
  }

  async function editComment(id) {
    const el = document.querySelector(`[data-edit-cmt="${id}"]`);
    const txt = el ? el.closest(".cmt").querySelector(".txt").textContent : "";
    const next = prompt("修改评论：", txt);
    if (next === null) return;
    if (!next.trim()) return toast("内容不能为空", true);
    if (next.trim() === txt.trim()) return;
    if (acting) return;
    acting = true;
    try {
      await api(`/community/comments/${id}`, { method: "PATCH", body: { content: next.trim() } });
      toast("已保存");
      const list = await api(`/community/posts/${postId}/comments`);
      renderComments(list);
    } catch (e) { toast(e.message, true); } finally { acting = false; }
  }

  async function restorePost() {
    if (acting) return;
    acting = true;
    try {
      await api(`/community/posts/${postId}/restore`, { method: "POST" });
      toast("已恢复");
      await loadAll();
    } catch (e) { toast(e.message, true); } finally { acting = false; }
  }

  async function appealPost() {
    const reason = prompt("说明一下为什么要恢复（管理员会看到）：");
    if (reason === null) return;
    if (reason.trim().length < 2) return toast("理由太短了，写两句", true);
    if (acting) return;
    acting = true;
    try {
      await api(`/community/posts/${postId}/appeal`, { method: "POST", body: { reason: reason.trim() } });
      toast("已提交，等管理员处理");
      await loadAll();               // 刷新申诉状态，避免以为没成功又点一次
    } catch (e) { toast(e.message, true); } finally { acting = false; }
  }

  function renderComments(list) {
    if (!list.length) {
      $("#comments").innerHTML = '<div class="empty">还没人评论，沙发留给你</div>';
      return;
    }
    const isAdmin = Auth.role() === "admin";
    $("#comments").innerHTML = list.map((c) => `
      <div class="cmt">
        <div class="who"><a href="user.html?id=${c.author.user_id}">${esc(c.author.nickname)}</a><br>${esc(fmt(c.create_time))}</div>
        <div class="txt">${RichText.rich(c.content)}</div>
        <div class="ops">
          ${c.mine ? `<span data-edit-cmt="${c.comment_id}">编辑</span>` : ""}
          ${(c.mine || isAdmin) ? `<span data-del-cmt="${c.comment_id}">删除</span>` : ""}
        </div>
      </div>`).join("");
  }

  async function loadAll() {
    state.post = await api(`/community/posts/${postId}`);
    renderPost();
    const list = await api(`/community/posts/${postId}/comments`);
    renderComments(list);
  }

  async function send() {
    if (sending) return;
    const v = $("#cmt").value.trim();
    if (!v) return;
    const btn = $("#send");
    sending = true;
    if (btn) btn.disabled = true;
    try {
      const c = await api(`/community/posts/${postId}/comments`, { method: "POST", body: { content: v } });
      $("#cmt").value = "";
      const box = $("#comments");
      if (box.querySelector(".empty")) box.innerHTML = "";
      box.insertAdjacentHTML("beforeend", `
        <div class="cmt">
          <div class="who"><a href="user.html?id=${c.author.user_id}">${esc(c.author.nickname)}</a><br>${esc(fmt(c.create_time))}</div>
          <div class="txt">${esc(c.content)}</div>
          <div class="ops"><span data-edit-cmt="${c.comment_id}">编辑</span>
            <span data-del-cmt="${c.comment_id}">删除</span></div>
        </div>`);
    } catch (e) {
      // 404 = 帖子刚被管理员删了（页面还停在旧状态）。
      // 只弹一句话用户会以为评论失败、继续在旧页面上操作，
      // 直接刷新让页面变成「已删除」的样子最不容易误解。
      if (e.status === 404) {
        toast("这条帖子已被删除，正在刷新…", true);
        setTimeout(() => location.reload(), 900);
        return;
      }
      toast(e.message, true);
    } finally {
      sending = false;
      if (btn) btn.disabled = false;
    }
  }

  async function removePost() {
    if (!confirm("删除这条帖子？评论会一起进回收站。")) return;
    if (acting) return;
    acting = true;
    try {
      await api(`/community/posts/${postId}`, { method: "DELETE" });
      // 详情页删完就空了，回广场继续提供撤销入口
      location.href = `community.html?undo=${postId}`;
    } catch (e) { toast(e.message, true); } finally { acting = false; }
  }

  async function removeComment(id) {
    if (!confirm("删除这条评论？")) return;
    if (acting) return;
    acting = true;
    try {
      await api(`/community/comments/${id}`, { method: "DELETE" });
      loadAll().catch(() => {});
      toast("已移到回收站", false, {
        label: "撤销",
        onClick: async () => {
          try {
            await api(`/community/comments/${id}/restore`, { method: "POST" });
            toast("已恢复");
            loadAll().catch(() => {});
          } catch (e) { toast(e.message, true); }
        },
      });
    } catch (e) { toast(e.message, true); } finally { acting = false; }
  }

  function bind() {
    $("#send").addEventListener("click", send);
    // 中文输入法选字时按回车不该发送
    $("#cmt").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing) send(); });
    $("#comments").addEventListener("click", (e) => {
      const ed = e.target.closest("[data-edit-cmt]");
      if (ed) { e.stopPropagation(); editComment(Number(ed.dataset.editCmt)); return; }
      const t = e.target.closest("[data-del-cmt]");
      if (t) removeComment(Number(t.dataset.delCmt));
    });
  }

  async function start() {
    try { await Auth.probe(); } catch (e) {}
    if (!postId) { $("#post").innerHTML = '<div class="empty">缺少帖子编号</div>'; return; }
    if (Auth.mode() === "demo") {
      $("#post").innerHTML = '<div class="empty">演示模式下没有真实数据</div>';
      return;
    }
    bind();
    try {
      await loadAll();
    } catch (e) {
      $("#post").innerHTML =
        `<div class="empty">${esc(e.message)}<br><br>` +
        `<a href="community.html" style="color:var(--cyan)">← 回广场看看</a></div>`;
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
