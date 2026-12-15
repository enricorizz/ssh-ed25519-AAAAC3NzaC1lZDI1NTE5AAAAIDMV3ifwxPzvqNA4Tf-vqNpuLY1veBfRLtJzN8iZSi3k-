"""Funzioni community: inviti con chiavi, storie segrete, votazioni, desideri,
recupero ex abbonati, annuncio nel canale e migrazione di un database gia' in uso."""

import asyncio
import json
import sqlite3
import time

from aiogram import Bot, Dispatcher
from aiogram.methods import SendAudio, SendMessage
from aiogram.types import CallbackQuery, Update, User

import bot.handlers as H
from bot import scheduler
from bot.config import Config
from bot.db import DB
from tests.test_flow import FakeSession, cb, msg

T0 = 1_800_000_000


def catalog(tmp_path, extra=()):
    content = tmp_path / "content"
    (content / "audio").mkdir(parents=True, exist_ok=True)
    (content / "audio" / "a.mp3").write_bytes(b"ID3fake")
    f = content / "stories.json"
    f.write_text(json.dumps({"stories": [
        {"slug": "treno", "title": "Il treno", "audio": "audio/a.mp3", "free": True},
        {"slug": "villa", "title": "La villa", "audio": "audio/a.mp3"},
        {"slug": "segreta", "title": "La stanza segreta", "audio": "audio/a.mp3", "secret": True},
        *extra,
    ]}))
    return content, f


def test_referral_gives_one_key_once(tmp_path):
    _, f = catalog(tmp_path)
    db = DB(":memory:")
    db.seed_stories(f)
    db.upsert_user(1, "a", "A", None, now=T0)
    db.upsert_user(2, "b", "B", "amico_1", now=T0)
    db.upsert_user(3, "c", "C", "amico_3", now=T0)       # auto-invito: ignorato
    db.upsert_user(4, "d", "D", "amico_999", now=T0)     # invitante inesistente: ignorato
    assert db.user(2)["referred_by"] == 1 and db.user(2)["source"] == "amico"
    assert db.user(3)["referred_by"] is None and db.user(4)["referred_by"] is None
    assert db.credit_referrer(2) is None                  # non ha ancora confermato l'eta'
    db.set_user(2, age_ok=1)
    assert db.credit_referrer(2) == 1
    assert db.credit_referrer(2) is None                  # una sola chiave per invitato
    assert db.user(1)["keys"] == 1 and db.referral_count(1) == 1


def test_keys_open_locked_and_secret_stories(tmp_path):
    _, f = catalog(tmp_path)
    db = DB(":memory:")
    db.seed_stories(f)
    db.upsert_user(1, "a", "A", None, now=T0)
    villa, secret = db.story("villa"), db.story("segreta")
    assert not db.can_play(1, villa) and not db.can_play(1, secret)
    assert db.use_key(1, "villa") is False
    db.set_user(1, keys=1)
    assert db.use_key(1, "villa") is True and db.can_play(1, villa)
    assert db.user(1)["keys"] == 0
    # un abbonato ascolta tutto tranne le segrete, che restano da aprire con una chiave
    db.set_user(1, sub_expires=T0 * 2)
    assert not db.can_play(1, secret)
    assert db.next_unheard(1).slug != "segreta"


def test_poll_votes_and_results():
    db = DB(":memory:")
    pid = db.create_poll("Dove?", ["Venezia", "Kyoto"])
    assert db.vote(pid, 1, 0) and db.vote(pid, 2, 1) and db.vote(pid, 2, 0)  # cambia voto
    assert db.poll_results(pid) == [("Venezia", 2), ("Kyoto", 0)]
    assert not db.vote(pid, 3, 5)
    pid2 = db.create_poll("E poi?", ["A", "B"])
    assert db.poll(pid)["closed"] == 1 and not db.vote(pid, 4, 0)
    db.close_poll(pid2)
    assert not db.vote(pid2, 4, 0)


