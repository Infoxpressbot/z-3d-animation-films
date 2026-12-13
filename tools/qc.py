#!/usr/bin/env python3
"""Quality gate. Run it on the FINAL mp4 before you deliver anything. Writes qc.md and contact sheets.

  python3 tools/qc.py --video final.mp4 [--words words.json] [--voice mix/voice_stem.wav --sfx mix/sfx_stem.wav]
                      [--captions captions.ass] [--segments segments.json] [--script narration.txt]
                      [--transcript transcript.json] [--watermark "MY BRAND"] [--out-dir qc/]

Automatic checks (PASS/FAIL): technical format, clean decode, loudness and true peak, voice >= 10 dB over SFX on every
phrase, pacing, pauses, voice start and ending tail, captions vs words, frozen/duplicated frames and stutter, retime
limits, and (if given) transcript vs script.
Manual checks (the agent MUST look at the contact sheets and tick them): AI artifacts, continuity/cause, watermark
spelling, the twist reads step by step. Exit code 0 only when every automatic check passes.
"""
from __future__ import annotations
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ffprobe, load_words, phrases  # noqa: E402

T = {"min_margin": 10.0, "lufs": -13.0, "lufs_tol": 1.0, "tp_max": -1.0, "wps": (2.6, 3.1), "max_pause": 0.6,
     "tail": (0.5, 0.8), "slow": 1.10, "fast": 1.15, "cap_words": 3, "cap_sync": 0.1}


class Report:
    def __init__(self):
        self.rows = []

    def add(self, name, ok, detail):
        self.rows.append((name, "PASS" if ok is True else ("FAIL" if ok is False else str(ok)), detail))
        print(f"[{self.rows[-1][1]}] {name}: {detail}")

    @property
    def failed(self):
        return [r for r in self.rows if r[1] == "FAIL"]


def technical(v, rep):
    p = ffprobe(v)
    vs = [s for s in p["streams"] if s["codec_type"] == "video"][0]
    aus = [s for s in p["streams"] if s["codec_type"] == "audio"]
    w, h = int(vs["width"]), int(vs["height"])
    rate = eval(vs["r_frame_rate"]); avg = eval(vs["avg_frame_rate"]) if vs.get("avg_frame_rate", "0/0") != "0/0" else 0
    rep.add("Resolution 1080x1920", (w, h) == (1080, 1920), f"{w}x{h}")
    rep.add("Frame rate 30 fps constant", abs(rate - 30) < 0.01 and abs(avg - 30) < 0.05, f"r={rate:.3f} avg={avg:.3f}")
    vd = float(vs.get("duration") or p["format"]["duration"])
    if aus:
        ad = float(aus[0].get("duration") or p["format"]["duration"])
        rep.add("Audio and video same length", abs(vd - ad) <= 0.1, f"video {vd:.2f}s, audio {ad:.2f}s")
        rep.add("Audio 44.1 kHz AAC", aus[0]["codec_name"] == "aac" and aus[0]["sample_rate"] == "44100",
                f"{aus[0]['codec_name']} {aus[0]['sample_rate']} Hz")
    else:
        rep.add("Has audio", False, "no audio stream")
    err = subprocess.run(["ffmpeg", "-v", "error", "-i", v, "-f", "null", "-"], capture_output=True, text=True).stderr.strip()
    rep.add("Decodes start to end without errors", not err, "clean" if not err else err[:200])
    return vd


def loudness(v, rep):
    e = subprocess.run(["ffmpeg", "-nostats", "-i", v, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]); tp = float(re.findall(r"Peak:\s+(-?[\d.inf]+) dBFS", e)[-1])
    rep.add(f"Integrated loudness {T['lufs']} ±{T['lufs_tol']} LUFS", abs(I - T["lufs"]) <= T["lufs_tol"], f"{I:.1f} LUFS")
    rep.add(f"True peak under {T['tp_max']} dBFS", tp < T["tp_max"], f"{tp:.1f} dBFS")


def margins(words, voice, sfx, rep, outdir):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import mix as M
    vo, sx = M.load(voice), M.load(sfx)
    n = min(len(vo), len(sx)); res = M.phrase_margins(vo[:n], sx[:n], phrases(words))
    worst = sorted(res, key=lambda r: r[4])[:5]
    bad = [r for r in res if r[4] < T["min_margin"]]
    rep.add(f"Voice >= {T['min_margin']:.0f} dB over SFX on every phrase", not bad,
            f"{len(res)} phrases, worst {worst[0][4]:.1f} dB at {worst[0][5]:.2f}s" + (f"; {len(bad)} under" if bad else ""))
    json.dump([dict(start=round(a, 2), end=round(b, 2), text=t, avg_db=round(av, 1), worst_400ms_db=round(w, 1)) for a, b, t, av, w, _ in res],
              open(outdir / "phrase_margins.json", "w"), indent=1)
    return bad


