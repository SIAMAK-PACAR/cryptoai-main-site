"""Nameyar / Brevhjälp — Telegram bot that explains Swedish official letters
in the user's own language (Persian, Arabic, English).

Hosted as its own Render web service (root directory: brevhjalp-bot).
Secrets come only from environment variables, never from code or chat.
Letter images and texts are processed in memory and never stored.
"""
import base64
import hashlib
import io
import logging
import os
import re
import sqlite3
import threading
import time

import requests
from flask import Flask, abort, request

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("brevhjalp")

TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
GROQ_KEY = os.environ.get("GROQ_API_KEY", "")
VISION_MODEL = os.environ.get("GROQ_VISION_MODEL", "qwen/qwen3.6-27b")
TEXT_MODEL = os.environ.get("GROQ_TEXT_MODEL", "qwen/qwen3.6-27b")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0") or 0)
SWISH = os.environ.get("SWISH_NUMBER", "")
PRICE = int(os.environ.get("PRICE_SEK", "59"))
PACK5 = int(os.environ.get("PACK5_SEK", "199"))
FREE = int(os.environ.get("FREE_LETTERS", "1"))
BASE_URL = (os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL", "")).rstrip("/")
DB_PATH = os.environ.get("DB_PATH", "data.db")
MAX_PAGES = 5
WAIT_FOR_MORE_PAGES = 5  # seconds to wait for more pages before explaining

API = f"https://api.telegram.org/bot{TOKEN}"
SECRET = hashlib.sha256(("brevhjalp-webhook:" + TOKEN).encode()).hexdigest()[:48]

app = Flask(__name__)

# ---------------------------------------------------------------- texts
LANGS = {"fa": "Persian (Farsi)", "ar": "Arabic", "en": "English"}
T = {
    "fa": {
        "welcome": "سلام 👋 من «نامه‌یار» هستم.\n\nاز نامه‌ای که از اداره‌های سوئد گرفتی (Försäkringskassan، Skatteverket، Migrationsverket، CSN، Kronofogden، کمون، بیمارستان، بانک، صاحبخانه…) عکس بگیر و بفرست.\n\nبه فارسی ساده بهت می‌گم:\n• نامه از کجاست و چه می‌گوید\n• چه کاری باید بکنی\n• مهلت و تاریخ‌ها\n• مبلغ‌ها و شماره پرداخت\n• یک پیش‌نویس جواب به سوئدی (اگر لازم باشد)\n\nاولین نامه رایگان است. 🎁\n📸 حالا عکس نامه را بفرست (اگر چند صفحه است، همه را پشت سر هم بفرست).",
        "choose": "زبان را انتخاب کن / اختر اللغة / Choose language:",
        "lang_set": "زبان روی فارسی تنظیم شد ✅ حالا عکس نامه را بفرست.",
        "got_page": "📄 صفحه {n} رسید. اگر صفحهٔ دیگری هست بفرست؛ وگرنه چند ثانیه صبر کن.",
        "working": "⏳ دارم نامه را می‌خوانم… معمولاً کمتر از یک دقیقه.",
        "need_pay": "نامهٔ رایگانت را استفاده کردی. 🙏\n\nقیمت:\n• یک نامه: {p} کرون\n• بستهٔ ۵ نامه: {p5} کرون\n\nپرداخت با Swish به شماره:\n{swish}\nدر توضیح Swish این کد را بنویس: {uid}\n\nبعد از پرداخت دکمهٔ زیر را بزن. صفحه‌هایی که فرستادی نگه داشته نمی‌شوند؛ بعد از تأیید دوباره بفرست.",
        "paid_btn": "✅ پرداخت کردم",
        "paid_wait": "ممنون! پرداختت بررسی می‌شود و به‌زودی خبرت می‌کنم. ⏳",
        "credited": "✅ {n} نامه به حسابت اضافه شد. حالا عکس نامه را بفرست.",
        "left": "📌 اعتبار باقی‌مانده: {n} نامه",
        "pdf_scanned": "این PDF متن قابل خواندن ندارد (اسکن است). لطفاً از صفحه‌ها عکس بگیر و بفرست.",
        "too_short": "برای توضیح، عکس نامه یا متن کامل آن را بفرست. 📸",
        "error": "متأسفم، الان نتوانستم نامه را بخوانم. چند دقیقه دیگر دوباره بفرست. اعتباری از تو کم نشد.",
        "too_many": "حداکثر {m} صفحه در هر بار. صفحه‌های اضافه نادیده گرفته شد.",
        "help": "📸 عکس نامه را بفرست (یا PDF یا متن آن).\n/lang — تغییر زبان\n/pay — خرید اعتبار\n/privacy — حریم خصوصی\n\nاین سرویس فقط توضیح می‌دهد و مشاورهٔ حقوقی نیست.",
        "privacy": "🔒 عکس‌ها و متن نامه‌ها فقط برای توضیح همان لحظه استفاده می‌شوند و ذخیره نمی‌شوند. فقط تعداد نامه‌ها و اعتبارت نگه داشته می‌شود.\nبرای پاک کردن اطلاعاتت /delete را بزن.",
        "deleted": "اطلاعاتت پاک شد. ✅",
        "footer": "ℹ️ این یک توضیح خودکار است، نه مشاورهٔ حقوقی. برای موارد مهم با خود اداره (شماره داخل نامه) تماس بگیر.",
    },
    "ar": {
        "welcome": "مرحباً 👋 أنا «نامه‌یار».\n\nصوّر الرسالة التي وصلتك من الجهات السويدية (Försäkringskassan، Skatteverket، Migrationsverket، CSN، Kronofogden، البلدية، المستشفى، البنك، المؤجر…) وأرسلها.\n\nسأشرح لك بالعربية البسيطة:\n• من أين الرسالة وماذا تقول\n• ماذا يجب أن تفعل\n• المواعيد النهائية والتواريخ\n• المبالغ وأرقام الدفع\n• مسودة رد بالسويدية (إن لزم)\n\nالرسالة الأولى مجانية. 🎁\n📸 أرسل صورة الرسالة الآن (إن كانت عدة صفحات أرسلها كلها).",
        "choose": "زبان را انتخاب کن / اختر اللغة / Choose language:",
        "lang_set": "تم اختيار العربية ✅ أرسل الآن صورة الرسالة.",
        "got_page": "📄 وصلت الصفحة {n}. إن كانت هناك صفحة أخرى أرسلها؛ وإلا انتظر بضع ثوانٍ.",
        "working": "⏳ أقرأ الرسالة الآن… عادة أقل من دقيقة.",
        "need_pay": "استخدمت رسالتك المجانية. 🙏\n\nالأسعار:\n• رسالة واحدة: {p} كرون\n• باقة ٥ رسائل: {p5} كرون\n\nادفع عبر Swish إلى الرقم:\n{swish}\nواكتب هذا الرمز في رسالة Swish: {uid}\n\nبعد الدفع اضغط الزر أدناه. الصفحات المرسلة لا تُحفظ؛ أرسلها من جديد بعد التأكيد.",
        "paid_btn": "✅ دفعت",
        "paid_wait": "شكراً! سنتحقق من الدفع ونخبرك قريباً. ⏳",
        "credited": "✅ أُضيفت {n} رسالة إلى رصيدك. أرسل صورة الرسالة الآن.",
        "left": "📌 الرصيد المتبقي: {n} رسالة",
        "pdf_scanned": "ملف PDF هذا لا يحتوي نصاً قابلاً للقراءة (ممسوح ضوئياً). صوّر الصفحات وأرسلها.",
        "too_short": "أرسل صورة الرسالة أو نصها الكامل لأشرحها لك. 📸",
        "error": "عذراً، لم أستطع قراءة الرسالة الآن. أعد الإرسال بعد بضع دقائق. لم يُخصم شيء من رصيدك.",
        "too_many": "الحد الأقصى {m} صفحات في كل مرة. تم تجاهل الصفحات الإضافية.",
        "help": "📸 أرسل صورة الرسالة (أو PDF أو نصها).\n/lang — تغيير اللغة\n/pay — شراء رصيد\n/privacy — الخصوصية\n\nهذه الخدمة للشرح فقط وليست استشارة قانونية.",
        "privacy": "🔒 تُستخدم الصور والنصوص للشرح في تلك اللحظة فقط ولا تُحفظ. نحتفظ فقط بعدد الرسائل ورصيدك.\nلحذف بياناتك اضغط /delete.",
        "deleted": "تم حذف بياناتك. ✅",
        "footer": "ℹ️ هذا شرح آلي وليس استشارة قانونية. في الأمور المهمة اتصل بالجهة نفسها (الرقم في الرسالة).",
    },
    "en": {
        "welcome": "Hi 👋 I'm Nameyar.\n\nTake a photo of a letter from a Swedish authority or company (Försäkringskassan, Skatteverket, Migrationsverket, CSN, Kronofogden, kommun, healthcare, bank, landlord…) and send it.\n\nI'll explain in plain English:\n• who sent it and what it says\n• what you need to do\n• deadlines and dates\n• amounts and payment numbers\n• a draft reply in Swedish (if needed)\n\nYour first letter is free. 🎁\n📸 Send the photo now (for several pages, send them all in a row).",
        "choose": "زبان را انتخاب کن / اختر اللغة / Choose language:",
        "lang_set": "Language set to English ✅ Now send a photo of your letter.",
        "got_page": "📄 Page {n} received. Send the next page if there is one; otherwise wait a few seconds.",
        "working": "⏳ Reading your letter… usually under a minute.",
        "need_pay": "You've used your free letter. 🙏\n\nPrices:\n• One letter: {p} SEK\n• Pack of 5 letters: {p5} SEK\n\nPay with Swish to:\n{swish}\nWrite this code in the Swish message: {uid}\n\nAfter paying, tap the button below. Pages you sent are not kept; send them again once confirmed.",
        "paid_btn": "✅ I've paid",
        "paid_wait": "Thanks! Your payment will be checked and you'll hear back soon. ⏳",
        "credited": "✅ {n} letter(s) added to your balance. Send your letter now.",
        "left": "📌 Letters left: {n}",
        "pdf_scanned": "This PDF has no readable text (it's a scan). Please send photos of the pages instead.",
        "too_short": "Send a photo of the letter or its full text and I'll explain it. 📸",
        "error": "Sorry, I couldn't read the letter right now. Please try again in a few minutes. Nothing was taken from your balance.",
        "too_many": "Up to {m} pages at a time. Extra pages were skipped.",
        "help": "📸 Send a photo of the letter (or a PDF, or its text).\n/lang — change language\n/pay — buy letters\n/privacy — privacy\n\nThis service explains letters; it is not legal advice.",
        "privacy": "🔒 Photos and letter text are used only to explain them at that moment and are not stored. Only your letter count and balance are kept.\nTo delete your data, send /delete.",
        "deleted": "Your data has been deleted. ✅",
        "footer": "ℹ️ This is an automatic explanation, not legal advice. For important matters, contact the sender (phone number in the letter).",
    },
}

SYSTEM_PROMPT = """You help immigrants in Sweden understand letters from Swedish authorities and companies
(Försäkringskassan, Skatteverket, Migrationsverket, CSN, Kronofogden, Arbetsförmedlingen, kommun,
region/healthcare, schools, banks, landlords, debt collectors, insurance, etc.).

Read the letter (images or text) carefully and answer ONLY in {lang}, in simple words and short sentences.
Use exactly these six sections, with the headings translated into {lang}:

1. Who sent it and what it is about — the sender and a short plain summary.
2. What you need to do — numbered, concrete steps. Say clearly if nothing needs to be done.
3. Dates and deadlines — every date and deadline exactly as written in the letter, and what happens if it is missed. Say clearly if there are none.
4. Money — every amount, who pays whom, and bankgiro/plusgiro/account/OCR numbers copied exactly. Say clearly if there is none.
5. How urgent — one line: "low", "important" or "urgent", and why.
6. Draft reply in Swedish — a short, polite reply the person can send, only if a reply is needed or useful. Otherwise say no reply is needed.

Rules:
- Never invent anything that is not in the letter. If a part is unreadable or missing, say so.
- Copy names of agencies, case numbers (ärendenummer), dates, amounts and payment numbers exactly.
- Briefly explain Swedish terms the first time (e.g. "beslut", "överklaga", "OCR").
- Do not give legal advice. For debts, appeals, migration or legal matters, recommend contacting the sender
  (use the phone number from the letter if there is one) or a free service such as the municipality's
  budget- och skuldrådgivning.
- If the image is not a letter or document, say so politely in one line.
- Plain text only: no markdown symbols such as **, #, or tables."""

# ---------------------------------------------------------------- storage
_db_lock = threading.Lock()


def db():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.execute(
        "CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, lang TEXT DEFAULT 'fa', "
        "used INTEGER DEFAULT 0, credits INTEGER DEFAULT 0, created INTEGER)"
    )
    con.execute("CREATE TABLE IF NOT EXISTS stats (k TEXT PRIMARY KEY, v INTEGER)")
    return con


def get_user(uid):
    with _db_lock:
        con = db()
        row = con.execute("SELECT lang, used, credits FROM users WHERE id=?", (uid,)).fetchone()
        if not row:
            con.execute("INSERT INTO users (id, created) VALUES (?, ?)", (uid, int(time.time())))
            con.commit()
            row = ("fa", 0, 0)
        con.close()
    return {"lang": row[0] or "fa", "used": row[1], "credits": row[2]}


def update_user(uid, **kw):
    get_user(uid)
    with _db_lock:
        con = db()
        for k, v in kw.items():
            if k in ("lang", "used", "credits"):
                con.execute(f"UPDATE users SET {k}=? WHERE id=?", (v, uid))
        con.commit()
        con.close()


def delete_user(uid):
    with _db_lock:
        con = db()
        con.execute("DELETE FROM users WHERE id=?", (uid,))
        con.commit()
        con.close()


def bump(k, n=1):
    with _db_lock:
        con = db()
        con.execute("INSERT INTO stats (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = v + ?", (k, n, n))
        con.commit()
        con.close()


def stats():
    with _db_lock:
        con = db()
        users = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        s = dict(con.execute("SELECT k, v FROM stats").fetchall())
        con.close()
    return users, s


# ---------------------------------------------------------------- telegram
def tg(method, **params):
    try:
        r = requests.post(f"{API}/{method}", json=params, timeout=30)
        data = r.json()
        if not data.get("ok"):
            log.warning("telegram %s failed: %s", method, data.get("description"))
        return data
    except Exception as e:  # network errors must never crash the bot
        log.warning("telegram %s error: %s", method, e)
        return {}


def send(chat_id, text, **kw):
    for i in range(0, len(text), 4000):
        tg("sendMessage", chat_id=chat_id, text=text[i:i + 4000], disable_web_page_preview=True, **kw)


def download(file_id):
    info = tg("getFile", file_id=file_id)
    path = (info.get("result") or {}).get("file_path")
    if not path:
        return None
    r = requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{path}", timeout=60)
    return r.content if r.ok else None


def to_jpeg_b64(raw):
    """Shrink big images so they fit the model's limits."""
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(raw))
        im = im.convert("RGB")
        im.thumbnail((2000, 2000))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=85)
        raw = out.getvalue()
    except Exception as e:
        log.info("image not re-encoded: %s", e)
    return base64.b64encode(raw).decode()


