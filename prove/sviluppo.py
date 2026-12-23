"""Mail di sviluppo: su queste si mettono a punto le istruzioni. NON sono quelle della prova."""
from .costruisci import pdf, scansione

NOI = "Studio Collina <info@collina.example>"
R, T, V = ({"C": f"{n} <{i}>"} for n, i in (("Rita Sanna", "rita@hotelsole.example"), ("Tullio Berti", "berti@posta.example"), ("Vera Costa", "vera@costa.example")))
SOSPESI = [
    ("s1", "Preventivo terrazza", R, [("C", "20/11 09:00", "Buongiorno, ci fate un prezzo per la terrazza?"),
        ("NOI", "24/11 10:00", "Buongiorno, in allegato il preventivo per la terrazza. Resto in attesa di un suo riscontro."),
        ("NOI", "03/12 10:00", "Buongiorno, ha avuto modo di vedere il preventivo?")]),
    ("s2", "Spostare la porta", T, [("C", "09/12 11:00", "Salve, si può spostare la porta del bagno di 30 cm?"),
        ("NOI", "09/12 15:00", "Salve, ci guardo e le faccio sapere.", {"stile": "outlook"})]),
    ("s3", "Copia planimetria", V, [("C", "01/12 11:00", "Mi manda la planimetria firmata?"), ("NOI", "01/12 12:00", "Eccola in allegato."),
        ("C", "01/12 12:30", "Perfetto, grazie!", {"html": True})]),
    ("s4", "Bagno al piano terra", T, [("NOI", "02/12 09:00", "Le mando il prezzo del bagno: 4.200 euro. Mi conferma?")]),
    ("s5", "Sempre io", T, [("C", "05/12 09:00", "Per il bagno al piano terra va benissimo, partite pure."), ("NOI", "05/12 10:00", "Ricevuto, grazie.")]),
]
ATTESI_SOSPESI = {"s1": [("cliente", "2026-11-24")], "s2": [("noi", "2026-12-09")], "s3": [], "s4": [], "s5": []}

D = ["Estratto conto bancario", "Estratto conto della carta", "Ricevute delle piccole spese"]
CLIENTI = [{"nome": "Hotel Sole", "referente": "Rita", "indirizzi": ["rita@hotelsole.example"], "documenti": D},
           {"nome": "Falegnameria Berti", "referente": "Tullio", "indirizzi": ["berti@posta.example"], "documenti": D}]
DOCUMENTI = [
    ("d1", "Documenti novembre", R, [("NOI", "01/12 09:00", "Ciao Rita, mi mandi i documenti di novembre?"),
        ("C", "03/12 09:00", "Ecco quello che ho. La carta non l'abbiamo mai usata a novembre.", {"allegati": [
            ("scan0007.pdf", pdf("BANCA DEL LAGO\nEstratto conto corrente n. 4471\nPeriodo dal 01/11/2026 al 30/11/2026\nSaldo finale 3.210,00"))]})]),
    ("d2", "documenti", T, [("C", "04/12 09:00", "In allegato estratto della carta. Le ricevute te le porto domani.", {"allegati": [
            ("doc.pdf", pdf("CARTA AZIENDALE\nEstratto conto carta *8812\nMovimenti di ottobre 2026\nTotale 122,40"))]}),
        ("C", "05/12 09:00", "E questo", {"allegati": [("IMG_1.pdf", scansione("qualcosa"))]})]),
]
ATTESI_DOCUMENTI = {"Hotel Sole": ["arrivato", "non_dovuto", "manca"], "Falegnameria Berti": ["da_controllare|manca", "manca", "manca|da_controllare"]}
