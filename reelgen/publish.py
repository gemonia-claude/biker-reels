"""Upload to Supabase (public link for Instagram), then post to Instagram Reels and YouTube Shorts."""
import os
import time

import requests

from . import env
from .env import ROOT


def upload_public(path):
    """Instagram needs a public https URL for the video. Supabase Storage (free) hosts it."""
    base, key, bucket = env.get("SUPABASE_URL", required=True).rstrip("/"), env.get("SUPABASE_SERVICE_KEY", required=True), env.get("SUPABASE_BUCKET", "reels")
    name = os.path.basename(path)
    with open(path, "rb") as f:
        r = requests.post(f"{base}/storage/v1/object/{bucket}/{name}", data=f, timeout=600,
                          headers={"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": "video/mp4", "x-upsert": "true"})
    r.raise_for_status()
    return f"{base}/storage/v1/object/public/{bucket}/{name}"


def post_instagram(video_url, caption):
    host = env.get("IG_GRAPH_HOST", "https://graph.facebook.com")
    uid, tok = env.get("IG_USER_ID", required=True), env.get("IG_ACCESS_TOKEN", required=True)
    r = requests.post(f"{host}/{uid}/media", timeout=120, data={"media_type": "REELS", "video_url": video_url, "caption": caption, "share_to_feed": "true", "access_token": tok})
    r.raise_for_status()
    cid = r.json()["id"]
    for _ in range(60):  # Instagram processes the video first
        s = requests.get(f"{host}/{cid}", params={"fields": "status_code", "access_token": tok}, timeout=60).json().get("status_code")
        if s == "FINISHED":
            break
        if s == "ERROR":
            raise RuntimeError("Instagram could not process the video")
        time.sleep(5)
    r = requests.post(f"{host}/{uid}/media_publish", data={"creation_id": cid, "access_token": tok}, timeout=120)
    r.raise_for_status()
    return r.json()["id"]


def _yt_service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    tp = os.path.join(ROOT, "token.json")
    if not os.path.exists(tp):
        raise SystemExit("YouTube is not connected yet. Run: python scripts/youtube_login.py")
    creds = Credentials.from_authorized_user_file(tp)
    if not creds.valid:
        creds.refresh(Request())
        open(tp, "w").write(creds.to_json())
    return build("youtube", "v3", credentials=creds)


def post_youtube(path, title, description):
    from googleapiclient.http import MediaFileUpload
    yt = _yt_service()
    body = {"snippet": {"title": (title + " #Shorts")[:100], "description": description[:4900], "categoryId": "2"},
            "status": {"privacyStatus": (env.get("YT_PRIVACY") or "private"), "selfDeclaredMadeForKids": False}}
    req = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(path, mimetype="video/mp4", resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]
