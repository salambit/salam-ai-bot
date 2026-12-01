# SALAM AI 🤖

Telegram chatbot using Groq with a lightweight SQLite conversation history per user.

## Setup

1. Install Python 3.10 or newer.
2. Copy `.env.example` to `.env` and add your keys:
   - `TELEGRAM_BOT_TOKEN`: token from Telegram's BotFather.
   - `GROQ_API_KEY`: key from the Groq console.
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run:
   ```bash
   python main.py
   ```

## Commands
- `/start` — welcome message
- `/help` — show commands
- `/reset` — clear this user's saved chat history

## Settings
- `GROQ_MODEL`: model name (default in this starter is `llama-3.3-70b-versatile`; check Groq's current model availability).
- `MAX_HISTORY_MESSAGES`: number of recent conversation messages included in context.
- `SALAM_DB_PATH`: SQLite database path.
- `SALAM_SYSTEM_PROMPT`: override assistant persona.


## Security
Never commit your `.env` file or publish API keys. If a key was exposed, revoke it and create a new one.
