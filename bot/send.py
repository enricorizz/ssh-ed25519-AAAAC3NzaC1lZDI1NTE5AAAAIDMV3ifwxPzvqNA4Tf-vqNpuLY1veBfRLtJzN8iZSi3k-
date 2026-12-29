"""Invii a molti utenti senza superare i limiti di Telegram e senza insistere con chi ci ha bloccato."""

import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter

from .db import DB

log = logging.getLogger(__name__)


async def safe_send(bot: Bot, db: DB, uid: int, text: str, **kw) -> bool:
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


async def broadcast(bot: Bot, db: DB, uids: list[int], text: str, **kw) -> int:
    sent = 0
    for uid in uids:
        sent += await safe_send(bot, db, uid, text, **kw)
        await asyncio.sleep(0.05)  # ~20 messaggi al secondo, sotto il limite di 30
    return sent
