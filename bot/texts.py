"""Tutti i testi del bot, in un posto solo, cosi' si cambiano senza toccare la logica."""

AI_LABEL = "Voce generata con AI · 18+"

AGE_GATE = (
    "<b>Sonno Proibito</b>\n\n"
    "Storie audio in italiano per addormentarsi diversamente. Una voce femminile, "
    "bassa e lenta, ti porta in posti dove di giorno non vai. Niente di esplicito: "
    "tutto suggerito, il resto lo immagini tu.\n\n"
    "Il servizio è riservato ai maggiorenni. La voce è generata con intelligenza artificiale.\n\n"
    "<b>Hai almeno 18 anni?</b>"
)
AGE_YES = "Sì, ho 18 anni o più"
AGE_NO = "No"
AGE_REFUSED = "Va bene. Questo servizio è solo per maggiorenni, quindi qui ci fermiamo. Buonanotte."

WELCOME = (
    "Benvenuto.\n\n"
    "Tre regole, niente eccezioni:\n"
    "1. Si ascolta solo a letto, con le cuffie, a luce spenta.\n"
    "2. Non si racconta a nessuno cosa hai sentito.\n"
    "3. Non si cerca il finale. Il finale è il sonno.\n\n"
    "La prima storia è un regalo. Quando sei pronto, premi il tasto qui sotto."
)
BTN_FREE = "Ascolta la prima storia (gratis)"
BTN_SUBSCRIBE = "Abbonati · {price} Stelle al mese"
BTN_TONIGHT = "Ascolta la storia di stanotte"
BTN_ARCHIVE = "Archivio"

AFTER_FREE = (
    "Se sei ancora sveglio, è andata male. Se stai leggendo domattina, è andata bene.\n\n"
    "<b>Con l'abbonamento</b> ricevi:\n"
    "• una storia nuova ogni sera alle 23:00\n"
    "• tutto l'archivio, quando vuoi\n"
    "• il voto sul posto dove ti porterà la prossima storia\n"
    "• disdetta in qualsiasi momento con /annulla\n\n"
    "{price} Stelle Telegram ogni 30 giorni (circa 9,90€)."
)
FREE_ALREADY_HEARD = (
    "La storia gratuita l'hai già ascoltata. Per le altre serve l'abbonamento: "
    "{price} Stelle ogni 30 giorni, disdici quando vuoi."
)
NUDGE = (
    "Ieri notte hai ascoltato la prima storia.\n"
    "Stanotte alle 23:00 ne esce un'altra. Se vuoi riceverla, l'abbonamento è qui sotto."
)
TONIGHT_READY = "La storia di stanotte è pronta: <b>{title}</b>\n\nCuffie, luce spenta, occhi chiusi."
ALL_HEARD = "Hai ascoltato tutto l'archivio. La prossima storia arriva stasera alle 23:00."
NO_STORIES = "Le storie stanno arrivando. Riprova tra poco."
ARCHIVE_HEADER = "<b>Archivio</b>\nScegli dove addormentarti stanotte:"
SUBSCRIBERS_ONLY = "Questa storia è per gli abbonati."

PAID_OK = (
    "Abbonamento attivo fino al {until}.\n\n"
    "Da stasera alle 23:00 ricevi una storia nuova. Intanto eccone una."
)
RENEWED = "Abbonamento rinnovato fino al {until}. Grazie."
STATUS_ACTIVE = "Abbonamento attivo fino al {until}.{canceled}\nNotifiche serali: {notify}."
STATUS_CANCELED_NOTE = "\nHai disdetto: non verrà rinnovato. Per riattivarlo usa /riattiva."
STATUS_NONE = "Non hai un abbonamento attivo."
CANCEL_OK = (
    "Fatto: l'abbonamento non si rinnoverà. Resti abbonato fino al {until}.\n"
    "Se cambi idea, /riattiva."
)
CANCEL_NONE = "Non risulta un abbonamento da disdire."
CANCEL_FAIL = (
    "Non sono riuscito a disdire da qui. Puoi farlo anche da Telegram: "
    "Impostazioni › Le mie Stelle › Abbonamenti. Se hai problemi scrivi /paysupport."
)
REACTIVATE_OK = "Abbonamento riattivato: si rinnoverà il {until}."
NOTIFY_ON = "Notifiche serali attive: alle 23:00 ti avviso della storia nuova."
NOTIFY_OFF = "Notifiche serali spente. Le storie restano in /archivio."

