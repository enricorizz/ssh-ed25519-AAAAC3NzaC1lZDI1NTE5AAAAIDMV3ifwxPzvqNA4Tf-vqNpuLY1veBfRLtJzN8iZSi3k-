"""Dal copione all'episodio finito: voce ElevenLabs, sottofondo, mp3 per il bot e video per YouTube.

Uso tipico (serve ffmpeg e la chiave ElevenLabs in ELEVENLABS_API_KEY):

    python scripts/make_episode.py content/scripts/02-la-villa-sul-lago.md --video --catalog

Cosa fa:
1. legge il copione (toglie l'intestazione) e chiede la voce a ElevenLabs in una sola
   richiesta (eleven_v4 accetta fino a 100.000 caratteri). Costo: 1 credito per carattere.
   Con --voice file.mp3 salta questo passo e usa una voce gia' generata (gratis).
2. mette sotto la voce un sottofondo morbido (rumore marrone filtrato, tipo treno o pioggia
   lontana) e lo lascia continuare dopo la voce fino a --minutes, con dissolvenza finale.
3. salva content/audio/<slug>.mp3, pronto per il bot.
4. con --video crea anche content/video/<slug>.mp4 (1920x1080, immagine fissa con il titolo,
   1 fotogramma al secondo: leggero e veloce da creare). --cover usa un'immagine tua.
5. con --catalog aggiorna audio e durata in content/stories.json.

Con --dry-run mostra solo quanti caratteri (e crediti) costerebbe.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from tts_text import body  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
VOICE_ID = "XaXO3jDm0fAd9aCZy5yN"  # Elena V. - Warm Storyteller
MODEL_ID = "eleven_v4"
API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128"
FONT_TITLE = ROOT / "marketing/fonts/CormorantGaramond-Italic.ttf"
FONT_SMALL = ROOT / "marketing/fonts/Inter.ttf"


def meta(path: pathlib.Path) -> dict[str, str]:
    raw = path.read_text(encoding="utf-8")
    out: dict[str, str] = {}
    if raw.startswith("---"):
        for line in raw.split("---", 2)[1].splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                out[k.strip()] = v.strip()
    out.setdefault("slug", path.stem)
    out.setdefault("title", out["slug"].replace("-", " ").capitalize())
    return out


def run(*cmd: str) -> None:
    subprocess.run(cmd, check=True)


def duration(path: pathlib.Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(out.stdout.strip())


def tts(text: str, dest: pathlib.Path, voice: str, model: str) -> None:
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        sys.exit("Manca ELEVENLABS_API_KEY (la trovi su elevenlabs.io > Developers > API keys).")
    req = urllib.request.Request(
        API.format(voice=voice),
        data=json.dumps({"text": text, "model_id": model, "language_code": "it"}).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=900) as r, dest.open("wb") as f:
            shutil.copyfileobj(r, f)
    except urllib.error.HTTPError as e:
        sys.exit(f"ElevenLabs ha risposto {e.code}: {e.read().decode(errors='replace')[:500]}")


def mix(voice: pathlib.Path, dest: pathlib.Path, minutes: float, lead: float = 6.0) -> float:
    """Voce + sottofondo continuo. Ritorna la durata finale in secondi."""
    total = max(minutes * 60, duration(voice) + lead + 90)
    fade = min(90.0, total / 4)
    graph = (
        f"anoisesrc=color=brown:amplitude=0.5:duration={total}:sample_rate=44100,"
        "lowpass=f=420,highpass=f=40,volume=0.12,"
        f"afade=t=in:d=8,afade=t=out:st={total - fade}:d={fade}[amb];"
        f"[0:a]aresample=44100,adelay={int(lead * 1000)}:all=1,volume=1.0[v];"
        "[v][amb]amix=inputs=2:duration=longest:normalize=0,"
        "loudnorm=I=-20:TP=-2:LRA=11[out]"
    )
    run("ffmpeg", "-y", "-v", "error", "-i", str(voice), "-filter_complex", graph,
        "-map", "[out]", "-t", f"{total}", "-c:a", "libmp3lame", "-b:a", "128k", str(dest))
    return duration(dest)


def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")


def video(audio: pathlib.Path, dest: pathlib.Path, title: str, cover: pathlib.Path | None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        if cover is None:
            cover = pathlib.Path(tmp) / "cover.png"
            draw = (
                f"drawtext=fontfile='{FONT_TITLE}':text='{esc(title)}':fontsize=110:"
                "fontcolor=0xECDEC8:x=(w-text_w)/2:y=h*0.40,"
                f"drawtext=fontfile='{FONT_SMALL}':text='S O N N O   P R O I B I T O':fontsize=30:"
                "fontcolor=0xC8A078:x=(w-text_w)/2:y=h*0.58,"
                f"drawtext=fontfile='{FONT_SMALL}':"
                "text='storia per addormentarsi · solo 18+ · voce generata con AI':fontsize=28:"
                "fontcolor=0x82808C:x=(w-text_w)/2:y=h*0.88,vignette=PI/4"
            )
            run("ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                "gradients=s=1920x1080:c0=0x0A0C24:c1=0x120E16:x0=960:y0=0:x1=960:y1=1080:d=1",
                "-vf", draw, "-frames:v", "1", str(cover))
        run("ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", "1", "-i", str(cover),
            "-i", str(audio), "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2",
            "-c:v", "libx264", "-tune", "stillimage", "-preset", "veryfast", "-crf", "22",
            "-pix_fmt", "yuv420p", "-r", "1", "-c:a", "aac", "-b:a", "160k", "-shortest",
            "-movflags", "+faststart", str(dest))


def update_catalog(slug: str, rel_audio: str, seconds: float) -> None:
    path = ROOT / "content/stories.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for s in data["stories"]:
        if s["slug"] == slug:
            s["audio"] = rel_audio
            s["duration"] = round(seconds)
            break
    else:
        sys.exit(f"{slug} non c'e' in content/stories.json: aggiungila prima a mano.")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", type=pathlib.Path, help="copione in content/scripts/")
    ap.add_argument("--voice", type=pathlib.Path, help="mp3 della sola voce gia' generata (salta ElevenLabs)")
    ap.add_argument("--minutes", type=float, default=20, help="durata minima con il sottofondo (default 20)")
    ap.add_argument("--video", action="store_true", help="crea anche il video 16:9 per YouTube")
    ap.add_argument("--cover", type=pathlib.Path, help="immagine di sfondo per il video")
    ap.add_argument("--catalog", action="store_true", help="aggiorna content/stories.json")
    ap.add_argument("--voice-id", default=VOICE_ID)
    ap.add_argument("--model", default=MODEL_ID)
    ap.add_argument("--dry-run", action="store_true", help="mostra solo il costo in caratteri")
    a = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("Serve ffmpeg (https://ffmpeg.org).")
    m = meta(a.script)
    text = body(a.script)
    slug = m["slug"]
    print(f"{m['title']}: {len(text)} caratteri, circa {len(text)} crediti ElevenLabs.")
    if a.dry_run:
        return

    work = ROOT / "content/audio/voce"
    work.mkdir(parents=True, exist_ok=True)
    voice = a.voice or work / f"{slug}-voce.mp3"
    if a.voice is None:
        if voice.exists():
            print(f"Uso la voce gia' generata: {voice} (cancellala per rigenerarla).")
        else:
            print("Chiedo la voce a ElevenLabs (qualche minuto)...")
            tts(text, voice, a.voice_id, a.model)
    out = ROOT / "content/audio" / f"{slug}.mp3"
    secs = mix(voice, out, a.minutes)
    print(f"Audio: {out} ({secs / 60:.1f} min, voce {duration(voice) / 60:.1f} min)")
    if a.video:
        (ROOT / "content/video").mkdir(exist_ok=True)
        vid = ROOT / "content/video" / f"{slug}.mp4"
        video(out, vid, m["title"], a.cover)
        print(f"Video: {vid}")
    if a.catalog:
        update_catalog(slug, f"audio/{slug}.mp3", secs)
        print("Catalogo aggiornato.")


if __name__ == "__main__":
    main()
