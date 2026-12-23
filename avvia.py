"""Legge la posta e scrive la pagina e il foglio. Non spedisce niente.

  python avvia.py configurazione.toml --collega              una volta sola, per Microsoft e Google: apre la pagina di accesso
  python avvia.py configurazione.toml [--oggi 2026-12-22]    l'elenco di oggi
  python avvia.py configurazione.toml --pulisci              cancella pagina e foglio se sono vecchi, senza leggere la posta
  python avvia.py configurazione.toml --attiva-pulizia       una volta sola: Windows fa --pulisci ogni giorno
"""
import argparse
import os
import sys
from datetime import date
from pathlib import Path

from elenco import accesso, casella, casella_api, configura, documenti, memoria, pulizia, sospesi, uscita
from elenco.mail import senza_doppioni
from elenco.motori import crea_motore


def mese_scorso(oggi):
    return (oggi.year - 1, 12) if oggi.month == 1 else (oggi.year, oggi.month - 1)


def scarica(c, oggi, password=None):
    k = c["casella"]
    if k.get("servizio"):
        return casella_api.scarica(k, accesso.gettone(k, configura.segreto_app()), c.get("giorni", 60), oggi)
    return casella.scarica(k["server"], k["utente"], password or configura.password(), c.get("giorni", 60), oggi, k.get("porta", 993),
                           k.get("cifrata", True), k.get("arrivo", "INBOX"), k.get("inviata"))


def lavora(c, oggi, motore, password, cartella):
    if getattr(motore, "solo_prove", False) and configura.casella_vera(c):
        raise configura.ErroreConfigurazione("MOTORE=claude serve solo per le prove su una casella finta: per una vera usa MOTORE=api.")
    ricordo = None
    if c.get("ricorda_giorni"):
        if os.name == "nt":
            ricordo = memoria.Memoria(memoria.file_memoria(c), c["ricorda_giorni"], oggi)
        else:
            print("Senza Windows non si puo' cifrare la memoria: le mail si rileggono tutte.", file=sys.stderr)
    mail = scarica(c, oggi, password)
    mail, doppie = senza_doppioni(mail)
    if c["modo"] == "sospesi":
        d = sospesi.prepara(motore, mail, c["noi"], oggi, c.get("link"), ricordo=ricordo)
    else:
        anno, mese = map(int, c["mese"].split("-")) if c.get("mese") else mese_scorso(oggi)
        d = documenti.prepara(motore, mail, c["noi"], c["cliente"], anno, mese, leggi_le_foto=c.get("foto", True), ricordo=ricordo)
    if ricordo:
        ricordo.salva()
    d["lette"], d["doppie"], d["gia_lette"] = len(mail), doppie, ricordo.usate if ricordo else 0
    return d, uscita.scrivi(c["modo"], d, oggi, Path(cartella), c.get("avviso", ""))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("configurazione")
    p.add_argument("--oggi", type=date.fromisoformat, default=date.today())
    p.add_argument("--collega", action="store_true")
    p.add_argument("--pulisci", action="store_true")
    p.add_argument("--attiva-pulizia", action="store_true")
    a = p.parse_args()
    try:
        c = configura.leggi(a.configurazione)
        if a.collega:
            if not c["casella"].get("servizio"):
                raise configura.ErroreConfigurazione("--collega serve solo con servizio = microsoft oppure google.")
            accesso.collega(c["casella"], segreto=configura.segreto_app())
            print("Casella collegata in sola lettura. Da adesso basta lanciare il programma senza --collega.")
            return
        if a.attiva_pulizia:
            if not c["cancella_dopo_giorni"]:
                raise configura.ErroreConfigurazione("cancella_dopo_giorni e' 0: la cancellazione e' spenta.")
            nome = pulizia.attiva(a.configurazione, Path.cwd())
            print(f"Ogni giorno Windows controlla e cancella dopo {c['cancella_dopo_giorni']} giorni senza un elenco nuovo.",
                  f'Per toglierla: schtasks /Delete /TN "{nome}"', sep="\n")
            return
        try:  # anche se poi la casella non si apre: e' proprio il caso in cui nessuno cancella
            tolti = pulizia.pulisci(c)
        except pulizia.ErrorePulizia as e:
            if a.pulisci:
                raise
            print(e, file=sys.stderr)
        else:
            if tolti or a.pulisci:
                print("Cancellati perche' vecchi:" if tolti else "Niente da cancellare.", *(f.name for f in tolti))
        if a.pulisci:
            return
        d, file = lavora(c, a.oggi, crea_motore(), None, c.get("uscita", "uscita"))
    except Exception as e:  # la mattina deve essere chiaro che l'elenco di oggi NON e' stato fatto
        cosa = "Casella NON collegata" if a.collega else "Pulizia NON riuscita" if a.pulisci or a.attiva_pulizia else "Elenco NON preparato"
        sys.exit(f"{cosa}: {type(e).__name__}: {e}")
    print(f"Lette {d['lette']} mail ({d['doppie']} doppie scartate). {d['gia_lette']} conversazioni o clienti non cambiati, non rimandati al modello.", *file, sep="\n")


if __name__ == "__main__":
    main()
