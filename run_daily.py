"""The automation. Examples:
    python run_daily.py --n 2 --watch 30     make 2 reels, send to Telegram, then watch your taps for 30 minutes
    python run_daily.py --publish-only       just post anything you already approved
    python run_daily.py --dry                make reels and send to Telegram, never post
"""
import argparse
import json
import os
import time

from reelgen import env, ideas, publish, state, stats, telegram_bot
from reelgen.env import ROOT
from reelgen.story import run as render_reel


def make(n, st):
    guidance = open(os.path.join(ROOT, "data", "guidance.txt")).read() if os.path.exists(os.path.join(ROOT, "data", "guidance.txt")) else ""
    recent = [r["meta"]["topic"] for r in list(st["reels"].values())[-3:]]
    gm = stats._gmean(st)
    prefer = [t for _, t in sorted(((stats.shrunk(v, gm), k) for k, v in stats.groups(st)["topic"].items()), reverse=True)][:2]
    for sc in ideas.generate(n, guidance, avoid=recent, prefer=prefer, styles=[stats.pick_style(st, ideas.STYLES) for _ in range(n)], formats=[stats.pick_format(st) for _ in range(n)]):
        os.makedirs(os.path.join(ROOT, "data", "scripts"), exist_ok=True)
        sp = os.path.join(ROOT, "data", "scripts", sc["id"] + ".json")
        json.dump(sc, open(sp, "w"), indent=2)
        final = render_reel(sp)
        meta = json.load(open(os.path.join(ROOT, "out", sc["id"] + ".meta.json")))
        auto = env.get("AUTO_APPROVE", "1") == "1"
        st["reels"][sc["id"]] = {"status": "approved" if auto else "pending", "file": final, "meta": meta}
        state.save(st)
        telegram_bot.send_reel(final, sc["id"], f'{meta["title"]}\n{meta["caption"]}\n\nstyle: {meta["tags"]["style"]} | hook: {meta["tags"]["hook_type"]}', buttons=not auto)
        print("auto-approved:" if auto else "sent for approval:", sc["id"])


def apply_decisions(st, wait=0):
    dec, st["tg_offset"] = telegram_bot.poll(st.get("tg_offset", 0), wait)
    for rid, d in dec:
        if rid in st["reels"] and st["reels"][rid]["status"] == "pending":
            st["reels"][rid]["status"] = d
    state.save(st)


def publish_approved(st, dry=False):
    for rid, r in st["reels"].items():
        if r["status"] != "approved" or dry:
            continue
        m, text = r["meta"], r["meta"]["caption"] + "\n\n" + " ".join(r["meta"]["hashtags"])
        posted = r.setdefault("posted", {})
        try:
            if env.get("IG_ACCESS_TOKEN") and "instagram" not in posted:
                posted["instagram"] = publish.post_instagram(publish.upload_public(r["file"]), text)
            if os.path.exists(os.path.join(ROOT, "token.json")) and "youtube" not in posted:
                posted["youtube"] = publish.post_youtube(r["file"], m["title"], text)
            r["status"] = "posted" if posted else "approved"
            r["posted_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            telegram_bot.send_text(f'Posted {rid}: {", ".join(posted) or "nowhere yet (no accounts connected)"}')
        except Exception as e:  # keep going, report it
            telegram_bot.send_text(f"Could not post {rid}: {e}")
        state.save(st)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--watch", type=int, default=0, help="minutes to keep listening for your taps")
    ap.add_argument("--publish-only", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--report", action="store_true", help="print how the posted reels are doing")
    a = ap.parse_args()
    env.load()
    st = state.load()
    if a.report:
        print(stats.report(st))
        raise SystemExit
    try:
        stats.update(st)
        stats.write_guidance(st)
        state.save(st)
    except Exception as e:
        print('stats skipped:', e)
    apply_decisions(st)
    publish_approved(st, a.dry)
    if a.n and not a.publish_only:
        make(a.n, st)
        publish_approved(st, a.dry)
    end = time.time() + a.watch * 60
    while time.time() < end:
        apply_decisions(st, wait=25)
        publish_approved(st, a.dry)
        if not any(r["status"] == "pending" for r in st["reels"].values()):
            break
    state.save(st)
