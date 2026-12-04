# Nameyar / Brevhjälp bot

Telegram bot that explains letters from Swedish authorities in Persian, Arabic or English.
It runs as its own Render web service and does not touch the CryptoAI site.

## Render settings

- Root directory: `brevhjalp-bot`
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app --workers 1 --threads 8 --timeout 120`

## Environment variables (set in Render, never in code)

| Name | What |
|---|---|
| `TELEGRAM_TOKEN` | Bot token from @BotFather |
| `GROQ_API_KEY` | Groq API key |
| `ADMIN_ID` | Your own Telegram user id (gets payment alerts, can use /credit and /stats) |
| `SWISH_NUMBER` | Swish number shown to customers |
| `PRICE_SEK` | Price for one letter (default 59) |
| `PACK5_SEK` | Price for 5 letters (default 199) |
| `FREE_LETTERS` | Free letters per new user (default 1) |
| `GROQ_VISION_MODEL` | Optional: vision model name if the default is retired |

The webhook is set automatically on start from Render's public URL.

## Admin commands (only from ADMIN_ID)

- `/credit USER_ID 1` or `/credit USER_ID 5` after checking the Swish payment
- `/stats`

## Note

Balances are kept in SQLite on the service's disk. On Render's free plan that disk can be reset on redeploys,
so every credit you add is also sent to you as a message. Move to a database before real scale.
