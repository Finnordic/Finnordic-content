"""v5 formats for faceless reels: reveal-steps (checklist, numbered list, calc, x-list),
split screen (før/efter), series badge ("DEL 1/3") and optional Danish speak (piper-tts).

Segment keys (in addition to kind/label/main/sub/dur):
  "items": [..]            lines revealed one per step (text animation per sentence)
  "mode": "check" | "num" | "calc" | "x"   how items are drawn (default "check")
  "split": {"top_title", "top", "bottom_title", "bottom"}   før/efter split screen
  "say": "..."             speak text for the segment (default: main + items + sub)
Style keys: "badge" (e.g. "DEL 1/3"), "item_size", "calc_size"/"calc_last" (calc font sizes, default 96/150), "split_top"/"split_bottom" (hex colours).
Script-level key "speak": true turns on speak (needs PIPER_VOICE or /root/piper_voice model).
"""
import os, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import sys
M = sys.modules['__main__'] if hasattr(sys.modules['__main__'], 'STYLE') else __import__('make_reel')

VOICE = os.environ.get("PIPER_VOICE", "/root/piper_voice/da-nst_talesyntese-medium.onnx")


def badge(im):
    b = M.st("badge")
    if not b:
        return im
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(M.F_BOLD, 46)
    w = d.textlength(b, font=f)
    acc = M._c(M.st("accent"), M.TURQ)
    x1 = M.W - 70
    d.rounded_rectangle((x1 - w - 56, 100, x1, 176), radius=38, fill=acc)
    d.text((x1 - w - 28, 112), b, font=f, fill=M._c(M.st("bg"), M.NAVY))
    return im


def _mark(d, mode, idx, x, y, size, acc, done=True, bgc=(0, 0, 0)):
    s = size
    if mode == "check":
        d.rounded_rectangle((x, y, x + s, y + s), radius=12, outline=acc, width=6, fill=acc if done else None)
        if done:
            d.line([(x + s * .22, y + s * .52), (x + s * .43, y + s * .74), (x + s * .80, y + s * .28)], fill=bgc, width=9, joint="curve")
    elif mode == "x":
        d.ellipse((x, y, x + s, y + s), fill=acc)
        m = s * .3
        d.line([(x + m, y + m), (x + s - m, y + s - m)], fill=bgc, width=9)
        d.line([(x + s - m, y + m), (x + m, y + s - m)], fill=bgc, width=9)
    elif mode == "num":
        d.ellipse((x, y, x + s, y + s), fill=acc)
        f = ImageFont.truetype(M.F_BOLD, int(s * .6))
        t = str(idx + 1)
        w = d.textlength(t, font=f)
        d.text((x + (s - w) / 2, y + s * .14), t, font=f, fill=bgc)


def steps_slide(seg, n_show, y0=None):
    """Heading (main) + first n_show items; block is vertically centred using the full layout."""
    if y0 is None:
        full = _steps_draw(seg, len(seg.get("items", [])), 0, Image.new("RGB", (M.W, M.H * 2)))
        y0 = max(260, int((M.H - full) / 2) - 40)
    return badge(_steps_draw(seg, n_show, y0, M.bg(), final=True))


