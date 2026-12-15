"""Gestori dei messaggi: /start con verifica eta', storia gratis, abbonamento in Stelle,
archivio, disdetta, voti, inviti con chiavi, votazioni, desideri anonimi, assistenza
e comandi per l'amministratore."""

import asyncio
import json
import logging
import re
import time
import unicodedata
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    CallbackQuery, CopyTextButton, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice,
    Message, PreCheckoutQuery,
)

from . import texts as T
from .config import Config
from .db import DB, REF_PREFIX, Story
from .send import broadcast

log = logging.getLogger(__name__)
router = Router()

SUB_PERIOD = 30 * 24 * 3600  # Telegram accetta solo 30 giorni per gli abbonamenti in Stelle
SUB_PAYLOAD = "sub30"

# Stato conversazione minimo: chi sta per scrivere un commento o una richiesta di assistenza.
_awaiting: dict[int, str] = {}
_invoice_link: dict[int, str] = {}
_username: list[str] = []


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


async def bot_username(bot: Bot, cfg: Config) -> str:
    if cfg.bot_username:
        return cfg.bot_username.lstrip("@")
    if not _username:
        _username.append((await bot.get_me()).username or "sonnoproibito_bot")
    return _username[0]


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
    if count == 1:
        ref = db.credit_referrer(uid)
        if ref:
            ref_user = db.user(ref)
            try:
                await bot.send_message(ref, T.KEY_EARNED.format(keys=ref_user["keys"]))
            except Exception:  # l'invitante puo' aver bloccato il bot: la chiave resta comunque
                log.info("avviso chiave a %s non consegnato", ref)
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
    rows = []
    for s in reversed(stories):
        if db.can_play(uid, s):
            mark = ""
        elif s.secret:
            mark = T.ARCHIVE_SECRET_PREFIX
        else:
            mark = "🔒 "
        rows.append([(mark + s.title, f"play:{s.slug}")])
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
    if not db.can_play(uid, story):
        user = db.user(uid)
        if user and user["keys"] > 0:
            await cb.answer()
            await bot.send_message(uid, T.KEY_ASK.format(title=escape(story.title), keys=user["keys"]),
                                   reply_markup=_kb([(T.BTN_USE_KEY, f"key:{story.slug}")]))
        else:
            await cb.answer(T.SECRET_LOCKED if story.secret else T.SUBSCRIBERS_ONLY, show_alert=True)
        return
    await cb.answer()
    await send_story(bot, db, config, uid, story)


@router.callback_query(F.data.startswith("key:"))
async def cb_use_key(cb: CallbackQuery, bot: Bot, db: DB, config: Config) -> None:
    uid = cb.from_user.id
    story = db.story(cb.data[4:])
    if story is None or story.publish_at > time.time():
        await cb.answer(T.NO_STORIES, show_alert=True)
        return
    if not db.use_key(uid, story.slug):
        await cb.answer(T.KEY_NONE, show_alert=True)
        return
    await cb.answer(T.KEY_USED)
    await send_story(bot, db, config, uid, story)


# ---------------------------------------------------------------- community

@router.message(Command("invita"))
async def cmd_invite(message: Message, bot: Bot, db: DB, config: Config) -> None:
    if not await require_age(message, db):
        return
    uid = message.from_user.id
    user = db.user(uid)
    link = f"https://t.me/{await bot_username(bot, config)}?start={REF_PREFIX}{uid}"
    await message.answer(
        T.INVITE.format(link=link, keys=user["keys"], friends=db.referral_count(uid)),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=T.BTN_SHARE, url="https://t.me/share/url?url="
                                  + link + "&text=" + T.INVITE_SHARE.replace(" ", "%20"))],
            [InlineKeyboardButton(text="Copia il link", copy_text=CopyTextButton(text=link))],
        ]),
        disable_web_page_preview=True,
    )


def _poll_kb(poll_id: int, options: list[str]) -> InlineKeyboardMarkup:
    return _kb(*[[(o, f"vote:{poll_id}:{i}")] for i, o in enumerate(options)])


@router.message(Command("vota"))
async def cmd_vote(message: Message, db: DB) -> None:
    if not await require_age(message, db):
        return
    p = db.last_poll()
    if not p or p["closed"]:
        await message.answer(T.VOTE_NONE)
        return
    await message.answer(T.VOTE_INTRO.format(question=escape(p["question"])),
                         reply_markup=_poll_kb(p["id"], json.loads(p["options"])))


@router.callback_query(F.data.startswith("vote:"))
async def cb_vote(cb: CallbackQuery, db: DB) -> None:
    try:
        _, pid, opt = cb.data.split(":")
        pid, opt = int(pid), int(opt)
    except ValueError:
        await cb.answer()
        return
    user = db.user(cb.from_user.id)
    if not user or not user["age_ok"] or not db.vote(pid, cb.from_user.id, opt):
        await cb.answer(T.VOTE_CLOSED, show_alert=True)
        return
    option = json.loads(db.poll(pid)["options"])[opt]
    await cb.answer(T.VOTE_THANKS.format(option=option).replace("<b>", "").replace("</b>", ""),
                    show_alert=True)


