#!/usr/bin/env python3
"""Sound effects with ElevenLabs (your own API key). No music, ever.

  python3 tools/sfx.py --list sfx_list.json --out runs/<id>/sfx/ [--dry-run]

sfx_list.json = [{"key": "explosion", "prompt": "huge deep explosion with metal debris tail", "seconds": 4}, ...]
Each effect is saved as <out>/<key>.mp3; cues.json refers to effects by key.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_config, need  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--config"); ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    items = json.load(open(a.list))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cfg = load_config(a.config)
    for it in items:
        dst = out / f"{it['key']}.mp3"
        body = {"text": it["prompt"], "duration_seconds": it.get("seconds"), "prompt_influence": it.get("influence", 0.5)}
        if a.dry_run:
            print("POST https://api.elevenlabs.io/v1/sound-generation", json.dumps(body)); continue
        if dst.exists() and not a.force:
            print("skip (exists)", dst); continue
        import requests
        key = need(cfg, "ELEVENLABS_API_KEY", "Get one at elevenlabs.io (Profile -> API keys).")
        r = requests.post("https://api.elevenlabs.io/v1/sound-generation", headers={"xi-api-key": key}, json=body, timeout=180)
        if r.status_code != 200:
            raise SystemExit(f"ElevenLabs error {r.status_code} on {it['key']}: {r.text[:300]}")
        dst.write_bytes(r.content); print("saved", dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
