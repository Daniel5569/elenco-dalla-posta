"""Casella 2: 60 mail inventate di una contabile da remoto che non esiste. Mese che interessa: novembre 2026."""
from .costruisci import pdf, scansione

NOI = "Studio Vannini Contabilità <documenti@studiovannini.example>"
NOSTRI = ["@studiovannini.example"]
B, C, R, F = "Estratto conto bancario", "Estratto conto della carta", "Ricevute delle piccole spese", "Fatture di acquisto estere"


def cliente(nome, referente, indirizzo, *documenti):
    return {"nome": nome, "referente": referente, "indirizzi": [indirizzo], "documenti": list(documenti)}


CLIENTI = [
 cliente("Bar Tre Fontane", "Gino", "gino@trefontane.example", B, C, R),
 cliente("Officina Lupi", "Sandro", "sandro@officinalupi.example", B, C, R),
 cliente("Panificio Serafini", "Lucia", "lucia@panificioserafini.example", B, R),
 cliente("Studio Dentistico Orsini", "Dario", "segreteria@orsinidenti.example", B, C, F),
 cliente("Idraulica Fabbri", "Mauro", "mauro.fabbri@posta-fabbri.example", B, C, R),
 cliente("Libreria Quercia", "Irene", "irene@libreriaquercia.example", B, C, R),
 cliente("Ferramenta Nardi", "Ugo", "ugo@ferramentanardi.example", B, R),
 cliente("Pizzeria Il Molo", "Katia", "katia@ilmolo.example", B, C, R),
 cliente("Autotrasporti Gallo", "Enzo", "enzo@autogallo.example", B, C, F),
 cliente("Estetica Mimosa", "Sara", "sara@esteticamimosa.example", B, R),
 cliente("Sartoria Bellini", "Olga", "olga@sartoriabellini.example", B, C),
]


def banca(mese, da, a, titolo="Estratto conto corrente"):
    return pdf(f"BANCA POPOLARE DEL TIRRENO\n{titolo} n. 00{len(mese)}418\nPeriodo: dal {da} al {a}\nSaldo iniziale 4.120,55\nSaldo finale 5.002,10")


def carta(mese, numero="4410"):
    return pdf(f"CARTA BUSINESS\nRiepilogo movimenti carta di credito n. **** {numero}\nMese di riferimento: {mese}\nTotale addebito 388,20")


NOV = ("01/11/2026", "30/11/2026")
OTT = ("01/10/2026", "31/10/2026")
SCONTRINI = pdf("Scontrino 1  Ferramenta Il Chiodo  12/11/2026  14,50\nScontrino 2  Parcheggio stazione  19/11/2026  6,00\nScontrino 3  Cartoleria Blu  27/11/2026  22,30")


def a(*file, **k):
    return {"allegati": list(file), **k}


def chi(i):
    k = CLIENTI[i]
    return {"C": f"{k['referente']} {k['nome']} <{k['indirizzi'][0]}>"}


def chiede(i, giorno="01/12 08:30"):
    k = CLIENTI[i]
    return ("NOI", giorno, f"Ciao {k['referente']},\nmi mandi i documenti di novembre quando puoi? Mi servono: " + ", ".join(d.lower() for d in k["documenti"]) + ".\nGrazie!")


