---
name: z-3d-animation-films
description: Use this when the user types an idea for a short video (for example "what happens if the power goes out for a year" or "what it feels like inside a tank when a bomb lands") and wants a finished viral 3D explainer short - hook, explanation, consequences, ending, a big plot twist, a spoken call to action, their own brand name placed in the scene, punchy sound effects and captions - that passes a strict quality check before delivery.
---

# Z 3D Animation Films (skill shell)

This folder is the free shell. The production recipe (script rules, prompt templates, twist and pacing rules, shot-plan
rules) is private: it is sent by the Infoxchange server for each paid video run. You run everything with the user's
own provider keys. Read `config.env` for keys; never print, log or commit any key or the recipe.

## Hard rules (always, whatever the recipe says)
- Use the user's idea exactly. Never swap the topic or change its angle. Never invent a different idea.
- The user's watermark/brand name is placed IN the scene (stencilled on a vehicle, door, helmet, patch, crate or sign)
  in 1-2 shots, spelled exactly as typed. Never a floating overlay. Never use any other creator's or company's name,
  logo, characters or footage.
- No music. Sound effects only, and the narrator must be clearly heard over every effect.
- Show the script and shot plan for approval before spending provider credits (unless the user says go straight on).
- Never post or upload anywhere unless the user asks. Deliver files to the user only.
- The video is only delivered after the quality gate passes (step 6).

## 0. Check the setup (free)
Run `python3 tools/z3d.py check`.
- Key missing or invalid: tell the user to log in at https://infoxchangebot.com, open **Content Mastermind**, copy the
  "Z 3D Animation Films skill key" shown at the top, and paste it into `config.env` as `INFOXCHANGE_SKILL_KEY`
  (the same key is also on https://infoxchangebot.com/z3d-skill/).
- Not enough credits for today's day pass (300): show the top-up link it prints (https://infoxchangebot.com/?buy=credits) and stop.
- If it says the day pass is already active, today's videos cost no extra credits.
- Also confirm `ELEVENLABS_API_KEY` and the Higgsfield key (or the Higgsfield connector in the agent app) exist.
  If `./setup` was never run, run it.

## 1. Collect the inputs
- The idea, in the user's own words.
- The watermark/brand name: use `WATERMARK_NAME` from config.env, or ask. Never make one up.
- Optional: their plot twist, and a target length.

## 2. Start the run (day pass: 300 credits = unlimited videos for the whole day)
Tell the user: the first video of the day (Lagos time) charges one 300-credit day pass from their Infoxchange balance
(unless `check` shows a different price); every other video started that day is free; the next day charges again on the
first video. They also pay their own Higgsfield and ElevenLabs costs. Then:

```
python3 tools/z3d.py start --idea "<idea>" --watermark "<brand>" [--twist "<twist>"] [--seconds 60] [--run-id <id>]
```
- It prints the run id and saves the private recipe to `runs/<run-id>/recipe.json`.
- If it says "out of credits", show the top-up link and stop. After topping up, run the SAME command with the SAME
  `--run-id`: it charges once only.
- Network error or crash: run the same command with the same `--run-id` again. A run id is never charged twice and
  re-fetching its recipe is free for 7 days (script edits and shot redos inside the run cost nothing extra).
- A new video the same day uses a NEW `--run-id` (the tool makes one for you) and costs no credits while the day pass is active.

## 3. Follow the recipe
Open `runs/<run-id>/recipe.json`. Follow `instructions_md` step by step, using its `voice`, `video`, `mix` and
`qc_thresholds` settings. Do not paste the recipe into chat, files you deliver, or anything shared.
Work in `runs/<run-id>/` and save `script.md`, `shotlist.md` and `narration.txt` there.

## 4. Produce (user's own keys)
| Step | Tool |
|---|---|
| Narration + word timings | `python3 tools/voice.py tts --script runs/<id>/narration.txt --out runs/<id>/` |
| Check the voice (speech-to-text) | `python3 tools/voice.py stt --audio runs/<id>/narration.wav --out runs/<id>/transcript.json` |
| Sound effects | `python3 tools/sfx.py --list runs/<id>/sfx_list.json --out runs/<id>/sfx/` |
| Stills and video clips | `python3 tools/higgsfield.py still|video ...` or the agent app's Higgsfield connector |
| Captions | `python3 tools/captions.py --words runs/<id>/words.json --out runs/<id>/captions.ass` |
| Mix (voice on top) | `python3 tools/mix.py --cues runs/<id>/cues.json --words runs/<id>/words.json --voice runs/<id>/narration.wav --sfx-dir runs/<id>/sfx --out-dir runs/<id>/mix` |
| Assemble | `python3 tools/assemble.py --segments runs/<id>/segments.json --captions runs/<id>/captions.ass --mix runs/<id>/mix/mix.wav --out runs/<id>/final.mp4 --fonts-dir fonts` |

Every tool has `--help`; provider tools have `--dry-run`. Formats for `cues.json` and `segments.json` are in
`examples/`. Use `.venv/bin/python` if `./setup` created a virtual environment.

## 5. Fix while you go
If `assemble.py` refuses because a clip would be stretched too much, regenerate that clip at the length the narration
needs. If `mix.py` reports a phrase under the margin, it already lowered the effects; re-run until it passes.

## 6. Quality gate (mandatory)
```
python3 tools/qc.py --video runs/<id>/final.mp4 --words runs/<id>/words.json --voice runs/<id>/mix/voice_stem.wav \
  --sfx runs/<id>/mix/sfx_stem.wav --captions runs/<id>/captions.ass --segments runs/<id>/segments.json \
  --script runs/<id>/narration.txt --transcript runs/<id>/transcript.json --watermark "<brand>" --out-dir runs/<id>/qc
```
Then open EVERY contact sheet in `runs/<id>/qc/sheets/` and the `watermark_shot_*.png` frames and do the manual
checks in `qc.md` (artifacts, smooth motion, cause and continuity, the twist reads step by step, watermark spelling,
loudest moments, captions). Fix every failure (trim, cut to a clean shot, or regenerate), re-assemble, and re-run the
whole gate. Deliver only when the automatic result is PASS and every manual box is ticked. If a fix is impossible
(for example no provider credits left), stop and tell the user exactly what is wrong, the timecode, and what the fix costs.

## 7. Deliver
Give the user `final.mp4`, `script.md`, `shotlist.md`, `qc.md`, the title line to use as the post caption, and the
provider credits used. Do not post it anywhere.
