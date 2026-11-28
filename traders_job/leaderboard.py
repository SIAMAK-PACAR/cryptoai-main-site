"""
Top crypto traders, from the public Hyperliquid leaderboard (fully on-chain, no key needed).

Runs on GitHub's free runners (the full file is ~40 MB, too heavy for the small Render server),
picks the best traders per window (day / week / month / all time) and posts a small JSON to
/api/traders/ingest. The site checks GitHub's signed OIDC token, so there is no secret anywhere.

    python traders_job/leaderboard.py          # fetch + send to the site (in GitHub Actions)
    DRY=1 python traders_job/leaderboard.py    # fetch + write traders.json only
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone

import requests

URL = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"
WINDOWS = ("day", "week", "month", "allTime")
TOP = 30
MIN_ACCOUNT = float(os.environ.get("MIN_ACCOUNT_USD", "100000"))   # skip tiny accounts (lucky one-offs)
MIN_VOLUME = float(os.environ.get("MIN_VOLUME_USD", "250000"))     # must actually trade in the window


def f(x, d=0.0):
    try:
        return float(x)
    except Exception:
        return d


def rows_from(payload):
    rows = payload.get("leaderboardRows") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError(f"unexpected leaderboard shape: {type(payload).__name__} {list(payload)[:5] if isinstance(payload, dict) else ''}")
    return rows


def perf(row):
    """windowPerformances: [["day", {"pnl","roi","vlm"}], ...] (or a dict) -> {window: {...}}"""
    wp = row.get("windowPerformances") or {}
    items = wp.items() if isinstance(wp, dict) else [tuple(x) for x in wp if isinstance(x, (list, tuple)) and len(x) == 2]
    return {k: {"pnl": f(v.get("pnl")), "roi": f(v.get("roi")), "vlm": f(v.get("vlm"))} for k, v in items if isinstance(v, dict)}


def build(rows):
    traders = []
    for r in rows:
        addr = (r.get("ethAddress") or r.get("user") or r.get("address") or "").lower()
        if not addr.startswith("0x") or len(addr) != 42:
            continue
        p = perf(r)
        traders.append({"a": addr, "name": (r.get("displayName") or "")[:24], "av": f(r.get("accountValue")), "p": p})
    out = {}
    for w in WINDOWS:
        pool = [t for t in traders if t["av"] >= MIN_ACCOUNT and w in t["p"] and t["p"][w]["vlm"] >= MIN_VOLUME and t["p"][w]["pnl"] > 0]
        pool.sort(key=lambda t: t["p"][w]["pnl"], reverse=True)
        out[w] = [{"a": t["a"], "name": t["name"], "av": round(t["av"], 2),
                   "pnl": round(t["p"][w]["pnl"], 2), "roi": round(t["p"][w]["roi"], 5), "vlm": round(t["p"][w]["vlm"], 2),
                   "pnl_all": round(t["p"].get("allTime", {}).get("pnl", 0), 2), "roi_month": round(t["p"].get("month", {}).get("roi", 0), 5)}
                  for t in pool[:TOP]]
    return {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "Hyperliquid",
            "ranked": len(traders), "windows": out}


def oidc_token(audience):
    url, tok = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL"), os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
    if not url or not tok:
        return None
    r = requests.get(url, params={"audience": audience}, headers={"Authorization": f"bearer {tok}"}, timeout=20)
    r.raise_for_status()
    return r.json()["value"]


def main():
    for attempt in range(3):
        try:
            r = requests.get(URL, timeout=180, headers={"User-Agent": "cryptoai-site/1.0"})
            r.raise_for_status()
            rows = rows_from(r.json())
            break
        except Exception as e:
            print("fetch failed:", e, flush=True)
            if attempt == 2:
                raise
            time.sleep(20)
    out = build(rows)
    print(f"ranked traders: {out['ranked']}; " + ", ".join(f"{w}: {len(v)}" for w, v in out["windows"].items()), flush=True)
    if out["windows"].get("week"):
        t = out["windows"]["week"][0]
        print(f"best this week: {t['a']} pnl ${t['pnl']:,.0f} roi {t['roi']:.1%}", flush=True)
    with open("traders.json", "w") as fh:
        json.dump(out, fh)
    if not any(out["windows"].values()):
        sys.exit("no traders passed the filters")
    if os.environ.get("DRY"):
        return
    token = oidc_token("cryptoai-traders")
    if not token:
        print("no OIDC token (local run): saved traders.json only")
        return
    site = os.environ.get("SITE_URL", "https://cryptoai-main-site.onrender.com")
    for attempt in range(4):    # the free server may be waking up
        try:
            r = requests.post(f"{site}/api/traders/ingest", json=out, headers={"Authorization": f"Bearer {token}"}, timeout=90)
            print("site:", r.status_code, r.text[:200])
            if r.ok:
                return
        except Exception as e:
            print("site error:", e)
        time.sleep(30)
    sys.exit("could not deliver the leaderboard to the site")


if __name__ == "__main__":
    main()
