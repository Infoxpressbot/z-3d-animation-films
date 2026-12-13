#!/usr/bin/env python3
"""Talk to your Infoxchange account: check your skill key and start a paid video run.

  python3 tools/z3d.py check
  python3 tools/z3d.py start --idea "What happens if the power goes out for a year" [--watermark "MY BRAND"]
                             [--twist "..."] [--seconds 60] [--run-id my-run-001]
  python3 tools/z3d.py status --run-id my-run-001

Pricing is a DAY PASS: the first video you start on a calendar day (Lagos time, WAT) charges 300 credits once from your
Infoxchange balance. Every other video you start the same day is free (you pay your own Higgsfield and ElevenLabs
costs). The next day charges again on your first video. 'start' saves the private recipe to runs/<run-id>/recipe.json.
Running 'start' again with the same run id and the same idea is always FREE (for 7 days), so a crash or a retry never
charges twice. The recipe is licensed to you for your own videos: do not share it.
"""
from __future__ import annotations
import argparse
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, load_config, need  # noqa: E402

UA = "z3d-skill-shell/1.0"


def call(cfg: dict, path: str, body: dict, opener=urllib.request.urlopen) -> tuple[int, dict]:
    key = need(cfg, "INFOXCHANGE_SKILL_KEY", "Get your key at https://infoxchangebot.com/z3d-skill/")
    url = cfg["INFOXCHANGE_API_BASE"].rstrip("/") + path
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": UA})
    last = None
    for attempt in range(4):   # safe to retry: the server charges a run id only once
        try:
            with opener(req, timeout=40) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                j = json.loads(e.read() or b"{}")
            except Exception:
                j = {"ok": False, "error": f"http_{e.code}", "message": "The Infoxchange server refused the request."}
            if e.code in (502, 503, 504) and attempt < 3:
                time.sleep(2 * (attempt + 1)); continue
            return e.code, j
        except Exception as e:  # network problem: retry the SAME run id (never double-charged)
            last = e
            time.sleep(2 * (attempt + 1))
    return 0, {"ok": False, "error": "network", "message": f"Could not reach Infoxchange ({type(last).__name__}). "
               "Check your internet and run the same command again; you will not be charged twice."}


def say(st: int, j: dict) -> None:
    if j.get("ok"):
        return
    print(f"\n✋ {j.get('message') or j.get('error')}")
    if j.get("topup_url"):
        print(f"   Top up here: {j['topup_url']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "start", "status"])
    ap.add_argument("--idea", default="")
    ap.add_argument("--watermark", default="")
    ap.add_argument("--twist", default="")
    ap.add_argument("--seconds", type=int, default=None)
    ap.add_argument("--run-id", default="")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default=None, help="where to save the recipe (default runs/<run-id>/recipe.json)")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    if a.cmd == "check":
        st, j = call(cfg, "/v1/key/check", {})
        if j.get("ok"):
            price = j.get("day_pass_credits", j.get("credits_per_run", 300))
            dp = j.get("day_pass") or {}
            print(f"✅ Skill key OK (…{j['last4']}). Balance: {j['balance']} credits.")
            if dp.get("active"):
                print(f"   Day pass ACTIVE until {dp.get('ends_text', 'midnight WAT')}: make as many videos as you like today, no extra credits.")
            elif j.get("enough_credits"):
                print(f"   No day pass yet today. Your first video today charges {price} credits (unlimited videos until midnight WAT).")
            else:
                print(f"   Not enough credits for today's day pass ({price}). Top up: {j['topup_url']}")
        say(st, j)
        return 0 if j.get("ok") else 1
    if a.cmd == "status":
        st, j = call(cfg, "/v1/run/status", {"run_id": a.run_id})
        print(json.dumps(j, indent=1)); return 0 if j.get("ok") else 1
    wm = a.watermark or cfg.get("WATERMARK_NAME", "")
    if not a.idea.strip():
        print("Please give the video idea with --idea \"...\""); return 2
    if not wm.strip() or wm.startswith("paste-"):
        print("Please give your watermark/brand name with --watermark or WATERMARK_NAME in config.env"); return 2
    run_id = a.run_id or time.strftime("z3d-%Y%m%d-%H%M%S-") + secrets.token_hex(3)
    body = {"run_id": run_id, "idea": a.idea, "watermark": wm, "twist": a.twist}
    if a.seconds:
        body["target_seconds"] = a.seconds
    st, j = call(cfg, "/v1/run/start", body)
    if not j.get("ok"):
        say(st, j); print(f"   (run id: {run_id} - reuse it to retry without a second charge)"); return 1
    out = Path(a.out) if a.out else ROOT / "runs" / run_id / "recipe.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(j["recipe"], indent=1, ensure_ascii=False), encoding="utf-8")
    try:
        out.chmod(0o600)
    except OSError:
        pass
    dp = j.get("day_pass") or {}
    until = dp.get("ends_text", "midnight WAT")
    if j.get("replay"):
        print(f"✅ Run {run_id} recipe fetched again (no charge).")
    elif j.get("charged"):
        print(f"✅ Run started: {run_id}. Day pass bought: charged {j['credits_charged']} credits. "
              f"Unlimited videos until {until}. Balance now {j['balance']}.")
    else:
        print(f"✅ Run started: {run_id}. Covered by today's day pass (no charge, active until {until}). Balance {j['balance']}.")
    print(f"   Recipe saved to {out} (private - do not share). Free re-fetch until "
          f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(j['free_refetch_until']))}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
