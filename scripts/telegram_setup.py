"""Finds your Telegram chat id and saves it in .env (so you never paste secrets in chat).
Before running: open your bot in Telegram, press Start, and send it any message like "hi"."""
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelgen import env

token = env.get("TELEGRAM_BOT_TOKEN", required=True)
r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30).json()
chats = [u["message"]["chat"] for u in r.get("result", []) if "message" in u]
if not chats:
    sys.exit("No message found. Open your bot in Telegram, press Start, send 'hi', then run this again.")
chat = chats[-1]
env.set_value("TELEGRAM_CHAT_ID", str(chat["id"]))
requests.post(f"https://api.telegram.org/bot{token}/sendMessage", data={"chat_id": chat["id"], "text": "Connected. I will send your reels here for approval."}, timeout=30)
print("Done. Chat id saved in .env. Check Telegram for the message.")
