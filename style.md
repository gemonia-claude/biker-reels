# style.md: rules for the biker reels automation

These rules apply to every script, render, message and instruction in this project.

## Goal
A free automation that makes short animated biker reels and posts them to Instagram Reels and YouTube Shorts.

## Workflow
1. Study the last posted reels (views, saves, shares, likes).
2. Write new scripts in the owner's voice.
3. Make the animation, voice and word-by-word captions.
4. Send the batch to the Telegram bot. The owner approves or rejects with one tap.
5. Post approved reels to Instagram and YouTube automatically.
6. Find the best reels and make more like them.
7. Later: when someone comments a keyword, send them a DM.

## Reel format
- A short skit with two original characters: a rider and a talking helmet sidekick.
- The rider has a random biking incident. Then the sidekick explains how it could have been avoided and what to do.
- Calm look, relaxed voice, minimal captions, one prop screen for the key tip.
- Start with low-poly 3D.
- Tag every reel with its style (for example `style: lowpoly3d`) so styles can be compared later and the best one kept.
- Never reuse a known character, mascot or logo from someone else. Original characters only.

## Rules
- Everything must be free. No paid APIs, no video generation credits.
- Runs on the owner's Windows laptop (RTX 4050). Python and ffmpeg are installed by following the steps in order.
- Start with 1 to 3 reels a day, not 15.
- Secrets live only in a local `.env` file. Never paste them in chat, never commit them.
- No em dashes anywhere (scripts, captions, messages, docs).
- Give one clear recommendation, not many options.

## How to guide the owner (a beginner)
- Give every step one at a time, in simple words: what to click and what to type.
- Wait for the owner to say "done" before the next step.
- Order: 1) Install Python and ffmpeg. 2) Build one test reel to approve. 3) Telegram approval bot. 4) Instagram posting (Meta developer app). 5) YouTube posting (Google Cloud project, YouTube Data API v3, OAuth; check whether uploads from a new project are still forced to private; do a private test first). 6) Learning step: read stats and make more of what works.