def pacing(words, vdur, rep):
    first, last = words[0][1], words[-1][2]
    wps = len(words) / max(0.01, last - first)
    gaps = [(words[i + 1][1] - words[i][2], words[i][2]) for i in range(len(words) - 1)]
    mg = max(gaps) if gaps else (0, 0)
    rep.add(f"Pacing {T['wps'][0]}-{T['wps'][1]} words/s", T["wps"][0] <= wps <= T["wps"][1], f"{wps:.2f} words/s ({len(words)} words)")
    rep.add(f"No pause over {T['max_pause']}s", mg[0] <= T["max_pause"] + 0.05, f"longest {mg[0]:.2f}s at {mg[1]:.2f}s")
    rep.add("Voice starts at 0.00s", first <= 0.15, f"first word at {first:.2f}s")
    tail = vdur - last
    rep.add(f"Ending {T['tail'][0]}-{T['tail'][1]}s after last word", T["tail"][0] - 0.05 <= tail <= T["tail"][1] + 0.05, f"{tail:.2f}s")


def ass_events(path):
    ev = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("Dialogue:"):
            parts = line.split(",", 9)
            def t(s):
                h, m, sec = s.split(":"); return int(h) * 3600 + int(m) * 60 + float(sec)
            txt = re.sub(r"\{[^}]*\}", "", parts[9]).strip()
            ev.append((t(parts[1]), t(parts[2]), txt))
    return ev


def norm(s):
    return re.sub(r"[^a-z0-9']", "", s.lower())


def captions(words, cap, rep):
    ev = ass_events(cap)
    toks = [norm(w[0]) for w in words]
    ctoks = [norm(x) for e in ev for x in e[2].split()]
    rep.add("Captions match spoken words", toks == ctoks, f"{len(ctoks)} caption words vs {len(toks)} spoken"
            + ("" if toks == ctoks else f"; first difference at word {next((i for i,(a,b) in enumerate(zip(toks,ctoks)) if a!=b), min(len(toks),len(ctoks)))}"))
    over = [e for e in ev if len(e[2].split()) > T["cap_words"]]
    rep.add(f"Captions 1-{T['cap_words']} words each", not over, f"{len(ev)} captions, {len(over)} too long")
    i = 0; worst = 0.0
    for st, en, txt in ev:
        n = len(txt.split())
        if i < len(words):
            worst = max(worst, abs(st - words[i][1]))
        i += n
    rep.add(f"Caption timing within {T['cap_sync']}s of speech", worst <= T["cap_sync"] + 0.011, f"worst offset {worst:.3f}s")


def motion(v, rep, outdir, holds):
    W, H = 72, 128
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", v, "-vf", f"scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.int16)
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))
    still = d < 0.05
    runs, s = [], None
    for i, x in enumerate(list(still) + [False]):
        if x and s is None:
            s = i
        elif not x and s is not None:
            if i - s >= 3:
                runs.append((s / 30, (i - s + 1)))
            s = None
    def in_hold(t):
        return any(a - 0.05 <= t <= b + 0.05 for a, b in holds)
    frozen = [r for r in runs if not in_hold(r[0])]
    rep.add("No frozen/duplicated frame runs (3+ identical frames)", not frozen,
            "none" if not frozen else ", ".join(f"{t:.2f}s x{n}" for t, n in frozen[:12]))
    stut = []
    for k in range(0, len(d) - 30, 15):
        w = still[k:k + 30]
        t = k / 30
        if w.mean() > 0.2 and not in_hold(t) and d[k:k + 30].max() > 1.0:
            stut.append(t)
    rep.add("No stutter/judder (repeated-frame cadence)", not stut, "none" if not stut else ", ".join(f"{t:.1f}s" for t in stut[:12]))
    np.save(outdir / "frame_diff.npy", d)


def retime(segs_path, rep):
    J = json.load(open(segs_path)); segs = J["segments"]; bad = []; holds = []
    for i, s in enumerate(segs):
        fac = (s["end"] - s["start"]) / max(1e-6, s["out"] - s["in"])
        if fac > T["slow"] + 1e-3 or fac < 1 / T["fast"] - 1e-3:
            bad.append(f"#{i} {s['file']} @{s['start']:.2f}s x{fac:.2f}")
        fx = s.get("fx") or {}
        if fx.get("hold_to_end"):
            holds.append((s["start"], float(J["end"])))
    rep.add(f"Retime within {T['slow']}x slow / {T['fast']}x fast", not bad, "all segments OK" if not bad else "; ".join(bad[:10]))
    wm = [f"{s['start']:.2f}-{s['end']:.2f}s" for s in segs if (s.get("fx") or {}).get("watermark")]
    return holds, wm