def pdf_text(raw):
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw))
        return "\n".join((p.extract_text() or "") for p in reader.pages[:10]).strip()
    except Exception as e:
        log.info("pdf read failed: %s", e)
        return ""


# ---------------------------------------------------------------- AI
def explain(lang, images, text):
    system = SYSTEM_PROMPT.format(lang=LANGS.get(lang, "Persian (Farsi)"))
    if images:
        content = [{"type": "text", "text": "Explain this letter." + (("\n\nExtra text:\n" + text) if text else "")}]
        content += [{"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b}"}} for b in images[:MAX_PAGES]]
        model = VISION_MODEL
    else:
        content = "Explain this letter:\n\n" + text[:20000]
        model = TEXT_MODEL
    # Groq renames models often: try the configured one, then known fallbacks.
    fallbacks = ["qwen/qwen3.6-27b", "meta-llama/llama-4-scout-17b-16e-instruct"]
    if not images:
        fallbacks.append("llama-3.3-70b-versatile")
    models = list(dict.fromkeys([model] + fallbacks))
    last = None
    for m in models:
        body = {
            "model": m,
            "temperature": 0.2,
            "max_tokens": 2500,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
        }
        tries = [dict(body, reasoning_effort="none"), body] if m.startswith("qwen/") else [body]
        for b in tries:
            r = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {GROQ_KEY}"},
                json=b,
                timeout=90,
            )
            if r.ok:
                out = r.json()["choices"][0]["message"]["content"] or ""
                out = re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()
                if out:
                    return out
            last = f"{m}: {r.status_code} {r.text[:200]}"
            log.warning("groq attempt failed %s", last)
            if r.status_code in (401, 429):
                raise RuntimeError(last)
    raise RuntimeError(last or "no model answered")