def test_winback_and_audiences():
    db = DB(":memory:")
    for uid in (1, 2, 3):
        db.upsert_user(uid, None, None, None, now=T0)
        db.set_user(uid, age_ok=1)
    db.set_user(1, sub_expires=T0 + 1000)                  # abbonato
    db.set_user(2, sub_expires=T0 - 6 * 24 * 3600)         # ex, scaduto da 6 giorni
    assert db.audience("abbonati", now=T0) == [1]
    assert db.audience("ex", now=T0) == [2]
    assert db.audience("liberi", now=T0) == [3]
    assert sorted(db.audience("tutti", now=T0)) == [1, 2, 3]
    assert db.to_winback(now=T0) == [2]
    db.set_user(2, winback_sent=1)
    assert db.to_winback(now=T0) == []


def test_old_database_is_migrated(tmp_path):
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, source TEXT,
            started_at INTEGER NOT NULL, age_ok INTEGER NOT NULL DEFAULT 0,
            blocked INTEGER NOT NULL DEFAULT 0, notify INTEGER NOT NULL DEFAULT 1,
            sub_expires INTEGER NOT NULL DEFAULT 0, sub_charge_id TEXT,
            sub_canceled INTEGER NOT NULL DEFAULT 0, nudged INTEGER NOT NULL DEFAULT 0,
            asked_rating INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE stories (slug TEXT PRIMARY KEY, title TEXT NOT NULL, teaser TEXT NOT NULL DEFAULT '',
            audio_path TEXT, file_id TEXT, duration INTEGER NOT NULL DEFAULT 0,
            is_free INTEGER NOT NULL DEFAULT 0, publish_at INTEGER NOT NULL DEFAULT 0,
            sort INTEGER NOT NULL DEFAULT 0);
        INSERT INTO users(id, started_at, age_ok) VALUES (5, 1, 1);
    """)
    con.commit()
    con.close()
    db = DB(path)
    assert db.user(5)["keys"] == 0 and db.user(5)["referred_by"] is None
    DB(path)  # una seconda apertura non deve fallire


def _setup(tmp_path, channel=""):
    H._invoice_link.clear()
    H._username.clear()
    content, f = catalog(tmp_path)
    db = DB(":memory:")
    db.seed_stories(f)
    cfg = Config(bot_token="1:x", admin_ids=frozenset({7}), content_dir=content,
                 bot_username="sonnoproibito_bot", channel_id=channel)
    session = FakeSession()
    bot = Bot("123:abc", session=session)
    dp = Dispatcher(db=db, config=cfg)
    H.router._parent_router = None
    dp.include_router(H.router)
    return db, cfg, session, bot, dp


def _cmd(text, user=None):
    m = msg(text, entities=[{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}])
    return m.model_copy(update={"from_user": user}) if user else m


def test_invite_flow_end_to_end(tmp_path):
    db, cfg, session, bot, dp = _setup(tmp_path)
    friend = User(id=43, is_bot=False, first_name="Amico")
    upd = iter(range(1, 100))

    async def feed(**kw):
        await dp.feed_update(bot, Update(update_id=next(upd), **kw))

    async def run():
        await feed(message=_cmd("/start"))
        await feed(callback_query=cb("age:yes"))
        await feed(message=_cmd("/invita"))
        assert "start=amico_42" in session.of(SendMessage)[-1].text

        # l'amico arriva dal link, conferma l'eta' e ascolta: 42 riceve una chiave
        await feed(message=_cmd("/start amico_42", friend))
        fcb = lambda d: CallbackQuery(id="c", from_user=friend, chat_instance="ci", data=d,  # noqa: E731
                                      message=msg("x"))
        await feed(callback_query=fcb("age:yes"))
        await feed(callback_query=fcb("free"))
        assert db.user(42)["keys"] == 1
        assert any(m.chat_id == 42 and "chiave nuova" in m.text for m in session.of(SendMessage))

        # 42 apre la villa con la chiave
        audios = len(session.of(SendAudio))
        await feed(callback_query=cb("play:villa"))
        assert "usare una chiave" in session.of(SendMessage)[-1].text
        await feed(callback_query=cb("key:villa"))
        assert len(session.of(SendAudio)) == audios + 1 and db.user(42)["keys"] == 0

        # desiderio anonimo
        await feed(message=_cmd("/desiderio"))
        await feed(message=msg("Un faro in Bretagna, durante una tempesta"))
        assert db.recent_wishes()[0]["text"].startswith("Un faro")

        # votazione: l'admin la apre, l'utente vota, l'admin legge i risultati
        admin = User(id=7, is_bot=False, first_name="Admin")
        await feed(message=_cmd("/sondaggio Dove? | Venezia | Kyoto", admin))
        await asyncio.sleep(0.2)  # l'invio parte in background
        pid = db.last_poll()["id"]
        await feed(callback_query=cb(f"vote:{pid}:1"))
        assert db.poll_results(pid) == [("Venezia", 0), ("Kyoto", 1)]
        await feed(message=_cmd("/risultati", admin))
        assert "Kyoto: 1 (100%)" in session.of(SendMessage)[-1].text

    asyncio.run(run())


def test_channel_announces_new_story_once(tmp_path):
    db, cfg, session, bot, _ = _setup(tmp_path, channel="@sonnoproibito")
    db.add_story("nuova", "La nuova", "Un teaser", "FID", 900, publish_at=int(time.time()) - 60)
    db.add_story("ombra", "Ombra", "Segreta", "FID2", 900, publish_at=int(time.time()) - 60, secret=True)

    async def run():
        assert await scheduler.announce_in_channel(bot, db, cfg) == 1
        posts = [m for m in session.of(SendMessage) if m.chat_id == "@sonnoproibito"]
        assert any("La nuova" in m.text for m in posts)
        assert not any("Ombra" in m.text for m in posts)
        assert await scheduler.announce_in_channel(bot, db, cfg) == 0

    asyncio.run(run())


def test_channel_calendar_posts_on_time_and_opens_polls(tmp_path):
    from aiogram.methods import SendPhoto
    db, cfg, session, bot, _ = _setup(tmp_path, channel="@canale")
    (cfg.content_dir / "channel").mkdir()
    (cfg.content_dir / "channel" / "a.jpg").write_bytes(b"\xff\xd8fake")
    (cfg.content_dir / "channel_posts.json").write_text(json.dumps({"posts": [
        {"at": "2026-12-16 21:30", "text": "vecchio"},
        {"at": "2026-12-20 21:30", "text": "con foto", "image": "channel/a.jpg"},
        {"at": "2026-12-20 21:31", "text": "vota", "poll": {"question": "Dove?", "options": ["A", "B"]}},
        {"at": "2026-12-25 21:30", "text": "futuro"},
    ]}))
    db.upsert_user(42, None, None, None)
    db.set_user(42, age_ok=1)
    posts = scheduler.load_channel_posts(cfg)
    now = posts[2]["ts"] + 60  # 20 dicembre 21:32 ora italiana

    async def run():
        assert await scheduler.channel_posts_round(bot, db, cfg, now=now) == 2
        assert session.of(SendPhoto)[-1].caption == "con foto"
        assert db.last_poll()["question"] == "Dove?"
        assert any(m.chat_id == 42 and "Dove?" in m.text for m in session.of(SendMessage))
        assert not any(getattr(m, "text", "") in ("vecchio", "futuro") for m in session.of(SendMessage))
        assert await scheduler.channel_posts_round(bot, db, cfg, now=now) == 0  # niente doppioni

    asyncio.run(run())


def test_real_channel_calendar_is_valid():
    from pathlib import Path
    cfg = Config(bot_token="1:x", admin_ids=frozenset(), content_dir=Path(__file__).parent.parent / "content")
    posts = scheduler.load_channel_posts(cfg)
    assert len(posts) == 30 and len({p["at"] for p in posts}) == 30
    for p in posts:
        limit = 1024 if p.get("image") else 4096
        assert len(p["text"]) <= limit, p["at"]
        assert p["text"].count("<b>") == p["text"].count("</b>")
        if p.get("image"):
            assert (cfg.content_dir / p["image"]).exists(), p["image"]
