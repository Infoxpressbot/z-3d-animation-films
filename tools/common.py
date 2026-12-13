"""Shared helpers: config loading and small utilities. Never prints secrets."""
from __future__ import annotations
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_config(path: str | os.PathLike | None = None) -> dict:
    """Read config.env (KEY=VALUE lines). Environment variables override the file."""
    p = Path(path) if path else ROOT / "config.env"
    cfg: dict = {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in list(cfg) + ["INFOXCHANGE_SKILL_KEY", "HIGGSFIELD_API_KEY", "HIGGSFIELD_API_SECRET", "ELEVENLABS_API_KEY",
                          "WATERMARK_NAME", "INFOXCHANGE_API_BASE"]:
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    cfg.setdefault("INFOXCHANGE_API_BASE", "https://infoxchangebot.com/z3d-skill")
    return cfg


def need(cfg: dict, key: str, hint: str) -> str:
    v = cfg.get(key, "")
    if not v or v.startswith("paste-") or v.startswith("<"):
        raise SystemExit(f"Missing {key} in config.env. {hint}")
    return v


def mask(v: str) -> str:
    return (v[:4] + "…" + v[-4:]) if v and len(v) > 10 else "…"


def run(cmd: list, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, **kw)


def ffprobe(path: str) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def load_words(path: str) -> list:
    """words.json = [[word, start, end], ...] (also accepts [{"word","start","end"}])."""
    w = json.load(open(path))
    if w and isinstance(w[0], dict):
        w = [[x.get("word") or x.get("text"), float(x["start"]), float(x["end"])] for x in w]
    return [[str(a), float(b), float(c)] for a, b, c in w]


def phrases(words: list, gap: float = 0.25) -> list:
    """Group words into spoken phrases split at pauses >= gap seconds. Returns [(start, end, text)]."""
    out, cur = [], [words[0]]
    for w in words[1:]:
        if w[1] - cur[-1][2] < gap:
            cur.append(w)
        else:
            out.append(cur); cur = [w]
    out.append(cur)
    return [(p[0][1], p[-1][2], " ".join(x[0] for x in p)) for p in out]
