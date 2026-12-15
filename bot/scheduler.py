"""Appuntamento serale: alle 23:00 (ora italiana) avvisa gli abbonati della storia nuova,
manda un solo promemoria a chi ha ascoltato la storia gratis senza abbonarsi, un solo
messaggio "torna" agli ex abbonati e annuncia le storie nuove nel canale pubblico."""

import asyncio
import logging
from datetime import datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

from aiogram import Bot

from . import texts as T
from .config import Config
from .db import DB
from .handlers import _kb, bot_username, subscribe_kb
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
