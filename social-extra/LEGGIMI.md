# Contenuti extra di Claude (slot fissi, Metricool)
Ogni giorno Claude pubblica 5 reel, 5 post e 5 storie. 4 di questi (post 13:00, storia 20:00, reel 21:30, storia 23:00) vengono dal piano 30 giorni in `instagram/`. Gli altri 11 sono qui, una cartella per giorno (MMDD):
reel 07:30, 13:00, 17:30, 23:15 · post 09:30, 16:00, 18:00, 21:00 · storie 10:30, 13:30, 17:00 (ora di Roma).
Testi in `scripts/contenuti.py`, resa con `scripts/render.py MMDD voce.mp3 '[[inizio,fine],...]'` (voce Elena, ElevenLabs eleven_v4, 4 reel in una sola generazione separati da [long pause]).
I file sono letti da Metricool tramite raw.githubusercontent.com: non cancellare questo branch.