# ---------------------------------------------------------------- letter sessions
SESS = {}
_sess_lock = threading.Lock()


def has_allowance(u):
    return u["used"] < FREE or u["credits"] > 0


def pay_keyboard(lang):
    return {"inline_keyboard": [[{"text": T[lang]["paid_btn"], "callback_data": "paid"}]]}


def ask_to_pay(chat_id, uid, lang):
    send(chat_id, T[lang]["need_pay"].format(p=PRICE, p5=PACK5, swish=SWISH or "—", uid=uid),
         reply_markup=pay_keyboard(lang))


def add_page(chat_id, uid, image_b64=None, text=None):
    u = get_user(uid)
    lang = u["lang"]
    if not has_allowance(u):
        ask_to_pay(chat_id, uid, lang)
        return
    with _sess_lock:
        s = SESS.setdefault(uid, {"images": [], "texts": [], "chat": chat_id, "timer": None})
        if image_b64:
            if len(s["images"]) >= MAX_PAGES:
                send(chat_id, T[lang]["too_many"].format(m=MAX_PAGES))
                return
            s["images"].append(image_b64)
        if text:
            s["texts"].append(text)
        n = len(s["images"]) + len(s["texts"])
        if s["timer"]:
            s["timer"].cancel()
        s["timer"] = threading.Timer(WAIT_FOR_MORE_PAGES, process, args=(uid,))
        s["timer"].daemon = True
        s["timer"].start()
    if image_b64 and n > 1:
        send(chat_id, T[lang]["got_page"].format(n=n))


