"""
trader_alerts.py — Telegram alerts when watched top traders open, add to, cut or close a position.

Watches a few Hyperliquid wallets (public on-chain data) once a minute and messages the site admin
in Telegram. It never trades: it only reports, so the admin can decide in his own app.

Watch list: the admin's picks (/watch 0x… in the bot, or 🔔 on the Top Traders page);
while the list is empty, the current top 5 of the week are watched automatically.
"""
from __future__ import annotations

import re
import threading
import time

ADDR = re.compile(r"0x[0-9a-fA-F]{40}")
MAX_WATCH = 15
MIN_VALUE = float(10_000)          # ignore dust positions
SIZE_STEP = 0.25                   # report adds/cuts of 25% or more
COOLDOWN_S = 10 * 60               # at most one "size change" alert per wallet+coin per 10 min

_lock = threading.Lock()
_rt = {"last": {}, "seen": set(), "cool": {}, "last_run": 0.0, "last_error": None, "sent": 0, "running": False}


def _pro():
    import pro
    return pro


def watchlist() -> list:
    p = _pro()
    lst = [a for a in (p.S.get("watch") or []) if ADDR.fullmatch(a)]
    return lst[:MAX_WATCH]


def _auto_list() -> list:
    try:
        import traders_store
        d = traders_store.latest() or {}
        return [r["a"] for r in (d.get("windows") or {}).get("week", [])[:5]]
    except Exception:
        return []


def active_list() -> tuple[list, bool]:
    own = watchlist()
    return (own, False) if own else (_auto_list(), True)


def _name(addr: str) -> str:
    try:
        import traders_store
        d = traders_store.latest() or {}
        for rows in (d.get("windows") or {}).values():
            for r in rows:
                if r["a"] == addr and r.get("name"):
                    return r["name"]
    except Exception:
        pass
    return addr[:6] + "…" + addr[-4:]


def set_watch(addr: str, on: bool) -> list:
    addr = addr.lower()
    if not ADDR.fullmatch(addr):
        raise ValueError("bad address")
    p = _pro()
    with _lock:
        lst = [a for a in (p.S.get("watch") or []) if a != addr]
        if on:
            lst = ([addr] + lst)[:MAX_WATCH]
        p.S["watch"] = lst
    try:
        p.backup()
    except Exception:
        pass
    return lst


def _fmt_usd(v: float) -> str:
    a = abs(v)
    s = f"${a / 1e6:.2f}M" if a >= 1e6 else f"${a / 1e3:.1f}K" if a >= 1e3 else f"${a:.0f}"
    return ("-" if v < 0 else "") + s


def _fmt_px(v) -> str:
    if v is None:
        return "—"
    return f"{v:,.2f}" if v >= 1 else f"{v:.6g}"


def _send(text: str):
    import telegram_bot as tb
    admin = tb.cfg()["admin"]
    if admin:
        tb.call("sendMessage", chat_id=admin, text=text, parse_mode="HTML", disable_web_page_preview=True)
        _rt["sent"] += 1


def _msg(kind, addr, p, old=None):
    who = _name(addr)
    side = "🟢 LONG" if p["side"] == "long" else "🔴 SHORT"
    head = {"open": "🚨 پوزیشن جدید", "close": "✅ پوزیشن بسته شد", "flip": "🔁 تغییر جهت", "add": "➕ پوزیشن بزرگ‌تر شد",
            "cut": "➖ پوزیشن کوچک‌تر شد"}[kind]
    lines = [f"<b>{head}</b> · {who}", f"{side} <b>{p['coin']}</b> · {p['lev']:.0f}x"]
    if kind == "close":
        lines.append(f"حجم قبلی: {_fmt_usd(old['value'])} · ورود: {_fmt_px(old['entry'])}")
        lines.append(f"سود/زیان آخر: {_fmt_usd(old['upnl'])}")
    else:
        lines.append(f"حجم: {_fmt_usd(p['value'])} · ورود: {_fmt_px(p['entry'])}")
        if old and kind in ("add", "cut"):
            lines.append(f"قبلاً: {_fmt_usd(old['value'])}")
        if p.get("liq"):
            lines.append(f"قیمت لیکوئید او: {_fmt_px(p['liq'])}")
        lines.append(f"سود/زیان باز: {_fmt_usd(p['upnl'])}")
    lines.append(f'<a href="https://app.hyperliquid.xyz/explorer/address/{addr}">مشاهدهٔ کیف پول</a>')
    lines.append("<i>فقط اطلاع است، نه سیگنال. با حد ضرر و مبلغ کم.</i>")
    return "\n".join(lines)


