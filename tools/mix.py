#!/usr/bin/env python3
"""SFX-only mix with the narrator ALWAYS on top. No music.

  python3 tools/mix.py --cues cues.json --words words.json --voice narration.wav --sfx-dir sfx/ --out-dir mix/

What it does:
  * places every sound effect from cues.json (beds, cut whooshes/risers, events) on an SFX bus
  * sidechain-ducks the SFX bus under the voice (default 9 dB, attack 10 ms, release 250 ms)
  * dips 1-4 kHz on the SFX bus while the voice speaks (speech clarity)
  * measures voice-vs-SFX loudness (K-weighted) on every spoken phrase and its worst 400 ms window and pulls the SFX
    down further on any phrase under the 10 dB margin, repeating until every phrase passes
  * writes sfx_stem.wav, voice_stem.wav, mix.wav, phrase_margins.json, sfx_log.json

cues.json:
{
  "dur": 61.5, "duck_db": 9, "eq_dip_db": 6, "bus_db": -9, "min_margin_db": 10,
  "cut_whoosh": "whoosh", "cut_riser": "riser",            # optional keys of the effects used on every cut
  "beds":   [["city_amb", 0, 30.0, -31, "city ambience", 0.6], ...],      # key, start, end, dB, label, fade_out
  "cuts":   [1.7, 3.5, ...],                                              # every shot change
  "events": [["explosion", 0.5, -12, {"label": "hook blast", "maxlen": 3.0}], ...]   # key, time, dB, options
}
Effects are looked up as <sfx-dir>/<key>.mp3|.wav (or sfx_<key>.*).
"""
from __future__ import annotations
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_words, phrases  # noqa: E402

SR = 44100


