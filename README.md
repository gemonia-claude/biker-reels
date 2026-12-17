# biker-reels (@dedsecbiker)

Free automation that makes calm, low-poly 3D biker story reels and posts them. Rules are in `style.md`.

## What a reel is
A rider (Arjun) has a small biking incident. His talking helmet sidekick (Bolt) explains how it could have been avoided and what to do. One prop screen shows the key tip. Every reel is tagged with its style (`lowpoly3d`) so styles can be compared later.

## Status
- [x] Step 1: Python, ffmpeg, Node.js installed on the laptop
- [x] Step 2: story reel pipeline (voice, 3D render, captions, music, mix)
- [ ] Step 3: Telegram approval bot
- [ ] Step 4: Instagram posting (Meta developer app)
- [ ] Step 5: YouTube Shorts posting (Google Cloud, YouTube Data API v3)
- [ ] Step 6: learning loop (read stats, make more of what works)

## Windows: first time
1. Double-click `setup_windows.bat` and wait until it says ALL DONE.
2. Double-click `run_reel.bat` to make the test reel. The video appears in the `out` folder.

## Files
- `scripts/story_001.json`: the story (lines, speakers, emphasis words, post caption, hashtags)
- `reelgen/story.py`: voice (Kokoro, free and offline), music, mixing, calls the renderer
- `web/scene.js`: the 3D world, characters, lipsync, prop screen, captions
- `out/`: finished videos and `*.meta.json` (style tag, caption, hashtags)

## Secrets
Copy `.env.example` to `.env`. Never commit `.env` and never paste keys in chat.
