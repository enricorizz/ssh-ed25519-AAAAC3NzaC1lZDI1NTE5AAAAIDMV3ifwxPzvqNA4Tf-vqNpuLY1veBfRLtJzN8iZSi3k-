# Genera post 4:5, storia teaser e storia CTA per ogni giorno.
import os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
sys.path.insert(0, os.path.dirname(__file__))
from piano import DAYS

RAW = "/home/claude/ig/raw"
OUT = "/mnt/project-files/instagram-30-giorni"
SERIF_I = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
CREAM = (243, 230, 196)
GOLD = (205, 165, 110)
GREY = (170, 160, 150)

def font(p, s): return ImageFont.truetype(p, s)

def wrap(d, text, f, maxw):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= maxw: cur = t
            else: lines.append(cur); cur = w
        lines.append(cur)
    return lines

def shadow_text(img, xy, text, f, fill, anchor="mm", blur=6):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text(xy, text, font=f, fill=(0, 0, 0, 230), anchor=anchor)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(sh)
    ImageDraw.Draw(img).text(xy, text, font=f, fill=fill, anchor=anchor)

def block(img, text, f, y, fill, maxw, lh=1.25, anchor_bottom=False):
    d = ImageDraw.Draw(img)
    lines = wrap(d, text, f, maxw)
    h = f.size * lh
    if anchor_bottom: y = y - h * (len(lines) - 1)
    for i, l in enumerate(lines):
        shadow_text(img, (img.width // 2, int(y + i * h)), l, f, fill)

def gradient(img, top=0.0, bottom=0.75):
    W, H = img.size
    g = Image.new("L", (1, 256))
    for y in range(256):
        t = y / 255
        a = 0
        if t > 0.5: a = int(255 * bottom * ((t - 0.5) / 0.5) ** 1.4)
        if t < 0.25: a = max(a, int(255 * top * (1 - t / 0.25)))
        g.putpixel((0, y), a)
    g = g.resize((W, H))
    black = Image.new("RGBA", (W, H), (0, 0, 0, 255)); black.putalpha(g)
    img.alpha_composite(black)

def brand(img, n, y=70):
    shadow_text(img, (img.width // 2, y), "S O N N O   P R O I B I T O", font(SANS, 26), GOLD, blur=4)
    shadow_text(img, (img.width // 2, y + 42), f"notte {n:02d}", font(SERIF_I, 30), GREY, blur=4)

def base(n, W, H, yoff_frac):
    im = Image.open(f"{RAW}/d{n:02d}.png").convert("RGB")
    s = W / im.width
    im = im.resize((W, round(im.height * s)), Image.LANCZOS)
    if im.height < H:
        s2 = H / im.height
        im = im.resize((round(im.width * s2), H), Image.LANCZOS)
        x = (im.width - W) // 2; im = im.crop((x, 0, x + W, H))
    else:
        y = int((im.height - H) * yoff_frac); im = im.crop((0, y, W, y + H))
    return im.convert("RGBA")

def post(n, d):
    img = base(n, 1080, 1350, 0.35)
    gradient(img, top=0.35, bottom=0.85)
    brand(img, n, 60)
    block(img, "«" + d["sub"] + "»", font(SERIF_I, 58), 1185, CREAM, 900, anchor_bottom=True)
    shadow_text(img, (540, 1290), "storie audio per adulti · 18+ · voce generata con AI", font(SANS, 22), GREY, blur=3)
    return img.convert("RGB")

def story_teaser(n, d):
    img = base(n, 1080, 1920, 0.0)
    gradient(img, top=0.55, bottom=0.8)
    brand(img, n, 250)
    block(img, d["teaser"], font(SERIF_I, 92), 440, CREAM, 940)
    shadow_text(img, (540, 1640), "stanotte, alle 23:00", font(SERIF_I, 44), GOLD, blur=4)
    shadow_text(img, (540, 1700), "rispondimi in DM", font(SANS, 28), GREY, blur=3)
    return img.convert("RGB")

def story_cta(n, d):
    img = base(n, 1080, 1920, 0.0)
    img = ImageEnhance.Brightness(img.convert("RGB")).enhance(0.55).filter(ImageFilter.GaussianBlur(10)).convert("RGBA")
    gradient(img, top=0.3, bottom=0.6)
    brand(img, n, 250)
    block(img, d["cta"], font(SERIF_I, 96), 700, CREAM, 940)
    shadow_text(img, (540, 1150), "Sonno Proibito · bot Telegram", font(SANS, 30), GOLD, blur=3)
    shadow_text(img, (540, 1200), "prima storia gratis · 18+ · voce AI", font(SANS, 26), GREY, blur=3)
    return img.convert("RGB")

if __name__ == "__main__":
    days = [int(a) for a in sys.argv[1:]] or range(1, 31)
    for n in days:
        d = DAYS[n - 1]
        dd = f"{OUT}/giorno-{n:02d}"; os.makedirs(dd, exist_ok=True)
        post(n, d).save(f"{dd}/post.jpg", quality=92)
        story_teaser(n, d).save(f"{dd}/storia-1-teaser.jpg", quality=92)
        story_cta(n, d).save(f"{dd}/storia-2-link.jpg", quality=92)
        print("ok", n)