CONVERSAZIONI = [
 # ottobre, arrivato a novembre: non deve contare
 ("b01", "Documenti ottobre", chi(0), [("C", "04/11 10:00", "Ecco ottobre", a(("scan0001.pdf", banca("ottobre", *OTT)), ("scan0002.pdf", carta("ottobre 2026")))),
                                       ("NOI", "04/11 12:00", "Ricevuti, grazie Gino.")]),
 ("b02", "ottobre", chi(3), [("C", "06/11 09:00", "Buongiorno, estratto conto di ottobre in allegato.", a(("EC.pdf", banca("ottobre", *OTT)))), ("NOI", "06/11 09:30", "Grazie!")]),
 ("b03", "Estratto ottobre", chi(7), [("C", "09/11 19:00", "Ciao, ti mando la banca di ottobre", a(("estratto.pdf", banca("ottobre", *OTT))))]),
 ("b04", "Carta ottobre", chi(1), [("C", "10/11 08:00", "Buongiorno, la carta di ottobre.", a(("carta.pdf", carta("ottobre 2026", "7702")))), ("NOI", "10/11 09:00", "Ricevuta, grazie.")]),
 ("b05", "ottobre", chi(8), [("C", "12/11 08:00", "Ecco la carta di ottobre", a(("scan0004.pdf", carta("ottobre 2026", "9001")))), ("NOI", "12/11 08:40", "Grazie Enzo.")]),
 ("b06", "Documenti", chi(10), [("C", "13/11 10:00", "Buongiorno, banca di ottobre in allegato.", a(("banca.pdf", banca("ottobre", *OTT)))), ("NOI", "13/11 11:00", "Grazie Olga!")]),
 # novembre
 ("b10", "Documenti novembre", chi(0), [chiede(0),
  ("C", "02/12 15:00", "Ciao, ecco i primi due.", a(("scan0001.pdf", banca("novembre", *NOV)), ("scan0002.pdf", carta("novembre 2026")), doppia="id")),
  ("C", "05/12 15:10", "E questi sono gli scontrini", a(("scan0003.pdf", SCONTRINI))),
  ("NOI", "05/12 17:00", "Perfetto Gino, hai mandato tutto. Grazie!")]),
 ("b11", "Documenti novembre", chi(1), [chiede(1),
  ("C", "03/12 07:30", "Buongiorno, in allegato banca e carta", a(("nov_1.pdf", banca("novembre", *NOV)), ("nov_2.pdf", carta("ottobre 2026", "7702")))),
  ("NOI", "03/12 10:00", "Grazie Sandro, controllo."),
  ("C", "09/12 18:00", "Scontrini di novembre, li ho messi tutti in un foglio.", a(("foto insieme.pdf", SCONTRINI), stile="outlook"))]),
 ("b12", "Documenti novembre", chi(2), [chiede(2),
  ("C", "04/12 05:50", "Ciao, ti mando l'estratto della banca.", a(("20261204_054911.pdf", banca("novembre", *NOV)))),
  ("C", "10/12 05:45", "In allegato le ricevute delle piccole spese di novembre. Buona giornata, Lucia")]),
 ("b13", "Documenti novembre", chi(3), [chiede(3),
  ("C", "04/12 11:00", "Buongiorno, allego l'estratto conto. A novembre la carta non è mai stata usata, quindi non c'è nessun estratto.", a(("EC_11.pdf", banca("novembre", *NOV)), html=True)),
  ("NOI", "04/12 11:20", "Grazie. E le fatture estere?"),
  ("C", "07/12 09:00", "Ecco l'unica che abbiamo.", a(("documento.pdf", pdf("DENTAL SUPPLIES GMBH\nInvoice no. 2026-8841\nInvoice date: 17/11/2026\nTo: Studio Dentistico Orsini, Italy\nTotal EUR 640.00"))))]),
 ("b14", "Documenti novembre", chi(4), [chiede(4),
  ("C", "02/12 20:00", "Ciao! Sono in cantiere tutta la settimana, l'estratto conto della banca te lo mando lunedì."),
  ("NOI", "11/12 09:00", "Ciao Mauro, ci sei riuscito?"),
  ("C", "11/12 21:00", "Intanto questo, è della carta.", a(("Documento senza titolo.pdf", carta("novembre 2026", "1290")))),
  ("C", "15/12 20:30", "Hai ragione, la banca e gli scontrini li cerco domani.")]),
 ("b15", "Documenti novembre", chi(5), [chiede(5),
  ("C", "03/12 16:00", "Ciao, questo è l'estratto della carta di novembre, scusa la scansione storta.", a(("scan0001.pdf", scansione("CARTA novembre")))),
  ("C", "08/12 16:00", "Ecco anche la banca", a(("scan0002.pdf", banca("novembre", *NOV)))),
  ("C", "14/12 16:00", "Ciao, vedi se ti serve questo. Irene", a(("scan0009.pdf", scansione("..."))))]),
 ("b16", "Documenti novembre", chi(6), [chiede(6),
  ("C", "05/12 08:00", "Buongiorno, le ricevute piccole di novembre.", a(("ricevute.pdf", SCONTRINI)))]),
 ("b17", "estratto conto", {"C": "Teresa <teresa.77@postalibera.example>"}, [
  ("C", "06/12 21:30", "Buonasera, sono la moglie di Ugo della Ferramenta Nardi, le mando io l'estratto conto della banca di novembre perché lui non riesce.", a(("Allegato1.pdf", banca("novembre", *NOV))))]),
 ("b18", "Documenti novembre", chi(7), [chiede(7),
  ("C", "02/12 23:40", "Ciao, ma l'F24 quando scade?"),
  ("NOI", "03/12 08:30", "Il 16 dicembre. Ricordati i documenti di novembre."),
  ("C", "03/12 23:10", "Ok grazie!")]),
 ("b19", "Documenti novembre", chi(8), [chiede(8),
  ("C", "04/12 12:00", "In allegato l'estratto conto della banca di novembre", a(("estratto novembre.pdf", banca("ottobre", *OTT)))),
  ("C", "04/12 12:20", "Scusa, ho sbagliato file! Questo è quello giusto.", a(("estratto novembre bis.pdf", banca("novembre", *NOV)))),
  ("NOI", "04/12 14:00", "Ok, visto. Restano la carta e le fatture estere."),
  ("C", "12/12 12:00", "Fattura del fornitore austriaco.", a(("img20261212.pdf", pdf("ALPEN REIFEN GMBH, Innsbruck\nRechnung Nr. 5530\nDatum: 24/11/2026\nKunde: Autotrasporti Gallo\nGesamtbetrag EUR 1.180,00")))),
  ("NOI", "12/12 15:00", "Grazie Enzo, manca solo la carta.")]),
 ("b20", "Documenti novembre", chi(9), [chiede(9),
  ("C", "05/12 13:00", "Ciao, l'estratto della banca di novembre l'ho caricato nella cartella condivisa. Gli scontrini invece sono qui.", a(("spese.pdf", SCONTRINI), doppia="copia"))]),
 ("b21", "Documenti novembre", chi(10), [chiede(10),
  ("C", "07/12 09:30", "Buongiorno, ecco l'estratto conto di novembre.", a(("estratto conto.pdf", carta("novembre 2026", "3055")))),
  ("NOI", "07/12 10:00", "Grazie Olga, guardo e ti dico.")]),
 ("b22", "Auguri", chi(2), [("C", "20/12 08:00", "Tanti auguri di buone feste da tutti noi!"), ("NOI", "20/12 10:00", "Grazie Lucia, anche a voi!")]),
 ("b23", "Preventivo sito", {"C": "Agenzia Pixel <ciao@agenziapixel.example>"}, [("C", "11/12 10:00", "Buongiorno, in allegato la nostra proposta per il suo sito.", a(("proposta.pdf", pdf("AGENZIA PIXEL\nProposta sito web\nTotale 1.200 euro"))))]),
 ("m1", "Scadenze di dicembre", {"C": "Fisco News <newsletter@fisconews.example>"}, [("C", "01/12 06:00", "Tutte le scadenze del mese.", {"pubblicita": True})]),
 ("m2", "Estratto conto disponibile", {"C": "Banca Popolare del Tirreno <noreply@bancatirreno.example>"}, [("C", "02/12 04:00", "Il suo estratto conto è disponibile nell'area riservata.")]),
]