RATE_ASK = (
    "Hai ascoltato tre storie. Una domanda veloce, anonima:\n"
    "<b>da 1 a 5, quanto ti aiutano ad addormentarti?</b>"
)
RATE_THANKS = (
    "Grazie. Se vuoi, scrivimi in una frase cosa ti è piaciuto (o cosa no). "
    "Altrimenti /salta."
)
RATE_PUBLISH_ASK = "Possiamo pubblicare la tua frase in forma anonima, senza nome né username?"
RATE_PUBLISH_YES = "Sì, anonima"
RATE_PUBLISH_NO = "No, resta privata"
RATE_DONE = "Grazie, davvero. Buonanotte."

TERMS = (
    "<b>Termini del servizio Sonno Proibito</b>\n\n"
    "<b>Chi vende.</b> {seller}\n\n"
    "<b>Cosa compri.</b> Accesso per 30 giorni alle storie audio del bot: una storia nuova "
    "ogni sera e l'archivio completo. Contenuti suggestivi e non espliciti, riservati ai "
    "maggiorenni. Le voci sono generate con intelligenza artificiale.\n\n"
    "<b>Prezzo e rinnovo.</b> {price} Stelle Telegram ogni 30 giorni. L'abbonamento si rinnova "
    "da solo finché non lo disdici con /annulla o da Telegram (Impostazioni › Le mie Stelle). "
    "La disdetta vale dal rinnovo successivo: fino alla scadenza continui ad ascoltare.\n\n"
    "<b>Problemi con un pagamento.</b> Scrivi /paysupport. Valutiamo i rimborsi caso per caso "
    "(per esempio doppio addebito o storie non ricevute).\n\n"
    "<b>Dati.</b> Salviamo il tuo ID Telegram, nome e username, da quale link sei arrivato, "
    "le storie ascoltate, i voti e i pagamenti. Servono solo a far funzionare il servizio e "
    "a capire quali storie piacciono. Con /cancellami cancelli i tuoi dati (quelli dei "
    "pagamenti restano per gli obblighi fiscali).\n\n"
    "Usando il bot dichiari di avere almeno 18 anni."
)
PAYSUPPORT = (
    "<b>Assistenza pagamenti</b>\n\n"
    "Scrivi qui sotto, in un solo messaggio, cosa è successo (data, importo, problema). "
    "Ti rispondiamo entro 48 ore.{contact}"
)
PAYSUPPORT_RECEIVED = "Ricevuto. Ti rispondiamo qui entro 48 ore."
DELETE_CONFIRM = "Vuoi cancellare i tuoi dati (ascolti, voti, preferenze)? Se sei abbonato, l'abbonamento va disdetto a parte con /annulla."
DELETE_YES = "Sì, cancella"
DELETE_DONE = "Dati cancellati. Se torni, ripartiamo da zero."

HELP = (
    "/storia: la storia di stanotte\n"
    "/archivio: tutte le storie\n"
    "/invita: regala la prima storia a un amico e guadagna chiavi\n"
    "/vota: scegli dove ti porta la prossima storia\n"
    "/desiderio: dimmi, in anonimo, dove vorresti addormentarti\n"
    "/abbonati: abbonamento\n"
    "/stato: il tuo abbonamento\n"
    "/annulla: disdici il rinnovo\n"
    "/notifiche: accendi o spegni l'avviso delle 23:00\n"
    "/terms: termini del servizio\n"
    "/paysupport: problemi con un pagamento\n"
    "/cancellami: cancella i tuoi dati"
)

