"""Gestori dei messaggi: /start con verifica eta', storia gratis, abbonamento in Stelle,
archivio, disdetta, voti, assistenza e comandi per l'amministratore."""

from html import escape
import json
import logging
import re
import time
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    CallbackQuery, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice,
    Message, PreCheckoutQuery,
)

from . import texts as T
from .config import Config
from .db import DB, Story

log = logging.getLogger(__name__)
router = Router()

SUB_PERIOD = 30 * 24 * 3600  # Telegram accetta solo 30 giorni per gli abbonamenti in Stelle
SUB_PAYLOAD = "sub30"

# Stato conversazione minimo: chi sta per scrivere un commento o una richiesta di assistenza.
_awaiting: dict[int, str] = {}
_invoice_link: dict[int, str] = {}


# ---------------------------------------------------------------- utilita'

def _kb(*rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    """Tastiera inline: ogni bottone e' (testo, callback_data) oppure (testo, 'url:https://...')."""
    out = []
    for row in rows:
        line = []
        for text, data in row:
            if data.startswith("url:"):
                line.append(InlineKeyboardButton(text=text, url=data[4:]))
            else:
                line.append(InlineKeyboardButton(text=text, callback_data=data))
        out.append(line)
    return InlineKeyboardMarkup(inline_keyboard=out)


def _date(ts: int, cfg: Config) -> str:
    return datetime.fromtimestamp(ts, ZoneInfo(cfg.timezone)).strftime("%d/%m/%Y")


def _clean_source(raw: str | None) -> str | None:
    if not raw:
        return None
    return re.sub(r"[^A-Za-z0-9_-]", "", raw)[:64] or None


def slugify(title: str) -> str:
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or f"storia-{int(time.time())}"


async def invoice_link(bot: Bot, cfg: Config) -> str:
    """Un solo link di pagamento valido per tutti, creato una volta per prezzo."""
    if cfg.stars_price not in _invoice_link:
        _invoice_link[cfg.stars_price] = await bot.create_invoice_link(
            title=T.INVOICE_TITLE,
            description=T.INVOICE_DESCRIPTION,
            payload=SUB_PAYLOAD,
            currency="XTR",
            prices=[LabeledPrice(label="30 giorni", amount=cfg.stars_price)],
            subscription_period=SUB_PERIOD,
        )
    return _invoice_link[cfg.stars_price]


async def subscribe_kb(bot: Bot, cfg: Config) -> InlineKeyboardMarkup:
    link = await invoice_link(bot, cfg)
    return _kb([(T.BTN_SUBSCRIBE.format(price=cfg.stars_price), "url:" + link)])


async def send_story(bot: Bot, db: DB, cfg: Config, uid: int, story: Story) -> None:
    """Invia l'audio (riusando il file_id di Telegram se c'e') e registra l'ascolto."""
    caption = f"<b>{escape(story.title)}</b>\n{escape(story.teaser)}\n\n<i>{T.AI_LABEL}</i>".strip()
    if story.file_id:
        media = story.file_id
    else:
        media = FSInputFile(cfg.content_dir / story.audio_path, filename=f"{story.slug}.mp3")
    msg = await bot.send_audio(
        uid, media, caption=caption, title=story.title, performer="Sonno Proibito",
        duration=story.duration or None, protect_content=True,
    )
    if not story.file_id and msg.audio:
        db.set_file_id(story.slug, msg.audio.file_id)
    count = db.record_play(uid, story.slug)
    user = db.user(uid)
    if count >= 3 and user and not user["asked_rating"]:
        db.set_user(uid, asked_rating=1)
        await bot.send_message(uid, T.RATE_ASK, reply_markup=_kb(
            [(str(n), f"rate:{n}") for n in range(1, 6)]))


async def require_age(message: Message, db: DB) -> bool:
    user = db.user(message.from_user.id)
    if user and user["age_ok"]:
        return True
    await message.answer(T.AGE_GATE, reply_markup=_kb([(T.AGE_YES, "age:yes"), (T.AGE_NO, "age:no")]))
    return False


# ---------------------------------------------------------------- avvio e eta'

@router.message(CommandStart())
async def start(message: Message, command: CommandObject, db: DB) -> None:
    u = message.from_user
    db.upsert_user(u.id, u.username, u.first_name, _clean_source(command.args))
    if await require_age(message, db):
        await message.answer(T.WELCOME, reply_markup=_kb([(T.BTN_FREE, "free")]))


@router.callback_query(F.data.startswith("age:"))
async def age_answer(cb: CallbackQuery, db: DB) -> None:
    uid = cb.from_user.id
    if db.user(uid) is None:
        db.upsert_user(uid, cb.from_user.username, cb.from_user.first_name, None)
    if cb.data == "age:yes":
        db.set_user(uid, age_ok=1)
        await cb.message.edit_text(T.WELCOME, reply_markup=_kb([(T.BTN_FREE, "free")]))
    else:
        db.set_user(uid, age_ok=0, blocked=1)
        await cb.message.edit_text(T.AGE_REFUSED)
    await cb.answer()


# ---------------------------------------------------------------- storie

@router.callback_query(F.data == "free")
async def free_story(cb: CallbackQuery, bot: Bot, db: DB, config: Config) -> None:
    await cb.answer()
    uid = cb.from_user.id
    user = db.user(uid)
    if not user or not user["age_ok"]:
        await cb.message.answer(T.AGE_GATE, reply_markup=_kb([(T.AGE_YES, "age:yes"), (T.AGE_NO, "age:no")]))
        return
    if db.is_subscriber(uid):
        await tonight(uid, bot, db, config)
        return
    story = db.free_story()
    if story is None:
        await bot.send_message(uid, T.NO_STORIES)
        return
    heard = db.conn.execute(
        "SELECT 1 FROM plays WHERE user_id=? AND slug=?", (uid, story.slug)).fetchone()
    if heard:
        await bot.send_message(uid, T.FREE_ALREADY_HEARD.format(price=config.stars_price),
                               reply_markup=await subscribe_kb(bot, config))
        return
    await send_story(bot, db, config, uid, story)
    await bot.send_message(uid, T.AFTER_FREE.format(price=config.stars_price),
                           reply_markup=await subscribe_kb(bot, config))


async def tonight(uid: int, bot: Bot, db: DB, cfg: Config) -> None:
    if not db.is_subscriber(uid):
        await bot.send_message(uid, T.FREE_ALREADY_HEARD.format(price=cfg.stars_price),
                               reply_markup=await subscribe_kb(bot, cfg))
        return
    story = db.next_unheard(uid)
    if story is None:
        await bot.send_message(uid, T.ALL_HEARD, reply_markup=_kb([(T.BTN_ARCHIVE, "archive")]))
        return
    await send_story(bot, db, cfg, uid, story)


@router.message(Command("storia"))
async def cmd_tonight(message: Message, bot: Bot, db: DB, config: Config) -> None:
    if not await require_age(message, db):
        return
    uid = message.from_user.id
    if db.is_subscriber(uid):
        await tonight(uid, bot, db, config)
    else:
        await message.answer(T.WELCOME, reply_markup=_kb([(T.BTN_FREE, "free")]))


@router.callback_query(F.data == "tonight")
async def cb_tonight(cb: CallbackQuery, bot: Bot, db: DB, config: Config) -> None:
    await cb.answer()
    await tonight(cb.from_user.id, bot, db, config)


async def _archive(uid: int, bot: Bot, db: DB, cfg: Config) -> None:
    stories = db.published()
    if not stories:
        await bot.send_message(uid, T.NO_STORIES)
        return
    sub = db.is_subscriber(uid)
    rows = [[(("" if sub or s.is_free else "🔒 ") + s.title, f"play:{s.slug}")] for s in reversed(stories)]
    if not sub:
        rows.append([(T.BTN_SUBSCRIBE.format(price=cfg.stars_price), "url:" + await invoice_link(bot, cfg))])
    await bot.send_message(uid, T.ARCHIVE_HEADER, reply_markup=_kb(*rows))


@router.message(Command("archivio"))
async def cmd_archive(message: Message, bot: Bot, db: DB, config: Config) -> None:
    if await require_age(message, db):
        await _archive(message.from_user.id, bot, db, config)


@router.callback_query(F.data == "archive")
async def cb_archive(cb: CallbackQuery, bot: Bot, db: DB, config: Config) -> None:
    await cb.answer()
    await _archive(cb.from_user.id, bot, db, config)


@router.callback_query(F.data.startswith("play:"))
async def cb_play(cb: CallbackQuery, bot: Bot, db: DB, config: Config) -> None:
    uid = cb.from_user.id
    story = db.story(cb.data[5:])
    if story is None or story.publish_at > time.time():
        await cb.answer(T.NO_STORIES, show_alert=True)
        return
    if story.is_free:
        await cb.answer()
        await free_story(cb, bot, db, config)
        return
    if not db.is_subscriber(uid):
        await cb.answer(T.SUBSCRIBERS_ONLY, show_alert=True)
        return
    await cb.answer()
    await send_story(bot, db, config, uid, story)


# ---------------------------------------------------------------- abbonamento

@router.message(Command("abbonati"))
async def cmd_subscribe(message: Message, bot: Bot, db: DB, config: Config) -> None:
    if not await require_age(message, db):
        return
    uid = message.from_user.id
    if db.is_subscriber(uid):
        await cmd_status(message, db, config)
        return
    await message.answer(T.AFTER_FREE.format(price=config.stars_price),
                         reply_markup=await subscribe_kb(bot, config))


@router.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery, db: DB) -> None:
    user = db.user(q.from_user.id)
    if q.invoice_payload != SUB_PAYLOAD:
        await q.answer(ok=False, error_message="Offerta non valida. Riprova da /abbonati.")
    elif not user or not user["age_ok"]:
        await q.answer(ok=False, error_message="Prima conferma di essere maggiorenne con /start.")
    else:
        await q.answer(ok=True)


