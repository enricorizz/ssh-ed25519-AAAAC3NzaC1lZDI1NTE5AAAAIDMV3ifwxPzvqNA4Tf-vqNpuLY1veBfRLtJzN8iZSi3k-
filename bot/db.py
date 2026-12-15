"""Archivio SQLite: utenti, abbonamenti, storie, ascolti, voti.

Tutto sincrono e in un solo file: per qualche migliaio di utenti basta e avanza.
"""

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    username      TEXT,
    first_name    TEXT,
    source        TEXT,            -- parametro di /start (es. reelA): da dove arriva
    started_at    INTEGER NOT NULL,
    age_ok        INTEGER NOT NULL DEFAULT 0,
    blocked       INTEGER NOT NULL DEFAULT 0,  -- ha bloccato il bot o ha detto di essere minorenne
    notify        INTEGER NOT NULL DEFAULT 1,
    sub_expires   INTEGER NOT NULL DEFAULT 0,  -- unix time di fine abbonamento pagato
    sub_charge_id TEXT,                         -- charge id del primo pagamento (serve per disdire)
    sub_canceled  INTEGER NOT NULL DEFAULT 0,
    nudged        INTEGER NOT NULL DEFAULT 0,   -- promemoria "abbonati" gia' inviato
    asked_rating  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS stories (
    slug         TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    teaser       TEXT NOT NULL DEFAULT '',
    audio_path   TEXT,           -- percorso relativo a content/
    file_id      TEXT,           -- file_id Telegram, salvato dopo il primo invio
    duration     INTEGER NOT NULL DEFAULT 0,
    is_free      INTEGER NOT NULL DEFAULT 0,
    publish_at   INTEGER NOT NULL DEFAULT 0,
    sort         INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS plays (
    user_id  INTEGER NOT NULL,
    slug     TEXT NOT NULL,
    at       INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS payments (
    user_id      INTEGER NOT NULL,
    charge_id    TEXT NOT NULL UNIQUE,
    amount       INTEGER NOT NULL,
    recurring    INTEGER NOT NULL DEFAULT 0,
    first        INTEGER NOT NULL DEFAULT 0,
    expires      INTEGER NOT NULL DEFAULT 0,
    at           INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS ratings (
    user_id    INTEGER NOT NULL,
    score      INTEGER,
    comment    TEXT,
    publish_ok INTEGER NOT NULL DEFAULT 0,
    at         INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS unlocks (
    user_id  INTEGER NOT NULL,
    slug     TEXT NOT NULL,
    at       INTEGER NOT NULL,
    PRIMARY KEY (user_id, slug)
);
CREATE TABLE IF NOT EXISTS polls (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    question   TEXT NOT NULL,
    options    TEXT NOT NULL,      -- lista JSON di opzioni
    created_at INTEGER NOT NULL,
    closed     INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS votes (
    poll_id  INTEGER NOT NULL,
    user_id  INTEGER NOT NULL,
    option   INTEGER NOT NULL,
    at       INTEGER NOT NULL,
    PRIMARY KEY (poll_id, user_id)
);
CREATE TABLE IF NOT EXISTS wishes (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL,
    text     TEXT NOT NULL,
    at       INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS channel_posts_done (
    key      TEXT PRIMARY KEY,   -- data e ora del post nel calendario
    status   TEXT NOT NULL,      -- pubblicato | saltato
    at       INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS plays_user ON plays(user_id);
"""

# Colonne aggiunte dopo il primo rilascio: un database gia' in uso le riceve con ALTER TABLE.
MIGRATIONS = {
    "users": [
        ("referred_by", "INTEGER"),                       # chi l'ha invitato (?start=amico_ID)
        ("ref_credited", "INTEGER NOT NULL DEFAULT 0"),   # la chiave all'invitante e' gia' data
        ("keys", "INTEGER NOT NULL DEFAULT 0"),           # chiavi per sbloccare storie
        ("winback_sent", "INTEGER NOT NULL DEFAULT 0"),   # messaggio "torna" gia' inviato
    ],
    "stories": [
        ("secret", "INTEGER NOT NULL DEFAULT 0"),         # si apre solo con una chiave
        ("announced", "INTEGER NOT NULL DEFAULT 0"),      # gia' annunciata nel canale
    ],
}

REF_PREFIX = "amico_"


@dataclass
class Story:
    slug: str
    title: str
    teaser: str
    audio_path: str | None
    file_id: str | None
    duration: int
    is_free: bool
    publish_at: int
    sort: int
    secret: bool = False


def _story(row: sqlite3.Row) -> Story:
    return Story(
        slug=row["slug"], title=row["title"], teaser=row["teaser"],
        audio_path=row["audio_path"], file_id=row["file_id"], duration=row["duration"],
        is_free=bool(row["is_free"]), publish_at=row["publish_at"], sort=row["sort"],
        secret=bool(row["secret"]),
    )


class DB:
    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self._migrate()
        self.conn.commit()

    def _migrate(self) -> None:
        for table, cols in MIGRATIONS.items():
            have = {r["name"] for r in self.conn.execute(f"PRAGMA table_info({table})")}
            for name, decl in cols:
                if name not in have:
                    self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")

    # ---------- utenti ----------
    def upsert_user(self, uid: int, username: str | None, first_name: str | None,
                    source: str | None, now: int | None = None) -> bool:
        """Registra l'utente. Ritorna True se e' nuovo. La fonte resta quella del primo /start."""
        now = now or int(time.time())
        cur = self.conn.execute("SELECT id FROM users WHERE id=?", (uid,))
        if cur.fetchone():
            self.conn.execute("UPDATE users SET username=?, first_name=?, blocked=0 WHERE id=?",
                              (username, first_name, uid))
            self.conn.commit()
            return False
        referred_by = None
        if source and source.startswith(REF_PREFIX):
            try:
                ref = int(source[len(REF_PREFIX):])
            except ValueError:
                ref = None
            if ref and ref != uid and self.user(ref) is not None:
                referred_by = ref
            source = "amico"
        self.conn.execute(
            "INSERT INTO users(id, username, first_name, source, started_at, referred_by)"
            " VALUES (?,?,?,?,?,?)",
            (uid, username, first_name, (source or "organico")[:64], now, referred_by),
        )
        self.conn.commit()
        return True

    def user(self, uid: int) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()

    def set_user(self, uid: int, **fields) -> None:
        cols = ", ".join(f"{k}=?" for k in fields)
        self.conn.execute(f"UPDATE users SET {cols} WHERE id=?", (*fields.values(), uid))
        self.conn.commit()

    def is_subscriber(self, uid: int, now: int | None = None) -> bool:
        row = self.user(uid)
        return bool(row and row["sub_expires"] > (now or int(time.time())))

    # ---------- pagamenti ----------
    def record_payment(self, uid: int, charge_id: str, amount: int, expires: int,
                       recurring: bool, first: bool, now: int | None = None) -> None:
        now = now or int(time.time())
        self.conn.execute(
            "INSERT OR IGNORE INTO payments(user_id, charge_id, amount, recurring, first, expires, at)"
            " VALUES (?,?,?,?,?,?,?)",
            (uid, charge_id, amount, int(recurring), int(first), expires, now),
        )
        row = self.user(uid)
        # Il charge id da usare per disdire e' quello del pagamento che ha aperto l'abbonamento.
        charge_for_cancel = charge_id if (first or not recurring or not row["sub_charge_id"]) \
            else row["sub_charge_id"]
        self.conn.execute(
            "UPDATE users SET sub_expires=MAX(sub_expires, ?), sub_charge_id=?, sub_canceled=0"
            " WHERE id=?",
            (expires, charge_for_cancel, uid),
        )
        self.conn.commit()

    # ---------- storie ----------
    def seed_stories(self, catalog_file: Path) -> int:
        """Carica/aggiorna le storie da content/stories.json senza perdere i file_id salvati."""
        data = json.loads(catalog_file.read_text(encoding="utf-8"))
        for i, s in enumerate(data["stories"]):
            self.conn.execute(
                "INSERT INTO stories(slug, title, teaser, audio_path, duration, is_free, publish_at, sort,"
                " secret) VALUES (?,?,?,?,?,?,?,?,?)"
                " ON CONFLICT(slug) DO UPDATE SET title=excluded.title, teaser=excluded.teaser,"
                " audio_path=excluded.audio_path, duration=excluded.duration,"
                " is_free=excluded.is_free, publish_at=excluded.publish_at, sort=excluded.sort,"
                " secret=excluded.secret,"
                " file_id=CASE WHEN stories.audio_path IS excluded.audio_path"
                "   THEN stories.file_id ELSE NULL END",
                (s["slug"], s["title"], s.get("teaser", ""), s.get("audio"),
                 int(s.get("duration", 0)), int(s.get("free", False)),
                 int(s.get("publish_at", 0)), i, int(s.get("secret", False))),
            )
        self.conn.commit()
        return len(data["stories"])

    def add_story(self, slug: str, title: str, teaser: str, file_id: str, duration: int,
                  publish_at: int, secret: bool = False) -> None:
        sort = self.conn.execute("SELECT COALESCE(MAX(sort),0)+1 FROM stories").fetchone()[0]
        self.conn.execute(
            "INSERT OR REPLACE INTO stories(slug, title, teaser, file_id, duration, is_free,"
            " publish_at, sort, secret) VALUES (?,?,?,?,?,0,?,?,?)",
            (slug, title, teaser, file_id, duration, publish_at, sort, int(secret)),
        )
        self.conn.commit()

    def set_file_id(self, slug: str, file_id: str) -> None:
        self.conn.execute("UPDATE stories SET file_id=? WHERE slug=?", (file_id, slug))
        self.conn.commit()

    def story(self, slug: str) -> Story | None:
        row = self.conn.execute("SELECT * FROM stories WHERE slug=?", (slug,)).fetchone()
        return _story(row) if row else None

    def published(self, now: int | None = None) -> list[Story]:
        """Storie pubblicate e con un audio disponibile, in ordine di uscita."""
        now = now or int(time.time())
        rows = self.conn.execute(
            "SELECT * FROM stories WHERE publish_at<=? AND (file_id IS NOT NULL OR audio_path IS NOT NULL)"
            " ORDER BY sort", (now,),
        ).fetchall()
        return [_story(r) for r in rows]

    def free_story(self, now: int | None = None) -> Story | None:
        for s in self.published(now):
            if s.is_free:
                return s
        return None

    def next_unheard(self, uid: int, now: int | None = None) -> Story | None:
        """La prossima storia non ancora ascoltata: prima le piu' recenti, poi l'archivio."""
        heard = {r[0] for r in self.conn.execute("SELECT DISTINCT slug FROM plays WHERE user_id=?", (uid,))}
        pending = [s for s in self.published(now)
                   if s.slug not in heard and (not s.secret or self.has_unlocked(uid, s.slug))]
        if not pending:
            return None
        return max(pending, key=lambda s: (s.publish_at, s.sort))

    # ---------- accesso, chiavi e inviti ----------
    def has_unlocked(self, uid: int, slug: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM unlocks WHERE user_id=? AND slug=?", (uid, slug)).fetchone() is not None

    def can_play(self, uid: int, story: Story, now: int | None = None) -> bool:
        if story.is_free or self.has_unlocked(uid, story.slug):
            return True
        return not story.secret and self.is_subscriber(uid, now)

    def use_key(self, uid: int, slug: str) -> bool:
        """Spende una chiave per aprire per sempre una storia. False se non ha chiavi."""
        if self.has_unlocked(uid, slug):
            return True
        cur = self.conn.execute("UPDATE users SET keys=keys-1 WHERE id=? AND keys>0", (uid,))
        if cur.rowcount == 0:
            return False
        self.conn.execute("INSERT INTO unlocks(user_id, slug, at) VALUES (?,?,?)",
                          (uid, slug, int(time.time())))
        self.conn.commit()
        return True

    def credit_referrer(self, uid: int) -> int | None:
        """Alla prima storia ascoltata da un invitato, l'invitante riceve una chiave.
        Ritorna l'id dell'invitante premiato, oppure None."""
        row = self.user(uid)
        if not row or not row["referred_by"] or row["ref_credited"] or not row["age_ok"]:
            return None
        ref = row["referred_by"]
        self.conn.execute("UPDATE users SET ref_credited=1 WHERE id=?", (uid,))
        self.conn.execute("UPDATE users SET keys=keys+1 WHERE id=?", (ref,))
        self.conn.commit()
        return ref

    def referral_count(self, uid: int) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM users WHERE referred_by=? AND ref_credited=1", (uid,)).fetchone()[0]

    # ---------- sondaggi e desideri ----------
    def create_poll(self, question: str, options: list[str]) -> int:
        self.conn.execute("UPDATE polls SET closed=1 WHERE closed=0")
        cur = self.conn.execute("INSERT INTO polls(question, options, created_at) VALUES (?,?,?)",
                                (question, json.dumps(options, ensure_ascii=False), int(time.time())))
        self.conn.commit()
        return cur.lastrowid

    def poll(self, poll_id: int) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM polls WHERE id=?", (poll_id,)).fetchone()

    def last_poll(self) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM polls ORDER BY id DESC LIMIT 1").fetchone()

    def vote(self, poll_id: int, uid: int, option: int) -> bool:
        """Un voto per persona; votare di nuovo cambia il voto. False se il sondaggio e' chiuso."""
        p = self.poll(poll_id)
        if not p or p["closed"] or not 0 <= option < len(json.loads(p["options"])):
            return False
        self.conn.execute(
            "INSERT INTO votes(poll_id, user_id, option, at) VALUES (?,?,?,?)"
            " ON CONFLICT(poll_id, user_id) DO UPDATE SET option=excluded.option, at=excluded.at",
            (poll_id, uid, option, int(time.time())))
        self.conn.commit()
        return True

    def poll_results(self, poll_id: int) -> list[tuple[str, int]]:
        p = self.poll(poll_id)
        if not p:
            return []
        counts = dict(self.conn.execute(
            "SELECT option, COUNT(*) FROM votes WHERE poll_id=? GROUP BY option", (poll_id,)).fetchall())
        return [(o, counts.get(i, 0)) for i, o in enumerate(json.loads(p["options"]))]

    def close_poll(self, poll_id: int) -> None:
        self.conn.execute("UPDATE polls SET closed=1 WHERE id=?", (poll_id,))
        self.conn.commit()

    def add_wish(self, uid: int, text: str) -> None:
        self.conn.execute("INSERT INTO wishes(user_id, text, at) VALUES (?,?,?)",
                          (uid, text[:600], int(time.time())))
        self.conn.commit()

    def recent_wishes(self, limit: int = 20) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT text, at FROM wishes ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

    # ---------- ascolti e voti ----------
    def record_play(self, uid: int, slug: str, now: int | None = None) -> int:
        self.conn.execute("INSERT INTO plays(user_id, slug, at) VALUES (?,?,?)",
                          (uid, slug, now or int(time.time())))
        self.conn.commit()
        return self.conn.execute(
            "SELECT COUNT(DISTINCT slug) FROM plays WHERE user_id=?", (uid,)).fetchone()[0]

    def add_rating(self, uid: int, score: int) -> None:
        self.conn.execute("INSERT INTO ratings(user_id, score, at) VALUES (?,?,?)",
                          (uid, score, int(time.time())))
        self.conn.commit()

    def set_rating_comment(self, uid: int, comment: str) -> None:
        self.conn.execute(
            "UPDATE ratings SET comment=? WHERE rowid=(SELECT MAX(rowid) FROM ratings WHERE user_id=?)",
            (comment[:500], uid))
        self.conn.commit()

    def set_rating_publish(self, uid: int, ok: bool) -> None:
        self.conn.execute(
            "UPDATE ratings SET publish_ok=? WHERE rowid=(SELECT MAX(rowid) FROM ratings WHERE user_id=?)",
            (int(ok), uid))
        self.conn.commit()

    # ---------- liste per i job ----------
    def active_subscribers(self, now: int | None = None) -> list[int]:
        now = now or int(time.time())
        return [r[0] for r in self.conn.execute(
            "SELECT id FROM users WHERE sub_expires>? AND notify=1 AND blocked=0", (now,))]

    def to_nudge(self, now: int | None = None, after: int = 20 * 3600) -> list[int]:
        """Chi ha ascoltato la storia gratis da almeno `after` secondi e non si e' abbonato."""
        now = now or int(time.time())
        return [r[0] for r in self.conn.execute(
            "SELECT u.id FROM users u WHERE u.sub_expires=0 AND u.nudged=0 AND u.blocked=0"
            " AND u.age_ok=1 AND EXISTS (SELECT 1 FROM plays p WHERE p.user_id=u.id AND p.at<=?)",
            (now - after,))]

    def to_winback(self, now: int | None = None, after: int = 5 * 24 * 3600) -> list[int]:
        """Ex abbonati scaduti da almeno `after` secondi: un solo messaggio, mai di piu'."""
        now = now or int(time.time())
        return [r[0] for r in self.conn.execute(
            "SELECT id FROM users WHERE sub_expires>0 AND sub_expires<=? AND winback_sent=0"
            " AND blocked=0 AND notify=1", (now - after,))]

    def audience(self, who: str, now: int | None = None) -> list[int]:
        """Destinatari di un annuncio: abbonati, non abbonati (maggiorenni), ex, tutti."""
        now = now or int(time.time())
        where = {
            "abbonati": "sub_expires>?",
            "liberi": "sub_expires=0 AND ?>0",
            "ex": "sub_expires>0 AND sub_expires<=?",
            "tutti": "?>0",
        }[who]
        return [r[0] for r in self.conn.execute(
            f"SELECT id FROM users WHERE age_ok=1 AND blocked=0 AND notify=1 AND {where}", (now,))]

    def to_announce(self, now: int | None = None) -> list[Story]:
        """Storie appena uscite (ultimi 2 giorni), non segrete, non ancora annunciate nel canale."""
        now = now or int(time.time())
        return [s for s in self.published(now)
                if not s.secret and s.publish_at >= now - 2 * 24 * 3600 and not self.conn.execute(
                    "SELECT announced FROM stories WHERE slug=?", (s.slug,)).fetchone()[0]]

    def channel_post_done(self, key: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM channel_posts_done WHERE key=?", (key,)).fetchone() is not None

    def mark_channel_post(self, key: str, status: str) -> None:
        self.conn.execute("INSERT OR REPLACE INTO channel_posts_done(key, status, at) VALUES (?,?,?)",
                          (key, status, int(time.time())))
        self.conn.commit()

    def mark_announced(self, slug: str) -> None:
        self.conn.execute("UPDATE stories SET announced=1 WHERE slug=?", (slug,))
        self.conn.commit()

    def delete_user(self, uid: int) -> None:
        """Diritto all'oblio: via utente, ascolti e voti. I pagamenti restano (obblighi fiscali)."""
        for table in ("plays", "ratings", "votes", "wishes", "unlocks"):
            self.conn.execute(f"DELETE FROM {table} WHERE user_id=?", (uid,))
        if self.is_subscriber(uid):
            # Abbonamento ancora pagato: teniamo solo cio' che serve a non togliergli l'accesso.
            self.conn.execute(
                "UPDATE users SET username=NULL, first_name=NULL, source='cancellato' WHERE id=?", (uid,))
        else:
            self.conn.execute("DELETE FROM users WHERE id=?", (uid,))
        self.conn.commit()

    # ---------- statistiche ----------
    def stats(self, now: int | None = None) -> dict:
        now = now or int(time.time())
        q = lambda sql, *a: self.conn.execute(sql, a).fetchall()  # noqa: E731
        by_source = q(
            "SELECT source, COUNT(*) AS avvii,"
            " SUM(age_ok) AS maggiorenni,"
            " SUM(EXISTS(SELECT 1 FROM plays p WHERE p.user_id=users.id)) AS ascolti,"
            " SUM(EXISTS(SELECT 1 FROM payments y WHERE y.user_id=users.id)) AS abbonati"
            " FROM users GROUP BY source ORDER BY avvii DESC")
        rating = q("SELECT COUNT(score), AVG(score) FROM ratings WHERE score IS NOT NULL")[0]
        stars = q("SELECT COALESCE(SUM(amount),0) FROM payments")[0][0]
        return {
            "utenti": q("SELECT COUNT(*) FROM users")[0][0],
            "abbonati_attivi": q("SELECT COUNT(*) FROM users WHERE sub_expires>?", now)[0][0],
            "disdette": q("SELECT COUNT(*) FROM users WHERE sub_canceled=1 AND sub_expires>?", now)[0][0],
            "stars_incassate": stars,
            "voti": rating[0], "voto_medio": round(rating[1], 2) if rating[1] else None,
            "inviti_riusciti": q("SELECT COUNT(*) FROM users WHERE ref_credited=1")[0][0],
            "desideri": q("SELECT COUNT(*) FROM wishes")[0][0],
            "per_fonte": [dict(r) for r in by_source],
        }

    def publishable_comments(self) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT score, comment, at FROM ratings WHERE publish_ok=1 AND comment IS NOT NULL"
            " ORDER BY at DESC LIMIT 20").fetchall()
