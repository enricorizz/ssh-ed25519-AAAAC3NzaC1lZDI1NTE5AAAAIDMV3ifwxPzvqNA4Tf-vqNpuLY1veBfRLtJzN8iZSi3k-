# -*- coding: utf-8 -*-
# Contenuti extra di Claude (slot fissi) per giorno. Chiave = 'MMDD'.
TAGS = "#sonnoproibito #storieaudio #storieperdormire #insonnia #asmritalia #vocenarrante #buonanotte #audiostorie"
FOOT = "Solo maggiorenni · 18+ · Voce generata con AI"
def link(d): return f"t.me/sonnoproibito_bot?start=social_{d}"

DAYS = {
"1219": dict(
 reels=[
  dict(t="07:30", sub="Hai dormito? Dimmi la verità.",
       vo="[softly] Buongiorno. Hai dormito? Dimmi la verità. Se ti sei girato e rigirato fino alle tre... stanotte facciamo diverso. Tu spegni la luce. Io comincio a parlare. E tu non arrivi alla fine.",
       cap="Hai dormito? Dimmi la verità.\n\nSe stanotte ti sei girato fino alle tre, la prossima la passiamo diversamente: una voce, una storia, la luce spenta."),
  dict(t="13:00", sub="Pausa pranzo. Chiudi gli occhi trenta secondi.",
       vo="[whispering] Pausa. Chiudi gli occhi trenta secondi. Senti il rumore intorno che si allontana? Ecco. È così che comincia, ogni notte. Solo che di notte... non ti sveglio io.",
       cap="Trenta secondi a occhi chiusi, anche adesso, in pausa pranzo.\n\nÈ lo stesso trucco che usiamo ogni notte su Sonno Proibito, solo più lungo."),
  dict(t="17:30", sub="Stasera niente telefono a letto. Tranne me.",
       vo="[softly] Un consiglio per stasera. Niente telefono a letto. Niente notizie, niente messaggi. Lo appoggi sul comodino, schermo in giù... e lasci accesa solo la mia voce. Il resto può aspettare domani.",
       cap="Il consiglio della sera: telefono sul comodino, schermo in giù.\n\nL'unica cosa che lasci accesa è la voce di Elena."),
  dict(t="23:15", sub="Sei ancora sveglio. Lo so.",
       vo="[whispering] Sei ancora sveglio. Lo so. Non c'è niente di sbagliato. Stenditi meglio. Il cuscino un po' più in basso. Respira con me, una volta sola... e adesso lasciami raccontare.",
       cap="Sei ancora sveglio. Lo so.\n\nStenditi, cuffie, luce spenta. La storia di stanotte ti aspetta."),
 ],
 posts=[
  dict(t="09:30", q="Le storie migliori\nsi ascoltano\na occhi chiusi.",
       cap="Le storie migliori si ascoltano a occhi chiusi.\n\nSonno Proibito: storie audio in italiano, sussurrate per farti addormentare."),
  dict(t="16:00", q="Non ti serve\nuna tisana.\nTi serve una voce.",
       cap="Non ti serve una tisana. Ti serve una voce che non ha fretta.\n\nVenti minuti, cuffie, luce spenta."),
  dict(t="18:00", q="Stanotte qualcuno\nti racconta\nuna storia.\nSolo a te.",
       cap="Stanotte qualcuno ti racconta una storia. Solo a te.\n\nLa prima è gratis."),
  dict(t="21:00", q="Tra due ore\nla porta\nsi apre.",
       cap="Tra due ore la porta della stanza 312 si apre.\n\nPreparati: cuffie, coperta, telefono sul comodino."),
 ],
 stories=[
  dict(t="10:30", big="Quante ore\nhai dormito\nstanotte?", small="rispondimi in DM"),
  dict(t="13:30", big="Voce sussurrata\no voce calda?", small="scrivimelo, scelgo io la prossima"),
  dict(t="17:00", big="Stanotte\nalle 23:00\nuna storia nuova.", small="prima storia gratis · link in bio"),
 ]),
"1220": dict(
 reels=[
  dict(t="07:30", sub="Domenica. Puoi restare a letto.",
       vo="[softly] È domenica. Nessuna sveglia, nessuna fretta. Puoi restare ancora un po' sotto le coperte... e se ti riaddormenti, va bene così. Io sono qui anche di giorno.",
       cap="È domenica. Nessuna sveglia.\n\nSe ti riaddormenti, va bene così: le storie di Sonno Proibito funzionano anche di giorno."),
  dict(t="13:00", sub="Il campanello suona a mezzanotte.",
       vo="[whispering] Stanotte il campanello suona a mezzanotte. Non aspetti nessuno. Apri lo stesso. Lei non si toglie il cappotto, si siede... e dice: adesso ti racconto io.",
       cap="Stanotte il campanello suona a mezzanotte.\n\n«L'ospite di mezzanotte» esce stasera alle 23:00."),
  dict(t="17:30", sub="Il segreto è la stanza fresca.",
       vo="[softly] Un segreto per dormire meglio. La stanza un po' fresca, le coperte calde. Il contrasto rilassa il corpo. Poi spegni tutto... e lasci che sia la voce a scaldare il resto.",
       cap="Il segreto per dormire meglio: stanza fresca, coperte calde.\n\nIl resto lo fa la voce."),
  dict(t="23:15", sub="Lei è già seduta. Aspetta te.",
       vo="[whispering] Lei è già seduta sulla poltrona, le gambe accavallate. Aspetta te. Non devi dire niente. Chiudi gli occhi... e ascolta cosa ha da raccontarti stanotte.",
       cap="Lei è già seduta. Aspetta te.\n\nL'ospite di mezzanotte è appena arrivata."),
 ],
 posts=[
  dict(t="09:30", q="La domenica\nsi dorme\ndue volte.",
       cap="La domenica si dorme due volte: la notte e il pomeriggio.\n\nPer tutte e due c'è una storia."),
  dict(t="16:00", q="Chi arriva\na mezzanotte\nnon fa domande.",
       cap="Chi arriva a mezzanotte non fa domande.\n\nStasera alle 23:00, «L'ospite di mezzanotte»."),
  dict(t="18:00", q="Una voce\nnell'orecchio sinistro.\nPoi nel destro.",
       cap="Una voce nell'orecchio sinistro. Poi nel destro.\n\nPer questo le storie si ascoltano con le cuffie."),
  dict(t="21:00", q="Domani è lunedì.\nStanotte no.",
       cap="Domani è lunedì. Stanotte no.\n\nRegalati venti minuti di storia prima di dormire."),
 ],
 stories=[
  dict(t="10:30", big="Ti addormenti\nprima o dopo\nmezzanotte?", small="rispondimi in DM"),
  dict(t="13:30", big="Chi vorresti\nche suonasse\nil campanello?", small="la risposta più bella diventa una storia"),
  dict(t="17:00", big="Stanotte\nalle 23:00\narriva l'ospite.", small="prima storia gratis · link in bio"),
 ]),
"1221": dict(
 reels=[
  dict(t="07:30", sub="Lunedì. Facciamolo lentamente.",
       vo="[softly] È lunedì. Lo so. Prima di alzarti, resta un attimo così. Gli occhi ancora chiusi, il cuscino caldo. Un respiro lungo... Ecco. Adesso puoi cominciare. Stasera ci ritroviamo qui.",
       cap="È lunedì. Prima di alzarti, resta un attimo a occhi chiusi.\n\nStasera ci ritroviamo qui, con le cuffie."),
  dict(t="13:00", sub="Perché le cuffie cambiano tutto.",
       vo="[whispering] Sai perché ti chiedo le cuffie? Perché senza, la mia voce è nella stanza. Con le cuffie... è qui. Vicina. A sinistra, poi a destra. Come se fossi sul cuscino accanto al tuo.",
       cap="Perché ti chiediamo sempre le cuffie?\n\nSenza, la voce è nella stanza. Con le cuffie è sul cuscino accanto al tuo."),
  dict(t="17:30", sub="Dieci minuti senza schermi prima di dormire.",
       vo="[softly] Il consiglio di stasera. Dieci minuti prima di dormire, spegni gli schermi. Tutti, tranne uno: quello che usi per sentirmi. Lo giri, schermo in giù. Il buio fa il resto.",
       cap="Dieci minuti senza schermi prima di dormire. Tutti, tranne quello che usi per ascoltare.\n\nGiralo schermo in giù: il buio fa il resto."),
  dict(t="23:15", sub="Le cuffie sono già sul cuscino.",
       vo="[whispering] Le cuffie sono già sul cuscino. Mettile piano. Senti com'è diverso il silenzio, adesso? È lì che arrivo io. Non devi fare niente. Solo ascoltare... e lasciarti andare.",
       cap="Le cuffie sono già sul cuscino.\n\nSenti com'è diverso il silenzio? È lì che arriva la storia."),
 ],
 posts=[
  dict(t="09:30", q="Il lunedì\nsi sopporta meglio\nse hai dormito.",
       cap="Il lunedì si sopporta meglio se hai dormito.\n\nStasera una storia, venti minuti, e il sonno arriva da solo."),
  dict(t="16:00", q="Con le cuffie\nla voce non è\nnella stanza.\nÈ accanto a te.",
       cap="Con le cuffie la voce non è nella stanza. È accanto a te.\n\nÈ il modo giusto di ascoltare Sonno Proibito."),
  dict(t="18:00", q="Il buio\nnon fa paura\nse qualcuno\nti parla piano.",
       cap="Il buio non fa paura se qualcuno ti parla piano.\n\nStorie audio in italiano, da ascoltare a luce spenta."),
  dict(t="21:00", q="Tra un'ora\nsolo tu,\nle cuffie\ne una voce.",
       cap="Tra un'ora: solo tu, le cuffie e una voce.\n\nPrepara il cuscino."),
 ],
 stories=[
  dict(t="10:30", big="Cuffie\no auricolari?", small="rispondimi in DM"),
  dict(t="13:30", big="Su che lato\ndormi?", small="sinistro o destro: scrivimelo"),
  dict(t="17:00", big="Stanotte\nmetti le cuffie.\nIl resto lo faccio io.", small="prima storia gratis · link in bio"),
 ]),
}
