"""lab.py — "AI Trading Room": six cooperating agents that build and test a strategy.

Agents: 1 Market scanner · 2 Fundamental/news analyst (+ trade thesis) · 3 Bull · 4 Bear ·
5 Risk manager · 6 Backtester (+ optimiser with an out-of-sample check) · Chief summary.

Educational only. It never places orders and never connects to an exchange account.
All numbers come from public daily candles (Binance market data) and the site's news brief.
"""
from __future__ import annotations

import json
import math
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any

COINS = ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "AVAX", "LINK", "TON"]
FEE = 0.001            # 0.1% per side (spot taker fee)
DEFAULT = {"n": 20, "m": 14, "rr": 2.0}
GRID_N = (10, 20, 30, 55)
GRID_M = (7, 14)
GRID_RR = (1.5, 2.0, 3.0)
HOSTS = ("https://api.binance.com", "https://data-api.binance.vision")

_cache: dict[str, dict] = {}
_ai_cache: dict[str, dict] = {}
_lock = threading.Lock()
_pool = ThreadPoolExecutor(2)


# ---------------------------------------------------------------- data
def _get(url: str, timeout: int = 12):
    req = urllib.request.Request(url, headers={"User-Agent": "CryptoAI/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _klines(sym: str, interval: str, limit: int, end: int | None = None):
    q = f"/api/v3/klines?symbol={sym}USDT&interval={interval}&limit={limit}" + (f"&endTime={end}" if end else "")
    last = None
    for h in HOSTS:
        try:
            raw = _get(h + q)
            return [[int(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5]), float(x[7])] for x in raw]
        except Exception as e:  # try the next public host
            last = e
    raise RuntimeError(f"no market data for {sym}: {str(last)[:120]}")


def daily(sym: str, days: int = 1825):
    """Up to ~5 years of daily candles: [t, o, h, l, c, vol, quote_vol]."""
    rows = _klines(sym, "1d", 1000)
    while rows and len(rows) < days:
        older = _klines(sym, "1d", min(1000, days - len(rows)), end=rows[0][0] - 1)
        if not older:
            break
        rows = older + rows
        if len(older) < 50:
            break
    return rows


# ---------------------------------------------------------------- maths
def ema(vals, n):
    k = 2 / (n + 1)
    out, e = [], None
    for v in vals:
        e = v if e is None else v * k + e * (1 - k)
        out.append(e)
    return out


def rsi(closes, n=14):
    if len(closes) <= n:
        return 50.0
    gains = losses = 0.0
    for i in range(1, n + 1):
        d = closes[i] - closes[i - 1]
        gains += max(d, 0); losses += max(-d, 0)
    ag, al = gains / n, losses / n
    for i in range(n + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        ag = (ag * (n - 1) + max(d, 0)) / n
        al = (al * (n - 1) + max(-d, 0)) / n
    return 100.0 if al == 0 else 100 - 100 / (1 + ag / al)


def atr_pct(rows, n=14):
    trs = []
    for i in range(1, len(rows)):
        h, l, pc = rows[i][2], rows[i][3], rows[i - 1][4]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    a = sum(trs[-n:]) / max(1, len(trs[-n:]))
    return 100 * a / rows[-1][4]


# ---------------------------------------------------------------- backtest
def backtest(rows, n=20, m=14, rr=2.0, start=0, end=None, risk=0.01):
    """Donchian breakout with an EMA-100 trend filter, both directions.
    Signal on a daily close beyond the prior n-day high/low (with the trend); entry next open;
    stop beyond the prior m-day low/high; target = rr x risk. Stop is checked before target (conservative).
    Each trade risks `risk` of equity; fees on both sides."""
    end = len(rows) if end is None else end
    closes = [r[4] for r in rows]
    trend = ema(closes, 100)
    eq, peak, mdd = 1.0, 1.0, 0.0
    curve, trades = [], []
    i = max(start, n + 1, m + 1, 100)
    pos = None
    while i < end:
        o, h, l, c = rows[i][1], rows[i][2], rows[i][3], rows[i][4]
        if pos:
            hit = None
            if pos["d"] > 0:
                if l <= pos["sl"]:
                    hit = pos["sl"]
                elif h >= pos["tp"]:
                    hit = pos["tp"]
            else:
                if h >= pos["sl"]:
                    hit = pos["sl"]
                elif l <= pos["tp"]:
                    hit = pos["tp"]
            if hit is not None:
                move = (hit - pos["e"]) / pos["e"] * pos["d"]
                r_mult = move / pos["rp"] - 2 * FEE / pos["rp"]
                eq *= 1 + risk * r_mult
                trades.append({"r": round(r_mult, 2), "d": pos["d"], "t": rows[i][0]})
                pos = None
        if pos is None and i + 1 < end:
            hi = max(r[2] for r in rows[i - n:i]); lo = min(r[3] for r in rows[i - n:i])
            d = 1 if (c > hi and c > trend[i]) else -1 if (c < lo and c < trend[i]) else 0
            if d:
                e = rows[i + 1][1]
                sl = (min(r[3] for r in rows[i - m + 1:i + 1]) if d > 0 else max(r[2] for r in rows[i - m + 1:i + 1]))
                rp = (e - sl) / e * d
                if 0.003 < rp < 0.30:
                    tp = e + rr * (e - sl) if d > 0 else e - rr * (sl - e)
                    pos = {"d": d, "e": e, "sl": sl, "tp": tp, "rp": rp}
        peak = max(peak, eq)
        mdd = max(mdd, (peak - eq) / peak)
        curve.append(eq)
        i += 1
    wins = [t for t in trades if t["r"] > 0]
    gp = sum(t["r"] for t in wins); gl = -sum(t["r"] for t in trades if t["r"] <= 0)
    return {
        "n": n, "m": m, "rr": rr,
        "trades": len(trades),
        "win_rate": round(100 * len(wins) / len(trades), 1) if trades else 0.0,
        "ret": round(100 * (eq - 1), 1),
        "mdd": round(100 * mdd, 1),
        "pf": round(gp / gl, 2) if gl > 0 else (99.0 if gp > 0 else 0.0),
        "avg_r": round(sum(t["r"] for t in trades) / len(trades), 2) if trades else 0.0,
        "curve": curve,
        "last": trades[-5:],
    }


def _score(b):
    if b["trades"] < 6:
        return -1e9
    return b["ret"] / max(b["mdd"], 5.0)


def optimise(rows):
    """Pick parameters on the first 70% of history, then test them on the last 30% (out-of-sample)."""
    split = int(len(rows) * 0.7)
    best, best_s = None, -1e18
    for n in GRID_N:
        for m in GRID_M:
            for rr in GRID_RR:
                b = backtest(rows, n, m, rr, end=split)
                s = _score(b)
                if s > best_s:
                    best, best_s = b, s
    p = {"n": best["n"], "m": best["m"], "rr": best["rr"]} if best and best_s > -1e9 else dict(DEFAULT)
    oos = backtest(rows, p["n"], p["m"], p["rr"], start=max(split - 1, 0))
    return p, oos, split


def _down(curve, k=120):
    if len(curve) <= k:
        return [round(x, 4) for x in curve]
    step = len(curve) / k
    return [round(curve[int(i * step)], 4) for i in range(k)] + [round(curve[-1], 4)]


# ---------------------------------------------------------------- agents
def _fmt(v):
    if v is None:
        return "—"
    return f"{v:,.0f}" if v >= 1000 else f"{v:,.2f}" if v >= 1 else f"{v:.5f}"


def _news(sym):
    try:
        import news_live
        b = news_live.get_brief()
    except Exception:
        return {"score": 0, "label": "", "label_en": "", "drivers": []}
    key = sym if sym in ("BTC", "ETH") else "ALT"
    for a in b.get("assets") or []:
        if a.get("key") == key:
            return {"score": a.get("score", 0), "label": a.get("label", ""), "label_en": a.get("label_en", ""),
                    "drivers": [{"fa": d.get("t", ""), "en": d.get("en_t", ""), "d": d.get("d", 0), "src": d.get("source", ""), "url": d.get("url", "")}
                                for d in (a.get("drivers") or [])[:3]]}
    return {"score": 0, "label": "", "label_en": "", "drivers": []}


def _debate(sym, facts: dict) -> dict:
    """Bull vs bear arguments. Uses the site's AI (cached 30 min); falls back to rules if it is busy."""
    now = time.time()
    c = _ai_cache.get(sym)
    if c and now - c["at"] < 1800:
        return c["data"]
    bull, bear, bull_en, bear_en = [], [], [], []
    if facts["trend_up"]:
        bull.append("قیمت بالای میانگین ۱۰۰ روزه است؛ روند بلندمدت صعودی است"); bull_en.append("Price is above the 100-day average: the long-term trend is up")
    else:
        bear.append("قیمت زیر میانگین ۱۰۰ روزه است؛ روند بلندمدت نزولی است"); bear_en.append("Price is below the 100-day average: the long-term trend is down")
    if facts["vol_ratio"] >= 1.3:
        (bull if facts["chg7"] >= 0 else bear).append(f"حجم ۳ روز اخیر {facts['vol_ratio']:.1f} برابر میانگین است")
        (bull_en if facts["chg7"] >= 0 else bear_en).append(f"Last 3 days' volume is {facts['vol_ratio']:.1f}x the average")
    if facts["rsi"] >= 70:
        bear.append(f"RSI روزانه {facts['rsi']:.0f}؛ بازار داغ و خطر اصلاح بالاست"); bear_en.append(f"Daily RSI {facts['rsi']:.0f}: overheated, pullback risk")
    elif facts["rsi"] <= 30:
        bull.append(f"RSI روزانه {facts['rsi']:.0f}؛ فروش بیش از حد، احتمال برگشت"); bull_en.append(f"Daily RSI {facts['rsi']:.0f}: oversold, bounce possible")
    if facts["news"] >= 12:
        bull.append("فشار خبری مثبت است"); bull_en.append("News pressure is positive")
    elif facts["news"] <= -12:
        bear.append("فشار خبری منفی است"); bear_en.append("News pressure is negative")
    bull.append(f"۷ روز اخیر {facts['chg7']:+.1f}٪") if facts["chg7"] > 0 else bear.append(f"۷ روز اخیر {facts['chg7']:+.1f}٪")
    (bull_en if facts["chg7"] > 0 else bear_en).append(f"Last 7 days {facts['chg7']:+.1f}%")
    if not bull:
        bull, bull_en = ["فعلاً دلیل محکمی برای صعود دیده نمی‌شود"], ["No strong bullish reason right now"]
    if not bear:
        bear, bear_en = ["هر شکستی می‌تواند فیک باشد؛ بدون استاپ وارد نشو"], ["Any breakout can be fake: never trade without a stop"]
    data = {"bull": bull[:3], "bull_en": bull_en[:3], "bear": bear[:3], "bear_en": bear_en[:3],
            "verdict": "", "verdict_en": "", "by": "rules"}
    fut = _pool.submit(_ask_ai, sym, facts, dict(data))
    try:
        return fut.result(timeout=20)   # the page must not wait on a slow AI; rules answer meanwhile
    except Exception:
        return data


def _ask_ai(sym, facts, data):
    try:
        import ai_client
        prompt = (
            "Two analysts debate " + sym + " for an educational trading room. Facts (daily candles): "
            + json.dumps({k: v for k, v in facts.items()}, ensure_ascii=False)
            + ". Return JSON: {\"bull\":[3 short points in Persian],\"bull_en\":[same 3 in English],"
              "\"bear\":[3 short points in Persian],\"bear_en\":[same in English],"
              "\"verdict\":\"one Persian sentence weighing both sides\",\"verdict_en\":\"same in English\"}. "
              "Use only these facts. No buy/sell advice, no price targets.")
        out = json.loads(ai_client.ask(prompt, json_mode=True, max_tokens=900, timeout=45))
        if out.get("bull") and out.get("bear"):
            for k in ("bull", "bull_en", "bear", "bear_en"):
                if isinstance(out.get(k), list) and out[k]:
                    data[k] = [str(x)[:160] for x in out[k][:3]]
            data["verdict"] = str(out.get("verdict", ""))[:240]
            data["verdict_en"] = str(out.get("verdict_en", ""))[:240]
            data["by"] = "ai"
    except Exception:
        pass
    _ai_cache[sym] = {"at": time.time(), "data": data}
    return data


def run(sym: str = "BTC") -> dict[str, Any]:
    sym = (sym or "BTC").upper()
    if sym not in COINS:
        return {"ok": False, "error": "unknown_coin", "coins": COINS}
    now = time.time()
    with _lock:
        c = _cache.get(sym)
    if c and now - c["at"] < 900:
        return c["data"]

    rows = daily(sym)
    if len(rows) < 220:
        return {"ok": False, "error": "not_enough_data", "sym": sym}
    closes = [r[4] for r in rows]
    price = closes[-1]
    e50, e100 = ema(closes, 50)[-1], ema(closes, 100)[-1]
    r_ = rsi(closes)
    vol20 = sum(r[5] for r in rows[-23:-3]) / 20
    vol_ratio = (sum(r[5] for r in rows[-3:]) / 3) / vol20 if vol20 else 1.0
    spike = rows[-1][5] > 1.8 * vol20 or rows[-2][5] > 1.8 * vol20
    qv24 = rows[-1][6] if rows[-1][6] else rows[-2][6]
    chg7 = 100 * (price / closes[-8] - 1)
    news = _news(sym)

    # 6. backtester first: the thesis uses the tested parameters
    full_default = backtest(rows, **DEFAULT)
    p, oos, split = optimise(rows)
    full_best = backtest(rows, p["n"], p["m"], p["rr"])

    n, m, rr = p["n"], p["m"], p["rr"]
    res = max(r[2] for r in rows[-n - 1:-1]); sup = min(r[3] for r in rows[-n - 1:-1])
    low_m = min(r[3] for r in rows[-m:]); high_m = max(r[2] for r in rows[-m:])
    trend_up = price > e100
    broke_up, broke_dn = price > res, price < sup

    # 1. scanner
    checks = [
        {"id": "flow", "ok": vol_ratio >= 1.2 and chg7 > 0, "fa": "ورود پول به نماد (حجم بالاتر با قیمت رو به بالا)", "en": "Money flowing in (higher volume with rising price)",
         "v": f"{vol_ratio:.1f}x"},
        {"id": "spike", "ok": spike, "fa": "جهش ناگهانی حجم معاملات", "en": "Sudden volume spike", "v": "≥1.8x" if spike else "—"},
        {"id": "break", "ok": broke_up or broke_dn, "fa": f"شکست سطح {n} روزه ({'حمایت' if broke_dn else 'مقاومت'})",
         "en": f"{n}-day level break ({'support' if broke_dn else 'resistance'})", "v": _fmt(res if not broke_dn else sup)},
        {"id": "news", "ok": abs(news["score"]) >= 12, "fa": "خبر تازهٔ اثرگذار", "en": "Fresh market-moving news", "v": f"{news['score']:+d}"},
    ]
    setup = sum(1 for x in checks if x["ok"]) >= 2

    # 2. thesis
    direction = 1 if trend_up else -1
    if direction > 0:
        entry, stop = res, low_m
        target = res + rr * (res - stop)
        th = {"dir": "long", "fa_dir": "خرید (صعودی)", "en_dir": "Long (bullish)",
              "entry_fa": f"بعد از شکست مقاومت (بسته شدن روزانه بالای سقف {n} روزه)", "entry_en": f"After a resistance break (daily close above the {n}-day high)",
              "target_fa": f"سقف قبلی؛ {rr:g} برابر ریسک", "target_en": f"Previous ceiling; {rr:g}x the risk",
              "stop_fa": f"زیر کف {m} روزه", "stop_en": f"Below the {m}-day low"}
    else:
        entry, stop = sup, high_m
        target = sup - rr * (stop - sup)
        th = {"dir": "short", "fa_dir": "فروش (نزولی)", "en_dir": "Short (bearish)",
              "entry_fa": f"بعد از شکست حمایت (بسته شدن روزانه زیر کف {n} روزه)", "entry_en": f"After a support break (daily close below the {n}-day low)",
              "target_fa": f"کف قبلی؛ {rr:g} برابر ریسک", "target_en": f"Previous floor; {rr:g}x the risk",
              "stop_fa": f"بالای سقف {m} روزه", "stop_en": f"Above the {m}-day high"}
    stop_pct = abs(entry - stop) / entry * 100 if entry else 0
    th.update({"entry": entry, "stop": stop, "target": target, "stop_pct": round(stop_pct, 2), "rr": rr,
               "status_fa": "شرط ورود برقرار است" if (broke_up if direction > 0 else broke_dn) else "منتظر شرط ورود",
               "status_en": "Entry condition is met" if (broke_up if direction > 0 else broke_dn) else "Waiting for the entry condition"})

    facts = {"price": round(price, 4), "chg7": round(chg7, 1), "rsi": round(r_, 1), "trend_up": trend_up,
             "ema50": round(e50, 4), "ema100": round(e100, 4), "vol_ratio": round(vol_ratio, 2), "news": news["score"],
             "res": round(res, 4), "sup": round(sup, 4)}
    deb = _debate(sym, facts)

    # 5. risk manager
    rchecks = [
        {"id": "rr", "ok": rr >= 1.5, "hard": True, "fa": f"نسبت ریسک به ریوارد ۱ به {rr:g}", "en": f"Risk:reward 1:{rr:g}"},
        {"id": "stop", "ok": 0.5 <= stop_pct <= 15, "hard": True, "fa": f"فاصلهٔ استاپ {stop_pct:.1f}٪ (بین ۰٫۵ و ۱۵٪)", "en": f"Stop distance {stop_pct:.1f}% (0.5–15%)"},
        {"id": "dd", "ok": full_best["mdd"] <= 30, "hard": True, "fa": f"حداکثر افت تاریخی {full_best['mdd']:.1f}٪ (سقف مجاز ۳۰٪)", "en": f"Historical max drawdown {full_best['mdd']:.1f}% (limit 30%)"},
        {"id": "oos", "ok": oos["trades"] == 0 or oos["ret"] > 0, "hard": True, "fa": f"نتیجه روی دادهٔ تست‌نشده: {oos['ret']:+.1f}٪", "en": f"Result on unseen data: {oos['ret']:+.1f}%"},
        {"id": "liq", "ok": qv24 >= 20e6, "hard": True, "fa": f"نقدشوندگی: حجم ۲۴ ساعته ${qv24/1e6:,.0f} میلیون (ریسک قفل‌شدن در صف فروش)", "en": f"Liquidity: 24h volume ${qv24/1e6:,.0f}M (risk of getting stuck)"},
        {"id": "rsi", "ok": not ((direction > 0 and r_ >= 75) or (direction < 0 and r_ <= 25)), "hard": False,
         "fa": f"RSI {r_:.0f}: ورود در نقطهٔ افراطی نیست", "en": f"RSI {r_:.0f}: not entering at an extreme"},
    ]
    approved = all(x["ok"] for x in rchecks if x["hard"])

    data = {
        "ok": True, "sym": sym, "price": price, "updated": now, "days": len(rows),
        "years": round(len(rows) / 365, 1),
        "scanner": {"checks": checks, "setup": setup, "rsi": round(r_, 1), "chg7": round(chg7, 1)},
        "analyst": {"news": news, "thesis": th, "trend_up": trend_up, "ema100": e100},
        "debate": deb,
        "risk": {"checks": rchecks, "approved": approved, "stop_pct": round(stop_pct, 2), "atr_pct": round(atr_pct(rows), 2)},
        "backtest": {
            "params": p, "default": {k: v for k, v in full_default.items() if k not in ("curve",)},
            "best": {k: v for k, v in full_best.items() if k not in ("curve",)},
            "oos": {k: v for k, v in oos.items() if k not in ("curve", "last")},
            "curve": _down(full_best["curve"]), "split_frac": round(split / len(rows), 2),
            "hold": round(100 * (price / closes[100] - 1), 1),
        },
    }
    data["chief"] = _chief(data)
    data["debate"] = dict(data["debate"])
    _persian_digits(data)
    with _lock:
        _cache[sym] = {"at": now, "data": data}
    return data


_FA = str.maketrans("0123456789%", "۰۱۲۳۴۵۶۷۸۹٪")
_FA_KEYS = ("fa", "fa_dir", "entry_fa", "target_fa", "stop_fa", "status_fa", "bull", "bear", "verdict")


def _fa(t: str) -> str:
    import re
    return re.sub(r"(?<=\d)\.(?=\d)", "٫", t).translate(_FA)


def _persian_digits(o):
    """Persian strings get Persian digits (English strings and numbers are left alone)."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k in _FA_KEYS:
                o[k] = [_fa(x) for x in v] if isinstance(v, list) else _fa(v) if isinstance(v, str) else v
            else:
                _persian_digits(v)
    elif isinstance(o, list):
        for x in o:
            _persian_digits(x)
    return o


def _chief(d):
    th, bt, rk = d["analyst"]["thesis"], d["backtest"], d["risk"]
    dir_fa = "صعودی" if th["dir"] == "long" else "نزولی"
    dir_en = "bullish" if th["dir"] == "long" else "bearish"
    if not rk["approved"]:
        fa = (f"مدیر ریسک این معامله را رد کرد. روند {dir_fa} است، ولی استراتژی تست‌شده شرط‌های ریسک را پاس نکرد. "
              "بهترین تصمیم فعلاً صبر است.")
        en = (f"The risk manager rejected this trade. The trend is {dir_en}, but the tested strategy failed the risk rules. "
              "The best decision right now is to wait.")
    elif not d["scanner"]["setup"]:
        fa = f"استراتژی تست‌شده و قابل قبول است، ولی اسکنر هنوز ستاپ کاملی ندیده. نقشه آماده است؛ فقط وقتی شرط ورود برقرار شد معنا دارد."
        en = "The strategy passed testing, but the scanner hasn't seen a full setup yet. The plan is ready; it only applies once the entry condition is met."
    else:
        fa = f"ستاپ {dir_fa} پیدا شد و مدیر ریسک تأیید کرد. حجم را طوری بگیر که اگر استاپ خورد فقط ۱٪ حسابت از دست برود."
        en = f"A {dir_en} setup was found and the risk manager approved it. Size it so a stop-out costs only 1% of your account."
    if d["debate"].get("verdict"):
        fa += " " + d["debate"]["verdict"]
        en += " " + (d["debate"].get("verdict_en") or "")
    return {"fa": fa, "en": en}


def scan_all() -> dict:
    """Quick multi-coin scan (cached 20 min): trend, 7-day change, volume ratio, breakout."""
    now = time.time()
    c = _cache.get("__scan")
    if c and now - c["at"] < 1200:
        return c["data"]

    def one(s):
        try:
            rows = _klines(s, "1d", 120)
            cl = [r[4] for r in rows]
            v20 = sum(r[5] for r in rows[-23:-3]) / 20
            vr = (sum(r[5] for r in rows[-3:]) / 3) / v20 if v20 else 1
            hi = max(r[2] for r in rows[-21:-1]); lo = min(r[3] for r in rows[-21:-1])
            e = ema(cl, 100)[-1]
            sc = (1 if vr >= 1.2 else 0) + (1 if cl[-1] > hi or cl[-1] < lo else 0) + (1 if abs(cl[-1] / cl[-8] - 1) > 0.05 else 0)
            return {"sym": s, "price": cl[-1], "chg7": round(100 * (cl[-1] / cl[-8] - 1), 1), "vol": round(vr, 2),
                    "trend": 1 if cl[-1] > e else -1, "brk": 1 if cl[-1] > hi else -1 if cl[-1] < lo else 0, "score": sc}
        except Exception:
            return None

    with ThreadPoolExecutor(5) as ex:
        out = [x for x in ex.map(one, COINS) if x]
    out.sort(key=lambda x: (-x["score"], -abs(x["chg7"])))
    data = {"ok": bool(out), "coins": out, "updated": now}
    if out:
        _cache["__scan"] = {"at": now, "data": data}
    return data