INVOICE_TITLE = "Sonno Proibito · 30 giorni"
INVOICE_DESCRIPTION = (
    "Una storia audio nuova ogni sera alle 23:00 e tutto l'archivio. "
    "Rinnovo ogni 30 giorni, disdici quando vuoi. Solo maggiorenni. Voce AI."
)

# ---------------------------------------------------------------- community

INVITE = (
    "<b>Porta qualcuno con te.</b>\n\n"
    "Questo è il tuo link personale:\n{link}\n\n"
    "Chi lo apre riceve la prima storia in regalo, come l'hai ricevuta tu. "
    "Quando la ascolta, tu ricevi una <b>chiave</b> 🗝.\n\n"
    "Una chiave apre per sempre una storia chiusa dell'archivio, oppure una delle "
    "<b>storie segrete</b>, che non escono mai alle 23:00 e non si comprano.\n\n"
    "Chiavi che hai ora: <b>{keys}</b> · amici arrivati: {friends}"
)
INVITE_SHARE = "Ascolta questa prima storia, poi dimmi se sei riuscito a restare sveglio. 🌙"
BTN_SHARE = "Manda il link a un amico"
KEY_EARNED = (
    "🗝 Qualcuno è arrivato con il tuo link e ha ascoltato la prima storia.\n"
    "Hai una chiave nuova (ora ne hai {keys}). Usala da /archivio."
)
KEY_ASK = "Vuoi usare una chiave per aprire per sempre <b>{title}</b>? Ne hai {keys}."
BTN_USE_KEY = "Sì, usa una chiave 🗝"
KEY_USED = "Aperta. È tua per sempre."
KEY_NONE = "Non hai chiavi. Le guadagni invitando qualcuno con /invita."
SECRET_LOCKED = "Questa è una storia segreta: si apre solo con una chiave. Le chiavi si guadagnano con /invita."
ARCHIVE_SECRET_PREFIX = "🗝 "

VOTE_NONE = "Nessuna votazione aperta in questo momento. Ti avviso quando ce n'è una."
VOTE_THANKS = "Voto registrato: <b>{option}</b>. Puoi cambiarlo finché la votazione è aperta."
VOTE_CLOSED = "Questa votazione è chiusa."
VOTE_INTRO = "<b>Dove ti porto la prossima volta?</b>\n{question}\n\nVota qui sotto. Il voto è anonimo."

WISH_ASK = (
    "Scrivimi in un solo messaggio <b>dove</b> vorresti addormentarti, o <b>chi</b> vorresti "
    "incontrare in una storia: un luogo, un'epoca, un'atmosfera.\n\n"
    "È anonimo: leggo solo il testo, non il tuo nome. Niente di esplicito, grazie."
)
WISH_THANKS = "Ricevuto. Se diventa una storia, la riconoscerai. Buonanotte."

WINBACK = (
    "È da un po' che non ci sentiamo.\n\n"
    "Nel frattempo sono uscite storie nuove, e la voce è sempre la stessa: bassa, lenta, "
    "accanto a te. Se ti mancano le notti così, l'abbonamento è qui sotto. Disdici quando vuoi."
)

CHANNEL = "Il canale pubblico di Sonno Proibito, con anteprime e votazioni: {url}"
CHANNEL_NONE = "Il canale pubblico arriva presto."
CHANNEL_NEW_STORY = (
    "🌙 <b>Stanotte alle 23:00: {title}</b>\n\n"
    "<i>{teaser}</i>\n\n"
    "Per gli abbonati del bot. La prima storia è sempre gratis.\n"
    "<i>Voce generata con AI · 18+</i>"
)
BTN_CHANNEL_LISTEN = "Ascolta nel bot"
