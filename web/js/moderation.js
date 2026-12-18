/* ============================================================================
   内容管理  moderation.js（仅 admin）
   ----------------------------------------------------------------------------
   操作后统一 refresh：不乐观更新，避免「界面说隐藏了但后端没成」。
   驳回必须填理由（后端只存 255 字，前端限制一致）。
   ========================================================================= */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const api = (p, o) => Auth.request(p, o);

  const state = { q: "", status: "", limit: 30, offset: 0, total: 0, items: [], acting: false };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function fmt(iso) {
    if (!iso) return "";
    const d = new Date(iso), p = (n) => String(n).padStart(2, "0");
    return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }
  let tt = null;
  function toast(msg, err) {
    const el = $("#toast");
    el.textContent = msg;
    el.className = "toast on" + (err ? " err" : "");
    clearTimeout(tt);
    tt = setTimeout(() => { el.className = "toast" + (err ? " err" : ""); }, 2600);
  }

  const STATUS_TAG = {
    published: ['pub', '已发布'],
    hidden: ['hid', '已隐藏'],
    rejected: ['rej', '已驳回'],
    deleted: ['rej', '已删除'],
  };

  async function loadStats() {
    try {
      const s = await api("/admin/social/summary");
      $("#s-posts").textContent = s.posts;
      $("#s-pub").textContent = s.published;
      $("#s-hid").textContent = s.hidden;
      $("#s-rej").textContent = s.rejected;
      $("#s-cmt").textContent = s.comments;
      $("#s-mute").textContent = s.muted_users;
      $("#s-del").textContent = s.deleted ?? 0;
      $("#s-appeal").textContent = s.appeals ?? 0;
    } catch (e) { /* 统计失败不挡列表 */ }
  }

  /* ---------------- 举报 ---------------- */
  async function loadReports() {
    try {
      const d = await api("/admin/social/reports");
      const box = $("#report-box");
      if (!d.items || !d.items.length) { box.hidden = true; return; }
      box.hidden = false;
      $("#rp-total").textContent = `${d.total} 条帖子`;
      $("#rp-list").innerHTML = d.items.map((p) => `
        <div class="ap">
          ${p.image_url ? `<img class="thumb" src="${esc(p.image_url)}" alt="" loading="lazy" decoding="async">` : ""}
          <div class="body">
            <div class="txt">${esc(p.content)}</div>
            <div class="why">${p.count} 人举报 · ${esc(p.reasons.join("；"))}</div>
          </div>
          <div class="acts">
            <button class="mini" data-rp="hide" data-id="${p.post_id}">隐藏</button>
            <button class="mini danger" data-rp="delete" data-id="${p.post_id}">删除</button>
            <button class="mini" data-rp="ignore" data-id="${p.post_id}">忽略</button>
          </div>
        </div>`).join("");
    } catch (e) { /* 举报区失败不影响主表 */ }
  }

  async function resolveReport(postId, action) {
    const label = { hide: "隐藏", delete: "删除", ignore: "忽略" }[action] || action;
    if (state.acting) return;
    if (!confirm(`确定${label}这条帖子？`)) return;
    state.acting = true;
    try {
      await api(`/admin/social/reports/${postId}/resolve`, {
        method: "POST", body: { action },
      });
      toast(`已${label}`);
      await Promise.all([loadReports(), loadStats(), loadList()]);
    } catch (e) { toast(e.message, true); } finally { state.acting = false; }
  }

  /* ---------------- 申诉 ---------------- */
  async function loadAppeals() {
    try {
      const d = await api("/admin/social/appeals");
      const box = $("#appeal-box");
      if (!d.items || !d.items.length) {
        box.hidden = true;
        return;
      }
      box.hidden = false;
      $("#ap-total").textContent = `${d.total} 条`;
      $("#ap-list").innerHTML = d.items.map((p) => `
        <div class="ap">
          ${p.image_url ? `<img class="thumb" src="${esc(p.image_url)}" alt="" loading="lazy" decoding="async">` : ""}
          <div class="body">
            <div class="txt">${esc(p.content)}</div>
            <div class="why">${esc(p.author.nickname)}：${esc(p.appeal_reason || "（没写理由）")}
              <span style="color:var(--faint)"> · ${esc(fmt(p.appeal_time))}</span></div>
          </div>
          <div class="acts">
            <button class="mini ok" data-ap="ok" data-id="${p.post_id}">恢复帖子</button>
            <button class="mini danger" data-ap="no" data-id="${p.post_id}">驳回</button>
          </div>
        </div>`).join("");
    } catch (e) { /* 申诉区失败不影响主表 */ }
  }

  async function resolveAppeal(id, approve) {
    if (state.acting) return;
    let note = "";
    if (!approve) {
      note = prompt("驳回理由（作者看不到具体文字，只会看到状态；可留空）") || "";
    }
    state.acting = true;
    try {
      await api(`/admin/social/appeals/${id}/resolve`, {
        method: "POST", body: { approve, note: note || null },
      });
      toast(approve ? "已恢复帖子" : "已驳回申诉");
      await Promise.all([loadAppeals(), loadStats(), loadList()]);
    } catch (e) { toast(e.message, true); } finally { state.acting = false; }
  }

  async function loadList() {
    const qs = new URLSearchParams({ q: state.q, status: state.status,
                                    limit: state.limit, offset: state.offset });
    const d = await api("/admin/social/posts?" + qs);
    state.total = d.total;
    state.items = d.items;
    render();
  }

  function render() {
    const tb = $("#rows");
    if (!state.items.length) {
      tb.innerHTML = '<tr><td colspan="7" class="empty">没有符合条件的帖子</td></tr>';
      return;
    }
    tb.innerHTML = state.items.map((p) => {
      const [cls, label] = STATUS_TAG[p.status] || ["", p.status];
      // 已删除的帖子不给「隐藏/驳回/删除」这些在架操作，只给「恢复」
      const acts = p.status === "deleted"
        ? `<div class="row-act">
             <button class="mini ok" data-act="restore" data-id="${p.post_id}">恢复</button>
           </div>`
        : `<div class="row-act">
             ${p.status !== "published" ? `<button class="mini" data-act="published" data-id="${p.post_id}">通过</button>` : ""}
             ${p.status !== "hidden" ? `<button class="mini" data-act="hidden" data-id="${p.post_id}">隐藏</button>` : ""}
             ${p.status !== "rejected" ? `<button class="mini" data-act="rejected" data-id="${p.post_id}">驳回</button>` : ""}
             <button class="mini danger" data-act="delete" data-id="${p.post_id}">删除</button>
           </div>`;
      return `
      <tr>
        <td class="mono">${p.post_id}</td>
        <td>
          <div class="cellflex">
            ${p.image_url ? `<img class="thumb" src="${esc(p.image_url)}" alt="" loading="lazy" decoding="async">` : ""}
            <a class="txt2" href="post.html?id=${p.post_id}" target="_blank">${esc(p.content)}</a>
          </div>
        </td>
        <td>${esc(p.author.nickname)}</td>
        <td class="mono">${esc(fmt(p.create_time))}</td>
        <td><span class="tag ${cls}">${label}</span></td>
        <td class="mono"><button class="mini" data-cmt="${p.post_id}"
              title="查看/管理这条帖子的全部评论（含已删除）">${p.comment_count}</button></td>
        <td>${acts}</td>
      </tr>`;
    }).join("");
  }

  async function setStatus(id, status) {
    if (state.acting) return;
    let reason = null;
    if (status === "rejected") {
      reason = prompt("驳回理由（会显示给作者，最多 255 字）：", "内容与本广场无关");
      if (reason === null) return;
      reason = reason.slice(0, 255);
    }
    state.acting = true;
    try {
      await api(`/admin/social/posts/${id}/status`, { method: "POST", body: { status, reason } });
      toast("已" + { published: "恢复", hidden: "隐藏", rejected: "驳回" }[status]);
      refresh();
    } catch (e) { toast(e.message, true); } finally { state.acting = false; }
  }

  async function del(id) {
    if (state.acting) return;
    if (!confirm("删除这条帖子？评论会一起删除，之后还能恢复。")) return;
    state.acting = true;
    try {
      const r = await api(`/admin/social/posts/${id}`, { method: "DELETE" });
      toast(`已删除（连带 ${r.removed_comments} 条评论），可在「已删除」筛选里恢复`);
      refresh();
    } catch (e) { toast(e.message, true); } finally { state.acting = false; }
  }

  async function restorePost(id) {
    if (state.acting) return;
    state.acting = true;
    try {
      await api(`/community/posts/${id}/restore`, { method: "POST" });
      toast("已恢复到广场");
      refresh();
    } catch (e) { toast(e.message, true); } finally { state.acting = false; }
  }

  async function muteUser(nickname, days, unmute) {
    if (!nickname) { toast("先填昵称", true); return; }
    if (state.acting) return;
    state.acting = true;
    try {
      const d = await api(`/admin/users?q=${encodeURIComponent(nickname)}&limit=5`);
      const u = d.items.find((x) => x.nickname === nickname) || d.items[0];
      if (!u) { toast("没找到这个用户", true); return; }
      if (unmute) {
        await api(`/admin/social/users/${u.user_id}/mute`, { method: "DELETE" });
        toast(`已解除 ${u.nickname} 的禁言`);
      } else {
        const r = await api(`/admin/social/users/${u.user_id}/mute`, {
          method: "POST", body: { days, reason: "管理台操作" }
        });
        toast(`${u.nickname} 禁言至 ${(r.muted_until || "").slice(0, 16).replace("T", " ")}（UTC）`);
      }
      refresh();
    } catch (e) { toast(e.message, true); } finally { state.acting = false; }
  }

  /* ---------------- 评论管理（弹窗） ---------------- */
  let cPost = 0;
  async function openComments(postId) {
    cPost = postId;
    const box = $("#cmodal");
    box.hidden = false;
    $("#cmodal-title").textContent = "帖子 #" + postId + " 的评论";
    $("#cmodal-sub").textContent = "";
    $("#cmodal-list").innerHTML = '<div class="empty">加载中…</div>';
    try {
      const list = await api(`/admin/social/posts/${postId}/comments`);
      $("#cmodal-sub").textContent = `共 ${list.length} 条`;
      if (!list.length) {
        $("#cmodal-list").innerHTML = '<div class="empty">这条帖子还没有评论</div>';
        return;
      }
      $("#cmodal-list").innerHTML = list.map((c) => `
        <div style="padding:9px 0;border-top:1px solid var(--line)">
          <div style="display:flex;gap:8px;align-items:center;font-size:11.5px;color:var(--faint);margin-bottom:4px">
            <b style="color:var(--dim);font-weight:500">${esc(c.author.nickname)}</b>
            <span>#${c.comment_id}</span>
            <span>${esc(fmt(c.create_time))}</span>
            ${c.deleted ? '<span class="tag rej">已删除</span>' : ''}
            <span style="flex:1"></span>
            ${c.deleted
              ? `<button class="mini ok" data-cmt-restore="${c.comment_id}">恢复</button>`
              : `<button class="mini danger" data-cmt-del="${c.comment_id}">删除</button>`}
          </div>
          <div style="font-size:13px;line-height:1.65;color:${c.deleted ? "var(--faint)" : "var(--fg)"};
               white-space:pre-wrap;word-break:break-word">${esc(c.content)}</div>
        </div>`).join("");
    } catch (e) {
      $("#cmodal-list").innerHTML = `<div class="empty" style="color:#E8A0A0">${esc(e.message)}</div>`;
    }
  }
  function closeComments() { $("#cmodal").hidden = true; cPost = 0; }

  async function handleCommentAction(act, id) {
    if (state.acting) return;
    if (act === "del" && !confirm("删除这条评论？会从评论数里扣掉，可在本弹窗里恢复。")) return;
    state.acting = true;
    try {
      if (act === "del") {
        await api(`/admin/social/comments/${id}`, { method: "DELETE" });
        toast("评论已删除");
      } else {
        await api(`/community/comments/${id}/restore`, { method: "POST", body: {} });
        toast("评论已恢复");
      }
      await Promise.all([refresh(), cPost ? openComments(cPost) : Promise.resolve()]);
    } catch (e) { toast(e.message, true); } finally { state.acting = false; }
  }

  function bind() {
    $("#rows").addEventListener("click", (e) => {
      const cb = e.target.closest("[data-cmt]");
      if (cb) { openComments(Number(cb.dataset.cmt)); return; }
      const b = e.target.closest("[data-act]");
      if (!b) return;
      const id = Number(b.dataset.id);
      if (b.dataset.act === "delete") del(id);
      else if (b.dataset.act === "restore") restorePost(id);
      else setStatus(id, b.dataset.act);
    });

    // 举报区
    $("#rp-list").addEventListener("click", (e) => {
      const b = e.target.closest("[data-rp]");
      if (!b) return;
      resolveReport(Number(b.dataset.id), b.dataset.rp);
    });

    // 申诉区：同意 / 驳回
    $("#ap-list").addEventListener("click", (e) => {
      const b = e.target.closest("[data-ap]");
      if (!b) return;
      resolveAppeal(Number(b.dataset.id), b.dataset.ap === "ok");
    });

    let t = null;
    $("#q").addEventListener("input", (e) => {
      clearTimeout(t);
      const v = e.target.value;
      t = setTimeout(() => { state.q = v; state.offset = 0; loadList().catch((x) => toast(x.message, true)); }, 250);
    });
    $("#f-status").addEventListener("change", (e) => { state.status = e.target.value; state.offset = 0; loadList(); });
    $("#reload").addEventListener("click", () => refresh().then(() => toast("已刷新")));

    $("#purge-trashed").addEventListener("click", async () => {
      if (state.acting) return;
      if (!confirm("把「删除超过 30 天」的帖子和评论真正删掉？\n\n这些内容已经不显示了，删除后无法恢复（包括图片文件）。")) return;
      state.acting = true;
      try {
        const r = await api("/admin/social/purge-trashed?days=30", { method: "POST" });
        toast(`已清理 ${r.posts} 帖 / ${r.comments} 评论` + (r.files ? ` / ${r.files} 张图` : ""));
        refresh();
      } catch (e) { toast(e.message, true); } finally { state.acting = false; }
    });

    // 评论弹窗
    $("#cmodal-close").addEventListener("click", closeComments);
    $("#cmodal").addEventListener("click", (e) => { if (e.target.id === "cmodal") closeComments(); });
    $("#cmodal-list").addEventListener("click", (e) => {
      const d = e.target.closest("[data-cmt-del]");
      const r = e.target.closest("[data-cmt-restore]");
      if (d) handleCommentAction("del", Number(d.dataset.cmtDel));
      else if (r) handleCommentAction("restore", Number(r.dataset.cmtRestore));
    });

    $("#do-mute").addEventListener("click", () => {
      muteUser($("#mute-nick").value.trim(), Number($("#mute-days").value) || 1, false);
    });
    $("#do-unmute").addEventListener("click", () => {
      muteUser($("#mute-nick").value.trim(), 0, true);
    });
  }

  async function refresh() {
    await Promise.all([loadStats(), loadList(), loadAppeals(), loadReports()]);
  }

  async function start() {
    try { await Auth.probe(); } catch (e) {}
    if (Auth.mode() === "demo") {
      $("#rows").innerHTML = '<tr><td colspan="7" class="empty">演示模式下没有真实数据</td></tr>';
      return;
    }
    // 「清理已删除」是不可逆的物理删除，只有超管能做；
    // 普通管理员即使拿到按钮也会被后端 403，不如直接不显示。
    if (!Auth.isSuper()) {
      const p = $("#purge-trashed");
      if (p) p.remove();
    }
    bind();
    refresh().catch((e) => toast(e.message, true));
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
