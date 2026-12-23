"""La prova: due caselle da 60 mail sul server finto, lette dal programma vero, confrontate con soluzioni.json.

python -m prove.prova haiku        chiama il modello e registra le risposte (una volta sola)
python -m prove.prova registrate   rifa' i conti dalle risposte registrate, senza chiamare nessuno
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from avvia import lavora
from elenco.motori import MotoreClaude, MotoreRegistrato, impronta
from prove import casella_contabile, casella_impianti
from prove.costruisci import costruisci
from prove.server_finto import Casella, ServerFinto

QUI = Path(__file__).parent
RISULTATI = QUI / "risultati"
OGGI = date(2026, 12, 22)
AVVISO = "Esempio: aziende, persone e mail sono inventate."


class Registra:
    def __init__(self, motore):
        self.motore, self.nome, self.risposte = motore, motore.nome, {}

    def chiedi(self, istruzioni, testo, schema, tipo=None, immagini=()):
        r = self.motore.chiedi(istruzioni, testo, schema, tipo, immagini)
        self.risposte[impronta(tipo, testo, immagini)] = r
        return r


def giro(modo, dati, motore, uscita, foto=False):  # la prima prova e' stata fatta quando le foto non si leggevano
    box = Casella(costruisci(dati.CONVERSAZIONI, dati.NOI))
    prima, inizio = box.impronta(), time.perf_counter()
    with ServerFinto(box) as s:
        c = {"modo": modo, "noi": dati.NOSTRI, "cliente": getattr(dati, "CLIENTI", []), "mese": "2026-11", "avviso": AVVISO, "foto": foto,
             "casella": {"server": "127.0.0.1", "utente": "prova", "cifrata": False, "porta": s.porta}}
        d, _ = lavora(c, OGGI, motore, "prova-locale", uscita)
    return d, {"mail": sum(map(len, box.cartelle.values())), "doppie_scartate": d["doppie"], "secondi": round(time.perf_counter() - inizio, 1),
               "casella_identica": box.impronta() == prima, "comandi": sorted({" ".join(k.split()[:2]) if k.startswith("UID") else k.split()[0] for k in box.comandi})}


def conta_sospesi(d, attesi):
    c = dict(attesi=sum(map(len, attesi.values())), giusti=0, mancati=0, inventati=0, da_controllare=0, giorni_giusti=0, tipo_giusto=0,
             chiuse_attese=sum(not v for v in attesi.values()), chiuse_giuste=0)
    errori = []
    for nome in sorted(set(attesi) | {r["conversazione"][1:].split(".")[0] for r in d["righe"]}):
        righe = [r for r in d["righe"] if r["conversazione"].startswith(f"<{nome}.")]
        aperte, dubbi = [r for r in righe if r["stato"] == "aperto"], [r for r in righe if r["stato"] == "da_controllare"]
        for chi, tipi, date_ok in attesi.get(nome, []):
            r = next((r for r in aperte if r["chi"] == chi), None)
            if r:
                aperte.remove(r)
                c["giusti"] += 1
                c["giorni_giusti"] += str(r["dal"]) in date_ok
                c["tipo_giusto"] += r["tipo"] in tipi
                if str(r["dal"]) not in date_ok or r["tipo"] not in tipi:
                    errori.append([nome, "giusto, ma data o tipo diversi", str(r["dal"]), r["tipo"]])
            elif not dubbi:
                c["mancati"] += 1
                errori.append([nome, "mancato", chi])
        c["inventati"] += len(aperte)
        c["da_controllare"] += len(dubbi)
        errori += [[nome, "inventato", r["chi"], r["argomento"], r["frase"]] for r in aperte]
        errori += [[nome, "da controllare", r["motivo"], r["argomento"], r["frase"]] for r in dubbi]
        c["chiuse_giuste"] += nome in attesi and not attesi[nome] and bool(righe) and all(r["stato"] == "chiuso" for r in righe)
    return {**c, "dettagli": errori}


def conta_documenti(d, attesi):
    """mancato: era arrivato e il programma dice che manca. sbagliato: lo da' per arrivato (o non dovuto) e non e' vero."""
    c = dict(attesi=sum(map(len, attesi.values())), giusti=0, mancati=0, sbagliati=0, mandati_a_controllare=0)
    errori = []
    for k in d["clienti"]:
        for v, giusto in zip(k["voci"], attesi[k["cliente"]], strict=True):
            s = v["stato"]
            if s == giusto or (k["cliente"] == "Libreria Quercia" and giusto == "da_controllare" and s == "manca" and any("scan0009" in x for x in k["da_aprire"])):
                c["giusti"] += 1
                continue
            c["mandati_a_controllare" if s == "da_controllare" else "mancati" if s == "manca" else "sbagliati"] += 1
            errori.append([k["cliente"], v["documento"], f"atteso {giusto}, detto {s}", v["nota"], v["frase"]])
    return {**c, "dettagli": errori}


def main():
    modello = sys.argv[1]
    registro = RISULTATI / "risposte.json"
    nuovo = modello != "registrate"
    if nuovo and registro.exists():
        sys.exit("La prova e' unica ed e' gia' stata fatta: usa 'registrate'.")
    motore = Registra(MotoreClaude(modello)) if nuovo else MotoreRegistrato(registro)
    soluzioni = json.loads((QUI / "soluzioni.json").read_text("utf-8"))
    uscita = RISULTATI / "pagine" if nuovo else Path("uscita/prova")
    with ThreadPoolExecutor(2) as p:
        a = p.submit(giro, "sospesi", casella_impianti, motore, uscita)
        b = p.submit(giro, "documenti", casella_contabile, motore, uscita)
        (ds, ms), (dd, md) = a.result(), b.result()
    esito = {"modello": motore.nome, "sospesi": {**ms, **conta_sospesi(ds, soluzioni["sospesi"])},
             "documenti": {**md, **conta_documenti(dd, soluzioni["documenti"])}}
    testo = json.dumps(esito, ensure_ascii=False, indent=1)
    if nuovo:
        registro.write_text(json.dumps({"modello": motore.nome, "risposte": motore.risposte}, ensure_ascii=False, indent=1), "utf-8")
        (RISULTATI / "esito.json").write_text(testo, "utf-8")
    sys.stdout.buffer.write(testo.encode() + b"\n")


if __name__ == "__main__":
    main()
