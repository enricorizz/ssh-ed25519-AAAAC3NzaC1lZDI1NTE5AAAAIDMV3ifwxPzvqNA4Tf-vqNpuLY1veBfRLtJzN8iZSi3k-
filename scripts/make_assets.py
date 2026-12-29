"""Genera le grafiche della campagna (post 4:5, storie 9:16) e i tre reel con voce e sottotitoli.

Uso:  python scripts/make_assets.py            (tutto)
      python scripts/make_assets.py --solo-grafiche
Richiede Pillow, numpy e ffmpeg. Le voci dei reel sono in marketing/audio/.
Niente volti, niente corpi: solo luce, porte, tipografia. Palette: nero inchiostro,
bordeaux scuro, oro spento. Ogni pezzo porta 18+ e "voce generata con AI".
"""

import argparse
import subprocess
import tempfile
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
MK = ROOT / "marketing"
FONTS = MK / "fonts"

INK = (12, 10, 14)
BORDEAUX = (74, 15, 28)
GOLD = (196, 166, 104)
CREAM = (236, 228, 214)
WARM = (255, 196, 120)

LABEL = "18+  ·  VOCE GENERATA CON AI"


# ------------------------------------------------------------------ font

def serif(size: int, weight: int = 400, italic: bool = False) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / ("CormorantGaramond-Italic.ttf" if italic else "CormorantGaramond.ttf")), size)
    f.set_variation_by_axes([weight])
    return f


