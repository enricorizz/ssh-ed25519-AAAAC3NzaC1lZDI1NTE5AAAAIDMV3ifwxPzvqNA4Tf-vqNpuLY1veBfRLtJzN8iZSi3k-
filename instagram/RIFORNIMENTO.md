# Rifornimento automatico coda Buffer (Instagram Sonno Proibito)

Buffer Free consente al massimo 10 post programmati per tutta l'organizzazione.
Un'attività programmata gira 3 volte al giorno (13:17, 20:17, 23:17 ora di Roma) e:

1. legge `instagram/coda.json` (120 elementi: 30 giorni × post 13:00, storia 20:00, reel 21:30, storia con link 23:00);
2. guarda su Buffer i post già programmati o pubblicati sul canale Instagram;
3. riempie i posti liberi con i prossimi elementi della coda, in ordine di data, saltando quelli già presenti o con orario passato.

Gli elementi saltati perché ormai passati non vengono recuperati: con Buffer a pagamento (Essentials) il limite sparisce e la coda si riempie tutta in un colpo.
