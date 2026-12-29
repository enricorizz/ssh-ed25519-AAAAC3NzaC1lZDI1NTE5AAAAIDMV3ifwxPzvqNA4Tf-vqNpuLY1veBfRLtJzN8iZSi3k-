"""Appuntamento serale: alle 23:00 (ora italiana) avvisa gli abbonati della storia nuova,
manda un solo promemoria a chi ha ascoltato la storia gratis senza abbonarsi, un solo
messaggio "torna" agli ex abbonati e annuncia le storie nuove nel canale pubblico."""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.types import FSInputFile

from . import texts as T
from .config import Config
from .db import DB
from .handlers import _kb, bot_username, subscribe_kb
from .send import broadcast
from .send import safe_send as _safe_send

log = logging.getLogger(__name__)


def seconds_until(hour: int, tz: str, now: datetime | None = None) -> float:
    zone = ZoneInfo(tz)
    now = now.astimezone(zone) if now else datetime.now(zone)
    target = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


async def announce_in_channel(bot: Bot, db: DB, cfg: Config) -> int:
    """Pubblica nel canale pubblico la locandina testuale di ogni storia appena uscita."""
    if not cfg.channel_id:
        return 0
    link = f"https://t.me/{await bot_username(bot, cfg)}?start=canale"
    done = 0
    for story in db.to_announce():
        try:
            await bot.send_message(
                cfg.channel_id,
                T.CHANNEL_NEW_STORY.format(title=escape(story.title), teaser=escape(story.teaser)),
                reply_markup=_kb([(T.BTN_CHANNEL_LISTEN, "url:" + link)]),
            )
        except Exception:
            log.exception("annuncio nel canale fallito (il bot e' amministratore del canale?)")
            return done
        db.mark_announced(story.slug)
        done += 1
    return done


CHANNEL_POST_GRACE = 6 * 3600  # un post in ritardo di piu' di 6 ore non si pubblica piu'


def load_channel_posts(cfg: Config) -> list[dict]:
    """Calendario dei post del canale (content/channel_posts.json), con l'ora in unix time."""
    path = cfg.content_dir / "channel_posts.json"
    if not path.exists():
        return []
    zone = ZoneInfo(cfg.timezone)
    posts = []
    for p in json.loads(path.read_text(encoding="utf-8"))["posts"]:
        ts = int(datetime.strptime(p["at"], "%Y-%m-%d %H:%M").replace(tzinfo=zone).timestamp())
        posts.append({**p, "ts": ts})
    return sorted(posts, key=lambda p: p["ts"])


async def channel_posts_round(bot: Bot, db: DB, cfg: Config, now: int | None = None) -> int:
    """Pubblica i post del calendario arrivati all'ora giusta; con 'poll' apre anche la votazione."""
    if not cfg.channel_id:
        return 0
    now = now or int(datetime.now().timestamp())
    done = 0
    for p in load_channel_posts(cfg):
        if p["ts"] > now or db.channel_post_done(p["at"]):
            continue
        if now - p["ts"] > CHANNEL_POST_GRACE:
            db.mark_channel_post(p["at"], "saltato")
            continue
        try:
            if p.get("image"):
                await bot.send_photo(cfg.channel_id, FSInputFile(cfg.content_dir / p["image"]),
                                     caption=p["text"])
            else:
                await bot.send_message(cfg.channel_id, p["text"], disable_web_page_preview=True)
        except Exception:
            log.exception("post del canale %s non pubblicato (il bot e' amministratore?)", p["at"])
            return done
        db.mark_channel_post(p["at"], "pubblicato")
        done += 1
        if p.get("poll"):
            q, options = p["poll"]["question"], p["poll"]["options"]
            pid = db.create_poll(q, options)
            await broadcast(bot, db, db.audience("tutti"), T.VOTE_INTRO.format(question=escape(q)),
                            reply_markup=_kb(*[[(o, f"vote:{pid}:{i}")] for i, o in enumerate(options)]))
    return done


async def run_channel_posts(bot: Bot, db: DB, cfg: Config) -> None:
    while True:
        try:
            await channel_posts_round(bot, db, cfg)
        except Exception:
            log.exception("giro dei post del canale fallito")
        await asyncio.sleep(60)


async def nightly_round(bot: Bot, db: DB, cfg: Config) -> tuple[int, int]:
    sent = nudged = 0
    await announce_in_channel(bot, db, cfg)
    for uid in db.active_subscribers():
        story = db.next_unheard(uid)
        if story is None:
            continue
        ok = await _safe_send(bot, db, uid, T.TONIGHT_READY.format(title=story.title),
                              reply_markup=_kb([(T.BTN_TONIGHT, "tonight")]))
        sent += ok
        await asyncio.sleep(0.05)  # resta sotto i limiti di invio di Telegram
    sub_kb = await subscribe_kb(bot, cfg)
    for uid in db.to_nudge():
        db.set_user(uid, nudged=1)
        nudged += await _safe_send(bot, db, uid, T.NUDGE, reply_markup=sub_kb)
        await asyncio.sleep(0.05)
    for uid in db.to_winback():
        db.set_user(uid, winback_sent=1)
        await _safe_send(bot, db, uid, T.WINBACK, reply_markup=sub_kb)
        await asyncio.sleep(0.05)
    return sent, nudged


async def run_forever(bot: Bot, db: DB, cfg: Config) -> None:
    while True:
        wait = seconds_until(cfg.nightly_hour, cfg.timezone)
        log.info("prossimo giro serale tra %.0f minuti", wait / 60)
        await asyncio.sleep(wait)
        try:
            sent, nudged = await nightly_round(bot, db, cfg)
            log.info("giro serale: %s avvisi, %s promemoria", sent, nudged)
        except Exception:
            log.exception("giro serale fallito")
        await asyncio.sleep(60)