def process(uid):
    with _sess_lock:
        s = SESS.pop(uid, None)
    if not s:
        return
    chat_id = s["chat"]
    u = get_user(uid)
    lang = u["lang"]
    if not has_allowance(u):
        ask_to_pay(chat_id, uid, lang)
        return
    send(chat_id, T[lang]["working"])
    tg("sendChatAction", chat_id=chat_id, action="typing")
    try:
        answer = explain(lang, s["images"], "\n\n".join(s["texts"]))
    except Exception as e:
        log.error("explain failed: %s", e)
        send(chat_id, T[lang]["error"])
        if ADMIN_ID:
            send(ADMIN_ID, f"⚠️ explain failed for {uid}: {e}")
        return
    # charge only after a successful explanation
    u = get_user(uid)
    if u["used"] < FREE:
        update_user(uid, used=u["used"] + 1)
        left = None
    else:
        update_user(uid, used=u["used"] + 1, credits=max(0, u["credits"] - 1))
        left = max(0, u["credits"] - 1)
    bump("letters")
    send(chat_id, answer + "\n\n" + T[lang]["footer"])
    if left is not None:
        send(chat_id, T[lang]["left"].format(n=left))


# ---------------------------------------------------------------- update handling
def lang_keyboard():
    return {"inline_keyboard": [[
        {"text": "فارسی", "callback_data": "lang:fa"},
        {"text": "العربية", "callback_data": "lang:ar"},
        {"text": "English", "callback_data": "lang:en"},
    ]]}


