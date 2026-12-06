/* desk.js — load multi-agent desk opinions into the floor panel */
(function () {
  function isEN() {
    if (window.LANG === "en") return true;
    if (window.LANG === "fa") return false;
    var lang = (document.documentElement.lang || "").toLowerCase();
    if (lang.indexOf("en") === 0) return true;
    if (location.pathname.indexOf("/en") === 0) return true;
    return false;
  }
  function activeSym() {
    var btn = document.querySelector("#fl-coins button[aria-pressed='true']");
    return (btn && btn.dataset.s) || "BTC";
  }
  function render(data) {
    var box = document.getElementById("desk-agents");
    if (!box || !data || !data.agents) return;
    var EN = isEN();
    box.innerHTML = "";
    // Top bias pill
    var pillWrap = document.createElement("div");
    pillWrap.style.cssText = "grid-column:1/-1;display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;";
    var pill = document.createElement("span");
    var pclass = (data.agents.find(function(a){return a.id==="chief";}) || {}).pill || "flat";
    pill.className = "fl-bias-pill " + pclass;
    var chief = data.agents.find(function(a){return a.id==="chief";}) || {};
    pill.textContent = EN ? (chief.en || "").split("·")[0] : (chief.fa || "").split("·")[0];
    var tf = document.createElement("span");
    tf.className = "fl-tf";
    tf.textContent = EN ? (data.tf_label_en || "1h") : (data.tf_label_fa || "۱ ساعت");
    pillWrap.appendChild(pill);
    pillWrap.appendChild(tf);
    box.appendChild(pillWrap);
    data.agents.forEach(function (a) {
      var card = document.createElement("div");
      card.style.cssText = "background:#111827;border-radius:10px;padding:10px 12px;border-left:4px solid " + (a.color || "#64748b") + ";";
      var name = document.createElement("div");
      name.style.cssText = "font-weight:700;font-size:13px;color:" + (a.color || "#e2e8f0") + ";margin-bottom:4px;";
      name.textContent = a.name;
      var txt = document.createElement("div");
      txt.style.cssText = "font-size:12.5px;line-height:1.45;color:#e2e8f0;white-space:pre-wrap;";
      txt.textContent = EN ? (a.en || a.fa) : (a.fa || a.en);
      card.appendChild(name);
      card.appendChild(txt);
      box.appendChild(card);
    });
  }
  var LAB = ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "AVAX", "LINK", "TON"];
  // The same desk bots, upgraded with the AI Trading Room skills: scan, research + thesis, bull vs bear,
  // risk check, backtest, shared-brain summary. Falls back to the classic desk if the room is unavailable.
  function renderLab(d) {
    var box = document.getElementById("desk-agents");
    if (!box) return false;
    var EN = isEN();
    function t(fa, en) { return EN ? (en || fa) : (fa || en); }
    var th = d.analyst.thesis, bt = d.backtest.best, rk = d.risk, sc = d.scanner, db = d.debate;
    var okN = sc.checks.filter(function (c) { return c.ok; }).length;
    var cards = [
      ["01", t("اسکنر بازار", "Market scanner"), "#3b82f6",
        (sc.setup ? t("✓ ستاپ معاملاتی پیدا شد", "✓ Trade setup found") : t("… هنوز ستاپ کامل نیست", "… No complete setup yet")) + " · " + okN + "/4"],
      ["02", t("تحلیلگر بنیادی", "Fundamental analyst"), "#f59e0b",
        (th.dir === "long" ? "▲ " : "▼ ") + t(th.fa_dir, th.en_dir) + "\n" + t("ورود: ", "Entry: ") + t(th.entry_fa, th.entry_en)],
      ["03", t("تحلیلگر خوش‌بین", "Bull analyst"), "#22c55e", "↗ " + (t(db.bull, db.bull_en) || [])[0]],
      ["04", t("تحلیلگر بدبین", "Bear analyst"), "#ef4444", "↘ " + (t(db.bear, db.bear_en) || [])[0]],
      ["05", t("مدیر ریسک", "Risk manager"), rk.approved ? "#22c55e" : "#ef4444",
        (rk.approved ? t("✓ تأیید شد", "✓ Approved") : t("⊘ رد شد: معامله متوقف شد", "⊘ Rejected: trade stopped")) + " · " + t("فاصلهٔ استاپ ", "stop ") + rk.stop_pct + "%"],
      ["06", t("بک‌تستر", "Backtester"), "#a855f7",
        t("بک‌تست " + d.years + " سال: ", d.years + "-year backtest: ") + t("برد ", "win ") + bt.win_rate + "% · " + t("بازده ", "return ") + (bt.ret > 0 ? "+" : "") + bt.ret + "% · " + t("افت ", "drawdown ") + "-" + bt.mdd + "%"],
      ["✺", t("مغز مشترک", "Shared brain"), "#22d3ee", t(d.chief.fa, d.chief.en)]
    ];
    box.innerHTML = "";
    cards.forEach(function (c) {
      var card = document.createElement("div");
      card.style.cssText = "background:#111827;border-radius:10px;padding:10px 12px;font-family:var(--f-body);border-inline-start:4px solid " + c[2] + ";";
      var name = document.createElement("div");
      name.style.cssText = "font-weight:700;font-size:13px;color:" + c[2] + ";margin-bottom:4px;display:flex;gap:6px;align-items:center;";
      var num = document.createElement("span");
      num.textContent = c[0];
      num.style.cssText = "background:#22d3ee;color:#04121a;border-radius:5px;padding:0 5px;font:700 11px monospace;";
      name.appendChild(num);
      name.appendChild(document.createTextNode(c[1]));
      var txt = document.createElement("div");
      txt.style.cssText = "font-size:12.5px;line-height:1.5;color:#e2e8f0;white-space:pre-wrap;";
      txt.textContent = c[3];
      card.appendChild(name); card.appendChild(txt); box.appendChild(card);
    });
    var a = document.createElement("a");
    a.href = (EN ? "/en/lab" : "/lab") + "?coin=" + encodeURIComponent(d.sym);
    a.textContent = t("اتاق معاملات کامل با بک‌تست و نمودار ←", "Open the full trading room with backtest chart →");
    a.style.cssText = "grid-column:1/-1;display:block;font-family:var(--f-body);text-align:center;background:#22d3ee;color:#04121a;border-radius:10px;padding:9px;font-weight:700;text-decoration:none;";
    box.appendChild(a);
    return true;
  }
  async function load() {
    var sym = activeSym();
    if (LAB.indexOf(sym) >= 0) {
      try {
        var lr = await fetch((window.API_BASE || "") + "/api/lab/" + encodeURIComponent(sym));
        var lj = await lr.json();
        if (lj && lj.ok && renderLab(lj)) return;
      } catch (e) { /* classic desk below */ }
    }
    var box = document.getElementById("desk-agents");
    if (box) box.innerHTML = "<div style='opacity:.6;padding:8px;'>Loading desk…</div>";
    try {
      var r = await fetch((window.API_BASE || "") + "/api/desk/" + encodeURIComponent(sym));
      var j = await r.json();
      if (j && j.ok) render(j);
      else if (box) box.innerHTML = "<div style='color:#f87171;padding:8px;'>Desk unavailable</div>";
    } catch (e) {
      if (box) box.innerHTML = "<div style='color:#f87171;padding:8px;'>Network error</div>";
    }
  }
  function boot() {
    var panel = document.getElementById("desk-panel");
    if (!panel) return;
    load();
    var btn = document.getElementById("desk-refresh");
    if (btn) btn.addEventListener("click", load);
    document.addEventListener("click", function (e) {
      if (e.target && e.target.closest && e.target.closest("#fl-coins button")) {
        setTimeout(load, 600);
      }
    });
    setInterval(load, 45000);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