def load(f) -> np.ndarray:
    b = subprocess.run(["ffmpeg", "-v", "0", "-i", str(f), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.float32).reshape(-1, 2).copy()


def save(x, p):
    subprocess.run(["ffmpeg", "-y", "-v", "0", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", str(p)],
                   input=x.astype(np.float32).tobytes(), check=True)


def rms_db(x):
    m = np.mean(x ** 2, axis=1); w = int(0.05 * SR)
    k = np.convolve(m, np.ones(w) / w, "valid") if len(m) > w else m
    return 10 * np.log10(np.percentile(k, 95) + 1e-12)


def peak_t(x):
    m = np.mean(x ** 2, axis=1); w = int(0.02 * SR)
    return np.argmax(np.convolve(m, np.ones(w) / w, "same")) / SR


def kweight(x):
    f0 = 1681.974450955533; G = 3.999843853973347; Q = 0.7071752369554196
    K = np.tan(np.pi * f0 / SR); Vh = 10 ** (G / 20); Vb = Vh ** 0.4996667741545416; a0 = 1 + K / Q + K * K
    b1 = [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a1 = [1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]
    f0 = 38.13547087602444; Q = 0.5003270373238773; K = np.tan(np.pi * f0 / SR)
    b2 = [1, -2, 1]; a2 = [1, 2 * (K * K - 1) / (1 + K / Q + K * K), (1 - K / Q + K * K) / (1 + K / Q + K * K)]
    return lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0)


def peaking(f0, gain_db, Q):
    A = 10 ** (gain_db / 40); w0 = 2 * np.pi * f0 / SR; al = np.sin(w0) / (2 * Q)
    b = np.array([1 + al * A, -2 * np.cos(w0), 1 - al * A]); a = np.array([1 + al / A, -2 * np.cos(w0), 1 - al / A])
    return b / a[0], a / a[0]


def phrase_margins(voice, sfx, PH):
    vK = np.sum(kweight(voice) ** 2, axis=1); sK = np.sum(kweight(sfx) ** 2, axis=1)
    W4 = int(0.4 * SR); HOP = int(0.1 * SR); res = []
    for a, b, txt in PH:
        i0, i1 = int(a * SR), max(int(b * SR), int(a * SR) + 1)
        avg = 10 * np.log10(vK[i0:i1].mean() / (sK[i0:i1].mean() + 1e-15) + 1e-15)
        worst, wt = (avg, a)
        if i1 - i0 > W4:
            worst = 99
            for j in range(i0, i1 - W4 + 1, HOP):
                v = vK[j:j + W4].mean()
                if v < vK[i0:i1].mean() * 0.1:
                    continue
                m = 10 * np.log10(v / (sK[j:j + W4].mean() + 1e-15))
                if m < worst:
                    worst, wt = m, j / SR
            if worst == 99:
                worst = avg
        res.append((a, b, txt, avg, worst, wt))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cues", required=True); ap.add_argument("--words", required=True); ap.add_argument("--voice", required=True)
    ap.add_argument("--sfx-dir", required=True); ap.add_argument("--out-dir", required=True)
    a = ap.parse_args(argv)
    C = json.load(open(a.cues)); DUR = float(C["dur"]); N = int(SR * DUR)
    MIN = float(C.get("min_margin_db", 10)); out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    sdir = Path(a.sfx_dir); cache: dict = {}; PK: dict = {}

    def get(key):
        if key not in cache:
            for cand in (f"{key}.mp3", f"{key}.wav", f"sfx_{key}.mp3", f"sfx_{key}.wav"):
                if (sdir / cand).exists():
                    cache[key] = load(sdir / cand); PK[key] = peak_t(cache[key]); break
            else:
                raise SystemExit(f"Sound effect '{key}' not found in {sdir}")
        return cache[key]

    voice = load(a.voice)[:N]; voice = np.pad(voice, ((0, N - len(voice)), (0, 0)))
    bus = np.zeros((N, 2), np.float32); log = []

    def place(x, t, target_db, off, fade_in=0.0, fade_out=0.0, label=""):
        x = x * 10 ** ((target_db - rms_db(x)) / 20)
        if fade_in:
            n = min(len(x), int(fade_in * SR)); x[:n] *= np.linspace(0, 1, n)[:, None]
        if fade_out:
            n = min(len(x), int(fade_out * SR)); x[-n:] *= np.linspace(1, 0, n)[:, None]
        s = int(round((t - off) * SR))
        if s < 0:
            x = x[-s:]; s = 0
        e = min(N, s + len(x))
        if e > s:
            bus[s:e] += x[:e - s]
        log.append((round(t, 2), label))

    def event(key, t, db, align="peak", maxlen=None, fade_in=0.0, fade_out=0.0, label=""):
        x = get(key).copy()
        if maxlen:
            x = x[:int(maxlen * SR)]
        off = (PK[key] if not (maxlen and PK[key] > maxlen) else 0) if align == "peak" else (len(x) / SR if align == "end" else 0.0)
        place(x, t, db, off, fade_in, fade_out, label or key)

    for key, t0, t1, db, label, *rest in C.get("beds", []):
        src = get(key); xf = int(0.5 * SR); loop = src
        while len(loop) < int((t1 - t0) * SR) + SR:
            r = np.linspace(0, 1, xf)[:, None]
            loop = np.concatenate([loop[:-xf], loop[-xf:] * (1 - r) + src[:xf] * r, src[xf:]])
        place(loop[:int((t1 - t0) * SR)].copy(), t0, db, 0.0, 0.3, rest[0] if rest else 0.6, label)
    for t in C.get("cuts", []):
        if C.get("cut_whoosh"):
            event(C["cut_whoosh"], t, C.get("cut_whoosh_db", -17), label="whoosh on cut")
        if C.get("cut_riser"):
            event(C["cut_riser"], t, C.get("cut_riser_db", -24), align="end", fade_in=0.2, label="riser into cut")
    for key, t, db, *opt in C.get("events", []):
        o = dict(opt[0]) if opt else {}
        event(key, t, db, **{k: v for k, v in o.items() if k in ("align", "maxlen", "fade_in", "fade_out", "label")})

    PH = phrases(load_words(a.words))
    CR = 1000; M = int(DUR * CR) + 1; act = np.zeros(M)
    for s, e, _ in PH:
        act[max(0, int((s - 0.04) * CR)):int((e + 0.06) * CR)] = 1
    atk, rel = C.get("attack_ms", 10) / 1000, C.get("release_ms", 250) / 1000

    def smooth(tgt):
        aa = np.exp(-1 / (atk * CR)); ar = np.exp(-1 / (rel * CR)); y = np.zeros(M); v = 0.0
        for i in range(M):
            c = aa if tgt[i] < v else ar; v = c * v + (1 - c) * tgt[i]; y[i] = v
        return y

    def up(ctrl):
        return np.interp(np.arange(N) / SR, np.arange(M) / CR, ctrl).astype(np.float32)
    b, aa_ = peaking(2200, -float(C.get("eq_dip_db", 6)), 0.6)
    bus_dip = lfilter(b, aa_, bus, axis=0).astype(np.float32)
    extra = np.zeros(M); BUS = 10 ** (float(C.get("bus_db", -9)) / 20); DUCK = float(C.get("duck_db", 9))
    eqm = up(smooth(-60 * act).clip(-60, 0) / -60)
    for it in range(10):
        duck = up(smooth(-DUCK * act + extra))
        sfx = (bus * (1 - eqm[:, None]) + bus_dip * eqm[:, None]) * (10 ** (duck / 20))[:, None] * BUS
        res = phrase_margins(voice, sfx, PH)
        bad = [r for r in res if r[4] < MIN + 0.5]
        print(f"pass {it}: worst phrase margin {min(r[4] for r in res):.1f} dB, phrases under {MIN+0.5:.1f} dB: {len(bad)}")
        if not bad:
            break
        for s, e, _t, _avg, worst, _wt in bad:
            extra[max(0, int((s - 0.05) * CR)):int((e + 0.05) * CR)] -= min(6.0, MIN + 0.8 - worst)
    mix = voice + sfx
    save(sfx, out / "sfx_stem.wav"); save(voice, out / "voice_stem.wav"); save(mix, out / "mix.wav")
    json.dump(sorted(log), open(out / "sfx_log.json", "w"), indent=0)
    json.dump([dict(start=round(s, 2), end=round(e, 2), text=t, avg_margin_db=round(av, 1), worst_400ms_margin_db=round(w, 1))
               for s, e, t, av, w, _ in res], open(out / "phrase_margins.json", "w"), indent=1)
    q = [np.sqrt(np.mean(sfx[i:i + 4410] ** 2)) for i in range(0, N - 4410, 4410)]
    print(f"phrases {len(res)} | min avg margin {min(r[3] for r in res):.1f} dB | min worst-400ms margin {min(r[4] for r in res):.1f} dB"
          f" | quietest SFX 100ms {20*np.log10(min(q)+1e-12):.1f} dBFS | effects placed {len(log)}")
    return 0 if min(r[4] for r in res) >= MIN else 1


if __name__ == "__main__":
    sys.exit(main())
