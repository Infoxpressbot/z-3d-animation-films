<p align="center">
  <img src="assets/hero.jpg" alt="Z 3D Animation Films: type an idea, get a finished 3D short" width="100%">
</p>

<h1 align="center">Z 3D Animation Films</h1>

<p align="center">
  <b>Type an idea. Your AI agent makes a finished, viral-style 3D explainer short.</b><br>
  Hook, story, a big plot twist, a clear voice, punchy sound effects, word-by-word captions,<br>
  and your own brand name built right into the scene.
</p>

<p align="center">
  <a href="https://infoxchangebot.com"><b>Get your skill key (Content Mastermind)</b></a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#pricing">Pricing</a> ·
  <a href="#questions">Questions</a>
</p>

---

## ▶ Watch a video made with this skill

<p align="center">
  <a href="https://infoxchangebot.com/z3d-skill/watch"><img src="assets/demo_poster.jpg" alt="Play the demo video: a 3D explainer short made from one typed idea" width="320"></a>
</p>

<p align="center">
  <a href="https://infoxchangebot.com/z3d-skill/watch"><b>▶ Play it in your browser (38 s)</b></a> ·
  <a href="assets/demo.mp4">Download the mp4</a>
</p>

<p align="center"><i>💡 Think of an idea… get a video like this.</i></p>

<!-- Inline player: GitHub only shows this when it allows the tag; the poster link above always works. -->
<video src="https://infoxchangebot.com/z3d-skill/demo.mp4" poster="https://infoxchangebot.com/z3d-skill/poster.jpg" controls muted playsinline width="320"></video>

---

## What it does

You type one line, like:

> *"What happens if the power goes out for a whole year?"*
> *"What it feels like inside a tank when a grenade goes down the barrel."*

Your AI agent (Claude Code, Cursor, Codex or any agent that can read a skill folder) then:

1. **Writes the script**: a hook in the first second, a clear explanation, the consequences, an ending and a twist people don't see coming.
2. **Shows it to you first.** Nothing is spent on video until you say go.
3. **Makes every shot** in a clean, cinematic 3D style with your own Higgsfield account.
4. **Records the voice and sound effects** with your own ElevenLabs account. No music, just hard-hitting effects, and the voice always stays clearly on top.
5. **Adds captions** that pop word by word, in time with the voice.
6. **Puts your name in the scene**: painted on a truck, a door or a sign, so nobody can crop it out.
7. **Checks the whole video** (picture, sound, voice, captions, timing) and fixes anything that fails **before** it hands it to you.

You get a ready-to-post vertical MP4 (1080 × 1920) for TikTok, Reels and Shorts.

## Real frames from finished shorts

<p align="center"><img src="assets/gallery.jpg" alt="Gallery of real frames made with this skill" width="100%"></p>

## Plot twists that make sense

Most AI shorts throw in a random explosion and call it a twist. This skill gives the twist **extra seconds** and shows the cause **step by step**, so viewers actually get it and watch again.

<p align="center"><img src="assets/twist_tank.jpg" alt="A twist shown step by step: grenade down the barrel" width="100%"></p>
<p align="center"><img src="assets/twist_solar.jpg" alt="Cause to consequence: a solar storm in five beats" width="100%"></p>

## Your brand, inside the video

<p align="center"><img src="assets/watermark.jpg" alt="Your brand name painted into the scene" width="100%"></p>

## What will you make next?

<p align="center"><img src="assets/concepts.jpg" alt="Example scenes: AI concept images" width="100%"></p>

<p align="center"><sub>These four are AI concept images of ideas you could type. They are not frames from finished videos.</sub></p>

---

## What you get

| | |
|---|---|
| 🎬 **Finished video** | 1080 × 1920 MP4, about 30 to 90 seconds, ready to post |
| 🧠 **Pro script rules** | Hook, explanation, consequences, ending, big twist, spoken call to action at the end |
| 🔊 **Sound that hits** | Sound effects on every beat, with the narrator always clearly heard over them |
| 💬 **Captions** | Bold, word-by-word, timed to the voice |
| 🏷️ **Your watermark** | Your brand name placed in the scene, spelled exactly as you typed it |
| ✅ **Quality gate** | Automatic checks for length, loudness, frozen or stuttering frames, caption timing and voice clarity, plus a checklist your agent must tick before delivery |
| ♾️ **Unlimited videos per day** | 300 credits = unlimited videos for the whole day (you pay your own AI costs) |
| 🔁 **Free retries** | Crashed or need edits? Same run, no extra charge, for 7 days |

## How it works

```
 You type an idea  ─▶  Your agent checks your skill key (free)
                   ─▶  Script + shot plan shown to you for a yes
                   ─▶  First video of the day starts your 300-credit day pass (more videos that day are free)
                   ─▶  Shots, voice, sound effects and captions made on YOUR accounts
                   ─▶  Mixed, assembled and quality-checked
                   ─▶  Finished MP4 delivered to you
```