def sans(size: int, weight: int = 400) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / "Inter.ttf"), size)
    f.set_variation_by_axes([min(32, max(14, size // 2)), weight])
    return f


# ------------------------------------------------------------------ sfondi

def background(w: int, h: int, seed: int = 0, glow=(0.5, 0.42), door: bool | float = False,
               moon: bool = False) -> Image.Image:
    """Gradiente inchiostro -> bordeaux, alone caldo, vignettatura e grana."""
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    base = np.zeros((h, w, 3), np.float32)
    t = np.clip((y - 0.25) / 0.75, 0, 1) ** 1.6
    for c in range(3):
        base[..., c] = INK[c] * (1 - t) + BORDEAUX[c] * 0.75 * t
    gx, gy = glow
    d = np.sqrt(((x - gx) * w / h) ** 2 + (y - gy) ** 2)
    g = np.exp(-(d / 0.32) ** 2)[..., None]
    base += g * np.array([60, 22, 18], np.float32) * 0.55
    v = np.sqrt((x - 0.5) ** 2 * 1.2 + (y - 0.5) ** 2)
    base *= np.clip(1.15 - v * 1.1, 0.35, 1)[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    if door:
        img = draw_door(img, 0.30 if door is True else door)
    if moon:
        img = draw_moon(img)
    rng = np.random.default_rng(seed)
    grain = rng.normal(0, 7, (h, w, 1)).astype(np.int16)
    arr = np.clip(np.asarray(img, np.int16) + grain, 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


def draw_door(img: Image.Image, top: float = 0.30) -> Image.Image:
    """Una porta socchiusa con la lama di luce calda e un riflesso morbido sul pavimento."""
    w, h = img.size
    dw, dh = int(w * 0.34), int(h * 0.36)
    x0, y0 = (w - dw) // 2, int(h * top)
    gap = max(6, w // 90)
    gx = x0 + int(dw * 0.62)
    slit = Image.new("RGB", (w, h), (0, 0, 0))
    ImageDraw.Draw(slit).rectangle([gx, y0, gx + gap, y0 + dh], fill=WARM)
    spill = Image.new("L", (w, h), 0)
    floor_end = min(int(h * 0.9), y0 + dh + int(h * 0.3))
    ImageDraw.Draw(spill).polygon(
        [(gx - gap, y0 + dh), (gx + gap * 2, y0 + dh),
         (gx + int(dw * 0.45), floor_end), (gx - int(dw * 0.2), floor_end)], fill=255)
    spill = spill.filter(ImageFilter.GaussianBlur(w // 60))
    fade = np.clip(1 - (np.arange(h, dtype=np.float32) - (y0 + dh)) / (floor_end - y0 - dh), 0, 1)
    fade[: y0 + dh] = 1
    spill_a = np.asarray(spill, np.float32) / 255 * fade[:, None] ** 1.5 * 0.55
    glow = slit.filter(ImageFilter.GaussianBlur(w // 25))
    arr = np.asarray(img, np.float32)
    arr += np.asarray(glow, np.float32) * 0.9 + np.asarray(slit.filter(ImageFilter.GaussianBlur(2)), np.float32) * 0.6
    arr += spill_a[..., None] * np.array([150, 92, 52], np.float32)
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    ImageDraw.Draw(out).rectangle([x0, y0, x0 + dw, y0 + dh], outline=(48, 30, 30), width=max(3, w // 300))
    return out


def draw_moon(img: Image.Image) -> Image.Image:
    w, h = img.size
    r = w // 14
    cx, cy = int(w * 0.72), int(h * 0.16)
    layer = Image.new("RGB", (w, h), (0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], fill=(220, 200, 160))
    halo = layer.filter(ImageFilter.GaussianBlur(r))
    ImageDraw.Draw(layer).ellipse([cx - r + r // 3, cy - r - r // 6, cx + r + r // 3, cy + r - r // 6], fill=(0, 0, 0))
    arr = np.asarray(img, np.int16) + np.asarray(halo, np.int16) * 0.5 + np.asarray(layer, np.int16)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


# ------------------------------------------------------------------ testo

def _greedy(draw, text, font, max_w):
    lines = []
    for para in text.split("\n"):
        words, cur = para.split(), ""
        for word in words:
            test = f"{cur} {word}".strip()
            if draw.textlength(test, font=font) <= max_w:
                cur = test
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    """A capo bilanciato: stesso numero di righe del metodo semplice, ma righe di lunghezza
    simile, cosi' non resta una parola orfana sull'ultima riga."""
    lines = _greedy(draw, text, font, max_w)
    lo, hi = int(max_w * 0.4), max_w
    while lo < hi:
        mid = (lo + hi) // 2
        if len(_greedy(draw, text, font, mid)) <= len(lines):
            hi = mid
        else:
            lo = mid + 1
    return _greedy(draw, text, font, hi)


def text_block(img: Image.Image, text: str, font, y: int, fill=CREAM, max_w: int | None = None,
               spacing: float = 1.15, shadow: bool = True) -> int:
    """Testo centrato su piu' righe; ritorna la y sotto l'ultima riga."""
    w = img.size[0]
    max_w = max_w or int(w * 0.84)
    d = ImageDraw.Draw(img)
    lines = wrap(d, text, font, max_w)
    lh = int(font.size * spacing)
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        for i, line in enumerate(lines):
            tw = sd.textlength(line, font=font)
            sd.text(((w - tw) / 2, y + i * lh + 3), line, font=font, fill=(0, 0, 0, 200))
        sh = sh.filter(ImageFilter.GaussianBlur(6))
        img.alpha_composite(sh) if img.mode == "RGBA" else img.paste(sh, (0, 0), sh)
        d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        tw = d.textlength(line, font=font)
        d.text(((w - tw) / 2, y + i * lh), line, font=font, fill=fill)
    return y + len(lines) * lh


def rule(img: Image.Image, y: int, width: int = 120, color=GOLD) -> None:
    w = img.size[0]
    ImageDraw.Draw(img).line([((w - width) // 2, y), ((w + width) // 2, y)], fill=color, width=2)


def footer(img: Image.Image, extra: str = "") -> None:
    w, h = img.size
    f = sans(max(20, w // 42), 500)
    d = ImageDraw.Draw(img)
    txt = f"{extra}  ·  {LABEL}" if extra else LABEL
    tw = d.textlength(txt, font=f)
    d.text(((w - tw) / 2, h - int(h * 0.06)), txt, font=f, fill=(*GOLD, 255) if img.mode == "RGBA" else GOLD)


def wordmark(img: Image.Image, y: int, size: int) -> int:
    y = text_block(img, "SONNO PROIBITO", serif(size, 500), y, fill=GOLD, spacing=1.0)
    return y


# ------------------------------------------------------------------ post 4:5

POST = (1080, 1350)
STORY = (1080, 1920)


def save(img: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(path, quality=92)


def make_posts(out: Path) -> None:
    # Post 1, manifesto
    im = background(*POST, seed=1, door=0.40, glow=(0.6, 0.55))
    wordmark(im, 120, 92)
    rule(im, 236)
    text_block(im, "Storie che non si raccontano di giorno.", serif(64, 400, italic=True), 270, max_w=820)
    footer(im)
    save(im, out / "post1-manifesto.jpg")

    # Post 2, citazione
    im = background(*POST, seed=2, glow=(0.5, 0.5), moon=True)
    y = text_block(im, "«Chiudi gli occhi.\nNon ti chiedo altro.»", serif(96, 400, italic=True), 470, max_w=900)
    rule(im, y + 50)
    text_block(im, "SONNO PROIBITO", sans(30, 500), y + 90, fill=GOLD)
    footer(im)
    save(im, out / "post2-citazione.jpg")

    # Post 3, carosello "Il catalogo"
    slides = [
        ("Dove vuoi addormentarti stanotte?", "scorri", dict(moon=True)),
        ("Il treno delle 23:40", "Una cabina di notte, le Alpi fuori dal finestrino, e una sconosciuta che sa il tuo nome.", dict()),
        ("La villa sul lago", "Tutte le finestre spente tranne una. Qualcuno ti aspetta davanti al camino.", dict(glow=(0.5, 0.6))),
        ("Room 312", "Un albergo di Parigi, un corridoio anni Cinquanta, una porta lasciata socchiusa.", dict(door=0.44)),
        ("L'ospite di mezzanotte", "Una baita isolata, la neve che cade, e qualcuno che bussa proprio quando stai per dormire.", dict(moon=True)),
        ("Una storia nuova ogni sera", "La prima è gratis. Su Telegram, link in bio.", dict(door=0.44)),
    ]
    for i, (title, sub, opts) in enumerate(slides, 1):
        im = background(*POST, seed=10 + i, **opts)
        num = f"{i - 1:02d}" if 1 < i < 6 else ""
        top = 360 if not opts.get("door") else 150
        if num:
            text_block(im, num, sans(30, 500), top - 70, fill=GOLD, shadow=False)
        y = text_block(im, title, serif(96 if i in (1, 6) else 104, 500), top, max_w=880)
        rule(im, y + 30)
        text_block(im, sub, serif(48, 400, italic=True), y + 70, max_w=780)
        footer(im, f"{i}/6")
        save(im, out / f"post3-carosello-{i}.jpg")


# ------------------------------------------------------------------ storie 9:16

STORIES = {
    "storia1": [
        ("Sono le 00:43.\nSei ancora sveglio, vero?", "[Sondaggio: «Sì, purtroppo» / «Sto per dormire»]", dict(moon=True)),
        ("Ho una storia per te.\nDura 20 minuti.\nNon arriverai alla fine.", "[Aggiungi 5 secondi della voce]", dict(door=True)),
        ("Non è meditazione.\nÈ proibita per un motivo.", "[Slider emoji luna: «Quanto sei curioso?»]", dict()),
        ("La prima storia è gratis.", "[Sticker Link → bot: «Ascoltala ora»]", dict(door=True)),
    ],
    "storia2": [
        ("Stanotte ti porto in un posto.\nScegli tu.", "[Quiz: Treno notturno / Villa sul lago / Hotel a Parigi]", dict(moon=True)),
        ("Il più votato diventa\nla storia di domani sera.", "[Countdown «Storia di domani» alle 23:00]", dict()),
        ("Gli abbonati la ricevono per primi,\ndirettamente nel bot.", "[Sticker Link → bot: «Entra»]", dict(door=True)),
    ],
    "storia3": [
        ("Mi chiedete sempre\nle stesse tre cose.", "[Box domande: «Chiedimi qualcosa su Sonno Proibito»]", dict()),
        ("È esplicito?\nNo. È tutto suggerito.\nIl resto lo immagini tu.", "", dict(moon=True)),
        ("Quanto costa?\nCirca 9,90€ al mese in Stelle Telegram.\nDisdici quando vuoi dal bot.", "", dict()),
        ("È una voce vera?\nÈ una voce AI, scritta e diretta da noi.\nProvala.", "[Sticker Link → bot: «Prima storia gratis»]", dict(door=True)),
    ],
}


def make_stories(out: Path) -> None:
    for name, frames in STORIES.items():
        for i, (text, sticker, opts) in enumerate(frames, 1):
            opts = {**opts, "door": 0.42} if opts.get("door") else opts
            im = background(*STORY, seed=zlib.crc32(f'{name}{i}'.encode()) % 1000, **opts)
            top = 300 if opts.get("door") else 640
            text_block(im, text, serif(84, 500), top, max_w=900)
            footer(im)
            save(im, out / f"{name}-{i}.jpg")
            if sticker:  # versione con la posizione dello sticker indicata, solo come guida
                guide = im.copy().convert("RGBA")
                d = ImageDraw.Draw(guide)
                d.rounded_rectangle([190, 1380, 890, 1560], radius=40, outline=(*GOLD, 255), width=3)
                text_block(guide, sticker, sans(30, 500), 1440, fill=(*GOLD, 255), max_w=640, shadow=False)
                save(guide, out / "guide" / f"{name}-{i}-guida-sticker.jpg")


# ------------------------------------------------------------------ reel

# (inizio, fine, testo grande a schermo) e (inizio, fine, sottotitolo). Tempi in secondi
# dall'inizio del reel; la voce parte a VO_DELAY. Sottotitoli presi dai tempi parola di ElevenLabs.
VO_DELAY = 0.6
REELS = {
    "reel1": dict(
        bg=dict(door=0.46, glow=(0.62, 0.55)), length=32.0,
        screen=[(0.0, 3.4, "NON ASCOLTARLA\nSTASERA"), (3.4, 11.0, "20 minuti.\nNessuno arriva alla fine."),
                (20.9, 23.0, "SONNO PROIBITO")],
        subs=[(0.16, 2.6, "Non metterla stasera. Davvero."), (2.88, 5.16, "È una storia. Dura venti minuti."),
              (5.36, 7.24, "Ma nessuno arriva alla fine sveglio."),
              (7.66, 11.64, "La mia voce ti accompagna in un posto dove le regole non valgono."),
              (11.92, 15.72, "Ti dice cosa immaginare. Il resto… lo fai tu."),
              (16.08, 20.08, "Non è meditazione. Non è un podcast. È un'altra cosa."),
              (20.5, 22.12, "Ed è proibita per un motivo."),
              (22.4, 26.4, "Il link è in bio. Se hai il coraggio, cercami su Telegram.")],
        end=(27.2, "Storie audio per adulti\nche vogliono addormentarsi diversamente", "Prima storia gratis · link in bio"),
    ),
    "reel2": dict(
        bg=dict(moon=True, glow=(0.45, 0.6)), length=31.0,
        screen=[(4.3, 7.5, "STANOTTE\nCI PENSO IO"), (7.7, 10.0, "Un treno notturno."),
                (10.0, 12.4, "Un'estranea che conosce il tuo nome."), (12.4, 15.5, "Una villa sul lago."),
                (18.0, 22.8, "Non hai mai provato niente del genere dormendo.")],
        subs=[(0.08, 4.04, "Quante volte ti sei addormentato pensando a qualcosa che non potevi avere?"),
              (4.32, 7.36, "Stanotte non devi pensarci. Ci penso io."),
              (7.68, 12.24, "Una cabina di treno notturno. Un'estranea che conosce il tuo nome."),
              (12.32, 15.36, "Una villa sul lago dove nessuno chiede chi sei."),
              (15.44, 17.8, "Tu chiudi gli occhi… io racconto."),
              (18.08, 22.68, "Non ti dico come finisce. Perché tu, alla fine, non ci arrivi mai."),
              (22.96, 27.28, "Sonno Proibito. Una storia nuova ogni sera. Solo su Telegram.")],
        end=(27.9, "Una storia nuova ogni sera.\nSolo su Telegram.", "Prima storia gratis · link in bio"),
    ),
    "reel3": dict(
        bg=dict(door=False, glow=(0.5, 0.45)), length=25.0,
        screen=[(0.0, 4.1, "3 REGOLE"), (4.2, 9.1, "1.\nSolo a letto.\nCuffie. Buio."),
                (9.2, 12.7, "2.\nNon lo racconti."), (12.8, 17.4, "3.\nIl finale è il sonno.")],
        subs=[(0.08, 3.92, "Ci sono tre regole. Se non ti stanno bene, scorri."),
              (4.24, 8.92, "Uno: si ascolta solo a letto, con le cuffie, a luce spenta."),
              (9.2, 12.56, "Due: non si racconta a nessuno cosa hai sentito."),
              (12.8, 15.04, "Tre: non si cerca il finale."), (15.44, 17.24, "Il finale è il sonno."),
              (17.52, 20.48, "Se sei ancora qui… ti aspetto su Telegram.")],
        end=(21.0, "Storie audio per dormire.\nSolo su Telegram.", "Prima storia gratis · link in bio"),
    ),
}


def overlay_png(path: Path, size, draw_fn) -> Path:
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    draw_fn(im)
    im.save(path)
    return path


def make_reel(name: str, spec: dict, out: Path, tmp: Path) -> None:
    W, H = STORY
    bg = background(int(W * 1.08), int(H * 1.08), seed=zlib.crc32(name.encode()) % 1000, **spec["bg"])
    bg_path = tmp / f"{name}-bg.png"
    bg.save(bg_path)

    layers = []  # (png, start, end)
    # etichetta fissa in alto
    layers.append((overlay_png(tmp / f"{name}-label.png", STORY,
                               lambda im: text_block(im, LABEL, sans(26, 500), 110, fill=(*GOLD, 230), shadow=False)),
                   0, spec["length"]))
    for i, (a, b, txt) in enumerate(spec["screen"]):
        big = serif(120 if len(txt) < 20 else 92, 500)
        y = 400 if spec["bg"].get("door") else 700
        layers.append((overlay_png(tmp / f"{name}-scr{i}.png", STORY,
                                   lambda im, t=txt, f=big, yy=y: text_block(im, t, f, yy, max_w=920)), a, b))
    for i, (a, b, txt) in enumerate(spec["subs"]):
        def sub(im, t=txt):
            d = ImageDraw.Draw(im)
            f = sans(46, 500)
            lines = wrap(d, t, f, 860)
            y0 = 1440
            box_h = len(lines) * 60 + 40
            d.rounded_rectangle([90, y0 - 20, W - 90, y0 - 20 + box_h], radius=22, fill=(0, 0, 0, 150))
            text_block(im, t, f, y0, fill=(255, 255, 255, 255), max_w=860, spacing=1.3, shadow=False)
        layers.append((overlay_png(tmp / f"{name}-sub{i}.png", STORY, sub), a + VO_DELAY, b + VO_DELAY + 0.15))
    t0, line1, line2 = spec["end"]

    def endcard(im):
        shade = Image.new("RGBA", STORY, (8, 6, 10, 215))
        im.alpha_composite(shade)
        y = wordmark(im, 640, 110)
        rule(im, y + 30, 160)
        y = text_block(im, line1, serif(64, 400, italic=True), y + 80, max_w=900)
        text_block(im, line2, sans(38, 500), y + 60, fill=(*GOLD, 255))
        text_block(im, LABEL, sans(30, 500), y + 140, fill=(*CREAM, 255), shadow=False)
    layers.append((overlay_png(tmp / f"{name}-end.png", STORY, endcard), t0, spec["length"]))

    # ffmpeg: sfondo con lento avvicinamento, overlay con dissolvenze, voce + drone ambient.
    L = spec["length"]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-loop", "1", "-framerate", "30", "-t", f"{L}", "-i", str(bg_path)]
    for png, a, b in layers:
        cmd += ["-loop", "1", "-framerate", "30", "-t", f"{L}", "-i", str(png)]
    audio_idx = len(layers) + 1
    cmd += ["-i", str(MK / "audio" / f"{name}.mp3")]
    dx, dy = int(W * 0.08), int(H * 0.08)
    fc = [f"[0:v]crop={W}:{H}:x='{dx}*t/{L}':y='{dy}*(1-t/{L})',format=yuv420p[v0]"]
    last = "v0"
    for i, (png, a, b) in enumerate(layers, 1):
        fade = min(0.35, (b - a) / 3)
        fc.append(f"[{i}:v]format=rgba,fade=t=in:st={a}:d={fade}:alpha=1,"
                  f"fade=t=out:st={max(a, b - fade)}:d={fade}:alpha=1[o{i}]")
        fc.append(f"[{last}][o{i}]overlay=0:0:enable='between(t,{a},{b})'[v{i}]")
        last = f"v{i}"
    fc.append(f"[{audio_idx}:a]adelay={int(VO_DELAY * 1000)}:all=1,loudnorm=I=-15:TP=-1.5[vo]")
    fc.append(f"anoisesrc=d={L}:c=brown:r=44100:a=0.5,lowpass=f=220,volume=0.12,"
              f"afade=t=in:d=1.5,afade=t=out:st={L - 2.5}:d=2.5[bed]")
    fc.append("[vo][bed]amix=inputs=2:duration=longest:normalize=0[a]")
    cmd += ["-filter_complex", ";".join(fc), "-map", f"[{last}]", "-map", "[a]",
            "-t", f"{L}", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-movflags", "+faststart",
            str(out / f"{name}.mp4")]
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, check=True)
    # Copertina del reel (primo fotogramma utile) per la griglia del profilo
    cover = bg.crop((0, 0, W, H)).convert("RGBA")
    wordmark(cover, 760, 110)
    text_block(cover, spec["screen"][0][2] if spec["screen"][0][0] < 1 else spec["end"][1],
               serif(76, 400, italic=True), 900, max_w=880)
    footer(cover)
    save(cover, out / f"{name}-copertina.jpg")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo-grafiche", action="store_true")
    ap.add_argument("--solo", help="genera un solo reel, es. reel1")
    a = ap.parse_args()
    if not a.solo:
        make_posts(MK / "post")
        make_stories(MK / "storie")
    if a.solo_grafiche:
        return
    with tempfile.TemporaryDirectory() as td:
        for name, spec in REELS.items():
            if a.solo and name != a.solo:
                continue
            make_reel(name, spec, MK / "reel", Path(td))


if __name__ == "__main__":
    main()
