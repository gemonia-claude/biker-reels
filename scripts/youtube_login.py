"""One-time YouTube sign-in. Needs client_secret.json (from Google Cloud) in the project folder.
Opens your browser, you click Allow, and token.json is saved (never committed)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from google_auth_oauthlib.flow import InstalledAppFlow

secret = os.path.join(ROOT, "client_secret.json")
if not os.path.exists(secret):
    sys.exit("client_secret.json not found in the project folder.")
flow = InstalledAppFlow.from_client_secrets_file(secret, ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"])
creds = flow.run_local_server(port=0)
open(os.path.join(ROOT, "token.json"), "w").write(creds.to_json())
print("YouTube connected. token.json saved.")
