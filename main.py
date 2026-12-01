
import os
import requests
from flask import Flask, request
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GROQ_KEY = os.environ["GROQ_API_KEY"]
PORT = int(os.environ.get("PORT", 10000))
WEBHOOK_URL = os.environ["WEBHOOK_URL"]

app = Flask(__name__)
bot_app = None
history = {}

def ask_ai(messages):
    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {GROQ_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": "llama-3.3-70b-versatile",
            "messages": messages,
            "max_tokens": 1000,
            "temperature": 0.7,
        },
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بيك 🤖\nأنا SALAM AI، مساعدك الذكي. شلون أگدر أساعدك؟"
    )

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    text = update.message.text

    if chat_id not in history:
        history[chat_id] = [{
            "role": "system",
            "content": (
                "You are SALAM AI, a smart and friendly assistant. "
                "Reply in Iraqi Arabic when the user speaks Iraqi Arabic. "
                "Also support Arabic and English. Be helpful and accurate."
            )
        }]

    history[chat_id].append({"role": "user", "content": text})
    history[chat_id] = [history[chat_id][0]] + history[chat_id][-10:]

    try:
        answer = await __import__("asyncio").to_thread(
            ask_ai, history[chat_id]
        )
        history[chat_id].append({
            "role": "assistant",
            "content": answer
        })
        await update.message.reply_text(answer)
    except Exception:
        await update.message.reply_text(
            "صار خطأ مؤقت، حاول مرة ثانية."
        )

@app.get("/")
def home():
    return "SALAM AI is running!"

@app.post("/webhook")
async def webhook():
    update = Update.de_json(
        request.get_json(force=True),
        bot_app.bot
    )
    await bot_app.process_update(update)
    return "OK"

async def initialize():
    global bot_app
    bot_app = Application.builder().token(TOKEN).build()
    bot_app.add_handler(CommandHandler("start", start))
    bot_app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, chat)
    )
    await bot_app.initialize()
    await bot_app.start()
    await bot_app.bot.set_webhook(WEBHOOK_URL + "/webhook")

if __name__ == "__main__":
    import asyncio
    from threading import Thread

    asyncio.run(initialize())
    app.run(host="0.0.0.0", port=PORT)