def handle_admin(chat_id, text):
    parts = text.split()
    cmd = parts[0].split("@")[0]
    if cmd == "/credit" and len(parts) == 3 and parts[1].lstrip("-").isdigit() and parts[2].lstrip("-").isdigit():
        target, n = int(parts[1]), int(parts[2])
        u = get_user(target)
        update_user(target, credits=max(0, u["credits"] + n))
        bump("credits_sold", max(0, n))
        send(chat_id, f"✅ {target}: +{n} → {max(0, u['credits'] + n)}")
        if n > 0:
            send(target, T[u["lang"]]["credited"].format(n=n))
        return True
    if cmd == "/stats":
        users, s = stats()
        send(chat_id, f"👥 users: {users}\n📄 letters explained: {s.get('letters', 0)}\n💳 credits added: {s.get('credits_sold', 0)}")
        return True
    if cmd == "/adminhelp":
        send(chat_id, "/credit USER_ID N — add N letters (negative removes)\n/stats — numbers")
        return True
    return False


def handle(update):
    cb = update.get("callback_query")
    if cb:
        uid = cb["from"]["id"]
        chat_id = cb["message"]["chat"]["id"]
        data = cb.get("data", "")
        tg("answerCallbackQuery", callback_query_id=cb["id"])
        if data.startswith("lang:") and data[5:] in T:
            update_user(uid, lang=data[5:])
            send(chat_id, T[data[5:]]["lang_set"])
        elif data == "paid":
            lang = get_user(uid)["lang"]
            send(chat_id, T[lang]["paid_wait"])
            if ADMIN_ID:
                who = cb["from"].get("username") or cb["from"].get("first_name", "")
                send(ADMIN_ID, f"💳 Payment claimed by {who} (id {uid}).\nCheck Swish for code {uid}, then:\n/credit {uid} 1   or   /credit {uid} 5")
        return

    msg = update.get("message")
    if not msg or msg.get("chat", {}).get("type") != "private":
        return
    uid = msg["from"]["id"]
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or msg.get("caption") or "").strip()
    u = get_user(uid)
    lang = u["lang"]

    if text.startswith("/"):
        if uid == ADMIN_ID and handle_admin(chat_id, text):
            return
        cmd = text.split()[0].split("@")[0]
        if cmd == "/start":
            code = (msg.get("from") or {}).get("language_code", "")
            if u["used"] == 0 and u["credits"] == 0 and code in ("ar", "en"):
                update_user(uid, lang=code)
                lang = code
            send(chat_id, T[lang]["welcome"])
            send(chat_id, T[lang]["choose"], reply_markup=lang_keyboard())
        elif cmd == "/lang":
            send(chat_id, T[lang]["choose"], reply_markup=lang_keyboard())
        elif cmd == "/pay":
            ask_to_pay(chat_id, uid, lang)
        elif cmd == "/privacy":
            send(chat_id, T[lang]["privacy"])
        elif cmd == "/delete":
            delete_user(uid)
            with _sess_lock:
                SESS.pop(uid, None)
            send(chat_id, T[lang]["deleted"])
        else:
            send(chat_id, T[lang]["help"])
        return

    if msg.get("photo"):
        raw = download(msg["photo"][-1]["file_id"])
        if raw:
            add_page(chat_id, uid, image_b64=to_jpeg_b64(raw), text=text or None)
        return

    doc = msg.get("document")
    if doc:
        mime = doc.get("mime_type", "")
        raw = download(doc["file_id"])
        if not raw:
            return
        if mime.startswith("image/"):
            add_page(chat_id, uid, image_b64=to_jpeg_b64(raw), text=text or None)
        elif mime == "application/pdf":
            body = pdf_text(raw)
            if len(body) < 40:
                send(chat_id, T[lang]["pdf_scanned"])
            else:
                add_page(chat_id, uid, text=body)
        else:
            send(chat_id, T[lang]["too_short"])
        return

    if len(text) >= 120:
        add_page(chat_id, uid, text=text)
    else:
        send(chat_id, T[lang]["too_short"])


