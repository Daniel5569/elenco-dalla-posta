"""Casella 3: sei clienti inventati che mandano i documenti fotografati. Mese che interessa: novembre 2026."""
from pathlib import Path

NOI = "Studio Vannini Contabilità <documenti@studiovannini.example>"
NOSTRI = ["@studiovannini.example"]
DOCUMENTI = ["Estratto conto della carta", "Ricevute delle piccole spese"]
FOTO = Path(__file__).parent / "foto"


def cliente(nome, referente, indirizzo):
    return {"nome": nome, "referente": referente, "indirizzi": [indirizzo], "documenti": DOCUMENTI}


CLIENTI = [
 cliente("Bar Tre Fontane", "Gino", "gino@trefontane.example"), cliente("Officina Lupi", "Sandro", "sandro@officinalupi.example"),
 cliente("Panificio Serafini", "Lucia", "lucia@panificioserafini.example"), cliente("Idraulica Fabbri", "Mauro", "mauro@idraulicafabbri.example"),
 cliente("Libreria Quercia", "Irene", "irene@libreriaquercia.example"), cliente("Pizzeria Il Molo", "Katia", "katia@ilmolo.example"),
]


def _f(numero, nome):
    dati = next(FOTO.glob(f"{numero}.*")).read_bytes()
    return {"allegati": [(nome, dati)]}


def _giro(n, i, *mail):
    k = CLIENTI[i]
    chiede = ("NOI", "01/12 08:30", f"Ciao {k['referente']},\nper chiudere novembre mi servono l'estratto conto della carta e le ricevute delle piccole spese.\nGrazie!")
    return (n, "Documenti novembre", {"C": f"{k['referente']} {k['nome']} <{k['indirizzi'][0]}>"}, [chiede, *(("C", *m) for m in mail)])


CONVERSAZIONI = [
 _giro("f1", 0, ("02/12 15:00", "Ciao, ecco la carta.", _f("01", "IMG_2201.jpg")), ("02/12 15:04", "E questo.", _f("02", "IMG_2202.jpg"))),
 _giro("f2", 1, ("03/12 07:30", "Buongiorno, estratto della carta di novembre.", _f("03", "WhatsApp Image 1.jpg")), ("03/12 07:41", "Scontrini, li ho fotografati insieme.", _f("04", "WhatsApp Image 2.jpg"))),
 _giro("f3", 2, ("04/12 05:50", "Ti mando la carta di novembre", _f("05", "20261204_055001.jpg")), ("04/12 05:55", "e lo scontrino", _f("06", "20261204_055207.jpg"))),
 _giro("f4", 3, ("05/12 20:00", "Ciao! In allegato l'estratto della carta.", _f("07", "foto.jpg")), ("05/12 20:10", "Scontrino di novembre", _f("08", "foto (1).jpg"))),
 _giro("f5", 4, ("07/12 16:00", "Ciao, ho passato la carta allo scanner.", _f("09", "Scansione0001.pdf")), ("07/12 16:20", "Questa è la copisteria.", _f("10", "IMG_0077.jpg"))),
 _giro("f6", 5, ("09/12 23:10", "Vedi se ti serve questo", _f("11", "IMG_9001.jpg")), ("09/12 23:12", "E questo", _f("12", "IMG_9002.jpg"))),
]
