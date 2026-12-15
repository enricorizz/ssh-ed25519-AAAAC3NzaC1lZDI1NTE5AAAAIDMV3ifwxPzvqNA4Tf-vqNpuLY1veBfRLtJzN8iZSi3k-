"""Appuntamento serale: alle 23:00 (ora italiana) avvisa gli abbonati della storia nuova
e manda un solo promemoria a chi ha ascoltato la storia gratis senza abbonarsi."""

import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter

from . import texts as T
from .config import Config
from .db import DB
from .handlers import _kb, subscribe_kb

log = logging.getLogger(__name__)


def seconds_until(hour: int, tz: str, now: datetime | None = None) -> float:
    zone = ZoneInfo(tz)
    now = now.astimezone(zone) if now else datetime.now(zone)
    target = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


async def _safe_send(bot: Bot, db: DB, uid: int, text: str, **kw) -> bool:
    for _ in range(3):
        try:
            await bot.send_message(uid, text, **kw)
            return True
        except TelegramForbiddenError:
            db.set_user(uid, blocked=1)  # ha bloccato il bot: non insistiamo
            return False
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)
        except Exception:
            log.exception("invio a %s fallito", uid)
            return False
    return False


async def nightly_round(bot: Bot, db: DB, cfg: Config) -> tuple[int, int]:
    sent = nudged = 0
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
