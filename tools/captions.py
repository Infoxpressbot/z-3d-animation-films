#!/usr/bin/env python3
"""Burned-in captions: white bold sans, 2-3 words at a time, soft shadow, centred at ~78 % of the frame height.

  python3 tools/captions.py --words words.json --out captions.ass [--max-words 3] [--font "Montserrat ExtraBold"]
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_words  # noqa: E402

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,0,3,2,60,60,{marginv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ts(t: float) -> str:
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def chunk(words: list, max_words: int = 3, max_chars: int = 16) -> list:
    out, cur = [], []
    for w in words:
        cur.append(w)
        txt = " ".join(x[0] for x in cur)
        if re.search(r"[,.!?:;]$", w[0]) or len(cur) >= max_words or len(txt) >= max_chars:
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def build(words: list, max_words=3, font="Montserrat ExtraBold", size=72, height=1920, y_frac=0.78) -> tuple[str, list]:
    chunks = chunk(words, max_words)
    lines, events = [], []
    for i, c in enumerate(chunks):
        st = c[0][1]
        en = chunks[i + 1][0][1] if i + 1 < len(chunks) else c[-1][2] + 0.4
        en = min(en, c[-1][2] + 0.6)
        txt = " ".join(x[0] for x in c).rstrip(",.:;")
        txt = txt.replace("{", "(").replace("}", ")")
        lines.append(f"Dialogue: 0,{ts(st)},{ts(en)},Cap,,0,0,0,,{{\\blur1}}{txt}")
        events.append((st, en, txt))
    marginv = int(height * (1 - y_frac))
    return HEADER.format(font=font, size=size, marginv=marginv) + "\n".join(lines) + "\n", events


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--words", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--max-words", type=int, default=3); ap.add_argument("--font", default="Montserrat ExtraBold")
    ap.add_argument("--size", type=int, default=72)
    a = ap.parse_args(argv)
    txt, ev = build(load_words(a.words), a.max_words, a.font, a.size)
    Path(a.out).write_text(txt, encoding="utf-8")
    print(f"captions: {len(ev)} chunks -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
