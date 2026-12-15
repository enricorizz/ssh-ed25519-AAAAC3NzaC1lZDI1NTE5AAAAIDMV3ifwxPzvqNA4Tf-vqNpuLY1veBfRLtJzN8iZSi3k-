"""Avvio: python -m bot.main"""

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from . import scheduler
from .config import load_config
from .db import DB
from .handlers import router

COMMANDS = [
    ("storia", "La storia di stanotte"),
    ("archivio", "Tutte le storie"),
    ("abbonati", "Abbonamento"),
    ("invita", "Regala la prima storia, guadagna chiavi"),
    ("vota", "Scegli la prossima storia"),
    ("desiderio", "Dove vorresti addormentarti"),
    ("canale", "Il canale pubblico"),
    ("stato", "Il tuo abbonamento"),
    ("annulla", "Disdici il rinnovo"),
    ("notifiche", "Avviso delle 23:00 on/off"),
    ("terms", "Termini del servizio"),
    ("paysupport", "Problemi con un pagamento"),
    ("cancellami", "Cancella i tuoi dati"),
]

DESCRIPTION = (
    "Storie audio in italiano per addormentarsi diversamente. Una voce femminile, lenta, "
    "ti porta dove di giorno non vai. Niente di esplicito. Prima storia gratis, poi "
    "abbonamento mensile in Stelle, disdici quando vuoi. Solo maggiorenni. Voce generata con AI."
)
SHORT_DESCRIPTION = "Storie audio per dormire. Prima storia gratis. 18+ · Voce AI"


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    db = DB(cfg.db_path)
    n = db.seed_stories(cfg.content_dir / "stories.json")
    logging.info("catalogo: %s storie, %s pubblicate con audio", n, len(db.published()))

    bot = Bot(cfg.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(db=db, config=cfg)
    dp.include_router(router)

    await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMANDS])
    await bot.set_my_description(DESCRIPTION)
    await bot.set_my_short_description(SHORT_DESCRIPTION)

    nightly = asyncio.create_task(scheduler.run_forever(bot, db, cfg))
    channel = asyncio.create_task(scheduler.run_channel_posts(bot, db, cfg))
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        nightly.cancel()
        channel.cancel()


if __name__ == "__main__":
    asyncio.run(main())