@router.message(Command("desiderio"))
async def cmd_wish(message: Message, db: DB) -> None:
    if not await require_age(message, db):
        return
    _awaiting[message.from_user.id] = "wish"
    await message.answer(T.WISH_ASK)


@router.message(Command("canale"))
async def cmd_channel(message: Message, config: Config) -> None:
    if config.channel_url:
        await message.answer(T.CHANNEL.format(url=config.channel_url))
    else:
        await message.answer(T.CHANNEL_NONE)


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


@router.message(F.audio & F.caption.regexp(r"^#(storia|segreta)\b"))
async def admin_new_story(message: Message, db: DB, config: Config) -> None:
    """Aggiunge una storia senza rideploy: l'admin invia l'mp3 con didascalia
    `#storia Titolo | frase di lancio | 2026-12-20 23:00` (data facoltativa).
    Con `#segreta` al posto di `#storia` la storia si apre solo con una chiave."""
    if not _is_admin(message, config):
        return
    secret = message.caption.startswith("#segreta")
    tag_len = len("#segreta") if secret else len("#storia")
    parts = [p.strip() for p in message.caption[tag_len:].split("|")]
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
    db.add_story(slug, title, teaser, message.audio.file_id, message.audio.duration or 0, publish_at,
                 secret=secret)
    kind = "Storia segreta" if secret else "Storia"
    await message.answer(f"{kind} salvata: <b>{escape(title)}</b> ({slug}), esce il {_date(publish_at, config)}.")


@router.message(Command("sondaggio"))
async def cmd_new_poll(message: Message, command: CommandObject, bot: Bot, db: DB, config: Config) -> None:
    """/sondaggio Domanda | opzione 1 | opzione 2 [| opzione 3 ...]: apre la votazione
    (chiude la precedente) e la manda a tutti i maggiorenni con le notifiche attive."""
    if not _is_admin(message, config):
        return
    parts = [p.strip() for p in (command.args or "").split("|") if p.strip()]
    if len(parts) < 3 or len(parts) > 7:
        await message.answer("Uso: /sondaggio Domanda | opzione 1 | opzione 2 (da 2 a 6 opzioni)")
        return
    question, options = parts[0], [o[:60] for o in parts[1:]]
    pid = db.create_poll(question, options)
    uids = db.audience("tutti")
    await message.answer(f"Votazione #{pid} aperta. La mando a {len(uids)} persone.")

    async def _go() -> None:
        n = await broadcast(bot, db, uids, T.VOTE_INTRO.format(question=escape(question)),
                            reply_markup=_poll_kb(pid, options))
        await message.answer(f"Votazione #{pid} consegnata a {n} persone. Risultati: /risultati")
    asyncio.create_task(_go())


@router.message(Command("risultati"))
async def cmd_results(message: Message, command: CommandObject, db: DB, config: Config) -> None:
    """/risultati mostra la votazione in corso; /risultati chiudi la chiude."""
    if not _is_admin(message, config):
        return
    p = db.last_poll()
    if not p:
        await message.answer("Nessuna votazione.")
        return
    if (command.args or "").strip().lower() == "chiudi":
        db.close_poll(p["id"])
    res = db.poll_results(p["id"])
    total = sum(n for _, n in res) or 1
    lines = [f"<b>#{p['id']} {escape(p['question'])}</b>"
             + (" (chiusa)" if p["closed"] or (command.args or "").strip().lower() == "chiudi" else "")]
    lines += [f"{escape(o)}: {n} ({round(100 * n / total)}%)" for o, n in res]
    await message.answer("\n".join(lines))


@router.message(Command("desideri"))
async def cmd_wishes(message: Message, db: DB, config: Config) -> None:
    """Gli ultimi desideri anonimi: idee per le storie. Senza nomi ne' id."""
    if not _is_admin(message, config):
        return
    rows = db.recent_wishes()
    if not rows:
        await message.answer("Nessun desiderio per ora.")
        return
    await message.answer("\n\n".join(f"• {escape(r['text'])}" for r in rows))


@router.message(Command("annuncio"))
async def cmd_broadcast(message: Message, command: CommandObject, bot: Bot, db: DB, config: Config) -> None:
    """/annuncio abbonati|liberi|ex|tutti testo: un messaggio a un gruppo di utenti."""
    if not _is_admin(message, config):
        return
    try:
        who, text = (command.args or "").split(maxsplit=1)
        uids = db.audience(who.lower())
    except (ValueError, KeyError):
        await message.answer("Uso: /annuncio abbonati|liberi|ex|tutti testo")
        return
    await message.answer(f"Invio a {len(uids)} persone ({who}).")

    async def _go() -> None:
        n = await broadcast(bot, db, uids, escape(text))
        await message.answer(f"Annuncio consegnato a {n} persone.")
    asyncio.create_task(_go())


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
    elif state == "wish":
        db.add_wish(uid, message.text)
        await message.answer(T.WISH_THANKS)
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
