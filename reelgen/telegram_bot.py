"""Telegram approval: send each reel with Approve / Reject buttons, read your taps."""
import requests

from . import env


def _api(method, **kw):
    token = env.get("TELEGRAM_BOT_TOKEN", required=True)
    return requests.post(f"https://api.telegram.org/bot{token}/{method}", timeout=120, **kw)


def send_reel(path, reel_id, caption, buttons=True):
    chat = env.get("TELEGRAM_CHAT_ID", required=True)
    kb = {"inline_keyboard": [[{"text": "Approve", "callback_data": f"ok:{reel_id}"}, {"text": "Reject", "callback_data": f"no:{reel_id}"}]]}
    import json
    with open(path, "rb") as f:
        r = _api("sendVideo", data={"chat_id": chat, "caption": caption[:900], **({"reply_markup": json.dumps(kb)} if buttons else {}), "supports_streaming": "true"}, files={"video": f})
    r.raise_for_status()


def send_text(text):
    _api("sendMessage", data={"chat_id": env.get("TELEGRAM_CHAT_ID", required=True), "text": text})


def poll(offset, wait=0):
    """Return (decisions, new_offset). decisions = [(reel_id, 'approved'|'rejected')]."""
    r = _api("getUpdates", data={"offset": offset, "timeout": wait, "allowed_updates": '["callback_query"]'})
    r.raise_for_status()
    out = []
    for u in r.json().get("result", []):
        offset = u["update_id"] + 1
        cq = u.get("callback_query")
        if not cq:
            continue
        act, _, rid = cq["data"].partition(":")
        out.append((rid, "approved" if act == "ok" else "rejected"))
        _api("answerCallbackQuery", data={"callback_query_id": cq["id"], "text": "Approved" if act == "ok" else "Rejected"})
    return out, offset
