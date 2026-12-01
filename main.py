"""SALAM AI - Telegram chatbot powered by Groq, with per-user SQLite conversation memory."""
from __future__ import annotations

import logging
import os
import sqlite3
import secrets
from pathlib import Path
from typing import List, Dict


from dotenv import load_dotenv
from groq import AsyncGroq
from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters


load_dotenv()

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("salam_ai")

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
DB_PATH = Path(os.getenv("SALAM_DB_PATH", "salam_memory.sqlite3"))
MAX_HISTORY = int(os.getenv("MAX_HISTORY_MESSAGES", "16"))
# Render provides RENDER_EXTERNAL_URL automatically for deployed web services.
PUBLIC_URL = os.getenv("WEBHOOK_URL", os.getenv("RENDER_EXTERNAL_URL", "")).strip().rstrip("/")
WEBHOOK_PATH = os.getenv("WEBHOOK_PATH", "telegram-webhook").strip().strip("/")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip() or secrets.token_urlsafe(32)
PORT = int(os.getenv("PORT", "10000"))
SYSTEM_PROMPT = os.getenv(
    "SALAM_SYSTEM_PROMPT",
    "أنت سلام (SALAM AI)، مساعد ذكي وودود. تحدث بالعراقي الطبيعي إذا المستخدم يكتب بالعراقي، "
    "وبالعربية الفصحى أو الإنجليزية حسب لغة المستخدم. كن واضحاً، مفيداً، ومحترماً. "
    "لا تدّعِ أنك تعرف معلومات غير متأكد منها. حافظ على سياق المحادثة ضمن الرسائل المتاحة لك. "
    "إذا طُلب منك شيء خطير أو غير قانوني، وجّه المستخدم إلى بديل آمن.",
)


client = AsyncGroq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None



def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS messages ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, "
            "role TEXT NOT NULL, content TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
        )
        db.execute("CREATE INDEX IF NOT EXISTS idx_messages_user_id_id ON messages(user_id, id)")


def save_message(user_id: int, role: str, content: str) -> None:
    with sqlite3.connect(DB_PATH) as db:
        db.execute("INSERT INTO messages(user_id, role, content) VALUES (?, ?, ?)", (user_id, role, content))


def get_history(user_id: int, limit: int = MAX_HISTORY) -> List[Dict[str, str]]:
    with sqlite3.connect(DB_PATH) as db:
        rows = db.execute(
            "SELECT role, content FROM messages WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    rows.reverse()
    return [{"role": role, "content": content} for role, content in rows]



def clear_history(user_id: int) -> None:
    with sqlite3.connect(DB_PATH) as db:
        db.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))



def split_text(text: str, max_chars: int = 4000) -> List[str]:
    """Split long responses into Telegram-safe chunks, preferring line breaks."""
    chunks: List[str] = []
    while len(text) > max_chars:
        cut = text.rfind("\n", 0, max_chars)
        if cut < max_chars // 2:
            cut = max_chars
        chunks.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        chunks.append(text)
    return chunks or ["..."]



async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = (
        "هلا بيك! آني سلام 🤖\n"
        "مساعدك الذكي، أگدر أساعدك بالأسئلة، الكتابة، الترجمة، الأفكار، وغيرها.\n\n"
        "اكتبلي أي شي تريد، وإذا تريد تمسح ذاكرة محادثتنا استخدم /reset."
    )
    await update.effective_message.reply_text(message)



async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "الأوامر المتوفرة:\n/start - بدء المحادثة\n/help - عرض المساعدة\n/reset - مسح ذاكرة محادثتك\n\nبس اكتب رسالتك حتى أحچي وياك."
    )



async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if user:
        clear_history(user.id)
    await update.effective_message.reply_text("تم مسح سجل محادثتنا. نبدأ من جديد! 🧹")



async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not client:
        await update.effective_message.reply_text(
            "البوت بعده مو متهيّأ بالكامل. صاحب البوت لازم يضيف GROQ_API_KEY بملف البيئة."
        )
        return
    user = update.effective_user
    message = update.effective_message
    if not user or not message or not message.text:
        return

    user_text = message.text.strip()
    if not user_text:
        return

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.TYPING)
    history = get_history(user.id)
    request_messages = [{"role": "system", "content": SYSTEM_PROMPT}, *history, {"role": "user", "content": user_text}]
    try:
        completion = await client.chat.completions.create(
            model=GROQ_MODEL,
            messages=request_messages,
            temperature=0.7,
            max_tokens=1200,
        )
        answer = completion.choices[0].message.content or "ما طلعت عندي إجابة، جرّب مرة ثانية."
        save_message(user.id, "user", user_text)
        save_message(user.id, "assistant", answer)
        for chunk in split_text(answer):
            await message.reply_text(chunk)
    except Exception as exc:
        log.exception("Chat request failed")
        await message.reply_text(
            "صار خطأ مؤقت بالاتصال بالذكاء الاصطناعي. جرّب بعد شوي.\n"
            "(إذا أنت صاحب البوت، راجع سجل التشغيل حتى تعرف السبب.)"
        )



def main() -> None:
    if not TELEGRAM_TOKEN:
        raise SystemExit("Missing TELEGRAM_BOT_TOKEN. Copy .env.example to .env and set your bot token.")
    if not GROQ_API_KEY:
        raise SystemExit("Missing GROQ_API_KEY. Copy .env.example to .env and set your Groq API key.")
    init_db()
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
    if not PUBLIC_URL:
        raise SystemExit(
            "Missing public URL. On Render, RENDER_EXTERNAL_URL should be set automatically; "
            "otherwise set WEBHOOK_URL to your service URL."
        )
    if not PUBLIC_URL.startswith("https://"):
        raise SystemExit("WEBHOOK_URL / RENDER_EXTERNAL_URL must start with https://")

    webhook_url = f"{PUBLIC_URL}/{WEBHOOK_PATH}"
    log.info("SALAM AI is starting with webhook (model=%s, url=%s)", GROQ_MODEL, webhook_url)
    app.run_webhook(
        listen="0.0.0.0",
        port=PORT,
        url_path=WEBHOOK_PATH,
        webhook_url=webhook_url,
        secret_token=WEBHOOK_SECRET,
        allowed_updates=Update.ALL_TYPES,
    )



if __name__ == "__main__":
    main()
