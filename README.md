# Sonno Proibito

Bot Telegram a pagamento: storie audio in italiano, suggestive e non esplicite, per
addormentarsi. Solo maggiorenni, voce generata con AI.

## Cosa fa il bot

- **/start con verifica dell'età**: chi dice di avere meno di 18 anni viene fermato.
- **Prima storia gratis** ("Il treno delle 23:40", 20 minuti), poi invito all'abbonamento.
- **Abbonamento in Stelle Telegram** ogni 30 giorni (`STARS_PRICE`, default 500 ≈ 9,90€),
  con rinnovo automatico gestito da Telegram. Nei bot i beni digitali si pagano solo in Stelle.
- **/annulla e /riattiva**: disdetta del rinnovo direttamente dal bot.
- **Ogni sera alle 23:00** avvisa gli abbonati della storia nuova; manda **un solo**
  promemoria a chi ha ascoltato la storia gratis senza abbonarsi.
- **/archivio**: tutte le storie uscite.
- **Voto 1–5 dopo la terza storia**, con frase facoltativa e consenso esplicito alla
  pubblicazione anonima. Serve alla settimana 2 della campagna, senza inventare nulla.
- **Tracciamento delle fonti**: `t.me/NOMEBOT?start=reel1` registra da quale contenuto arriva
  ogni utente. `/stats` (solo admin) mostra avvii › maggiorenni › ascolti › abbonati per fonte.
- **/terms, /paysupport** (obbligatori per i pagamenti Telegram), **/cancellami** (dati).
- **Nuove storie senza rideploy**: l'admin manda al bot l'mp3 con didascalia
  `#storia Titolo | frase di lancio | 2026-12-20 23:00` (data facoltativa).
- Comandi admin: `/stats`, `/recensioni`, `/rispondi ID testo`.

## Metterlo online

1. Crea il bot con [@BotFather](https://t.me/BotFather): `/newbot`, poi copia il token.
   Sempre da BotFather imposta foto e nome.
2. Copia `.env.example` in `.env` e compila almeno `BOT_TOKEN`, `ADMIN_IDS` e `SELLER_INFO`.
3. Avvio:
   ```bash
   pip install -r requirements.txt
   python -m bot.main
   ```
   oppure con Docker (il volume `/data` conserva il database):
   ```bash
   docker build -t sonno-proibito .
   docker run -d --restart=always --env-file .env -v sonno-data:/data sonno-proibito
   ```
   Il bot usa il long polling: serve un processo sempre acceso (una piccola VPS, Railway,
   Fly.io, Render worker…), non una piattaforma "serverless".
4. Scrivi `/start` al bot, ascolta la storia gratis, prova l'abbonamento con le tue Stelle e
   poi `/annulla`. Con `/stats` controlla che tutto sia stato registrato.

## Contenuti

- `content/stories.json`: catalogo. Una storia appare solo se ha un audio e la data di uscita
  è passata.
- `content/audio/`: gli mp3 pronti. Ora c'è la storia gratuita.
- `content/scripts/`: i copioni (4 storie). `scripts/tts_text.py` li divide in blocchi per
  ElevenLabs. Voce usata: *Elena V. – Warm Storyteller*, modello `eleven_v4`.
- `scripts/make_episode.py`: dal copione all'episodio finito in un comando. Chiede la voce a
  ElevenLabs (serve `ELEVENLABS_API_KEY`), aggiunge il sottofondo fino a 20 minuti, salva
  l'mp3 per il bot e con `--video` anche un video 1920x1080 per YouTube; `--catalog` aggiorna
  `stories.json`. `--dry-run` mostra il costo in caratteri senza spendere niente:
  ```bash
  python scripts/make_episode.py content/scripts/02-la-villa-sul-lago.md --dry-run
  python scripts/make_episode.py content/scripts/02-la-villa-sul-lago.md --video --catalog
  ```
  Costo indicativo: circa 1 credito per carattere, cioè 4.000–6.000 crediti a storia con
  i copioni attuali (circa 0,40–0,50 € ai prezzi API di dicembre 2026).

**Attenzione:** al lancio servono altre storie narrate, altrimenti gli abbonati non ricevono
niente di nuovo. I copioni 2–4 sono pronti; la narrazione richiede un piano ElevenLabs a
pagamento (il piano gratuito non consente l'uso commerciale ed è limitato a 10.000 caratteri
al mese).

## Campagna

`marketing/` contiene 3 reel (mp4 9:16 con voce e sottotitoli), 3 storie, 3 post e il
carosello, più `marketing/PUBBLICAZIONE.md` con didascalie, link tracciati e calendario.
`scripts/make_assets.py` rigenera tutte le grafiche.

## Test

```bash
pip install -r requirements-dev.txt
pytest
```