def check_once():
    import traders_store
    addrs, auto = active_list()
    p_ = _pro()
    if addrs and not p_.S.get("alerts_hello") and p_.S.get("restored"):
        # one-time hello, so the admin knows alerts are on without typing anything
        p_.S["alerts_hello"] = time.strftime("%Y-%m-%d")
        try:
            p_.backup()
        except Exception:
            pass
        _send("🔔 <b>هشدار تریدرها روشن شد.</b>\nلازم نیست کاری بکنی: هر وقت این تریدرها پوزیشن باز، بزرگ، کوچک یا بسته کنند، همین‌جا خبرت می‌کنم.\n\n" + list_text())
    for addr in addrs:
        try:
            st = traders_store.positions(addr)
        except Exception as e:
            _rt["last_error"] = f"{addr[:8]}: {e}"[:150]
            continue
        now = {p["coin"]: p for p in st.get("positions", []) if p["value"] >= MIN_VALUE}
        first = addr not in _rt["seen"]
        prev = _rt["last"].get(addr, {})
        _rt["last"][addr], _rt["seen"] = now, _rt["seen"] | {addr}
        if first:
            continue          # baseline: no alerts for positions that were already open
        for coin, p in now.items():
            o = prev.get(coin)
            key = (addr, coin)
            if not o:
                _send(_msg("open", addr, p))
            elif o["side"] != p["side"]:
                _send(_msg("flip", addr, p, o))
            elif o["value"] > 0 and abs(p["size"] - o["size"]) / max(o["size"], 1e-9) >= SIZE_STEP:
                if time.time() - _rt["cool"].get(key, 0) >= COOLDOWN_S:
                    _rt["cool"][key] = time.time()
                    _send(_msg("add" if p["size"] > o["size"] else "cut", addr, p, o))
        for coin, o in prev.items():
            if coin not in now:
                _send(_msg("close", addr, o, o))
    # forget wallets no longer watched
    for a in list(_rt["last"]):
        if a not in addrs:
            _rt["last"].pop(a, None); _rt["seen"].discard(a)
    _rt["last_run"] = time.time()


def tick():
    """Called from the bot's 60-second loop."""
    if _rt["running"]:
        return
    _rt["running"] = True
    try:
        check_once()
    except Exception as e:
        _rt["last_error"] = f"{type(e).__name__}: {e}"[:150]
    finally:
        _rt["running"] = False


def list_text() -> str:
    addrs, auto = active_list()
    if not addrs:
        return "هنوز هیچ کیف پولی زیر نظر نیست و جدول تریدرهای برتر هم هنوز پر نشده."
    head = ("🔔 خودکار: ۵ تریدر برتر این هفته زیر نظرند. برای انتخاب خودت: /watch 0x…" if auto
            else f"🔔 {len(addrs)} کیف پول زیر نظر است:")
    return head + "\n" + "\n".join(f"• {_name(a)}  <code>{a}</code>" for a in addrs) + \
        "\n\nحذف: /unwatch 0x… · لیست: /watchlist"


def status() -> dict:
    addrs, auto = active_list()
    return {"watching": len(addrs), "auto": auto, "alerts_sent": _rt["sent"],
            "last_run_s": int(time.time() - _rt["last_run"]) if _rt["last_run"] else None, "last_error": _rt["last_error"]}
