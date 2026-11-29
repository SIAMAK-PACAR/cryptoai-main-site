"""
traders_store.py — "Top traders" leaderboard (public Hyperliquid on-chain data).

The hourly GitHub Action (traders_job/leaderboard.py) ranks traders and posts a small JSON to
/api/traders/ingest; we accept it only with GitHub's signed OIDC token for this repo's
top-traders workflow on main (same proof as the AI forecast, no secret). Live open positions of
one trader are read on demand from Hyperliquid's public info API and cached briefly.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time

ISSUER = "https://token.actions.githubusercontent.com"
AUDIENCE = "cryptoai-traders"
REPO_ID = os.environ.get("FORECAST_REPO_ID", "1431990166")
REPO_NAMES = {"siamak-pacar/cryptoai-main-site"}
WORKFLOW = "/.github/workflows/top-traders.yml@refs/heads/main"
PATH = os.environ.get("TRADERS_FILE", "/tmp/cryptoai_traders.json")
INFO_URL = "https://api.hyperliquid.xyz/info"
WINDOWS = ("day", "week", "month", "allTime")
ADDR = re.compile(r"^0x[0-9a-f]{40}$")

_jwks = None
_lock = threading.Lock()
_state = {"data": None, "received": 0.0, "last_error": None}
_pos_cache: dict = {}


def _load():
    try:
        with open(PATH) as f:
            d = json.load(f)
        _state["data"], _state["received"] = d.get("data"), float(d.get("received", 0))
    except Exception:
        pass


_load()


def verify(auth_header: str) -> dict:
    if not auth_header or not auth_header.lower().startswith("bearer "):
        raise PermissionError("missing token")
    import jwt  # PyJWT, imported lazily so a missing package never stops the site
    global _jwks
    if _jwks is None:
        _jwks = jwt.PyJWKClient(ISSUER + "/.well-known/jwks", cache_keys=True, lifespan=3600)
    token = auth_header.split(" ", 1)[1].strip()
    key = _jwks.get_signing_key_from_jwt(token).key
    claims = jwt.decode(token, key, algorithms=["RS256"], audience=AUDIENCE, issuer=ISSUER, leeway=60)
    repo = (claims.get("repository") or "").lower()
    if str(claims.get("repository_id")) != REPO_ID and repo not in REPO_NAMES:
        raise PermissionError("wrong repository")
    if (claims.get("workflow_ref") or "").lower() != f"{repo}{WORKFLOW}":
        raise PermissionError("wrong workflow")
    return claims


def _num(x, d=0.0):
    try:
        v = float(x)
        return v if v == v and abs(v) < 1e15 else d
    except Exception:
        return d


def _clean(payload: dict) -> dict:
    out = {}
    for w in WINDOWS:
        rows = []
        for r in (payload.get("windows") or {}).get(w) or []:
            a = str(r.get("a", "")).lower()
            if not ADDR.match(a):
                continue
            name = re.sub(r"[^\w .\-]", "", str(r.get("name") or ""))[:24]
            rows.append({"a": a, "name": name, "av": _num(r.get("av")), "pnl": _num(r.get("pnl")), "roi": _num(r.get("roi")),
                         "vlm": _num(r.get("vlm")), "pnl_all": _num(r.get("pnl_all")), "roi_month": _num(r.get("roi_month"))})
        out[w] = rows[:30]
    if not any(out.values()):
        raise ValueError("empty leaderboard")
    return {"generated_at": str(payload.get("generated_at", ""))[:25], "ranked": int(_num(payload.get("ranked"))),
            "source": "Hyperliquid", "windows": out}


def ingest(auth_header: str, payload: dict) -> None:
    try:
        verify(auth_header)
        data = _clean(payload)
    except Exception as e:
        _state["last_error"] = f"{type(e).__name__}: {e}"[:200]
        raise
    with _lock:
        _state["data"], _state["received"], _state["last_error"] = data, time.time(), None
        try:
            with open(PATH, "w") as f:
                json.dump({"data": data, "received": _state["received"]}, f)
        except Exception:
            pass
    try:   # survive Render restarts/sleep: keep a copy in the bot's pinned backup
        import pro
        pro.S["traders"] = {"data": data, "received": _state["received"]}
        pro.backup()
    except Exception:
        pass


def _from_backup():
    try:
        import pro
        b = pro.S.get("traders") or {}
        if b.get("data"):
            _state["data"], _state["received"] = b["data"], float(b.get("received", 0))
    except Exception:
        pass


def latest() -> dict | None:
    if not _state["data"]:
        _from_backup()
    if not _state["data"]:
        return None
    return dict(_state["data"], age_min=int((time.time() - _state["received"]) / 60))


def positions(addr: str) -> dict:
    """Live open perp positions of one wallet (public), cached 60 s."""
    addr = (addr or "").lower()
    if not ADDR.match(addr):
        raise ValueError("bad address")
    hit = _pos_cache.get(addr)
    if hit and time.time() - hit[0] < 60:
        return hit[1]
    import requests
    r = requests.post(INFO_URL, json={"type": "clearinghouseState", "user": addr}, timeout=15)
    r.raise_for_status()
    st = r.json() or {}
    out = []
    for ap in st.get("assetPositions") or []:
        p = ap.get("position") or {}
        size = _num(p.get("szi"))
        if not size:
            continue
        lev = p.get("leverage") or {}
        out.append({"coin": str(p.get("coin", ""))[:16], "side": "long" if size > 0 else "short",
                    "size": abs(size), "entry": _num(p.get("entryPx")), "value": _num(p.get("positionValue")),
                    "upnl": _num(p.get("unrealizedPnl")), "roe": _num(p.get("returnOnEquity")),
                    "lev": _num(lev.get("value")), "liq": _num(p.get("liquidationPx"), None)})
    out.sort(key=lambda x: -x["value"])
    ms = st.get("marginSummary") or {}
    data = {"address": addr, "account_value": _num(ms.get("accountValue")), "positions": out[:25], "time": int(time.time())}
    with _lock:
        if len(_pos_cache) > 500:
            _pos_cache.clear()
        _pos_cache[addr] = (time.time(), data)
    return data


def status() -> dict:
    return {"has_data": bool(_state["data"]), "age_min": int((time.time() - _state["received"]) / 60) if _state["received"] else None,
            "last_error": _state["last_error"]}
