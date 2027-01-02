# FinNordic reels v4

Tekst-reels uden ansigt med original musik.

Render: `python3 tools/make_reel.py scripts/<fil>.json <outdir> [id ...]`
Kræver: pillow, numpy, scipy, ffmpeg. Videoer lægges i reels_v4/ og hentes af Buffer via raw.githubusercontent.com.

## v5 (fra 30. dec. 2026)
`tools/reel_v5.py` bruges automatisk, når et manus har `"speak": true`, `items` eller `split`:
- `items` + `mode` (`check`, `num`, `calc`, `x`): linjerne vises én ad gangen (tekst-animation pr. sætning).
- `split`: før/efter-delt skærm (top/bund), farver via `split_top`/`split_bottom`.
- `style.badge`: fx `"DEL 1/3"` på alle frames.
- `style.calc_size` / `style.calc_last`: skriftstørrelse i regnestykker (standard 96/150) – brug 84/112 ved lange linjer.
- `speak`: dansk talesyntese med piper-tts. Stemmen `da-nst_talesyntese-medium` hentes fra GitHub (huggingface.co er blokeret):
  `curl -L -o v.tar.gz https://github.com/rhasspy/piper/releases/download/v0.0.2/voice-da-nst_talesyntese-medium.tar.gz` og pak ud i /root/piper_voice. `say` pr. segment styrer udtalen (fx "C V R").
