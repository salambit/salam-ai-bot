
import os
import asyncio
import requests
from threading import Thread
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")

MODEL = "llama-3.3-70b-versatile"
history = {}

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"SALAM AI is running!")

    def log_message(self, *args):
        pass

def start_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    server.serve_forever()

def ask_groq(messages):
    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": MODEL,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 1000,
        },
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بيك! أنا SALAM AI 🤖\n"
        "اسألني أي سؤال، وأنا حاضر."
    )

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_text = update.message.text

    if chat_id not in history:
        history[chat_id] = [{
            "role": "system",
            "content": (
                "You are SALAM AI, a helpful intelligent assistant. "
                "Speak Arabic, Iraqi dialect, or English according "
                "to the user's language. Be friendly and accurate."
            ),
        }]

    history[chat_id].append({
        "role": "user",
        "content": user_text,
    })

    history[chat_id] = [
        history[chat_id][0]
    ] + history[chat_id][-10:]

    try:
        answer = await asyncio.to_thread(
            ask_groq, history[chat_id]
        )
        history[chat_id].append({
            "role": "assistant",
            "content": answer,
        })
        await update.message.reply_text(answer)

    except Exception:
        await update.message.reply_text(
            "عذراً، صار خطأ مؤقت. حاول مرة ثانية."
        )

def main():
    if not TELEGRAM_TOKEN or not GROQ_API_KEY:
        raise RuntimeError("Missing API keys!")

    Thread(target=start_server, daemon=True).start()

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, chat)
    )

    print("SALAM AI is starting...")
    app.run_polling()

if __name__ == "__main__":
    main()
