# File formats

- `sfx_list.example.json` - effects to generate with `tools/sfx.py` (key, prompt, seconds).
- `cues.example.json` - where each effect goes, for `tools/mix.py` (beds, cuts, events; levels in dB).
- `segments.example.json` - the edit list for `tools/assemble.py` (which part of which clip plays when, plus shake / crop / hold / watermark marks).

`words.json` (made by `tools/voice.py`) is `[[word, start_seconds, end_seconds], ...]`.
