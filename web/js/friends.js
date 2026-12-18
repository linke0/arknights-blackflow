/* ============================================================================
   好友与私聊  friends.js
   ----------------------------------------------------------------------------
   轮询策略：选中好友后每 5 秒拉一次「最后一页消息」，用 message_id 去重后追加。
   为什么不拉增量接口：消息量小（几十条），整页拉最多 50 条，实现简单、不会漏。
   ========================================================================= */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const api = (p, o) => Auth.request(p, o);

  const state = { friends: [], current: null, lastId: 0, timer: null,
                  sending: false, acting: false };   // 发送中 / 其它写操作进行中：防连点重复提交

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function hm(iso) {
    if (!iso) return "";
    const d = new Date(iso), p = (n) => String(n).padStart(2, "0");
    return `${p(d.getHours())}:${p(d.getMinutes())}`;
  }
  let tt = null;
  function toast(msg, err) {
    const el = $("#toast");
    el.textContent = msg;
    el.className = "toast on" + (err ? " err" : "");
    clearTimeout(tt);
    tt = setTimeout(() => { el.className = "toast" + (err ? " err" : ""); }, 2600);
  }

  /* -------- 渲染 -------- */
  function renderFriends() {
    const box = $("#friends");
    if (!state.friends.length) {
      box.innerHTML = '<div class="empty">还没好友，上面输个昵称加一下</div>';
      return;
    }
    box.innerHTML = state.friends.map((f) => `
      <div class="fitem ${state.current === f.user_id ? "on" : ""}" data-uid="${f.user_id}">
        <span class="n">${esc(f.nickname)}</span>
        ${f.unread ? `<span class="dot">${f.unread}</span>` : ""}
        <span class="t">${esc(f.last_message || "")}</span>
      </div>`).join("");
  }

  function renderRequests(d) {
    const rows = [];
    (d.incoming || []).forEach((r) => rows.push(`
      <div class="req"><span class="n">${esc(r.nickname)}</span>
        <button class="mini" data-acc="${r.friendship_id}">接受</button>
        <button class="mini" data-rej="${r.friendship_id}">拒绝</button></div>`));
    (d.outgoing || []).forEach((r) => rows.push(`
      <div class="req"><span class="n">${esc(r.nickname)}</span><span>等待对方处理</span></div>`));
    $("#requests").innerHTML = rows.length ? rows.join("") : '<div class="empty">没有待处理申请</div>';
  }

  function renderMsgs(list) {
    const box = $("#msgs");
    if (!list.length) {
      box.innerHTML = '<div class="empty">还没聊过，先打个招呼</div>';
      return;
    }
    box.innerHTML = list.map((m) => `
      <div class="msg ${m.from_me ? "me" : "other"}">
        ${m.from_me ? `<span class="recall" data-recall="${m.message_id}">撤回</span>` : '<span class="time"></span>'}
        <div class="b">${RichText.rich(m.content)}</div>
        <span class="time">${esc(hm(m.create_time))}</span>
        ${m.from_me ? `<span class="seen ${m.read_at ? "on" : ""}">${m.read_at ? "已读" : "未读"}</span>` : ""}
      </div>`).join("");
    box.scrollTop = box.scrollHeight;
  }

  /* -------- 数据 -------- */
  async function loadSide() {
    const [friends, reqs] = await Promise.all([api("/social/friends"), api("/social/requests")]);
    state.friends = friends;
    renderFriends();
    renderRequests(reqs);
  }

  async function openChat(uid) {
    state.current = uid;
    state.lastId = 0;
    const f = state.friends.find((x) => x.user_id === uid);
    $("#chat-title").textContent = "与 " + (f ? f.nickname : uid) + " 聊天";
    $("#delFriend").hidden = false;
    $("#text").disabled = false;
    $("#send").disabled = false;
    renderFriends();
    const list = await api(`/social/messages/${uid}`);
    state.lastId = list.length ? list[list.length - 1].message_id : 0;
    renderMsgs(list);
    await api(`/social/messages/${uid}/read`, { method: "POST", body: {} }).catch(() => {});
    state.friends = state.friends.map((x) => (x.user_id === uid ? { ...x, unread: 0 } : x));
    renderFriends();
    // 手机上列表与聊天是上下堆叠的，点完好友得把聊天区滚进视野，
    // 否则用户会以为「点了没反应」（其实聊天区在屏幕下方老远）。
    if (window.innerWidth <= 820) {
      const chat = document.querySelector(".chat");
      if (chat) chat.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    startPolling();
  }

  function startPolling() {
    stopPolling();
    state.timer = setInterval(async () => {
      if (!state.current) return;
      try {
        const list = await api(`/social/messages/${state.current}`);
        const last = list.length ? list[list.length - 1].message_id : 0;
        if (last > state.lastId) {
          state.lastId = last;
          renderMsgs(list);
          await api(`/social/messages/${state.current}/read`, { method: "POST", body: {} });
          await loadSide();
        } else {
          // 顺手刷新未读角标 + 已读回执（对方读了你的消息时，「未读」要变「已读」）
          renderMsgs(list);
          loadSide().catch(() => {});
        }
      } catch (e) { /* 轮询失败静默重试 */ }
    }, 5000);
  }
  function stopPolling() { if (state.timer) { clearInterval(state.timer); state.timer = null; } }

  async function removeFriend() {
    if (!state.current) return;
    const f = state.friends.find((x) => x.user_id === state.current);
    if (!f) return;
    if (!confirm(`删除好友「${f.nickname}」？\n删除后双方不能再私聊，需要重新发送好友申请。`)) return;
    if (state.acting) return;
    state.acting = true;
    try {
      await api(`/social/friends/${f.friendship_id}`, { method: "DELETE" });
      toast("已删除好友");
      stopPolling();
      state.current = null;
      state.lastId = 0;
      $("#chat-title").textContent = "选一个好友开始聊天";
      $("#delFriend").hidden = true;
      $("#delFriend").dataset.fid = "";
      $("#msgs").innerHTML = '<div class="empty">消息会显示在这里</div>';
      $("#text").value = "";
      $("#text").disabled = true;
      $("#send").disabled = true;
      await loadSide();
    } catch (e) { toast(e.message, true); } finally { state.acting = false; }
  }

  async function send() {
    if (state.sending) return;
    const v = $("#text").value.trim();
    if (!v || !state.current) return;
    state.sending = true;
    $("#send").disabled = true;
    try {
      await api(`/social/messages/${state.current}`, { method: "POST", body: { content: v } });
      $("#text").value = "";
      const list = await api(`/social/messages/${state.current}`);
      state.lastId = list.length ? list[list.length - 1].message_id : 0;
      renderMsgs(list);
      loadSide().catch(() => {});
    } catch (e) { toast(e.message, true); } finally {
      state.sending = false;
      if (state.current) $("#send").disabled = false;
    }
  }

  async function addFriend() {
    if (state.acting) return;
    const nick = $("#nick").value.trim();
    if (!nick) return;
    state.acting = true;
    const btn = $("#add");
    if (btn) btn.disabled = true;
    try {
      await api("/social/requests", { method: "POST", body: { nickname: nick } });
      $("#nick").value = "";
      toast("申请已发送");
      loadSide();
    } catch (e) { toast(e.message, true); } finally {
      state.acting = false;
      if (btn) btn.disabled = false;
    }
  }

  function bind() {
    $("#friends").addEventListener("click", (e) => {
      const it = e.target.closest("[data-uid]");
      if (it) openChat(Number(it.dataset.uid)).catch((x) => toast(x.message, true));
    });
    $("#requests").addEventListener("click", async (e) => {
      const acc = e.target.closest("[data-acc]");
      const rej = e.target.closest("[data-rej]");
      if (!acc && !rej) return;
      if (state.acting) return;
      state.acting = true;
      const btn = acc || rej;
      btn.disabled = true;
      try {
        if (acc) { await api(`/social/requests/${acc.dataset.acc}/accept`, { method: "POST", body: {} }); toast("已接受"); }
        if (rej) { await api(`/social/requests/${rej.dataset.rej}/reject`, { method: "POST", body: {} }); toast("已拒绝"); }
        loadSide();
      } catch (err) { toast(err.message, true); } finally {
        state.acting = false;
        btn.disabled = false;
      }
    });
    $("#add").addEventListener("click", addFriend);
    $("#delFriend").addEventListener("click", removeFriend);
    $("#nick").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing) addFriend(); });
    // 撤回：委托到消息容器，只有自己发的消息才带 [data-recall]
    $("#msgs").addEventListener("click", async (e) => {
      const b = e.target.closest("[data-recall]");
      if (!b) return;
      if (!confirm("撤回这条消息？双方都会看不到。")) return;
      if (state.acting) return;
      state.acting = true;
      try {
        await api(`/social/messages/${b.dataset.recall}`, { method: "DELETE" });
        b.closest(".msg").remove();
        if (!$("#msgs").querySelector(".msg")) {
          $("#msgs").innerHTML = '<div class="empty">还没聊过，先打个招呼</div>';
        }
      } catch (err) { toast(err.message, true); } finally { state.acting = false; }
    });

    $("#send").addEventListener("click", send);
        // 中文输入法选字时按回车不该发送：加 isComposing 判断
    $("#text").addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.isComposing) send();
    });
  }

  async function start() {
    try { await Auth.probe(); } catch (e) {}
    if (Auth.mode() === "demo") {
      $("#friends").innerHTML = '<div class="empty">演示模式下没有真实好友数据</div>';
      return;
    }
    bind();
    await loadSide().catch((e) => toast(e.message, true));
    // 从个人主页点「私聊」会带 ?to=<uid>，直接打开对话
    const to = Number(new URLSearchParams(location.search).get("to")) || 0;
    if (to) {
      if (state.friends.some((f) => f.user_id === to)) openChat(to).catch(() => {});
      else toast("你们还不是好友，先发个申请", true);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