def _steps_draw(seg, n_show, y0, im, final=False):
    if not final:
        im = im
    d = ImageDraw.Draw(im)
    txt, acc = M._c(M.st("text"), (255, 255, 255)), M._c(M.st("accent"), M.TURQ)
    acc2, subc = M._c(M.st("accent2"), acc), M._c(M.st("sub"), M.GREY)
    bgc = M._c(M.st("bg"), M.NAVY)
    mode = seg.get("mode", "check")
    left = M.st("layout") == "left"
    x0 = 110 if left else 90
    y = y0
    if seg.get("label"):
        fl = ImageFont.truetype(M.F_SEMI, 44)
        d.text((x0, y), seg["label"], font=fl, fill=acc)
        y += 80
    fh = ImageFont.truetype(M.F_BOLD, 80 if seg["kind"] != "hook" else M.st("hook_size"))
    for ln in M.wrap(seg["main"], fh, 900):
        d.text((x0, y), ln, font=fh, fill=acc2 if seg.get("mode") == "calc" else txt)
        y += int(fh.size * 1.15)
    y += 70
    items = seg.get("items", [])
    if mode == "calc":
        for k, it in enumerate(items):
            last = k == len(items) - 1
            f = ImageFont.truetype(M.F_BOLD, M.STYLE.get("calc_last", 150) if last else M.STYLE.get("calc_size", 96))
            if last:
                if k < n_show:
                    d.line((x0, y, M.W - 90, y), fill=subc, width=5)
                y += 40
            for ln in M.wrap(it, f, 900):
                d.text((x0, y), ln, font=f, fill=acc2 if last else txt) if k < n_show else None
                y += int(f.size * 1.2)
            y += 24
    else:
        fi = ImageFont.truetype(M.F_SEMI, M.st("item_size"))
        ms = int(fi.size * 1.15)
        for k, it in enumerate(items):
            lines = M.wrap(it, fi, 900 - ms - 40)
            shown = k < n_show
            if shown:
                _mark(d, mode, k, x0, y + 4, ms, acc, True, bgc)
                yy = y
                for ln in lines:
                    d.text((x0 + ms + 36, yy), ln, font=fi, fill=txt)
                    yy += int(fi.size * 1.3)
            elif mode == "check":  # empty boxes hint what is coming
                _mark(d, mode, k, x0, y + 4, ms, subc, False, bgc)
            y += max(ms, int(fi.size * 1.3) * len(lines)) + 46
    if seg.get("sub"):
        fs = ImageFont.truetype(M.F_REG, 48)
        y += 20
        for ln in M.wrap(seg["sub"], fs, 900):
            if n_show >= len(items):
                d.text((x0, y), ln, font=fs, fill=subc)
            y += int(fs.size * 1.35)
    return im if final else y


