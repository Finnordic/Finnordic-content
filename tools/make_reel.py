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


def bg():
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


def slide(label, main, sub, kind):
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
        t = "finnordic.io"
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
    fade = 0.4
    inputs, filt = [], []
    for i, (p, d) in enumerate(files):
        inputs += ["-framerate", "30", "-loop", "1", "-t", str(d + fade), "-i", p]
        # gentle push-in per slide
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
        music = os.path.join(sys.argv[2], "music_" + v["id"] + ".wav")
        if not os.path.exists(music):
            subprocess.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_music.py"), v["id"], "40", music, v.get("genre", "lofi")], check=True)
        print(render(v, sys.argv[2], music))
