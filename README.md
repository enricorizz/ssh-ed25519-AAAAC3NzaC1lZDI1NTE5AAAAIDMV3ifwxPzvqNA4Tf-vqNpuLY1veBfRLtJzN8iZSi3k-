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

### Community (crescita e fidelizzazione)

- **/invita**: link personale `?start=amico_ID`. Quando l'amico conferma l'età e ascolta la
  prima storia, chi l'ha invitato riceve una **chiave** 🗝. Una chiave apre per sempre una
  storia chiusa dell'archivio o una **storia segreta** (`"secret": true` nel catalogo, oppure
  mp3 mandato al bot con didascalia `#segreta Titolo | frase | data`). Le segrete non escono
  alle 23:00 e neanche l'abbonamento le apre: si guadagnano solo invitando.
- **/vota**: votazione anonima sul posto della prossima storia. L'admin la apre con
  `/sondaggio Domanda | opzione 1 | opzione 2` (arriva a tutti i maggiorenni), legge i voti con
  `/risultati` e la chiude con `/risultati chiudi`.
- **/desiderio**: ognuno scrive in anonimo dove vorrebbe addormentarsi; l'admin legge con
  `/desideri` (solo il testo, mai nomi o id).
- **Canale pubblico**: con `CHANNEL_ID` e il bot amministratore del canale, ogni storia nuova
  viene annunciata lì alle 23:00 con il tasto "Ascolta nel bot" (`?start=canale`, quindi
  tracciato in `/stats`). `/canale` mostra `CHANNEL_URL`.
- **Calendario del canale**: `content/channel_posts.json` contiene 30 post (16 dicembre - 14
  gennaio, ore 21:30, alcuni con immagine da `content/channel/`). Il bot li pubblica da solo
  nel canale; i post con `poll` aprono anche la votazione nel bot e la mandano a tutti. Un post
  in ritardo di oltre 6 ore viene saltato, cosi' un avvio tardivo non riempie il canale.
- **Recupero ex abbonati**: 5 giorni dopo la scadenza parte **un solo** messaggio "torna".
- **/annuncio abbonati|liberi|ex|tutti testo** (admin): un messaggio a un gruppo.

Il database già in uso si aggiorna da solo all'avvio (nuove colonne e tabelle).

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
