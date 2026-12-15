# biker-reels (@dedsecbiker)

Automated, free-stack Instagram reels: 1-bit glitch look, mascot host, riding tips.

## Status
- [x] Renderer: script JSON -> 1080x1920 mp4 (captions, mascot, glitch, generated beat)
- [x] Voice: free `edge-tts` voiceover (run on a machine with internet)
- [ ] Script generator (Gemini free tier) - writes tips in the channel voice
- [ ] Telegram approval bot
- [ ] Supabase upload + Instagram Graph API publish
- [ ] Analytics loop + comment-to-DM
- [ ] Daily scheduler (Windows Task Scheduler)

## Run (needs Python 3.10+ and ffmpeg on PATH)
```
pip install -r requirements.txt
python -m reelgen.pipeline scripts/tip_001.json out/tip_001.mp4          # silent test (beat only)
python -m reelgen.pipeline scripts/tip_001.json out/tip_001.mp4 --voice  # with voiceover
```

## Script format
See `scripts/tip_001.json`. Scenes: `hook`, `road` (focus: pothole_look | pothole | gap),
`card` (terminal text), `cta`. Captions are timed from the voice audio.

## Secrets
Copy `.env.example` to `.env` (gitignored). Never commit keys.

## Brand
Mascot: `assets/mascot.jpg` (own artwork). Look: 1-bit dither, glitch, acid green + magenta accents.