@router.message(F.successful_payment)
async def paid(message: Message, bot: Bot, db: DB, config: Config) -> None:
    p = message.successful_payment
    uid = message.from_user.id
    expires = p.subscription_expiration_date or int(time.time()) + SUB_PERIOD
    renewal = bool(p.is_recurring and not p.is_first_recurring)
    db.record_payment(uid, p.telegram_payment_charge_id, p.total_amount, expires,
                      recurring=bool(p.is_recurring), first=bool(p.is_first_recurring or not p.is_recurring))
    for admin in config.admin_ids:
        try:
            await bot.send_message(admin, f"{'Rinnovo' if renewal else 'Nuovo abbonato'}: "
                                          f"{p.total_amount} Stelle (utente {uid}).")
        except Exception:  # l'avviso all'admin non deve mai bloccare il pagamento
            log.exception("avviso admin fallito")
    until = _date(expires, config)
    if renewal:
        await message.answer(T.RENEWED.format(until=until))
        return
    await message.answer(T.PAID_OK.format(until=until))
    await tonight(uid, bot, db, config)


@router.message(Command("stato"))
async def cmd_status(message: Message, db: DB, config: Config) -> None:
    user = db.user(message.from_user.id)
    if not user or not db.is_subscriber(user["id"]):
        await message.answer(T.STATUS_NONE + " /abbonati")
        return
    await message.answer(T.STATUS_ACTIVE.format(
        until=_date(user["sub_expires"], config),
        canceled=T.STATUS_CANCELED_NOTE if user["sub_canceled"] else "",
        notify="attive" if user["notify"] else "spente"))


