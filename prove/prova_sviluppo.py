import sys
from datetime import date

from avvia import lavora
from elenco.motori import MotoreClaude
from prove.costruisci import costruisci
from prove.server_finto import Casella, ServerFinto
from prove.sviluppo import ATTESI_DOCUMENTI, ATTESI_SOSPESI, CLIENTI, DOCUMENTI, NOI, SOSPESI

for modo, conv in (("sospesi", SOSPESI), ("documenti", DOCUMENTI)):
    with ServerFinto(Casella(costruisci(conv, NOI))) as s:
        c = {"modo": modo, "noi": ["@collina.example"], "cliente": CLIENTI, "casella": {"server": "127.0.0.1", "utente": "x", "cifrata": False, "porta": s.porta}}
        d, _ = lavora(c, date(2026, 12, 22), MotoreClaude(sys.argv[1] if len(sys.argv) > 1 else "haiku"), "prova-locale", "uscita/sviluppo")
    for r in d.get("righe", []):
        print(r["conversazione"][1:3], r["stato"], r["chi"], r["tipo"], r["dal"], "|", r["argomento"], "|", r["frase"], "|", r["motivo"], "| atteso", ATTESI_SOSPESI[r["conversazione"][1:3]])
    for k in d.get("clienti", []):
        for v, a in zip(k["voci"], ATTESI_DOCUMENTI[k["cliente"]]):
            print(k["cliente"], v, "| atteso", a)
