"""Small JSON state file: which reels exist and what happened to them."""
import json
import os

from .env import ROOT

PATH = os.path.join(ROOT, "data", "state.json")


def load():
    if os.path.exists(PATH):
        return json.load(open(PATH, encoding="utf-8"))
    return {"reels": {}, "tg_offset": 0}


def save(st):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    json.dump(st, open(PATH, "w", encoding="utf-8"), indent=2)