async def _set_canceled(message: Message, bot: Bot, db: DB, config: Config, cancel: bool) -> None:
    uid = message.from_user.id
    user = db.user(uid)
    if not user or not user["sub_charge_id"] or not db.is_subscriber(uid):
        await message.answer(T.CANCEL_NONE)
        return
    try:
        await bot.edit_user_star_subscription(
            user_id=uid, telegram_payment_charge_id=user["sub_charge_id"], is_canceled=cancel)
    except TelegramBadRequest:
        log.exception("edit_user_star_subscription fallito")
        await message.answer(T.CANCEL_FAIL)
        return
    db.set_user(uid, sub_canceled=int(cancel))
    until = _date(user["sub_expires"], config)
    await message.answer(T.CANCEL_OK.format(until=until) if cancel else T.REACTIVATE_OK.format(until=until))


@router.message(Command("annulla"))
async def cmd_cancel(message: Message, bot: Bot, db: DB, config: Config) -> None:
    await _set_canceled(message, bot, db, config, True)


@router.message(Command("riattiva"))
async def cmd_reactivate(message: Message, bot: Bot, db: DB, config: Config) -> None:
    await _set_canceled(message, bot, db, config, False)


@router.message(Command("notifiche"))
async def cmd_notify(message: Message, db: DB) -> None:
    user = db.user(message.from_user.id)
    if not user:
        return
    new = 0 if user["notify"] else 1
    db.set_user(user["id"], notify=new)
    await message.answer(T.NOTIFY_ON if new else T.NOTIFY_OFF)


