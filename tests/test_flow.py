"""Percorso completo senza Telegram: /start, conferma eta', storia gratis, pagamento, disdetta.
Una sessione finta registra le chiamate all'API e risponde come farebbe Telegram."""

import asyncio
import datetime as dt
import json

from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.methods import (
    AnswerCallbackQuery, AnswerPreCheckoutQuery, CreateInvoiceLink, EditMessageText,
    EditUserStarSubscription, SendAudio, SendMessage,
)
from aiogram.types import (
    Audio, CallbackQuery, Chat, Message, PreCheckoutQuery, SuccessfulPayment, Update, User,
)

import bot.handlers as H
from bot.config import Config
from bot.db import DB

USER = User(id=42, is_bot=False, first_name="Test")
CHAT = Chat(id=42, type="private")
NOW = dt.datetime(2026, 12, 15, 21, 0, tzinfo=dt.timezone.utc)


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls = []

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, CreateInvoiceLink):
            return "https://t.me/$invoice"
        if isinstance(method, (SendMessage, EditMessageText)):
            return Message(message_id=len(self.calls), date=NOW, chat=CHAT, text=method.text)
        if isinstance(method, SendAudio):
            return Message(message_id=len(self.calls), date=NOW, chat=CHAT,
                           audio=Audio(file_id="FILE123", file_unique_id="u", duration=1196))
        return True

    async def close(self):
        pass

    async def stream_content(self, *a, **kw):  # pragma: no cover
        yield b""

    def of(self, kind):
        return [c for c in self.calls if isinstance(c, kind)]


def msg(text, **kw):
    return Message(message_id=1, date=NOW, chat=CHAT, from_user=USER, text=text, **kw)


def cb(data):
    return CallbackQuery(id="cb", from_user=USER, chat_instance="ci", data=data, message=msg("x"))


def test_full_flow(tmp_path):
    H._invoice_link.clear()
    content = tmp_path / "content"
    (content / "audio").mkdir(parents=True)
    (content / "audio" / "treno.mp3").write_bytes(b"ID3fake")
    (content / "stories.json").write_text(json.dumps({"stories": [
        {"slug": "treno", "title": "Il treno", "audio": "audio/treno.mp3", "free": True},
        {"slug": "villa", "title": "La villa", "audio": "audio/treno.mp3"},
    ]}))
    db = DB(":memory:")
    db.seed_stories(content / "stories.json")
    cfg = Config(bot_token="1:x", admin_ids=frozenset({7}), content_dir=content)
    session = FakeSession()
    bot = Bot("123:abc", session=session)
    dp = Dispatcher(db=db, config=cfg)
    H.router._parent_router = None  # il router e' globale: lo si riaggancia a ogni test
    dp.include_router(H.router)
    upd = iter(range(1, 100))

    async def feed(**kw):
        await dp.feed_update(bot, Update(update_id=next(upd), **kw))

    async def run():
        # /start da un reel: chiede l'eta' e registra la fonte
        await feed(message=msg("/start reel1", entities=[{"type": "bot_command", "offset": 0, "length": 6}]))
        assert "18 anni" in session.of(SendMessage)[-1].text
        assert db.user(42)["source"] == "reel1"

        # senza conferma, la storia gratis non parte
        await feed(callback_query=cb("free"))
        assert not session.of(SendAudio)

        await feed(callback_query=cb("age:yes"))
        await feed(callback_query=cb("free"))
        assert len(session.of(SendAudio)) == 1
        assert db.story("treno").file_id == "FILE123"
        assert session.of(CreateInvoiceLink)[0].subscription_period == 30 * 24 * 3600
        assert session.of(CreateInvoiceLink)[0].currency == "XTR"

        # seconda volta: niente seconda storia gratis, solo invito ad abbonarsi
        await feed(callback_query=cb("free"))
        assert len(session.of(SendAudio)) == 1

        # una storia a pagamento senza abbonamento viene rifiutata
        await feed(callback_query=cb("play:villa"))
        assert len(session.of(SendAudio)) == 1

        # pagamento
        await feed(pre_checkout_query=PreCheckoutQuery(
            id="pc", from_user=USER, currency="XTR", total_amount=500, invoice_payload="sub30"))
        assert session.of(AnswerPreCheckoutQuery)[-1].ok is True
        expires = int(NOW.timestamp()) + 10**8
        await feed(message=msg(None, successful_payment=SuccessfulPayment(
            currency="XTR", total_amount=500, invoice_payload="sub30",
            telegram_payment_charge_id="CH1", provider_payment_charge_id="",
            subscription_expiration_date=expires, is_recurring=True, is_first_recurring=True)))
        assert db.is_subscriber(42)
        # dopo il pagamento arriva subito la storia nuova (la villa)
        assert len(session.of(SendAudio)) == 2
        assert any("Nuovo abbonato" in m.text for m in session.of(SendMessage) if m.chat_id == 7)

        # disdetta dal bot
        await feed(message=msg("/annulla", entities=[{"type": "bot_command", "offset": 0, "length": 8}]))
        edit = session.of(EditUserStarSubscription)[-1]
        assert edit.telegram_payment_charge_id == "CH1" and edit.is_canceled is True
        assert db.user(42)["sub_canceled"] == 1

        # /terms e /paysupport rispondono
        await feed(message=msg("/terms", entities=[{"type": "bot_command", "offset": 0, "length": 6}]))
        assert "Termini" in session.of(SendMessage)[-1].text
        await feed(message=msg("/paysupport", entities=[{"type": "bot_command", "offset": 0, "length": 11}]))
        assert "Assistenza" in session.of(SendMessage)[-1].text
        assert session.of(AnswerCallbackQuery)

    asyncio.run(run())


def test_minor_is_turned_away():
    db = DB(":memory:")
    cfg = Config(bot_token="1:x", admin_ids=frozenset())
    session = FakeSession()
    bot = Bot("123:abc", session=session)
    dp = Dispatcher(db=db, config=cfg)
    H.router._parent_router = None  # il router e' globale: lo si riaggancia a ogni test
    dp.include_router(H.router)

    async def run():
        await dp.feed_update(bot, Update(update_id=1, message=msg(
            "/start", entities=[{"type": "bot_command", "offset": 0, "length": 6}])))
        await dp.feed_update(bot, Update(update_id=2, callback_query=cb("age:no")))
        assert db.user(42)["blocked"] == 1 and db.user(42)["age_ok"] == 0
        await dp.feed_update(bot, Update(update_id=3, pre_checkout_query=PreCheckoutQuery(
            id="pc", from_user=USER, currency="XTR", total_amount=500, invoice_payload="sub30")))
        assert session.of(AnswerPreCheckoutQuery)[-1].ok is False

    asyncio.run(run())
