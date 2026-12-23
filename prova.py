"""Prova subito, senza chiavi e senza posta vera: due caselle inventate da 60 mail su un server finto in questo computer.

Il programma le legge davvero; le risposte del modello sono quelle registrate il 22/12/2026. Poi apre le due pagine.
  python prova.py            prepara gli elenchi in uscita/prova e apre le pagine
  python prova.py --chiuso   uguale, senza aprire il browser
"""
import sys
import webbrowser
from pathlib import Path

from elenco.motori import MotoreRegistrato
from prove import casella_contabile, casella_impianti
from prove.prova import RISULTATI, giro

USCITA = Path(__file__).parent / "uscita" / "prova"


def main():
    motore = MotoreRegistrato(RISULTATI / "risposte.json")
    for modo, dati in (("sospesi", casella_impianti), ("documenti", casella_contabile)):
        _, misure = giro(modo, dati, motore, USCITA)
        pagina = USCITA / f"{modo}.html"
        print(f"{modo}: {misure['mail']} mail lette, casella identica prima e dopo: {'si' if misure['casella_identica'] else 'NO'} -> {pagina}")
        if "--chiuso" not in sys.argv:
            webbrowser.open(pagina.resolve().as_uri())


if __name__ == "__main__":
    main()