def split_slide(seg, show_bottom):
    sp = seg["split"]
    im = Image.new("RGB", (M.W, M.H), M._c(M.st("bg"), M.NAVY))
    d = ImageDraw.Draw(im)
    ct = M._c(M.st("split_top"), (120, 30, 40))
    cb = M._c(M.st("split_bottom"), (16, 110, 80))
    d.rectangle((0, 0, M.W, M.H // 2), fill=ct)
    if show_bottom:
        d.rectangle((0, M.H // 2, M.W, M.H), fill=cb)
    white = (255, 255, 255)
    ft = ImageFont.truetype(M.F_BOLD, 58)
    fm = ImageFont.truetype(M.F_BOLD, 78)

    def block(title, body, y0):
        ft = ImageFont.truetype(M.F_BOLD, 58)
        while d.textlength(title, font=ft) > 840 and ft.size > 30:
            ft = ImageFont.truetype(M.F_BOLD, ft.size - 2)
        d.rounded_rectangle((90, y0, 90 + d.textlength(title, font=ft) + 60, y0 + 90), radius=45, fill=white)
        d.text((120, y0 + 12), title, font=ft, fill=(20, 20, 20))
        y = y0 + 140
        for ln in M.wrap(body, fm, 900):
            d.text((90, y), ln, font=fm, fill=white)
            y += int(fm.size * 1.15)
    block(sp["top_title"], sp["top"], 230)
    if show_bottom:
        block(sp["bottom_title"], sp["bottom"], M.H // 2 + 110)
    if M.st("wordmark"):
        f = ImageFont.truetype(M.F_SEMI, 40)
        d.text((90, M.H - 110), M.st("wordmark"), font=f, fill=white)
    return badge(im)


def frames_for(seg):
    """-> list of (PIL image, weight). Weights split the segment duration."""
    if "split" in seg:
        return [(split_slide(seg, False), 0.4), (split_slide(seg, True), 0.6)]
    if seg.get("items"):
        n = len(seg["items"])
        out = [(steps_slide(seg, k), 1.0) for k in range(1, n + 1)]
        if seg.get("sub"):
            out[-1] = (out[-1][0], 1.4)
        # hook with items: first frame already shows item 1 so the hook is readable at 0.0
        return out
    return [(badge(M.slide(seg.get("label", ""), seg["main"], seg.get("sub", ""), seg["kind"])), 1.0)]


def say_text(seg):
    if "say" in seg:
        return seg["say"]
    parts = [seg["main"]]
    if "split" in seg:
        sp = seg["split"]
        parts = [sp["top_title"] + ": " + sp["top"], sp["bottom_title"] + ": " + sp["bottom"]]
    parts += seg.get("items", [])
    if seg.get("sub"):
        parts.append(seg["sub"])
    t = ". ".join(p.strip().rstrip(".") for p in parts if p.strip()) + "."
    return t.replace("\n", " ").replace("·", ",").replace("→", ",").replace("×", "gange").replace("=", "er lig med")


def tts(text, out):
    subprocess.run(["python3", "-m", "piper", "-m", VOICE, "-f", out, "--length-scale", "0.95"],
                   input=text.encode(), check=True, stderr=subprocess.DEVNULL)
    with wave.open(out) as w:
        return w.getnframes() / w.getframerate()


def _read(path, sr=44100):
    from scipy.io import wavfile
    from scipy.signal import resample_poly
    r, a = wavfile.read(path)
    a = a.astype(np.float32)
    if a.dtype != np.float32 or np.abs(a).max() > 2:
        a = a / 32768.0
    if a.ndim == 1:
        a = np.stack([a, a], 1)
    if r != sr:
        from math import gcd
        g = gcd(r, sr)
        a = resample_poly(a, sr // g, r // g, axis=0)
    return a


def render(v, outdir, music_fn):
    os.makedirs(outdir, exist_ok=True)
    speak = v.get("speak", False) and os.path.exists(VOICE)
    segs = v["segments"]
    speech = []
    for i, s in enumerate(segs):
        if speak:
            p = f"{outdir}/{v['id']}_say{i}.wav"
            L = tts(say_text(s), p)
            s = dict(s, dur=max(s["dur"], L + 0.45))
            speech.append((p, L))
        segs[i] = s
    frames = []  # (png, dur, fade_before)
    fade = max(0.04, float(M.st("fade")))  # xfade breaks (truncated video) at duration 0
    for i, s in enumerate(segs):
        fr = frames_for(s)
        tot = sum(w for _, w in fr)
        for k, (im, w) in enumerate(fr):
            p = f"{outdir}/{v['id']}_{i}_{k}.png"
            im.save(p)
            frames.append((p, s["dur"] * w / tot, fade if k == 0 else 0.06, len(fr) == 1))
    total = sum(f[1] for f in frames)
    music = music_fn(int(total) + 3)
    # audio mix
    from scipy.io import wavfile
    m = _read(music)
    n = int(total * 44100)
    m = np.pad(m, ((0, max(0, n - len(m))), (0, 0)))[:n]
    gain_m = 0.22 if speak else 0.8
    mix = m * gain_m
    if speak:
        t0 = 0.0
        for i, s in enumerate(segs):
            a = _read(speech[i][0])
            st = int((t0 + 0.15) * 44100)
            e = min(n, st + len(a))
            mix[st:e] += a[: e - st] * 0.95
            t0 += s["dur"]
    fi, fo = int(0.3 * 44100), int(1.2 * 44100)
    mix[:fi] *= np.linspace(0.3 if speak else 0, 1, fi)[:, None]
    mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    mix = np.clip(mix, -1, 1)
    apath = f"{outdir}/{v['id']}_mix.wav"
    wavfile.write(apath, 44100, (mix * 32767).astype(np.int16))
    inputs, filt = [], []
    for i, (p, d, fd, single) in enumerate(frames):
        nxt = frames[i + 1][2] if i + 1 < len(frames) else 0
        inputs += ["-framerate", "30", "-loop", "1", "-t", f"{d + nxt:.3f}", "-i", p]
        if M.st("zoom") and single:
            filt.append(f"[{i}:v]scale=1188:2112,zoompan=z='min(1+0.0006*on,1.1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={M.W}x{M.H}:fps=30,setsar=1,format=yuv420p[v{i}]")
        else:
            filt.append(f"[{i}:v]fps=30,setsar=1,format=yuv420p[v{i}]")
    cur, off = "v0", 0.0
    for i in range(1, len(frames)):
        off += frames[i - 1][1]
        fd = frames[i][2]
        filt.append(f"[{cur}][v{i}]xfade=transition=fade:duration={fd}:offset={off - 0 if fd < 0.1 else off:.3f}[x{i}]")
        cur = f"x{i}"
    out = f"{outdir}/{v['id']}.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-i", apath,
           "-filter_complex", ";".join(filt), "-map", f"[{cur}]", "-map", f"{len(frames)}:a",
           "-t", f"{total:.3f}", "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    for p, *_ in frames:
        os.remove(p)
    return out, total, speak
