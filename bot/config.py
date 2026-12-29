"""Configurazione letta dalle variabili d'ambiente (vedi .env.example)."""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Legge un file .env semplice (CHIAVE=valore) senza dipendenze esterne."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_ids: frozenset[int]
    stars_price: int = 500
    db_path: Path = ROOT / "data" / "sonno.db"
    content_dir: Path = ROOT / "content"
    timezone: str = "Europe/Rome"
    nightly_hour: int = 23
    support_contact: str = ""
    bot_username: str = ""
    seller_info: str = ""
    channel_id: str = ""     # @canale o id numerico: dove il bot annuncia le storie nuove
    channel_url: str = ""    # link pubblico del canale, mostrato da /canale


def load_config() -> Config:
    _load_dotenv(ROOT / ".env")
    token = os.environ.get("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Manca BOT_TOKEN: crealo con @BotFather e mettilo nel file .env")
    admins = frozenset(
        int(x) for x in os.environ.get("ADMIN_IDS", "").replace(" ", "").split(",") if x
    )
    return Config(
        bot_token=token,
        admin_ids=admins,
        stars_price=int(os.environ.get("STARS_PRICE", "500")),
        db_path=Path(os.environ.get("DB_PATH", str(ROOT / "data" / "sonno.db"))),
        timezone=os.environ.get("TIMEZONE", "Europe/Rome"),
        nightly_hour=int(os.environ.get("NIGHTLY_HOUR", "23")),
        support_contact=os.environ.get("SUPPORT_CONTACT", ""),
        bot_username=os.environ.get("BOT_USERNAME", ""),
        seller_info=os.environ.get("SELLER_INFO", ""),
        channel_id=os.environ.get("CHANNEL_ID", "").strip(),
        channel_url=os.environ.get("CHANNEL_URL", "").strip(),
    )
