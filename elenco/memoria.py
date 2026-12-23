"""Che cosa il modello ha gia' detto delle conversazioni che non sono cambiate, per non rimandargliele ogni mattina.

E' un dato personale, quindi il minimo: per ogni conversazione un'impronta (che non si puo' rileggere), il giorno della
lettura e quello che finisce comunque nella pagina: argomento, frase citata, a chi tocca, documento trovato. Niente testo
delle mail, indirizzi o trascrizioni delle foto. Il file e' cifrato con l'account Windows, come il permesso di accesso.

Sparisce da solo: una conversazione cambiata, chiusa fuori dal periodo o tolta dalla casella se ne va al giro dopo; tutte le
altre dopo `ricorda_giorni` dalla lettura, e allora si rileggono. Se il programma non gira piu' ci pensa pulizia.py.
"""
import hashlib
import json
import os
from datetime import date
from pathlib import Path

from .accesso import ErroreAccesso, _windows

# Cambia a ogni modifica del programma: le risposte lette con le regole di prima non si riusano.
PROGRAMMA = hashlib.sha256(b"".join(f.read_bytes() for f in sorted(Path(__file__).parent.glob("*.py")))).hexdigest()


def file_memoria(c) -> Path:
    k = c["casella"]
    base = Path(c.get("memoria") or Path(os.environ.get("LOCALAPPDATA", ".")) / "elenco-dalla-posta")
    chi = json.dumps([c["modo"], k.get("servizio") or k["server"], k["utente"].lower(), str(Path(c.get("uscita", "uscita")).resolve())])
    return base / f"memoria-{hashlib.sha256(chi.encode()).hexdigest()[:16]}.bin"


def apri(file: Path) -> dict:
    return json.loads(_windows(file.read_bytes(), False))


class Memoria:
    def __init__(self, file: Path, giorni: int, oggi: date):
        self.file, self.oggi, self.usate, self.nuove = file, oggi, 0, {}
        try:
            self.vecchie = {k: v for k, v in apri(file).items() if 0 <= (oggi - date.fromisoformat(v["letta"])).days <= giorni}
        except (OSError, ErroreAccesso, ValueError, TypeError, KeyError, AttributeError):
            self.vecchie = {}  # non c'e', e' rovinata o e' di un altro account: si rilegge tutto

    def chiave(self, motore, *cose) -> str:
        return hashlib.sha256(json.dumps([PROGRAMMA, motore.nome, getattr(motore, "url", ""), *cose], ensure_ascii=False).encode()).hexdigest()

    def cerca(self, chiave):
        if v := self.vecchie.get(chiave):
            self.nuove[chiave] = v
            self.usate += 1
            return v["risposta"]

    def tieni(self, chiave, risposta: dict):
        self.nuove[chiave] = {"letta": self.oggi.isoformat(), "risposta": risposta}

    def salva(self):
        """Restano solo le conversazioni viste in questo giro."""
        if not self.nuove:
            self.file.unlink(missing_ok=True)
            return
        self.file.parent.mkdir(parents=True, exist_ok=True)
        nuovo = self.file.with_suffix(".tmp")
        nuovo.write_bytes(_windows(json.dumps(self.nuove, ensure_ascii=False).encode(), True))
        nuovo.replace(self.file)