# ---------------------------------------------------------------- voti

@router.callback_query(F.data.startswith("rate:"))
async def cb_rate(cb: CallbackQuery, db: DB) -> None:
    score = int(cb.data[5:])
    if not 1 <= score <= 5:
        await cb.answer()
        return
    db.add_rating(cb.from_user.id, score)
    _awaiting[cb.from_user.id] = "comment"
    await cb.message.edit_text(T.RATE_THANKS)
    await cb.answer()


@router.message(Command("salta"))
async def cmd_skip(message: Message) -> None:
    _awaiting.pop(message.from_user.id, None)
    await message.answer(T.RATE_DONE)


@router.callback_query(F.data.startswith("pub:"))
async def cb_publish(cb: CallbackQuery, db: DB) -> None:
    db.set_rating_publish(cb.from_user.id, cb.data == "pub:yes")
    await cb.message.edit_text(T.RATE_DONE)
    await cb.answer()


# ---------------------------------------------------------------- termini, assistenza, dati

@router.message(Command("terms"))
async def cmd_terms(message: Message, config: Config) -> None:
    seller = escape(config.seller_info) or "[DA COMPLETARE: nome, P.IVA e contatto del titolare]"
    await message.answer(T.TERMS.format(seller=seller, price=config.stars_price))


@router.message(Command("paysupport"))
async def cmd_paysupport(message: Message, config: Config) -> None:
    _awaiting[message.from_user.id] = "support"
    contact = f"\nOppure: {config.support_contact}" if config.support_contact else ""
    await message.answer(T.PAYSUPPORT.format(contact=contact))


@router.message(Command("cancellami"))
async def cmd_delete(message: Message) -> None:
    await message.answer(T.DELETE_CONFIRM, reply_markup=_kb([(T.DELETE_YES, "delete:yes")]))


@router.callback_query(F.data == "delete:yes")
async def cb_delete(cb: CallbackQuery, db: DB) -> None:
    db.delete_user(cb.from_user.id)
    await cb.message.edit_text(T.DELETE_DONE)
    await cb.answer()


@router.message(Command("aiuto", "help"))
async def cmd_help(message: Message) -> None:
    await message.answer(T.HELP)


# ---------------------------------------------------------------- amministratore

def _is_admin(message: Message, config: Config) -> bool:
    return message.from_user is not None and message.from_user.id in config.admin_ids


