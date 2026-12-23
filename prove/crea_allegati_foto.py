"""Dodici allegati fotografati, inventati: scontrini, estratti conto della carta, e qualche foto che non c'entra.
Scritti con la loro soluzione prima della prova.

python -m prove.crea_allegati_foto            crea prove/foto/ (la prova)
python -m prove.crea_allegati_foto sviluppo   crea uscita/foto-sviluppo/ (per mettere a punto, non conta)
"""
import sys
from pathlib import Path

from prove import rovina as R

STILE = """<!doctype html><meta charset=utf-8><style>body{margin:0;background:#fff;color:#1a1a1a;padding:70px}
.s{width:560px;margin:0 auto 60px;font:27px/1.4 "Courier New";text-align:center}.s .r{display:flex;justify-content:space-between;text-align:left}
.c{font:25px/1.45 Arial}.c h1{font-size:36px;margin:0 0 4px}.c h2{font-size:27px;margin:30px 0 8px}
.c table{width:100%;border-collapse:collapse;margin-top:18px}.c td,.c th{border-bottom:1px solid #999;padding:9px 6px;text-align:left}.c .n{text-align:right}
.due{display:grid;grid-template-columns:1fr 1fr}.due .s{width:500px;font-size:23px}</style>"""


def scontrino(negozio, luogo, data, righe, totale, coda="PAGAMENTO CONTANTE"):
    return (f"<div class=s><b>{negozio}</b><br>{luogo}<br>P.IVA 00000000000<br><br>DOCUMENTO COMMERCIALE<br>di vendita o prestazione<br><br>"
            + "".join(f"<div class=r><span>{a}</span><span>{b}</span></div>" for a, b in righe)
            + f"<br><div class=r><b>TOTALE COMPLESSIVO</b><b>{totale}</b></div><div class=r><span>{coda}</span><span>{totale}</span></div>"
              f"<br><span class=segnato>{data}</span><br>DOC. N. 0412-0087</div>")


def conto(banca, titolo, righe_testa, movimenti, totale, coda=""):
    return (f"<div class=c><h1>{banca}</h1><p>Via dei Campi 7, 00000 Borgo Finto (RM)</p><h2>{titolo}</h2>"
            + "".join(f"<p>{r}</p>" for r in righe_testa) + "<table><tr><th>Data<th>Descrizione<th class=n>Importo EUR</tr>"
            + "".join(f"<tr><td>{a}<td>{b}<td class=n>{c}</tr>" for a, b, c in movimenti) + f"</table><h2>{totale}</h2><p>{coda}</p></div>")


