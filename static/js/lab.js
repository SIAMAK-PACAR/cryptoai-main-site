/* lab.js — AI Trading Room: runs /api/lab/<coin>, then reveals the six agents one by one. */
(function () {
  "use strict";
  var EN = !!window.LAB_EN;
  var $ = function (id) { return document.getElementById(id); };
  var FA_DIG = "۰۱۲۳۴۵۶۷۸۹";
  function fa(s) { return EN ? String(s) : String(s).replace(/[0-9]/g, function (d) { return FA_DIG[d]; }); }
  function T(f, e) { return EN ? (e || f) : (f || e); }
  function money(v) {
    if (v == null || isNaN(v)) return "—";
    var a = Math.abs(v), s = a >= 1000 ? v.toLocaleString("en-US", { maximumFractionDigits: 0 }) : a >= 1 ? v.toFixed(2) : v.toPrecision(4);
    return "$" + s;
  }
  function pct(v, sign) { return (sign && v > 0 ? "+" : "") + (Math.round(v * 10) / 10) + "%"; }
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function num(text) { var s = el("span", "num", text); return s; }

  var sym = "BTC", last = null, busy = false;

  function setStatus(t) { $("lab-status").textContent = t; }
  function roster(state) {
    document.querySelectorAll("#lab-roster li").forEach(function (li) {
      var a = +li.dataset.a;
      li.className = state === "reset" ? "" : state >= a ? "done" : state + 1 === a ? "work" : "";
    });
  }

  function checks(ul, list) {
    ul.innerHTML = "";
    list.forEach(function (c) {
      var li = el("li", c.ok ? "ok" : "no");
      li.appendChild(el("b", "", c.ok ? "✓" : "✕"));
      li.appendChild(el("span", "", T(c.fa, c.en)));
      if (c.v) li.appendChild(num(c.v));
      ul.appendChild(li);
    });
  }

  function s1(d) {
    $("s1-sym").textContent = d.sym + " · " + money(d.price);
    checks($("s1-checks"), d.scanner.checks);
    var r = $("s1-result");
    r.className = "lab-result " + (d.scanner.setup ? "good" : "wait");
    r.textContent = d.scanner.setup ? T("✓ ستاپ معاملاتی پیدا شد", "✓ Trade setup found") : T("… ستاپ کامل هنوز شکل نگرفته", "… No complete setup yet");
  }

  function scanTable(data) {
    var box = $("s1-scan");
    box.innerHTML = "";
    if (!data || !data.ok) { box.appendChild(el("p", "lab-muted", T("اسکن همهٔ ارزها فعلاً در دسترس نیست.", "Multi-coin scan unavailable right now."))); return; }
    var t = el("table", "lab-table");
    var h = el("tr");
    [T("ارز", "Coin"), T("قیمت", "Price"), T("۷ روز", "7d"), T("حجم", "Volume"), T("روند", "Trend"), T("شکست", "Break")].forEach(function (x) { h.appendChild(el("th", "", x)); });
    t.appendChild(h);
    data.coins.forEach(function (c) {
      var tr = el("tr");
      tr.tabIndex = 0;
      tr.setAttribute("role", "button");
      tr.addEventListener("click", function () { pick(c.sym, true); });
      tr.addEventListener("keydown", function (e) { if (e.key === "Enter") pick(c.sym, true); });
      tr.appendChild(el("td", "", c.sym));
      var p = el("td"); p.appendChild(num(money(c.price))); tr.appendChild(p);
      var ch = el("td", c.chg7 >= 0 ? "up" : "dn"); ch.appendChild(num(pct(c.chg7, true))); tr.appendChild(ch);
      var v = el("td", c.vol >= 1.2 ? "hot" : ""); v.appendChild(num(c.vol.toFixed(1) + "x")); tr.appendChild(v);
      tr.appendChild(el("td", c.trend > 0 ? "up" : "dn", c.trend > 0 ? "▲" : "▼"));
      tr.appendChild(el("td", c.brk > 0 ? "up" : c.brk < 0 ? "dn" : "", c.brk > 0 ? T("سقف", "High") : c.brk < 0 ? T("کف", "Low") : "—"));
      t.appendChild(tr);
    });
    box.appendChild(t);
  }

  function s2(d) {
    var ul = $("s2-news"); ul.innerHTML = "";
    var n = d.analyst.news;
    var trend = el("li", d.analyst.trend_up ? "ok" : "no");
    trend.appendChild(el("b", "", d.analyst.trend_up ? "▲" : "▼"));
    trend.appendChild(el("span", "", T("روند بلندمدت (میانگین ۱۰۰ روزه): ", "Long-term trend (100-day average): ") + (d.analyst.trend_up ? T("صعودی", "up") : T("نزولی", "down"))));
    ul.appendChild(trend);
    var sc = el("li", n.score >= 12 ? "ok" : n.score <= -12 ? "no" : "");
    sc.appendChild(el("b", "", "◉"));
    sc.appendChild(el("span", "", T("فشار خبری: ", "News pressure: ") + (T(n.label, n.label_en) || T("خنثی", "Neutral"))));
    sc.appendChild(num((n.score > 0 ? "+" : "") + n.score));
    ul.appendChild(sc);
    (n.drivers || []).forEach(function (x) {
      var li = el("li", x.d > 0 ? "ok" : x.d < 0 ? "no" : "");
      li.appendChild(el("b", "", x.d > 0 ? "↑" : x.d < 0 ? "↓" : "•"));
      var a = el("a", "", T(x.fa, x.en)); a.href = x.url; a.target = "_blank"; a.rel = "noopener";
      li.appendChild(a);
      ul.appendChild(li);
    });
    if (!(n.drivers || []).length) ul.appendChild(el("li", "lab-muted", T("خبر تازهٔ مهمی برای این ارز ثبت نشده.", "No major fresh news for this coin.")));

    var th = d.analyst.thesis, box = $("s2-thesis");
    box.innerHTML = "";
    box.className = "lab-card lab-thesis " + th.dir;
    box.appendChild(el("h3", "", T("تز معاملاتی", "Trade thesis")));
    box.appendChild(el("div", "lab-dir", (th.dir === "long" ? "▲ " : "▼ ") + T(th.fa_dir, th.en_dir)));
    [[T("ورود", "Entry"), T(th.entry_fa, th.entry_en)], [T("هدف", "Target"), T(th.target_fa, th.target_en)], [T("حد ضرر", "Stop"), T(th.stop_fa, th.stop_en)]].forEach(function (r) {
      var row = el("div", "lab-row"); row.appendChild(el("span", "", r[0] + ":")); row.appendChild(el("b", "", r[1])); box.appendChild(row);
    });
    box.appendChild(el("div", "lab-pill " + (th.status_en.indexOf("met") > 0 ? "good" : "wait"), T(th.status_fa, th.status_en)));
  }

  function s3(d) {
    var b = d.debate;
    [["s3-bull", T(b.bull, b.bull_en)], ["s3-bear", T(b.bear, b.bear_en)]].forEach(function (p) {
      var ul = $(p[0]); ul.innerHTML = "";
      (p[1] || []).forEach(function (x) { ul.appendChild(el("li", "", x)); });
    });
    var v = T(b.verdict, b.verdict_en);
    $("s3-verdict").textContent = "⚖ " + (v || T("دو دیدگاه، یه معاملهٔ بهتر: مغز مشترک هر دو طرف رو می‌شنوه و بعد جمع‌بندی می‌کنه.", "Two views, one better trade: the shared brain hears both sides, then decides."));
  }

  function sizeBox(d) {
    var box = $("s5-size"); box.innerHTML = "";
    var cap = Math.max(0, parseFloat($("lab-cap").value) || 0);
    var risk = Math.min(5, Math.max(0.1, parseFloat($("lab-risk").value) || 1));
    var stopPct = d.risk.stop_pct || 0;
    var loss = cap * risk / 100;
    var size = stopPct > 0 ? loss / (stopPct / 100) : 0;
    var lev = cap > 0 ? size / cap : 0;
    box.appendChild(el("h3", "", T("حجم پوزیشن (قانون درس ۷)", "Position size (lesson 7 rule)")));
    [[T("ریسک این معامله", "Risk on this trade"), money(loss) + " (" + risk + "%)"],
     [T("فاصلهٔ استاپ", "Stop distance"), stopPct.toFixed(2) + "%"],
     [T("حجم پوزیشن", "Position size"), money(size)],
     [T("اهرم لازم", "Leverage needed"), lev <= 1 ? T("ندارد", "none") : lev.toFixed(1) + "x"]].forEach(function (r) {
      var row = el("div", "lab-row"); row.appendChild(el("span", "", r[0])); var b = el("b"); b.appendChild(num(r[1])); row.appendChild(b); box.appendChild(row);
    });
    box.appendChild(el("p", "lab-muted", T("حجم = ریسک ÷ فاصلهٔ استاپ. اگر استاپ بخورد فقط همان مقدار ریسک از دست می‌رود.", "Size = risk ÷ stop distance. If the stop is hit, you lose only the risk amount.")));
  }

  function s5(d) {
    checks($("s5-checks"), d.risk.checks);
    var r = $("s5-result");
    r.className = "lab-result " + (d.risk.approved ? "good" : "bad");
    r.textContent = d.risk.approved ? T("✓ تأیید شد: معامله مجاز است", "✓ Approved: trade allowed") : T("⊘ رد شد: معامله متوقف شد", "⊘ Rejected: trade stopped");
    sizeBox(d);
  }

  function chart(curve, split) {
    var W = 640, H = 200, P = 8;
    var mn = Math.min.apply(null, curve), mx = Math.max.apply(null, curve);
    if (mx - mn < 1e-6) { mx += 0.01; mn -= 0.01; }
    var x = function (i) { return P + (W - 2 * P) * i / (curve.length - 1); };
    var y = function (v) { return H - P - (H - 2 * P) * (v - mn) / (mx - mn); };
    var d = curve.map(function (v, i) { return (i ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1); }).join(" ");
    var sx = x(Math.round((curve.length - 1) * split));
    var base = y(1);
    var up = curve[curve.length - 1] >= 1;
    return '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + T("منحنی سرمایه", "Equity curve") + '" preserveAspectRatio="none">' +
      '<rect x="' + sx + '" y="0" width="' + (W - sx) + '" height="' + H + '" class="oos"/>' +
      '<line x1="' + P + '" x2="' + (W - P) + '" y1="' + base + '" y2="' + base + '" class="base"/>' +
      '<path d="' + d + '" class="eq ' + (up ? "up" : "dn") + '"/>' +
      '<text x="' + (sx + 6) + '" y="16" class="lbl">' + T("دادهٔ تست‌نشده", "unseen data") + '</text></svg>';
  }

  function stat(label, value, cls) {
    var s = el("div", "lab-stat " + (cls || ""));
    s.appendChild(el("small", "", label));
    var b = el("b"); b.appendChild(num(value)); s.appendChild(b);
    return s;
  }

  function s6(d) {
    var bt = d.backtest, b = bt.best, p = bt.params;
    $("s6-years").textContent = T("داده‌های " + fa(d.years) + " سال گذشته", "last " + d.years + " years of data");
    $("s6-chart").innerHTML = chart(bt.curve, bt.split_frac);
    var st = $("s6-stats"); st.innerHTML = "";
    st.appendChild(stat(T("نرخ برد", "Win rate"), b.win_rate + "%"));
    st.appendChild(stat(T("بازده کل", "Total return"), pct(b.ret, true), b.ret >= 0 ? "up" : "dn"));
    st.appendChild(stat(T("بدترین افت", "Max drawdown"), "-" + b.mdd + "%", "dn"));
    st.appendChild(stat(T("تعداد معامله", "Trades"), String(b.trades)));
    st.appendChild(stat(T("فاکتور سود", "Profit factor"), String(b.pf)));
    var c = $("s6-compare"); c.innerHTML = "";
    c.appendChild(el("p", "", T("استراتژی: شکست سقف/کف " + fa(p.n) + " روزه هم‌جهت با روند، استاپ پشت کف/سقف " + fa(p.m) + " روزه، هدف " + fa(p.rr) + " برابر ریسک. هر معامله ۱٪ حساب را ریسک می‌کند و کارمزد حساب شده.",
      "Strategy: break of the " + p.n + "-day high/low with the trend, stop beyond the " + p.m + "-day low/high, target " + p.rr + "x the risk. Each trade risks 1% of the account; fees included.")));
    var t = el("table", "lab-table");
    var hd = el("tr"); [T("نسخه", "Version"), T("بازده", "Return"), T("افت", "Drawdown"), T("برد", "Win")].forEach(function (x) { hd.appendChild(el("th", "", x)); }); t.appendChild(hd);
    [[T("پیش‌فرض (۲۰/۱۴/۲)", "Default (20/14/2)"), bt.default], [T("بهینه‌شده", "Optimised"), b], [T("روی دادهٔ تست‌نشده", "On unseen data"), bt.oos]].forEach(function (r) {
      var tr = el("tr"); tr.appendChild(el("td", "", r[0]));
      var a = el("td", r[1].ret >= 0 ? "up" : "dn"); a.appendChild(num(pct(r[1].ret, true))); tr.appendChild(a);
      var m = el("td"); m.appendChild(num("-" + r[1].mdd + "%")); tr.appendChild(m);
      var w = el("td"); w.appendChild(num(r[1].win_rate + "%")); tr.appendChild(w);
      t.appendChild(tr);
    });
    c.appendChild(t);
    c.appendChild(el("p", "lab-muted", T("بهینه‌ساز تنظیمات را روی ۷۰٪ اول تاریخ انتخاب می‌کند و روی ۳۰٪ آخر که ندیده امتحان می‌کند؛ اگر آنجا ضرر بدهد، مدیر ریسک ردش می‌کند. برای مقایسه، فقط نگه داشتن " + d.sym + " در همین مدت: " + pct(bt.hold, true),
      "The optimiser picks settings on the first 70% of history and tests them on the last 30% it never saw; if it loses there, the risk manager rejects it. For comparison, just holding " + d.sym + " over the same period: " + pct(bt.hold, true))));
  }

  function s7(d) { $("s7-text").textContent = T(d.chief.fa, d.chief.en); }

  var steps = [s1, s2, s3, s5, s6, s7];
  var secs = ["1", "2", "3", "5", "6", "7"];

  function reveal(d) {
    $("lab-out").hidden = false;
    document.querySelectorAll("#lab-out .lab-sec").forEach(function (s) { s.classList.remove("in"); });
    var i = 0;
    (function next() {
      if (i >= steps.length) { roster(6); setStatus(T("اتاق کارش را تمام کرد. تصمیم آخر با توست.", "The room is done. The final decision is yours.")); busy = false; return; }
      steps[i](d);
      var sec = document.querySelector('.lab-sec[data-a="' + secs[i] + '"]');
      if (sec) sec.classList.add("in");
      roster([1, 2, 4, 5, 6, 6][i]);
      i++;
      setTimeout(next, matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 380);
    })();
  }

  function run() {
    if (busy) return;
    busy = true;
    roster(0);
    setStatus(T("ایجنت‌ها دارند روی " + sym + " کار می‌کنند… (بار اول تا ۳۰ ثانیه)", "Agents are working on " + sym + "… (first run up to 30s)"));
    fetch("/api/lab/" + encodeURIComponent(sym)).then(function (r) { return r.json(); }).then(function (d) {
      if (!d || !d.ok) throw new Error(d && d.error || "error");
      last = d;
      reveal(d);
    }).catch(function () {
      busy = false; roster("reset");
      setStatus(T("داده‌ها فعلاً در دسترس نیست. چند لحظه بعد دوباره امتحان کن.", "Data isn't available right now. Try again in a moment."));
    });
  }

  function pick(s, go) {
    sym = s;
    document.querySelectorAll("#lab-coins button").forEach(function (b) { b.setAttribute("aria-checked", b.dataset.s === s ? "true" : "false"); });
    if (go) { window.scrollTo({ top: $("lab-form").offsetTop - 70, behavior: "smooth" }); run(); }
  }

  document.querySelectorAll("#lab-coins button").forEach(function (b) { b.addEventListener("click", function () { pick(b.dataset.s, false); }); });
  $("lab-run").addEventListener("click", run);
  ["lab-cap", "lab-risk"].forEach(function (id) { $(id).addEventListener("input", function () { if (last) sizeBox(last); }); });
  fetch("/api/lab/scan").then(function (r) { return r.json(); }).then(scanTable).catch(function () { scanTable(null); });
  var q = new URLSearchParams(location.search).get("coin");
  if (q && document.querySelector('#lab-coins button[data-s="' + q.toUpperCase() + '"]')) pick(q.toUpperCase(), true);
})();
