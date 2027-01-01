"""Render FinNordic text reels (1080x1920) from scripts: slides -> ffmpeg with fades + music."""
import json, os, subprocess, sys, textwrap
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FD = "/usr/share/fonts/opentype/inter/"
F_BOLD = FD + "Inter-ExtraBold.otf"
F_SEMI = FD + "Inter-SemiBold.otf"
F_REG = FD + "Inter-Regular.otf"
NAVY = (10, 22, 40)
TURQ = (0, 207, 188)
BLUE = (45, 140, 227)
PURP = (124, 104, 238)
GREY = (200, 208, 224)

_L = Image.open("" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo_source.png") + "").convert("RGB").crop((80, 95, 425, 165))
import numpy as _np
_a = _np.asarray(_L).astype(int)
_alpha = _np.clip((_a.max(axis=2) - 70) * 3, 0, 255).astype("uint8")
LOGO = Image.fromarray(_np.dstack([_a.astype("uint8"), _alpha]), "RGBA").resize((414, 84))


# Per-video style (optional "style" key in the script). Defaults = classic FinNordic look.
STYLE = {}
DEFAULT_STYLE = {"bg": None, "bg2": None, "text": None, "accent": None, "accent2": None, "sub": None,
                 "layout": "center", "logo": True, "wordmark": "", "url": "finnordic.io",
                 "fade": 0.4, "zoom": True, "hook_size": 96, "main_size": 76, "label_bar": False,
                 "badge": "", "item_size": 60, "split_top": None, "split_bottom": None}


def _c(v, default):
    if v is None:
        return default
    if isinstance(v, str):
        v = v.lstrip("#")
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(v)


def st(k):
    return STYLE.get(k, DEFAULT_STYLE[k])


def bg():
    if st("bg") is not None:
        return bg_styled()
    im = Image.new("RGB", (W, H), NAVY)
    # soft glows (drawn small, blurred, upscaled)
    s = Image.new("RGB", (W // 4, H // 4), NAVY)
    d = ImageDraw.Draw(s)
    d.ellipse((-60, 40, 200, 300), fill=(8, 80, 85))
    d.ellipse((120, 300, 380, 560), fill=(50, 45, 110))
    s = s.filter(ImageFilter.GaussianBlur(45)).resize((W, H))
    im = Image.blend(im, s, 0.85)
    d = ImageDraw.Draw(im)
    for x in range(W):  # top gradient bar
        t = x / W
        c = tuple(int(TURQ[i] * (1 - t) + PURP[i] * t) for i in range(3))
        d.line((x, 0, x, 10), fill=c)
    im.paste(LOGO, (70, 110), LOGO)
    return im


def bg_styled():
    c1 = _c(st("bg"), NAVY)
    c2 = _c(st("bg2"), c1)
    im = Image.new("RGB", (W, H), c1)
    if c2 != c1:  # vertical gradient
        g = Image.linear_gradient("L").resize((W, H))
        im = Image.composite(Image.new("RGB", (W, H), c2), im, g)
    d = ImageDraw.Draw(im)
    acc = _c(st("accent"), TURQ)
    if st("layout") == "left":
        d.rectangle((0, 0, 24, H), fill=acc)  # side bar
    elif st("layout") == "bottom":
        d.rectangle((0, H - 18, W, H), fill=acc)
    else:
        d.rectangle((0, 0, W, 14), fill=acc)
    if st("logo"):
        im.paste(LOGO, (70, 110), LOGO)
    if st("wordmark"):
        f = ImageFont.truetype(F_SEMI, 40)
        d.text((90 if st("layout") == "left" else 70, 110), st("wordmark"), font=f, fill=_c(st("sub"), GREY))
    return im


def grad_text(im, xy_center_y, text, font, maxw):
    lines = wrap(text, font, maxw)
    d = ImageDraw.Draw(im)
    lh = int(font.size * 1.18)
    total = lh * len(lines)
    y = xy_center_y - total // 2
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    for ln in lines:
        w = md.textlength(ln, font=font)
        md.text(((W - w) / 2, y), ln, font=font, fill=255)
        y += lh
    grad = Image.new("RGB", (W, H))
    gd = ImageDraw.Draw(grad)
    for x in range(W):
        t = x / W
        c = tuple(int(TURQ[i] * (1 - t) ** 1 + BLUE[i] * 0 + PURP[i] * t) for i in range(3))
        gd.line((x, 0, x, H), fill=c)
    im.paste(grad, (0, 0), mask)
    return xy_center_y + total // 2


def plain_text(im, top, text, font, fill, maxw, center=True):
    lines = wrap(text, font, maxw)
    d = ImageDraw.Draw(im)
    lh = int(font.size * 1.35)
    y = top
    for ln in lines:
        w = d.textlength(ln, font=font)
        d.text(((W - w) / 2 if center else 90, y), ln, font=font, fill=fill)
        y += lh
    return y


def wrap(text, font, maxw):
    out = []
    for para in text.split("\n"):
        words, cur = para.split(), ""
        for w_ in words:
            test = (cur + " " + w_).strip()
            if font.getlength(test) <= maxw:
                cur = test
            else:
                out.append(cur)
                cur = w_
        out.append(cur)
    return out


def slide_styled(label, main, sub, kind):
    im = bg()
    d = ImageDraw.Draw(im)
    txt, acc = _c(st("text"), (255, 255, 255)), _c(st("accent"), TURQ)
    acc2, subc = _c(st("accent2"), acc), _c(st("sub"), GREY)
    layout = st("layout")
    left = layout == "left"
    x0, maxw = (110, 860) if left else (90, 900)
    big = ImageFont.truetype(F_BOLD, st("hook_size") if kind == "hook" else (int(st("main_size") * 1.45) if kind == "cta" else st("main_size")))
    fl = ImageFont.truetype(F_SEMI, 44)
    fs = ImageFont.truetype(F_REG, 50)
    lines = wrap(main, big, maxw)
    lh = int(big.size * 1.15)
    sub_lines = wrap(sub, fs, maxw) if sub else []
    block = (70 if label and kind != "hook" else 0) + lh * len(lines) + (40 + int(fs.size * 1.35) * len(sub_lines) if sub_lines else 0)
    if layout == "bottom":
        y = 1500 - block
    elif layout == "top":
        y = 380
    else:
        y = 900 - block // 2
    def put(text, font, fill, y):
        w = d.textlength(text, font=font)
        d.text((x0 if left else (W - w) / 2, y), text, font=font, fill=fill)
    if label and kind != "hook":
        if st("label_bar"):
            w = d.textlength(label, font=fl)
            bx = x0 if left else (W - w) / 2
            d.rectangle((bx - 18, y - 8, bx + w + 18, y + 56), fill=acc)
            d.text((bx, y), label, font=fl, fill=_c(st("bg"), NAVY))
        else:
            put(label, fl, acc, y)
        y += 70
    for i, ln in enumerate(lines):
        put(ln, big, acc2 if (kind == "hook" and i == len(lines) - 1 and len(lines) > 1) else txt, y)
        y += lh
    if sub_lines:
        y += 40
        for ln in sub_lines:
            put(ln, fs, subc, y)
            y += int(fs.size * 1.35)
    if kind == "cta" and st("url"):
        fb = ImageFont.truetype(F_BOLD, 52)
        t = st("url")
        tw = d.textlength(t, font=fb)
        bx = x0 - 10 if left else (W - tw) / 2 - 50
        by = min(max(y + 80, 1300), 1640)
        d.rounded_rectangle((bx, by, bx + tw + 100, by + 120), radius=60, fill=acc)
        d.text((bx + 50, by + 28), t, font=fb, fill=_c(st("bg"), NAVY))
    return im


def slide(label, main, sub, kind):
    if st("bg") is not None:
        return slide_styled(label, main, sub, kind)
    im = bg()
    d = ImageDraw.Draw(im)
    fl = ImageFont.truetype(F_SEMI, 44)
    if kind == "hook":
        bottom = grad_text(im, 900, main, ImageFont.truetype(F_BOLD, 96), 920)
    else:
        lw = d.textlength(label, font=fl)
        d.text(((W - lw) / 2, 560), label, font=fl, fill=TURQ)
        bottom = grad_text(im, 860, main, ImageFont.truetype(F_BOLD, 76), 920)
    if sub:
        plain_text(im, bottom + 60, sub, ImageFont.truetype(F_REG, 50), GREY, 900)
    if kind == "cta":
        fb = ImageFont.truetype(F_BOLD, 52)
        t = st("url")
        tw = d.textlength(t, font=fb)
        x0 = (W - tw) / 2 - 50
        d.rounded_rectangle((x0, 1460, x0 + tw + 100, 1580), radius=60, fill=TURQ)
        d.text((x0 + 50, 1488), t, font=fb, fill=NAVY)
    return im


def render(v, outdir, music):
    os.makedirs(outdir, exist_ok=True)
    segs = v["segments"]
    files = []
    for i, s in enumerate(segs):
        p = f"{outdir}/{v['id']}_{i}.png"
        slide(s.get("label", ""), s["main"], s.get("sub", ""), s["kind"]).save(p)
        files.append((p, s["dur"]))
    total = sum(d for _, d in files)
    fade = max(0.04, float(st("fade")))  # xfade breaks (truncated video) at duration 0
    inputs, filt = [], []
    for i, (p, d) in enumerate(files):
        inputs += ["-framerate", "30", "-loop", "1", "-t", str(d + fade), "-i", p]
        # gentle push-in per slide
        if not st("zoom"):
            filt.append(f"[{i}:v]fps=30,setsar=1,format=yuv420p[v{i}]")
            continue
        filt.append(f"[{i}:v]scale=1188:2112,zoompan=z='min(1+0.0006*on,1.1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps=30,setsar=1,format=yuv420p[v{i}]")
    cur, off = "v0", 0.0
    for i in range(1, len(files)):
        off += files[i - 1][1]
        filt.append(f"[{cur}][v{i}]xfade=transition=fade:duration={fade}:offset={off:.2f}[x{i}]")
        cur = f"x{i}"
    n = len(files)
    out = f"{outdir}/{v['id']}.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-i", music,
           "-filter_complex", ";".join(filt) + f";[{n}:a]atrim=0:{total},afade=t=in:d=0.5,afade=t=out:st={total-1.5}:d=1.5,volume=0.8[a]",
           "-map", f"[{cur}]", "-map", "[a]", "-t", str(total), "-r", "30",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    return out


if __name__ == "__main__":
    data = json.load(open(sys.argv[1]))
    only = sys.argv[3:] if len(sys.argv) > 3 else None
    for v in data:
        if only and v["id"] not in only:
            continue
        STYLE.clear()
        STYLE.update(v.get("style", {}))
        music = os.path.join(sys.argv[2], "music_" + v["id"] + ".wav")
        if v.get("v5") or v.get("speak") or any("items" in s or "split" in s for s in v["segments"]):
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import reel_v5

            def _music(sec, v=v, music=music):
                if not os.path.exists(music):
                    subprocess.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_music.py"), v["id"], str(max(sec, 40)), music, v.get("genre", "lofi")], check=True)
                return music
            print(*reel_v5.render(v, sys.argv[2], _music))
            continue
        if not os.path.exists(music):
            subprocess.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_music.py"), v["id"], "40", music, v.get("genre", "lofi")], check=True)
        print(render(v, sys.argv[2], music))
