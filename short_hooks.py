"""
short_hooks.py: a short, honest hook for the daily news Short, Reel and TikTok.

The headline of a news item is written for readers, not for someone swiping through videos.
This asks the site's AI for a short hook and one easy question in Persian and English, and
throws the answer away when it is too long or holds a number the original headline doesn't have
(example that went out: "S&P 500 above 73000"). Without AI the original headline is used.
"""
from __future__ import annotations

import json
import re

MAX_HOOK = 60
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_ADVICE = re.compile(r"\b(buy now|sell now|guaranteed|entry point|target price)\b|بخرید|بفروشید|همین حالا بخر|سود تضمینی|نقطه ورود", re.I)


def numbers(text: str) -> set:
    """All numbers in a text as plain strings: '۴۵ هزار', '45K' and '45,000' all give '45000'."""
    t = (text or "").translate(_DIGITS).replace("٬", ",").replace("٫", ".")
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)
    out = set()
    for num, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(k\b|thousand|هزار|m\b|million|میلیون|bn?\b|billion|میلیارد|tn?\b|trillion|تریلیون)?", t, re.I):
        u = unit.lower()
        mult = (1e3 if u in ("k", "thousand", "هزار") else 1e6 if u in ("m", "million", "میلیون")
                else 1e9 if u in ("b", "bn", "billion", "میلیارد") else 1e12 if u else 1)
        out.add(f"{float(num) * mult:.10g}")
    return out


def numbers_ok(text: str, source: str) -> bool:
    return numbers(text) <= numbers(source)


def shorten(text: str, limit: int = 80) -> str:
    """Cut at a word, never in the middle of one."""
    t = " ".join((text or "").split())
    if len(t) <= limit:
        return t
    return t[:limit].rsplit(" ", 1)[0].rstrip(" ،,;:؛|-") + "…"


def _clean(value, limit: int, source: str) -> str:
    t = " ".join(str(value or "").replace("<", "").replace(">", "").replace("#", "").split())
    if not t or len(t) > limit or _ADVICE.search(t) or not numbers_ok(t, source):
        return ""
    return t


def with_hooks(news: dict) -> dict:
    """A copy of the news item with hook_fa, hook_en, ask_fa and ask_en. Never raises."""
    n = dict(news or {})
    fa, en = (n.get("t") or "").strip(), (n.get("en_t") or "").strip()
    source = en or fa
    got = {}
    try:
        import ai_client
        prompt = (
            "Write the opening of a 30-second vertical news video about this headline.\n"
            f"Original headline: {source}\nPersian headline: {fa}\n\n"
            "Return JSON with exactly these keys:\n"
            f"hook_fa: natural spoken Persian, at most {MAX_HOOK} characters\n"
            f"hook_en: plain English, at most {MAX_HOOK} characters\n"
            "ask_fa: one easy question in Persian that viewers can answer in a word, at most 60 characters\n"
            "ask_en: the same question in English, at most 60 characters\n\n"
            "Rules: say only what the headline says. Use no number that is not in the original headline. "
            "Start with the surprising part or with what it means for an ordinary person. "
            "One curiosity gap that the news itself answers. No clickbait lie, no buy or sell advice, "
            "no price prediction, no emoji, no hashtag.")
        raw = ai_client.ask(prompt, json_mode=True, max_tokens=500, timeout=60)
        got = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
    except Exception:
        got = {}
    if not isinstance(got, dict):
        got = {}
    n["hook_fa"] = _clean(got.get("hook_fa"), MAX_HOOK, source)
    n["hook_en"] = _clean(got.get("hook_en"), MAX_HOOK, source)
    n["ask_fa"] = _clean(got.get("ask_fa"), 70, source)
    n["ask_en"] = _clean(got.get("ask_en"), 70, source)
    if en and fa and not numbers_ok(fa, en):     # wrong number in the translation: don't show it
        n["t"] = n["hook_fa"] or en
    return n
