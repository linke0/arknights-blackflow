/* ============================================================================
   账号清理  purge.js
   ----------------------------------------------------------------------------
   两次确认才真删：
     ① 扫描 → 勾选 → 点「删除选中」→ prompt 里手打 DELETE
     ② 后端还要求 confirm=DELETE，dry_run 默认 true，任何一步没对上都不会删
   这样即使误点，也不会「一下就清空一批账号」。
   ========================================================================= */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const api = (p, o) => Auth.request(p, o);

  let items = [];              // 最近一次扫描结果
  const picked = new Set();

  function fmt(iso) {
    if (!iso) return "从未登录";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  let timer = null;
  function toast(msg, isErr) {
    const el = $("#toast");
    el.textContent = msg;
    el.className = "toast on" + (isErr ? " err" : "");
    clearTimeout(timer);
    timer = setTimeout(() => { el.className = "toast" + (isErr ? " err" : ""); }, 3200);
  }

  function days() {
    return Math.max(1, Math.min(3650, Number($("#days").value) || 30));
  }

  function render() {
    const tb = $("#rows");
    if (!items.length) {
      tb.innerHTML = '<tr><td colspan="6" class="empty">没有符合条件的账号</td></tr>';
    } else {
      tb.innerHTML = items.map((u) => {
        const on = picked.has(u.user_id) ? "checked" : "";
        return `
          <tr>
            <td><input type="checkbox" class="pick" data-id="${u.user_id}"
                 ${u.deletable ? "" : "disabled title=\"有数据，不可删除\""} ${on}></td>
            <td class="mono">${u.user_id}</td>
            <td>${esc(u.nickname)}</td>
            <td class="mono">${esc(fmt(u.create_time))}</td>
            <td class="mono">${esc(fmt(u.last_login_at))}</td>
            <td>${u.deletable
                  ? '<span class="tag ok">可删除</span>'
                  : `<span class="tag skip">跳过 · ${esc(u.reason)}</span>`}</td>
          </tr>`;
      }).join("");
    }
    const del = items.filter((i) => i.deletable).length;
    $("#s-total").textContent = items.length;
    $("#s-del").textContent = del;
    $("#s-skip").textContent = items.length - del;
    $("#picked").textContent = `已选 ${picked.size} 个`;
  }

  async function scan() {
    try {
      const d = await api(`/admin/users/stale?days=${days()}`);
      items = d.items || [];
      picked.clear();
      $("#check-all").checked = false;
      render();
      toast(`扫描完成：${d.total} 个符合，${d.deletable} 个可删`);
    } catch (e) { toast(e.message, true); }
  }

  async function purge() {
    const ids = [...picked];
    if (!ids.length) { toast("先勾选要删除的账号", true); return; }
    const typed = prompt(
      `将删除 ${ids.length} 个账号，不可恢复。\n` +
      `确认请在下面输入 DELETE（区分大小写）：`);
    if (typed === null) return;
    if (typed !== "DELETE") { toast("输入不匹配，已取消", true); return; }

    try {
      const r = await api("/admin/users/purge-inactive", {
        method: "POST",
        body: { days: days(), user_ids: ids, dry_run: false, confirm: "DELETE" }
      });
      toast(`已删除 ${r.deleted} 个，跳过 ${r.skipped.length} 个`);
      if (r.skipped.length) {
        alert("以下账号被跳过：\n" +
          r.skipped.map((s) => `${s.nickname}（${s.reason}）`).join("\n"));
      }
      await scan();
    } catch (e) { toast(e.message, true); }
  }

  function bind() {
    $("#btn-scan").addEventListener("click", scan);
    $("#btn-purge").addEventListener("click", purge);
    $("#btn-backup").addEventListener("click", makeBackup);

    $("#rows").addEventListener("change", (e) => {
      const box = e.target.closest("input.pick");
      if (!box) return;
      const id = Number(box.dataset.id);
      if (box.checked) picked.add(id); else picked.delete(id);
      $("#picked").textContent = `已选 ${picked.size} 个`;
    });

    $("#check-all").addEventListener("change", (e) => {
      const on = e.target.checked;
      document.querySelectorAll(".pick:not(:disabled)").forEach((c) => {
        c.checked = on;
        const id = Number(c.dataset.id);
        if (on) picked.add(id); else picked.delete(id);
      });
      $("#picked").textContent = `已选 ${picked.size} 个`;
    });
  }

  /* ---------------- 删除前快照 ----------------
     每次破坏性操作前，后端会把整个库 VACUUM INTO 一份到 data/backups/。
     这里只负责展示；恢复是运维动作（停容器、覆盖 blackflow.db），不在页面上做。 */
  const REASON_LABEL = {
    "manual": "手动备份",
    "daily": "每日定时",
    "before-delete-user": "删除用户前",
    "before-batch-delete-users": "批量删用户前",
    "before-purge-users": "批量清理前",
    "before-delete-post": "删除帖子前",
    "before-delete-comment": "删除评论前",
  };

  function sizeof(n) {
    if (!n) return "–";
    return n > 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB";
  }

  async function loadBackups() {
    try {
      const d = await api("/admin/users/backups");
      $("#bk-help").textContent = d.note || "";
      $("#bk-note").textContent = d.items && d.items.length
        ? `共 ${d.items.length} 份 · 自动保留最近 40 份`
        : "还没有快照";
      const tb = $("#bk-rows");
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
      $("#bk-rows").innerHTML =
        `<tr><td colspan="4" class="empty">读取失败：${esc(e.message)}</td></tr>`;
    }
  }

  async function makeBackup() {
    const btn = $("#btn-backup");
    btn.disabled = true;
    btn.textContent = "备份中…";
    try {
      const r = await api("/admin/users/backups", { method: "POST" });
      toast("已生成 " + r.name);
      await loadBackups();
    } catch (e) {
      toast(e.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "立即备份";
    }
  }

  async function start() {
    try { await Auth.probe(); } catch (e) {}
    if (Auth.mode() === "demo") {
      $("#rows").innerHTML = '<tr><td colspan="6" class="empty">演示模式下没有真实账号数据</td></tr>';
      return;
    }
    bind();
    scan().catch(() => {});
    loadBackups();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