# ---------------------------------------------------------------- web
@app.get("/")
def health():
    return "Nameyar bot is running", 200


@app.post("/tg")
def webhook():
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != SECRET:
        abort(403)
    update = request.get_json(silent=True) or {}
    threading.Thread(target=_safe_handle, args=(update,), daemon=True).start()
    return "ok", 200


def _safe_handle(update):
    try:
        handle(update)
    except Exception as e:
        log.exception("update failed: %s", e)


def setup_webhook():
    if not (TOKEN and BASE_URL):
        log.warning("TELEGRAM_TOKEN or public URL missing; webhook not set")
        return
    tg("setWebhook", url=f"{BASE_URL}/tg", secret_token=SECRET,
       allowed_updates=["message", "callback_query"], drop_pending_updates=False)
    for lang_code, cmds in {
        "fa": [("start", "شروع"), ("lang", "تغییر زبان"), ("pay", "خرید اعتبار"), ("privacy", "حریم خصوصی")],
        "ar": [("start", "ابدأ"), ("lang", "تغيير اللغة"), ("pay", "شراء رصيد"), ("privacy", "الخصوصية")],
        "en": [("start", "Start"), ("lang", "Change language"), ("pay", "Buy letters"), ("privacy", "Privacy")],
    }.items():
        tg("setMyCommands", commands=[{"command": c, "description": d} for c, d in cmds], language_code=lang_code)
    tg("setMyCommands", commands=[{"command": c, "description": d} for c, d in
                                  [("start", "Start"), ("lang", "Language"), ("pay", "Buy"), ("privacy", "Privacy")]])
    log.info("webhook set to %s/tg", BASE_URL)


if os.environ.get("SKIP_WEBHOOK_SETUP") != "1":
    threading.Thread(target=setup_webhook, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
