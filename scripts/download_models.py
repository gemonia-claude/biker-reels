"""Download the free offline voice model (about 120 MB, one time)."""
import os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = ["kokoro-v1.0.int8.onnx", "voices-v1.0.bin"]

os.makedirs(os.path.join(ROOT, "models"), exist_ok=True)
for f in FILES:
    dest = os.path.join(ROOT, "models", f)
    if os.path.exists(dest) and os.path.getsize(dest) > 1_000_000:
        print("already have", f)
        continue
    print("downloading", f, "...")
    urllib.request.urlretrieve(BASE + f, dest)
    print("ok", f, os.path.getsize(dest) // 1_000_000, "MB")
print("Models ready.")
