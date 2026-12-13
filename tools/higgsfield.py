#!/usr/bin/env python3
"""Stills and video clips with Higgsfield (your own API key id + secret, from cloud.higgsfield.ai / the Higgsfield console).

  python3 tools/higgsfield.py still --prompt-file p.txt --out runs/<id>/still1.png [--dry-run]
  python3 tools/higgsfield.py video --prompt-file clip1.txt --image runs/<id>/still1.png --seconds 10 --out runs/<id>/c1.mp4 [--dry-run]

Uses the official SDK (pip install higgsfield-client). Endpoints are set in config.env
(HIGGSFIELD_IMAGE_ENDPOINT, HIGGSFIELD_VIDEO_ENDPOINT) so you can switch models without code changes.
If your agent app has the Higgsfield connector (MCP), you can use that instead: same prompts, model "happy_wan".
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_config, need  # noqa: E402


def creds(cfg):
    kid = need(cfg, "HIGGSFIELD_API_KEY", "Create an API key in the Higgsfield console.")
    sec = need(cfg, "HIGGSFIELD_API_SECRET", "Copy the key secret shown when you create the key.")
    os.environ["HF_KEY"] = f"{kid}:{sec}"


def first_url(res: dict, kind: str) -> str:
    if kind == "video":
        v = res.get("video") or (res.get("videos") or [{}])[0]
        return v.get("url")
    im = res.get("images") or [res.get("image") or {}]
    return im[0].get("url")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["still", "video"])
    ap.add_argument("--prompt-file", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--image", action="append", default=[], help="reference image(s) for video/still")
    ap.add_argument("--seconds", type=int, default=10); ap.add_argument("--resolution", default="720p")
    ap.add_argument("--aspect", default="9:16"); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--config")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    prompt = Path(a.prompt_file).read_text(encoding="utf-8").strip()
    ep = cfg.get("HIGGSFIELD_VIDEO_ENDPOINT" if a.kind == "video" else "HIGGSFIELD_IMAGE_ENDPOINT") or \
        ("wan/v2.7/image-to-video" if a.kind == "video" else "higgsfield-ai/soul/v2/standard")
    args = {"prompt": prompt}
    if a.kind == "video":
        args.update({"duration": a.seconds, "resolution": a.resolution})
    else:
        args.update({"aspect_ratio": a.aspect})
    if a.dry_run:
        print(json.dumps({"endpoint": ep, "arguments": args, "reference_images": a.image}, indent=1)); return 0
    creds(cfg)
    import higgsfield_client as hf
    if a.image:
        urls = [hf.upload_file(p) for p in a.image]
        if a.kind == "video":
            args["image_url"] = urls[0]
        else:
            args["image_urls"] = urls
    res = hf.subscribe(ep, arguments=args)
    url = first_url(res, a.kind)
    if not url:
        raise SystemExit("Higgsfield returned no file: " + json.dumps(res)[:400])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, a.out)
    print("saved", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