This repo is the **skill shell**: the tools that mix the sound, build captions, assemble and check the video. The production recipe (the script, twist, pacing and prompt rules that make the shorts look this good) stays private and is sent to your agent for each paid video run.

## What you need

- An **AI agent** that can use skill folders (Claude Code, Cursor, Codex, or similar)
- A **Higgsfield** account and API key, for the pictures and video clips
- An **ElevenLabs** account and API key, for the voice and sound effects
- An **Infoxchange** account with credits, for your skill key: [infoxchangebot.com](https://infoxchangebot.com)
- Python 3.10+ and ffmpeg. The setup script installs them if they're missing.

Higgsfield and ElevenLabs usage is billed by them, on your own accounts.

## Setup (about 5 minutes)

1. **Get the folder** into your agent's skills folder, for example:
   ```bash
   git clone https://github.com/Infoxpressbot/z-3d-animation-films.git
   ```
2. **Run setup:**
   ```bash
   cd z-3d-animation-films
   ./setup
   ```
   On Windows, run it from Git Bash or WSL.
3. **Get your skill key:** log in at [infoxchangebot.com](https://infoxchangebot.com), open **Content Mastermind**, and press
   **Copy key** on the **"Z 3D Animation Films skill key"** card at the top. (The same key is also on the
   [key page](https://infoxchangebot.com/z3d-skill/).)
4. **Fill in `config.env`** (setup created it for you):
   ```env
   INFOXCHANGE_SKILL_KEY=your skill key
   HIGGSFIELD_API_KEY=your Higgsfield key
   HIGGSFIELD_API_SECRET=your Higgsfield secret
   ELEVENLABS_API_KEY=your ElevenLabs key
   WATERMARK_NAME=YOUR BRAND
   ```
5. **Check it** (free):
   ```bash
   python3 tools/z3d.py check
   ```

Keep `config.env` private. It's already in `.gitignore`.

## Make your first video

Just tell your agent:

> *Use the Z 3D Animation Films skill: "What happens if the power goes out for a whole year?"*

It will show you the script and shot plan, ask for your go-ahead, then make, check and deliver the video.

## Pricing

**300 credits = unlimited videos for the whole day** (you pay your own AI costs).

- **Day pass: 300 credits** from your Infoxchange balance. The **first video you start each day** (Lagos time, WAT) starts your day pass. Every other video you start **that same day is free**, until midnight WAT.
- The next day, your first video starts a new day pass. If you don't make a video, you pay nothing.
- Top up any time at **[infoxchangebot.com/?buy=credits](https://infoxchangebot.com/?buy=credits)**. Out of credits? Your agent tells you and shows the top-up link. Nothing else is spent.
- **Charged once per day.** If your agent crashes, loses the network, or you want script or shot changes, it re-uses the same run for free for 7 days.
- **Refunded automatically** if our server can't send the recipe right after charging your day pass.
- Your Higgsfield and ElevenLabs usage is paid to them directly, on your own accounts.
- The exact price is always shown by `python3 tools/z3d.py check`, which also tells you when your day pass is active.

## Your skill key

Log in at [infoxchangebot.com](https://infoxchangebot.com) and open **Content Mastermind**. The **Z 3D Animation Films skill key** card at the top lets you:

- see and copy your key,
- see whether your day pass is active until midnight WAT,
- get the skill on GitHub (this repo) and top up credits,
- make a new key if the old one leaked (the old one stops working straight away).

Content Mastermind itself still works as before (50 credits per production kit). The skill key is separate. You can also open the key page directly at [infoxchangebot.com/z3d-skill](https://infoxchangebot.com/z3d-skill/).

## Questions

**Do I need to know how to edit video?**
No. Type the idea, approve the script, and your agent does the rest.

**Will my videos look like everyone else's?**
No. Every script, shot and twist is written for your idea, and your brand is inside the scene.

**Can I use the videos commercially?**
Yes. You own the videos you make. See [LICENSE](LICENSE) for the skill itself.

**What if a video comes out with a glitch?**
The quality gate catches frozen or stuttering frames, clips stretched too far, loud effects over the voice and caption timing problems. Your agent has to fix them before delivering. Fixes inside the same run cost no extra credits (your Higgsfield and ElevenLabs usage still applies).

**Is there music?**
No, on purpose. These shorts use sound effects only, which is what keeps viewers hooked in this style.

**Can I share my skill key?**
Please don't. It's tied to your Infoxchange balance. If it leaks, make a new one from the key card in Content Mastermind.

**How much does it cost?**
300 credits = unlimited videos for the whole day (you pay your own AI costs). Your first video of the day starts the day pass; every other video that day is free. See [Pricing](#pricing).

**Do I pay again for every video?**
No. One day pass covers every video you start that day, until midnight WAT.

**Which languages?**
The voice and captions work best in English today.

## Support

Questions or problems? Visit **[infoxchangebot.com](https://infoxchangebot.com)**.

---

<p align="center"><sub>© Infoxchange. The skill shell is licensed for personal and client use; the production recipe and server are proprietary. See <a href="LICENSE">LICENSE</a>.</sub></p>
