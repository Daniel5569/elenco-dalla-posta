"""La prova sulle foto: 12 allegati fotografati inventati, 6 clienti, 12 righe da riempire.

python -m prove.prova_foto haiku        chiama il modello e registra le risposte (una volta sola)
python -m prove.prova_foto registrate   rifa' i conti dalle risposte registrate, senza chiamare nessuno
python -m prove.prova_foto sviluppo     quattro foto diverse, per mettere a punto
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from elenco.motori import MotoreClaude, MotoreRegistrato
from prove import casella_foto
from prove.prova import RISULTATI, Registra, giro

QUI = Path(__file__).parent


def conta(d, attesi):
    c = dict(attesi=sum(map(len, attesi.values())), giusti=0, passati_per_buoni=0, detti_mancanti_ma_arrivati=0, in_piu_da_controllare=0, altro=0)
    errori = []
    for k in d["clienti"]:
        for v, giusto in zip(k["voci"], attesi[k["cliente"]], strict=True):
            s = v["stato"]
            nome = ("giusti" if s == giusto else "passati_per_buoni" if s == "arrivato" else "in_piu_da_controllare" if s == "da_controllare"
                    else "detti_mancanti_ma_arrivati" if giusto == "arrivato" else "altro")
            c[nome] += 1
            if s != giusto:
                errori.append([k["cliente"], v["documento"], f"atteso {giusto}, detto {s}", v["nota"], v["frase"]])
    return {**c, "dettagli": errori}


def sviluppo():
    f = lambda n: {"allegati": [(f"IMG_{n}.jpg", Path(f"uscita/foto-sviluppo/{n}.jpg").read_bytes())]}
    cl = [casella_foto.cliente("Hotel Sole", "Rita", "rita@hotelsole.example"), casella_foto.cliente("Falegnameria Berti", "Tullio", "berti@posta.example")]
    conv = [("d1", "novembre", {"C": "Rita <rita@hotelsole.example>"}, [("C", "02/12 09:00", "Ecco la carta", f("a")), ("C", "02/12 09:10", "e questo", f("b"))]),
            ("d2", "novembre", {"C": "Tullio <berti@posta.example>"}, [("C", "02/12 09:00", "Scontrino di novembre", f("c")), ("C", "02/12 09:10", "e questo", f("d"))])]
    return SimpleNamespace(NOI=casella_foto.NOI, NOSTRI=casella_foto.NOSTRI, CLIENTI=cl, CONVERSAZIONI=conv)


def main():
    modello = sys.argv[1]
    if modello == "sviluppo":
        m = Registra(MotoreClaude("haiku"))
        d, misure = giro("documenti", sviluppo(), m, "uscita/foto-sviluppo", foto=True)
        sys.stdout.buffer.write(json.dumps([d, misure, list(m.risposte.values())], ensure_ascii=False, indent=1).encode())
        return
    registro, nuovo = RISULTATI / "risposte-foto.json", modello != "registrate"
    if nuovo and registro.exists():
        sys.exit("La prova e' unica ed e' gia' stata fatta: usa 'registrate'.")
    motore = Registra(MotoreClaude(modello)) if nuovo else MotoreRegistrato(registro)
    d, misure = giro("documenti", casella_foto, motore, RISULTATI / "pagine-foto" if nuovo else Path("uscita/prova-foto"), foto=True)
    esito = {"modello": motore.nome, **misure, **conta(d, json.loads((QUI / "soluzioni_foto.json").read_text("utf-8")))}
    testo = json.dumps(esito, ensure_ascii=False, indent=1)
    if nuovo:
        registro.write_text(json.dumps({"modello": motore.nome, "risposte": motore.risposte}, ensure_ascii=False, indent=1), "utf-8")
        (RISULTATI / "esito-foto.json").write_text(testo, "utf-8")
    sys.stdout.buffer.write(testo.encode() + b"\n")


if __name__ == "__main__":
    main()
