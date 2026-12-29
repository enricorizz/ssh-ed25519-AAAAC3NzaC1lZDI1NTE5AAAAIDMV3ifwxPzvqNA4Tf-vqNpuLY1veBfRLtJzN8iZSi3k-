"""Prepara il testo di un copione (content/scripts/*.md) per ElevenLabs.

Toglie l'intestazione, unisce i paragrafi e divide in blocchi sotto `--max` caratteri,
sempre a fine paragrafo. Uso: python scripts/tts_text.py content/scripts/01-*.md --max 3200
"""

import argparse
import pathlib


def blocks(text: str, max_chars: int) -> list[str]:
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    out, cur = [], ""
    for p in paras:
        if cur and len(cur) + len(p) + 2 > max_chars:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur}\n\n{p}" if cur else p
    if cur:
        out.append(cur)
    return out


def body(path: pathlib.Path) -> str:
    raw = path.read_text(encoding="utf-8")
    return raw.split("---", 2)[2].strip() if raw.startswith("---") else raw.strip()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("script", type=pathlib.Path)
    ap.add_argument("--max", type=int, default=3200)
    a = ap.parse_args()
    for i, b in enumerate(blocks(body(a.script), a.max), 1):
        print(f"===== blocco {i} ({len(b)} caratteri) =====\n{b}\n")