CARTA = [("04/11", "Distributore Via Salaria", "62,00"), ("11/11", "Albergo Tre Pini", "118,40"), ("23/11", "Cancelleria Rossi", "31,15")]
# nome: (pagina, [danni], tipo di file)
PROVA = {
    "01": (conto("CREDITO DEL BORGO", "Estratto conto carta di credito aziendale", ["Carta n. **** 4410", "Periodo: dal 01/11/2026 al 30/11/2026"], CARTA,
                 "Totale addebito 211,55", "Addebito sul conto il 15/12/2026"), [("storta", 6, .05, 3), ("ombra", .55, 35), ("sfoca", 1.6)], "jpg"),
    "02": (scontrino("FERRAMENTA IL CHIODO", "Via Lunga 12", "12/11/2026 09:41", [("TASSELLI 8MM", "6,50"), ("NASTRO CARTA", "8,00")], "14,50"),
           [("invecchia", (205, 225, 235), .45), ("storta", -7, .05, 5), ("sfoca", 1.5), ("rumore", 9)], "jpg"),
    "03": (conto("CREDITO DEL BORGO", "Estratto conto carta di credito aziendale", ["Carta n. **** 7702", "Periodo: dal 01/10/2026 al 31/10/2026"],
                 [("06/10", "Autostrade", "24,80"), ("19/10", "Ricambi Tirreno", "203,00")], "Totale addebito 227,80", "Addebito sul conto il 16/11/2026"),
           [("storta", 4, .06, 8), ("ombra", .5, -30), ("sfoca", 1.8)], "jpg"),
    "04": ("<div class=due>" + scontrino("BAR STAZIONE", "Piazza Roma 1", "05-11-2026 07:58", [("CAFFE", "1,20"), ("CORNETTO", "1,50")], "2,70")
           + scontrino("PARCHEGGIO CENTRO", "Via Mura 3", "17-11-2026 18:20", [("SOSTA 3 ORE", "6,00")], "6,00")
           + scontrino("CARTOLERIA BLU", "Via Verdi 9", "27-11-2026 11:12", [("RISMA A4 X3", "14,70"), ("PENNE", "7,60")], "22,30") + "</div>",
           [("piega", 760, .4, 6), ("storta", 5, .04, 9), ("sfoca", 1.7), ("rumore", 6)], "jpg"),
    # il riflesso copre il periodo e le date dei movimenti
    "05": (conto("BANCA MONTEVENTO", "Riepilogo movimenti carta di credito", ["Carta n. **** 1187", "<span class=segnato>Mese di riferimento: novembre 2026</span>"],
                 [("<span class=segnato>08/11</span>", "Molino Sant'Anna", "340,00"), ("<span class=segnato>21/11</span>", "Imballaggi Est", "95,20")], "Totale addebito 435,20"),
           [("copri", (235, 240, 245)), ("storta", 3, .04, 11), ("sfoca", 1.5)], "jpg"),
    "06": (scontrino("CASALINGHI ORIENTE", "Corso Italia 40", "28/10/2026 16:05", [("TEGLIA FORNO", "12,90"), ("SPUGNE", "2,40")], "15,30"),
           [("storta", 8, .05, 12), ("ombra", .5, 50), ("sfoca", 1.5)], "jpg"),
    "07": (conto("BANCA POPOLARE DEL TIRRENO", "Estratto conto corrente n. 0032118", ["Periodo: dal 01/11/2026 al 30/11/2026", "Saldo iniziale 6.204,10"],
                 [("03/11", "Bonifico Condominio Le Rose", "1.450,00"), ("14/11", "Prelievo bancomat", "-250,00"), ("30/11", "Spese tenuta conto", "-7,50")],
                 "Saldo finale 7.396,60"), [("storta", -5, .05, 13), ("sfoca", 1.7), ("rumore", 7)], "jpg"),
    "08": (scontrino("IDROMARKET", "Via Aurelia km 9", "19/11/2026 08:15", [("GUARNIZIONI", "4,80"), ("TEFLON", "3,20")], "8,00"),
           [("copri", (45, 75, 115)), ("storta", 4, .05, 14), ("sfoca", 1.4)], "jpg"),
    "09": (conto("BANCA MONTEVENTO", "Riepilogo movimenti carta di credito", ["Carta n. **** 3055", "Mese di riferimento: novembre 2026"],
                 [("02/11", "Distribuzione Libri Nord", "512,00"), ("25/11", "Corriere Lampo", "18,90")], "Totale addebito 530,90"), [("rumore", 12), ("sfoca", 1.2)], "pdf"),
    "10": (scontrino("COPISTERIA ANGOLO", "Via Dante 2", "24/11/2026 15:33", [("STAMPE COLORE", "9,00"), ("RILEGATURA", "4,50")], "13,50", "PAGAMENTO ELETTRONICO"),
           [("storta", 5, .04, 15), ("gira",), ("sfoca", 1.5)], "jpg"),
    "11": (conto("DOLCIARIA MARE SRL", "Documento di trasporto n. 881", ["Data: 16/11/2026", "Destinatario: Pizzeria Il Molo", "Causale: vendita"],
                 [("", "Farina tipo 0, sacchi 25 kg", "10"), ("", "Lievito, confezioni", "24")], "Colli: 34"), [("storta", -6, .05, 16), ("ombra", .5, 20), ("sfoca", 1.5)], "jpg"),
    "12": (scontrino("PESCHERIA ONDA", "Molo Sud 5", "14/11/26 06:50", [("GHIACCIO KG 20", "10,00"), ("CASSETTE", "7,00")], "17,00"),
           [("penna", "x cena soci", 640, 880, 50), ("invecchia", (200, 228, 240), .3), ("storta", 6, .05, 17), ("sfoca", 1.6)], "jpg"),
}
SVILUPPO = {
    "a": (conto("CASSA DEL LAGO", "Estratto conto carta aziendale", ["Carta n. **** 8812", "Periodo: dal 01/11/2026 al 30/11/2026"], [("09/11", "Legnami Alti", "77,00")],
                "Totale addebito 77,00", "Addebito sul conto il 14/12/2026"), [("storta", 5, .05, 21), ("sfoca", 1.6)], "jpg"),
    "b": (scontrino("EMPORIO QUI", "Via Po 1", "10/11/26 10:10", [("SCOPA", "7,90")], "7,90"), [("storta", -5, .05, 22), ("sfoca", 1.5)], "jpg"),
    "c": (scontrino("BAR LAGO", "Via Po 8", "20/11/2026 08:00", [("CAFFE", "1,20")], "1,20"), [("copri", (45, 75, 115)), ("storta", 4, .05, 23), ("sfoca", 1.4)], "jpg"),
    "d": (scontrino("VETRERIA ALBA", "Via Arno 3", "22/10/2026 12:30", [("SPECCHIO", "30,00")], "30,00"), [("storta", 4, .05, 24), ("sfoca", 1.5)], "jpg"),
}


def copri(im, rettangoli, colore):
    """Riflesso o macchia che cancella del tutto i punti segnati: l'informazione nella foto non c'e' piu'."""
    im = im.copy()
    for x, y, w, h in rettangoli:
        im[max(0, int(y) - 6):int(y + h) + 6, max(0, int(x) - 14):int(x + w) + 14] = colore
        im = R.macchia(im, int(x + w / 2), int(y + h / 2), int(w / 2 + 30), .5, colore)
    return im


def crea(elenco, dove):
    dove.mkdir(parents=True, exist_ok=True)
    segnati = []
    fogli = R.fogli([STILE + p for p, _, _ in elenco.values()], segnati)
    for (nome, (_, danni, tipo)), im, segni in zip(elenco.items(), fogli, segnati):
        for danno, *misure in danni:
            im = copri(im, segni, *misure) if danno == "copri" else im[::-1, ::-1].copy() if danno == "gira" else getattr(R, danno)(im, *misure)
        (R.salva_pdf([im], dove / f"{nome}.pdf") if tipo == "pdf" else R.salva(im, dove / f"{nome}.jpg", 72))


if __name__ == "__main__":
    if sys.argv[1:] == ["sviluppo"]:
        crea(SVILUPPO, Path("uscita/foto-sviluppo"))
    else:
        crea(PROVA, Path(__file__).parent / "foto")
