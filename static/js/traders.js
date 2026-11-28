/* Top traders: leaderboard tabs, follow (saved in this browser), live open positions on demand. */
(function () {
  const EN = !!window.TT_EN, ADMIN = !!window.TT_ADMIN;
  let watch = [];
  const T = EN ? {
    trader: "Trader", acct: "Account", vol: "Volume", roi: "ROI", follow: "☆ Follow", following: "★ Following",
    pos: "👁 Live positions", hide: "Hide positions", explorer: "Explorer ↗", none: "No open positions right now.",
    loading: "Loading…", err: "Could not load right now. Try again in a minute.", empty: "The leaderboard is updating. Check back in a few minutes.",
    noFollow: "You are not following anyone yet. Tap ☆ Follow on any trader.", updated: "Updated", minAgo: "min ago",
    entry: "Entry", lev: "lev", upnl: "Unrealized"
  } : {
    trader: "تریدر", acct: "حساب", vol: "حجم", roi: "بازده", follow: "☆ دنبال کردن", following: "★ دنبال می‌کنی",
    pos: "👁 پوزیشن‌های زنده", hide: "بستن پوزیشن‌ها", explorer: "اکسپلورر ↗", none: "الان پوزیشن بازی ندارد.",
    loading: "در حال بارگذاری…", err: "الان بارگذاری نشد؛ یک دقیقهٔ دیگر دوباره امتحان کن.", empty: "جدول در حال به‌روزرسانی است؛ چند دقیقهٔ دیگر سر بزن.",
    noFollow: "هنوز کسی را دنبال نمی‌کنی. روی «☆ دنبال کردن» هر تریدر بزن.", updated: "به‌روزرسانی:", minAgo: "دقیقه پیش",
    entry: "ورود", lev: "اهرم", upnl: "سود/زیان باز"
  };
  const $ = (s) => document.querySelector(s);
  const list = $("#tt-list"), tabs = $("#tt-tabs");
  let data = null, win = "week";
  const KEY = "cryptoai_follow";
  const getF = () => { try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch (e) { return []; } };
  const setF = (a) => { try { localStorage.setItem(KEY, JSON.stringify(a.slice(0, 50))); } catch (e) {} };

  const usd = (v) => {
    const a = Math.abs(v), s = v < 0 ? "-" : "";
    if (a >= 1e9) return s + "$" + (a / 1e9).toFixed(2) + "B";
    if (a >= 1e6) return s + "$" + (a / 1e6).toFixed(2) + "M";
    if (a >= 1e3) return s + "$" + (a / 1e3).toFixed(1) + "K";
    return s + "$" + a.toFixed(0);
  };
  const pct = (v) => (v >= 0 ? "+" : "") + (v * 100).toFixed(1) + "%";
  const short = (a) => a.slice(0, 6) + "…" + a.slice(-4);
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function avatar(a) {
    const h1 = parseInt(a.slice(2, 8), 16) % 360, h2 = parseInt(a.slice(8, 14), 16) % 360;
    return `background:conic-gradient(from ${h1}deg, hsl(${h1} 70% 55%), hsl(${h2} 70% 45%), hsl(${h1} 70% 55%))`;
  }

  function card(t, i) {
    const f = getF().includes(t.a);
    const top = i < 3 && win !== "follow";
    const medal = ["🥇", "🥈", "🥉"][i] || (i + 1);
    const pnlLine = t.pnl !== undefined
      ? `<b class="num">${t.pnl >= 0 ? "+" : ""}${usd(t.pnl)}</b><small>${T.roi} <span class="num">${pct(t.roi)}</span></small>`
      : `<b class="num" style="color:var(--fg)">${usd(t.av || 0)}</b><small>${T.acct}</small>`;
    return `<div class="tt-card" data-a="${t.a}">
      <div class="tt-row">
        <div class="tt-rank ${top ? "top" : ""}">${win === "follow" ? "★" : medal}</div>
        <div class="tt-av" style="${avatar(t.a)}"></div>
        <div class="tt-id"><b>${esc(t.name || short(t.a))}</b><small>${t.av ? T.acct + ' <span class="num">' + usd(t.av) + "</span>" : ""}${t.vlm ? " · " + T.vol + ' <span class="num">' + usd(t.vlm) + "</span>" : ""}</small></div>
        <div class="tt-pnl">${pnlLine}</div>
      </div>
      <div class="tt-acts">
        <button type="button" class="tt-f ${f ? "on" : ""}">${f ? T.following : T.follow}</button>
        <button type="button" class="tt-show">${T.pos}</button>
        ${ADMIN ? `<button type="button" class="tt-w ${watch.includes(t.a) ? "on" : ""}">${watch.includes(t.a) ? (EN ? "🔔 Alerts on" : "🔔 هشدار روشن") : (EN ? "🔕 Telegram alert" : "🔕 هشدار تلگرام")}</button>` : ""}
        <a href="https://app.hyperliquid.xyz/explorer/address/${t.a}" target="_blank" rel="noopener">${T.explorer}</a>
      </div>
      <div class="tt-pos" hidden></div>
    </div>`;
  }

  function render() {
    tabs.querySelectorAll("button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.w === win)));
    const fc = getF().length; $("#tt-fc").textContent = fc ? "(" + fc + ")" : "";
    if (win === "follow") {
      const f = getF();
      if (!f.length) { list.innerHTML = `<p class="tt-empty">${T.noFollow}</p>`; return; }
      const known = {};
      if (data) Object.values(data.windows).forEach((rows) => rows.forEach((r) => { if (!known[r.a]) known[r.a] = r; }));
      list.innerHTML = f.map((a, i) => { const r = known[a] || { a }; return card({ a, name: r.name, av: r.av }, i); }).join("");
      list.querySelectorAll(".tt-card").forEach((c) => openPos(c, true));
      return;
    }
    if (!data) { list.innerHTML = `<p class="tt-empty">${T.empty}</p>`; return; }
    const rows = data.windows[win] || [];
    list.innerHTML = rows.length ? rows.map(card).join("") : `<p class="tt-empty">${T.empty}</p>`;
  }

  async function openPos(c, force) {
    const box = c.querySelector(".tt-pos"), btn = c.querySelector(".tt-show");
    if (!box.hidden && !force) { box.hidden = true; btn.textContent = T.pos; return; }
    box.hidden = false; btn.textContent = T.hide; box.innerHTML = `<small style="color:var(--muted)">${T.loading}</small>`;
    try {
      const j = await (await fetch("/api/traders/" + c.dataset.a)).json();
      if (!j.ok) throw new Error();
      const ps = j.data.positions || [];
      box.innerHTML = ps.length ? ps.map((p) => `<div class="tt-p">
          <span class="tt-side ${p.side}">${p.side === "long" ? "LONG ▲" : "SHORT ▼"}</span>
          <span><b>${esc(p.coin)}</b> <small style="color:var(--muted)"><span class="num">${usd(p.value)}</span> · ${T.entry} <span class="num">${p.entry}</span> · <span class="num">${p.lev}x</span></small></span>
          <span class="num ${p.upnl >= 0 ? "up" : "down"}">${p.upnl >= 0 ? "+" : ""}${usd(p.upnl)}</span>
        </div>`).join("") : `<small style="color:var(--muted)">${T.none}</small>`;
    } catch (e) { box.innerHTML = `<small style="color:var(--down)">${T.err}</small>`; }
  }

  list.addEventListener("click", (e) => {
    const c = e.target.closest(".tt-card"); if (!c) return;
    if (e.target.closest(".tt-f")) {
      let f = getF(); const a = c.dataset.a;
      f = f.includes(a) ? f.filter((x) => x !== a) : [a].concat(f);
      setF(f); render();
    } else if (e.target.closest(".tt-show")) openPos(c, false);
    else if (e.target.closest(".tt-w")) {
      const on = !watch.includes(c.dataset.a);
      fetch("/api/traders/watch", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ a: c.dataset.a, on }) })
        .then((r) => r.json()).then((j) => { if (j.ok) { watch = j.watch; render(); } });
    }
  });
  tabs.addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { win = b.dataset.w; render(); } });

  async function load() {
    if (ADMIN) { try { const w = await (await fetch("/api/traders/watch")).json(); if (w.ok) watch = w.watch; } catch (e) {} }
    try {
      const j = await (await fetch("/api/traders")).json();
      if (j.ok && j.data) {
        data = j.data;
        $("#tt-age").textContent = `${T.updated} ${j.data.age_min} ${T.minAgo}`;
      }
    } catch (e) {}
    render();
  }
  load();
  setInterval(load, 5 * 60 * 1000);
  setInterval(() => { if (win === "follow" && !document.hidden) render(); }, 60 * 1000);
})();