@router.message(Command("stats"))
async def cmd_stats(message: Message, db: DB, config: Config) -> None:
    if not _is_admin(message, config):
        return
    s = db.stats()
    lines = [
        f"Utenti: {s['utenti']} · Abbonati attivi: {s['abbonati_attivi']} (disdetti in scadenza: {s['disdette']})",
        f"Stelle incassate in totale: {s['stars_incassate']}",
        f"Voti: {s['voti']} · media {s['voto_medio']}",
        "",
        "<b>Per fonte</b> (avvii › maggiorenni › ascolto › abbonati):",
    ]
    for r in s["per_fonte"]:
        lines.append(f"{r['source']}: {r['avvii']} › {r['maggiorenni']} › {r['ascolti']} › {r['abbonati']}")
    await message.answer("\n".join(lines))


@router.message(Command("recensioni"))
async def cmd_reviews(message: Message, db: DB, config: Config) -> None:
    """Solo frasi che l'utente ha permesso di pubblicare in forma anonima."""
    if not _is_admin(message, config):
        return
    rows = db.publishable_comments()
    if not rows:
        await message.answer("Nessuna frase pubblicabile per ora.")
        return
    await message.answer("\n\n".join(f"{r['score']}/5 · «{escape(r['comment'])}»" for r in rows))


@router.message(F.audio & F.caption.startswith("#storia"))
async def admin_new_story(message: Message, db: DB, config: Config) -> None:
    """Aggiunge una storia senza rideploy: l'admin invia l'mp3 con didascalia
    `#storia Titolo | frase di lancio | 2026-12-20 23:00` (data facoltativa)."""
    if not _is_admin(message, config):
        return
    parts = [p.strip() for p in message.caption[len("#storia"):].split("|")]
    title = parts[0] if parts and parts[0] else (message.audio.title or "Senza titolo")
    teaser = parts[1] if len(parts) > 1 else ""
    publish_at = int(time.time())
    if len(parts) > 2 and parts[2]:
        try:
            publish_at = int(datetime.strptime(parts[2], "%Y-%m-%d %H:%M")
                             .replace(tzinfo=ZoneInfo(config.timezone)).timestamp())
        except ValueError:
            await message.answer("Data non valida: usa AAAA-MM-GG HH:MM")
            return
    slug = slugify(title)
    db.add_story(slug, title, teaser, message.audio.file_id, message.audio.duration or 0, publish_at)
    await message.answer(f"Storia salvata: <b>{escape(title)}</b> ({slug}), esce il {_date(publish_at, config)}.")


@router.message(Command("rispondi"))
async def cmd_reply(message: Message, command: CommandObject, bot: Bot, config: Config) -> None:
    """Risposta dell'admin a una richiesta di assistenza: /rispondi <id utente> <testo>."""
    if not _is_admin(message, config):
        return
    try:
        uid_s, text = (command.args or "").split(maxsplit=1)
        await bot.send_message(int(uid_s), f"<b>Assistenza Sonno Proibito</b>\n\n{escape(text)}")
    except ValueError:
        await message.answer("Uso: /rispondi ID_UTENTE testo")
        return
    await message.answer("Inviato.")


# ---------------------------------------------------------------- testo libero

@router.message(F.text & ~F.text.startswith("/"))
async def free_text(message: Message, bot: Bot, db: DB, config: Config) -> None:
    uid = message.from_user.id
    state = _awaiting.pop(uid, None)
    if state == "comment":
        db.set_rating_comment(uid, message.text)
        await message.answer(T.RATE_PUBLISH_ASK, reply_markup=_kb(
            [(T.RATE_PUBLISH_YES, "pub:yes"), (T.RATE_PUBLISH_NO, "pub:no")]))
    elif state == "support":
        payload = json.dumps({"utente": uid, "username": message.from_user.username}, ensure_ascii=False)
        for admin in config.admin_ids:
            try:
                await bot.send_message(admin, f"<b>/paysupport</b> {escape(payload)}\nRispondi con /rispondi {uid} testo")
                await message.forward(admin)
            except Exception:
                log.exception("inoltro assistenza fallito")
        await message.answer(T.PAYSUPPORT_RECEIVED)
    else:
        await message.answer(T.HELP)
