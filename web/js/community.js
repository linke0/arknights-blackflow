/* ============================================================================
   广场  community.js
   ----------------------------------------------------------------------------
   发帖前把图片压到宽 ≤1600 且 JPEG 0.82：一张手机原图 4-8MB，压完通常 200-400KB，
   服务器存得下、别人也加载得快。压缩在 canvas 里做，不依赖任何库。
   ========================================================================= */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const api = (p, o) => Auth.request(p, o);

  const state = { offset: 0, limit: 10, total: 0, items: [], image: null, busy: false };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function fmt(iso) {
    if (!iso) return "";
    const d = new Date(iso), p = (n) => String(n).padStart(2, "0");
    const diff = (Date.now() - d.getTime()) / 1000;
    if (diff < 60) return "刚刚";
    if (diff < 3600) return Math.floor(diff / 60) + " 分钟前";
    if (diff < 86400) return Math.floor(diff / 3600) + " 小时前";
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }
  let tt = null;
  /* action = {label, onClick} 时显示一个可点的「撤销」，停留 7 秒；
     普通提示 2.6 秒自动消失。用 innerHTML 重建，避免上一条的按钮残留。 */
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

  /* -------- 图片压缩 -------- */
  function compress(file, maxW) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      const url = URL.createObjectURL(file);
      img.onload = () => {
        const scale = Math.min(1, (maxW || 1600) / img.width);
        const w = Math.round(img.width * scale), h = Math.round(img.height * scale);
        const cv = document.createElement("canvas");
        cv.width = w; cv.height = h;
        cv.getContext("2d").drawImage(img, 0, 0, w, h);
        URL.revokeObjectURL(url);
        resolve({ data: cv.toDataURL("image/jpeg", 0.82), w, h });
      };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("这张图片读不出来")); };
      img.src = url;
    });
  }

  /* -------- 渲染 -------- */
  function render(append) {
    const box = $("#feed");
    if (!state.items.length) {
      box.innerHTML = '<div class="empty">还没人发帖，来占个楼</div>';
      $("#more").hidden = true;
      return;
    }
    const html = state.items.map((p) => {
      // 刚删掉的帖子留在原位，变成灰卡 + 恢复按钮：不另开回收站，也不让人找不到
      if (p._deleted) {
        return `
      <div class="card is-deleted">
        <div class="head">
          <a class="nick" href="user.html?id=${p.author.user_id}">${esc(p.author.nickname)}</a>
          <span class="badge dead">已删除</span>
          <span>·</span><span>${esc(fmt(p.create_time))}</span>
        </div>
        <div class="body">${RichText.rich(p.content)}</div>
        <div class="foot">
          <span style="color:var(--faint)">别人已经看不到这条了</span>
          <span style="flex:1"></span>
          <button class="mini ok" data-restore="${p.post_id}">恢复</button>
        </div>
      </div>`;
      }
      return `
      <div class="card">
        <div class="head">
          <a class="nick" href="user.html?id=${p.author.user_id}">${esc(p.author.nickname)}</a>
          ${p.author.role === "admin" ? '<span class="badge">管理员</span>' : ""}
          ${p.author.pro ? '<span class="badge">VIP</span>' : ""}
          <span>·</span><span>${esc(fmt(p.create_time))}</span>
          ${p.status !== "published" ? '<span class="badge hidden">已被隐藏</span>' : ""}
        </div>
        <div class="body" data-open="${p.post_id}">${RichText.rich(p.content)}</div>
        ${p.image_url ? `<img class="shot" src="${esc(p.thumb_url || p.image_url)}" data-open="${p.post_id}" loading="lazy" decoding="async">` : ""}
        <div class="foot">
          <span>评论 ${p.comment_count} 条</span>
          <a href="post.html?id=${p.post_id}" style="color:var(--cyan)">查看 / 评论 →</a>
          <span style="flex:1"></span>
          ${p.mine ? `<button class="mini danger" data-del="${p.post_id}">删除</button>`
                   : `<button class="mini" data-report="${p.post_id}">举报</button>`}
        </div>
      </div>`;
    }).join("");
    box.innerHTML = append ? box.innerHTML + html : html;
    $("#more").hidden = state.items.length >= state.total;
  }

  async function load(reset) {
    if (reset) { state.offset = 0; state.items = []; }
    const d = await api(`/community/posts?limit=${state.limit}&offset=${state.offset}`);
    state.total = d.total;
    state.items = reset ? d.items : state.items.concat(d.items);
    state.offset += d.items.length;
    render(!reset);
  }

  async function publish() {
    if (state.busy) return;
    const content = $("#content").value.trim();
    if (!content) { toast("写点什么再发", true); return; }
    state.busy = true;
    $("#publish").textContent = "发布中…";
    try {
      const body = { content };
      if (state.image) body.image = state.image;
      const p = await api("/community/posts", { method: "POST", body });
      toast("已发布");
      $("#content").value = "";
      clearImage();
      state.items.unshift(p);
      state.total += 1;
      render(false);
      $("#compose").hidden = true;      // 发完收起来，回到看帖状态
    } catch (e) {
      toast(e.message, true);
    } finally {
      state.busy = false;
      $("#publish").textContent = "发布";
    }
  }

  function clearImage() {
    state.image = null;
    $("#preview").style.display = "none";
    $("#preview").src = "";
    $("#clear-img").hidden = true;
    $("#file").value = "";
  }

  async function del(id) {
    if (!confirm("删除这条帖子？删错了可以马上点「恢复」。")) return;
    if (state.busy) return;
    state.busy = true;
    try {
      await api(`/community/posts/${id}`, { method: "DELETE" });
      // 不把它从列表里拿掉，而是原地变成「已删除」的灰卡，
      // 这样"我误删了"这件事一眼可见，恢复也只有一个按钮的距离。
      const it = state.items.find((x) => x.post_id === id);
      if (it) it._deleted = true;
      state.total = Math.max(0, state.total - 1);   // 列表里留灰卡，但总数要跟着减，否则「加载更多」提前消失
      render(false);
      toast("已删除", false, {
        label: "撤销",
        onClick: () => restore(id),
      });
    } catch (e) { toast(e.message, true); } finally { state.busy = false; }
  }

  async function report(id) {
    const reason = prompt("举报理由（管理员会看到）：");
    if (reason === null) return;
    if (reason.trim().length < 2) return toast("理由太短了，写两句", true);
    if (state.busy) return;
    state.busy = true;
    try {
      const r = await api(`/community/posts/${id}/report`, {
        method: "POST", body: { reason: reason.trim() },
      });
      toast(r.already ? "已经举报过了，等管理员处理" : "已举报，谢谢");
    } catch (e) { toast(e.message, true); } finally { state.busy = false; }
  }

  async function restore(id) {
    if (state.busy) return;
    state.busy = true;
    try {
      await api(`/community/posts/${id}/restore`, { method: "POST" });
      const it = state.items.find((x) => x.post_id === id);
      if (it) delete it._deleted;
      render(false);
      toast("已恢复");
    } catch (e) { toast(e.message, true); } finally { state.busy = false; }
  }

  function bind() {
    $("#open-compose").addEventListener("click", () => {
      const box = $("#compose");
      box.hidden = false;
      $("#content").focus();
    });
    $("#cancel-compose").addEventListener("click", () => {
      $("#compose").hidden = true;
      $("#content").value = "";
      clearImage();
    });
    $("#publish").addEventListener("click", publish);

    // 灰卡上的「恢复」/ 正常卡片上的「举报」
    $("#feed").addEventListener("click", (e) => {
      const r = e.target.closest("[data-restore]");
      if (r) { e.stopPropagation(); restore(Number(r.dataset.restore)); return; }
      const rep = e.target.closest("[data-report]");
      if (rep) { e.stopPropagation(); report(Number(rep.dataset.report)); }
    });
    $("#more").addEventListener("click", () => load(false).catch((e) => toast(e.message, true)));

    $("#file").addEventListener("change", async (e) => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      if (f.size > 12 * 1024 * 1024) { toast("图片超过 12MB，先裁一下", true); return; }
      try {
        const r = await compress(f, 1600);
        state.image = r.data;
        $("#preview").src = r.data;
        $("#preview").style.display = "block";
        $("#clear-img").hidden = false;
        const kb = Math.round(r.data.length * 0.75 / 1024);
        $("#hint").textContent = `已压缩：${r.w}×${r.h}，约 ${kb}KB`;
      } catch (err) { toast(err.message, true); }
    });
    $("#clear-img").addEventListener("click", clearImage);

    $("#feed").addEventListener("click", (e) => {
      const open = e.target.closest("[data-open]");
      if (open) { location.href = "post.html?id=" + open.dataset.open; return; }
      const delBtn = e.target.closest("[data-del]");
      if (delBtn) del(Number(delBtn.dataset.del));
    });
  }

  async function start() {
    try { await Auth.probe(); } catch (e) {}
    if (Auth.mode() === "demo") {
      $("#feed").innerHTML = '<div class="empty">演示模式下没有真实数据，请用后端模式打开</div>';
      return;
    }
    bind();
    load(true).catch((e) => toast(e.message, true));
    offerUndo();
  }

  /* 从详情页删帖后会跳回这里并带上 ?undo=<id>：
     在广场页继续给 7 秒撤销机会，避免「跳走了就没法撤回」。 */
  function offerUndo() {
    const id = new URLSearchParams(location.search).get("undo");
    if (!id) return;
    history.replaceState(null, "", location.pathname);
    toast("已移到回收站", false, {
      label: "撤销",
      onClick: async () => {
        try {
          await api(`/community/posts/${id}/restore`, { method: "POST" });
          toast("已恢复");
          await load(true);
        } catch (e) { toast(e.message, true); }
      },
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