def transcript_check(script, transcript, rep):
    import difflib
    st = [norm(x) for x in Path(script).read_text(encoding="utf-8").split() if norm(x)]
    j = json.load(open(transcript))
    tt = [norm(w.get("text", "")) for w in j.get("words", []) if w.get("type", "word") == "word" and norm(w.get("text", ""))] \
        or [norm(x) for x in j.get("text", "").split() if norm(x)]
    r = difflib.SequenceMatcher(a=st, b=tt).ratio()
    rep.add("Spoken words match the script (speech-to-text)", r >= 0.97, f"match {r*100:.1f}%")


def sheets(v, outdir, vdur, fps=6, cols=8, rows=5):
    sd = outdir / "sheets"; sd.mkdir(parents=True, exist_ok=True)
    for f in sd.glob("*.jpg"):
        f.unlink()
    subprocess.run(["ffmpeg", "-v", "error", "-i", v, "-vf", f"fps={fps},scale=200:-1,drawtext=text='%{{pts\\:hms}}':x=4:y=4:fontsize=14:fontcolor=yellow:box=1:boxcolor=black@0.6,tile={cols}x{rows}",
                    str(sd / "sheet_%03d.jpg")], check=True)
    return sorted(sd.glob("*.jpg"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True); ap.add_argument("--words"); ap.add_argument("--voice"); ap.add_argument("--sfx")
    ap.add_argument("--captions"); ap.add_argument("--segments"); ap.add_argument("--script"); ap.add_argument("--transcript")
    ap.add_argument("--watermark", default=""); ap.add_argument("--out-dir", default=None)
    ap.add_argument("--sheet-fps", type=int, default=6)
    a = ap.parse_args(argv)
    out = Path(a.out_dir or Path(a.video).with_suffix("").as_posix() + "_qc"); out.mkdir(parents=True, exist_ok=True)
    rep = Report()
    vdur = technical(a.video, rep)
    loudness(a.video, rep)
    words = load_words(a.words) if a.words else None
    if words:
        pacing(words, vdur, rep)
    if words and a.voice and a.sfx:
        margins(words, a.voice, a.sfx, rep, out)
    elif words:
        rep.add("Voice vs SFX per phrase", "SKIPPED", "pass --voice and --sfx stems to measure")
    if words and a.captions:
        captions(words, a.captions, rep)
    holds, wm = ([], [])
    if a.segments:
        holds, wm = retime(a.segments, rep)
    motion(a.video, rep, out, holds)
    if a.script and a.transcript:
        transcript_check(a.script, a.transcript, rep)
    sh = sheets(a.video, out, vdur, a.sheet_fps)
    if wm:
        for i, span in enumerate(wm):
            t = float(span.split("-")[0]) + 0.5
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", a.video, "-frames:v", "1", str(out / f"watermark_shot_{i+1}.png")])
    status = "PASS" if not rep.failed else "FAIL"
    md = [f"# QC report: {Path(a.video).name}", "", f"**Automatic result: {status}** ({len(rep.failed)} failing checks)", "",
          "| Check | Result | Detail |", "|---|---|---|"]
    md += [f"| {n} | {r} | {d} |" for n, r, d in rep.rows]
    md += ["", "## Manual checks (look at every sheet in sheets/ and tick each box; fix anything that fails)", "",
           f"Contact sheets: {len(sh)} files at {a.sheet_fps} fps in {out/'sheets'}", "",
           "- [ ] 1. No AI artifacts: no morphing/merging bodies, hands, animals or objects; no extra/missing limbs; nothing pops in or vanishes; no melting faces, flicker, warped text or stray lettering",
           "- [ ] 2. Motion looks smooth (no slow-motion look, no judder)",
           "- [ ] 3. Every event has a visible cause; nothing on screen contradicts the narration",
           "- [ ] 4. The twist reads step by step (cause -> spread -> result) and is the strongest set-piece",
           f"- [ ] 5. Watermark \"{a.watermark}\" appears in 1-2 shots, spelled exactly, legible at full size, not an overlay"
           + (f" (shots: {', '.join(wm)}; full-size frames saved as watermark_shot_*.png)" if wm else ""),
           "- [ ] 6. Listen to the 5 loudest moments: no clicks, pops, abrupt cut-offs; narrator clear over every effect",
           "- [ ] 7. Captions never cover the key action or the watermark; no typos",
           "", "Deliver only when the automatic result is PASS and every manual box is ticked."]
    (out / "qc.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nQC {status}. Report: {out/'qc.md'}  Sheets: {len(sh)}")
    return 0 if not rep.failed else 1


if __name__ == "__main__":
    sys.exit(main())
