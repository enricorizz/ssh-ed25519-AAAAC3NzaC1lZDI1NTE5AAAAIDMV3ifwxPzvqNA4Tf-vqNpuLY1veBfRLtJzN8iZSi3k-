import json
from datetime import datetime
from zoneinfo import ZoneInfo

from bot.db import DB
from bot.handlers import _clean_source, slugify
from bot.scheduler import seconds_until

NOW = 1_800_000_000


def make_db(tmp_path, stories=None):
    stories = stories or [
        {"slug": "treno", "title": "Il treno", "audio": "audio/treno.mp3", "free": True},
        {"slug": "villa", "title": "La villa", "audio": "audio/villa.mp3", "publish_at": NOW - 10},
        {"slug": "room", "title": "Room 312", "audio": "audio/room.mp3", "publish_at": NOW + 3600},
        {"slug": "noaudio", "title": "Senza audio"},
    ]
    f = tmp_path / "stories.json"
    f.write_text(json.dumps({"stories": stories}), encoding="utf-8")
    db = DB(":memory:")
    db.seed_stories(f)
    return db, f


def test_source_is_kept_from_first_start(tmp_path):
    db, _ = make_db(tmp_path)
    assert db.upsert_user(1, "u", "U", "reelA", now=NOW) is True
    assert db.upsert_user(1, "u", "U", "reelB", now=NOW) is False
    assert db.user(1)["source"] == "reelA"
    db.upsert_user(2, None, None, None, now=NOW)
    assert db.user(2)["source"] == "organico"


def test_published_hides_future_and_audioless(tmp_path):
    db, _ = make_db(tmp_path)
    assert [s.slug for s in db.published(NOW)] == ["treno", "villa"]
    assert db.free_story(NOW).slug == "treno"


def test_next_unheard_prefers_newest(tmp_path):
    db, _ = make_db(tmp_path)
    db.upsert_user(1, None, None, None, now=NOW)
    assert db.next_unheard(1, NOW).slug == "villa"
    db.record_play(1, "villa", NOW)
    assert db.next_unheard(1, NOW).slug == "treno"
    db.record_play(1, "treno", NOW)
    assert db.next_unheard(1, NOW) is None
    assert db.next_unheard(1, NOW + 7200).slug == "room"


def test_subscription_and_renewal_keep_original_charge(tmp_path):
    db, _ = make_db(tmp_path)
    db.upsert_user(1, None, None, "reelA", now=NOW)
    assert not db.is_subscriber(1, NOW)
    db.record_payment(1, "c1", 500, NOW + 30 * 86400, recurring=True, first=True, now=NOW)
    assert db.is_subscriber(1, NOW)
    db.record_payment(1, "c2", 500, NOW + 60 * 86400, recurring=True, first=False, now=NOW)
    row = db.user(1)
    assert row["sub_charge_id"] == "c1"
    assert row["sub_expires"] == NOW + 60 * 86400
    # stesso pagamento ricevuto due volte: conta una volta sola
    db.record_payment(1, "c2", 500, NOW + 60 * 86400, recurring=True, first=False, now=NOW)
    assert db.stats(NOW)["stars_incassate"] == 1000
    assert db.active_subscribers(NOW) == [1]
    assert db.stats(NOW)["per_fonte"][0]["abbonati"] == 1


def test_nudge_only_after_free_play_and_once(tmp_path):
    db, _ = make_db(tmp_path)
    db.upsert_user(1, None, None, None, now=NOW)
    db.set_user(1, age_ok=1)
    assert db.to_nudge(NOW) == []
    db.record_play(1, "treno", NOW)
    assert db.to_nudge(NOW + 3600) == []
    assert db.to_nudge(NOW + 21 * 3600) == [1]
    db.set_user(1, nudged=1)
    assert db.to_nudge(NOW + 21 * 3600) == []


def test_reseed_keeps_file_id_unless_audio_changes(tmp_path):
    db, f = make_db(tmp_path)
    db.set_file_id("treno", "FILEID")
    db.seed_stories(f)
    assert db.story("treno").file_id == "FILEID"
    data = json.loads(f.read_text())
    data["stories"][0]["audio"] = "audio/treno-v2.mp3"
    f.write_text(json.dumps(data))
    db.seed_stories(f)
    assert db.story("treno").file_id is None


def test_ratings_and_publishable_comments(tmp_path):
    db, _ = make_db(tmp_path)
    db.upsert_user(1, None, None, None, now=NOW)
    db.add_rating(1, 5)
    db.set_rating_comment(1, "Dormo prima")
    assert db.publishable_comments() == []
    db.set_rating_publish(1, True)
    assert db.publishable_comments()[0]["comment"] == "Dormo prima"


def test_delete_user_keeps_paid_access(tmp_path):
    db, _ = make_db(tmp_path)
    db.upsert_user(1, "u", "U", "reelA")
    db.record_payment(1, "c1", 500, 4_000_000_000, recurring=True, first=True)
    db.delete_user(1)
    assert db.user(1)["username"] is None and db.is_subscriber(1)
    db.upsert_user(2, "x", "X", None)
    db.delete_user(2)
    assert db.user(2) is None


def test_helpers():
    assert _clean_source("reelA<script>") == "reelAscript"
    assert _clean_source("") is None
    assert slugify("L'ospite di mezzanotte") == "l-ospite-di-mezzanotte"
    rome = ZoneInfo("Europe/Rome")
    assert seconds_until(23, "Europe/Rome", datetime(2026, 12, 15, 22, 0, tzinfo=rome)) == 3600
    assert seconds_until(23, "Europe/Rome", datetime(2026, 12, 15, 23, 30, tzinfo=rome)) == 23.5 * 3600
