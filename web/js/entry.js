/* ============================================================================
   入场页 #entry —— 首次进站显示一次（版式见 css/entry.css）
   ----------------------------------------------------------------------------
   规则：
   - 看过就记 localStorage[bf_entry_v1]="1"，之后什么都不建、图也不加载
   - 点「进入」/ Enter / Esc 收场（0.55s 淡出 + 放大），随后移除节点
   - 已登录的人访问 login.html 会被页内脚本立刻 replace 走 —— 这种情况不显示，
     否则入场会闪半秒再跳走
   - 页脚「重播开场」清标记后刷新；任何页面加 ?entry=1 强制重看
   - 尘埃粒子用 canvas 自己画（≤64 个），不引库；prefers-reduced-motion 直接不跑
   ========================================================================= */
(function () {
  var KEY = "bf_entry_v1";
  var page = location.pathname.split("/").pop() || "index.html";

  /* 页脚「重播开场」：清掉标记再刷新。这段要在「已看过 return」之前绑好，
     否则看过的访客点它没反应。 */
  var rp = document.getElementById("replayEntry");
  if (rp) rp.addEventListener("click", function (e) {
    e.preventDefault();
    try { localStorage.removeItem(KEY); } catch (_) {}
    location.reload();
  });

  var seen = false;
  try { seen = localStorage.getItem(KEY) === "1"; } catch (e) {}
  var forceEntry = location.search.indexOf("entry=1") >= 0;
  if (seen && !forceEntry) return;

  /* 已登录的人访问 login 会被 skipIfLoggedIn 立刻跳走 —— 这种情况不显示 */
  if (page === "login.html" && window.Auth && Auth.user && Auth.user()
      && !/[?&]force=1(&|$)/.test(location.search)) return;

  var reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

  var el = document.createElement("div");
  el.id = "entry";
  el.innerHTML =
    '<div class="e-bg"></div><div class="e-veil"></div><div class="e-light"></div>' +
    '<canvas id="eDust"></canvas>' +
    '<div class="e-box">' +
      '<img class="e-title" src="assets/entry/title.png" alt="沉沦者的黑流树海">' +
      '<button class="e-enter" id="entryGo" type="button" aria-label="进入">' +
        '<img src="assets/entry/enter.png" alt=""><span>进入</span>' +
      '</button>' +
    '</div>' +
    '<div class="e-foot">非官方同人作品 · 视觉素材版权归上海鹰角网络所有</div>';
  document.body.insertBefore(el, document.body.firstChild);

  function close() {
    try { localStorage.setItem(KEY, "1"); } catch (e) {}
    document.removeEventListener("keydown", onKey);
    el.classList.add("hide");
    setTimeout(function () { if (el.parentNode) el.remove(); }, 650);
  }
  function onKey(e) {
    if (e.key === "Escape" || e.key === "Enter" || e.key === " ") { e.preventDefault(); close(); }
  }
  var go = document.getElementById("entryGo");
  go.addEventListener("click", close);
  go.focus();
  document.addEventListener("keydown", onKey);

  if (reduce) return;

  /* 尘埃粒子：上行、微闪；越多屏幕密度越低，最多 64 个 */
  var cv = document.getElementById("eDust"), cx = cv.getContext("2d");
  var W = 0, H = 0, DPR = 1, ps = [], raf = 0;
  function resize() {
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    W = cv.width = Math.floor(innerWidth * DPR);
    H = cv.height = Math.floor(innerHeight * DPR);
    cv.style.width = innerWidth + "px";
    cv.style.height = innerHeight + "px";
    var n = Math.max(24, Math.min(64, Math.round(innerWidth * innerHeight / 26000)));
    ps = [];
    for (var i = 0; i < n; i++) ps.push({
      x: Math.random(), y: Math.random(), r: Math.random() * 1.5 + .4,
      a: Math.random() * .45 + .12, s: Math.random() * .0005 + .00018,
      t: Math.random() * 6.28, ts: Math.random() * .018 + .004
    });
  }
  function tick() {
    if (!el.isConnected) return;
    cx.clearRect(0, 0, W, H);
    for (var i = 0; i < ps.length; i++) {
      var p = ps[i];
      p.y -= p.s; if (p.y < -.02) { p.y = 1.02; p.x = Math.random(); }
      p.t += p.ts;
      var a = p.a * (.55 + .45 * Math.sin(p.t));
      cx.beginPath();
      cx.arc(p.x * W, p.y * H, p.r * DPR, 0, 6.283);
      cx.fillStyle = "rgba(160,232,222," + a.toFixed(3) + ")";
      cx.fill();
    }
    raf = requestAnimationFrame(tick);
  }
  resize();
  addEventListener("resize", resize);
  document.addEventListener("visibilitychange", function () {
    cancelAnimationFrame(raf);
    if (!document.hidden && el.isConnected) raf = requestAnimationFrame(tick);
  });
  raf = requestAnimationFrame(tick);
})();
