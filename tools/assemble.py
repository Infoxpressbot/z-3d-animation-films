#!/usr/bin/env python3
"""Assemble the final 1080x1920 30 fps video: clips + captions + mix, loudness to about -13 LUFS, peaks under -1 dBFS.

  python3 tools/assemble.py --segments segments.json --captions captions.ass --mix mix/mix.wav --out final.mp4
                            [--fonts-dir /path/to/Montserrat] [--target-lufs -13] [--allow-retime]

segments.json:
{ "end": 61.5,                       # video length (0.5-0.8 s after the last word)
  "segments": [ {"file": "c1.mp4", "in": 0.0, "out": 1.6, "start": 0.0, "end": 1.6,
                 "fx": {"shake": {"amp": 40, "t0": 0.4, "decay": 1.5, "dur": 1.0},   # impact camera shake (optional)
                        "crop": "w:h:x:y", "sharpen": true,                         # punch-in (optional)
                        "darken_from": 1.6, "hold_to_end": true,                    # final fade to dark + hold (optional)
                        "interpolate": false,                                       # slow-downs are interpolated unless false
                        "watermark": true}} ] }                                     # this shot carries the brand name
Speed limits: a segment may be at most 1.10x slower or 1.15x faster than shot. Beyond that the tool stops: regenerate
the clip at the right length instead (stretched footage looks choppy).
"""
from __future__ import annotations
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SLOW_MAX, FAST_MAX = 1.10, 1.15


def shake(s):
    a, t0, d, du = s["amp"], s["t0"], s.get("decay", 1.5), s.get("dur", 1.0)
    return (f"scale=1188:2112,crop=1080:1920:x='54+if(between(t,{t0},{t0+du}),{a}*sin(2*PI*14*(t-{t0}))*exp(-{d}*(t-{t0})),0)'"
            f":y='96+if(between(t,{t0},{t0+du}),{a*0.8}*sin(2*PI*12*(t-{t0})+1)*exp(-{d}*(t-{t0})),0)'")


def retime_report(segs):
    out = []
    for i, s in enumerate(segs):
        fac = (s["end"] - s["start"]) / max(1e-6, (s["out"] - s["in"]))
        bad = fac > SLOW_MAX + 1e-3 or fac < 1 / FAST_MAX - 1e-3
        out.append((i, round(fac, 3), bad))
    return out


def integrated_lufs(path: str) -> float:
    err = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    return float(m[-1])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--segments", required=True); ap.add_argument("--captions"); ap.add_argument("--mix", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--fonts-dir", default="")
    ap.add_argument("--target-lufs", type=float, default=-13.0); ap.add_argument("--allow-retime", action="store_true")
    ap.add_argument("--crf", type=int, default=18)
    a = ap.parse_args(argv)
    J = json.load(open(a.segments)); segs = J["segments"]; END = float(J["end"])
    base = Path(a.segments).resolve().parent
    rt = retime_report(segs)
    bad = [r for r in rt if r[2]]
    for i, fac, b in bad:
        print(f"segment {i}: speed factor {fac} is beyond {SLOW_MAX}x slow / {FAST_MAX}x fast")
    if bad and not a.allow_retime:
        print("Stopped: regenerate those clips at the length the narration needs (or pass --allow-retime for drafts).")
        return 2
    files = []
    for s in segs:
        f = str((base / s["file"]).resolve()) if not Path(s["file"]).is_absolute() else s["file"]
        s["_f"] = f
        if f not in files:
            files.append(f)
    inputs = sum((["-i", f] for f in files), [])
    fc = []
    for i, s in enumerate(segs):
        fx = s.get("fx") or {}
        fac = (s["end"] - s["start"]) / (s["out"] - s["in"])
        # take 0.3 s of extra source so interpolation/fps conversion never runs short; the exact frame count is cut below
        ch = f"[{files.index(s['_f'])}:v]trim={s['in']}:{s['out'] + 0.3},setpts=(PTS-STARTPTS)*{fac:.5f}"
        if fx.get("crop"):
            ch += f",crop={fx['crop']}"
        # any slow-down is motion-interpolated (never frame duplication); turn off per segment with "interpolate": false
        ch += ",minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1" if (fx.get("interpolate", True) and fac > 1.02) else ",fps=30"
        ch += ",scale=1080:1920:flags=lanczos,setsar=1"
        if fx.get("sharpen"):
            ch += ",unsharp=5:5:0.7"
        if fx.get("shake"):
            ch += "," + shake(fx["shake"]) + ",setsar=1"
        f0, f1 = round(s["start"] * 30), round(s["end"] * 30)        # frame-accurate: no drift across many cuts
        if fx.get("hold_to_end"):
            f1 = round(END * 30)
        if fx.get("darken_from") is not None:
            t0 = float(fx["darken_from"])
            ch += f",hue=s='if(lt(t\\,{t0})\\,1\\,max(0.3\\,1-0.4*(t-{t0})))':b='if(lt(t\\,{t0})\\,0\\,max(-0.8\\,-0.35*(t-{t0})))'"
        pad = max(0.0, END - s["end"]) + 0.2 if fx.get("hold_to_end") else 0.1
        ch += f",tpad=stop_mode=clone:stop_duration={pad:.3f},trim=end_frame={f1 - f0},setpts=PTS-STARTPTS"
        fc.append(ch + f"[v{i}]")
    vf = "".join(f"[v{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=1:a=0"
    if a.captions:
        cap = str(Path(a.captions).resolve()).replace(":", "\\:")
        vf += f",subtitles={cap}" + (f":fontsdir={a.fonts_dir}" if a.fonts_dir else "")
    fc.append(vf + "[vout]")
    gain = a.target_lufs - integrated_lufs(a.mix)
    ai = len(files)
    fc.append(f"[{ai}:a]aformat=sample_rates=44100:channel_layouts=stereo,apad,atrim=0:{END:.3f},volume={gain:.2f}dB,"
              "alimiter=limit=0.77:attack=3:release=60:level=false,aresample=176400,"
              "alimiter=limit=0.75:attack=1:release=40:level=false,aresample=44100[aout]")
    cmd = ["ffmpeg", "-y", "-v", "error"] + inputs + ["-i", a.mix, "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "slow", "-crf", str(a.crf), "-pix_fmt", "yuv420p", "-r", "30", "-fps_mode", "cfr",
           "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart", "-t", f"{END:.3f}", a.out]
    subprocess.run(cmd, check=True)
    print(f"assembled {a.out} ({END:.2f}s, {len(segs)} segments, audio gain {gain:+.1f} dB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
