"""Cancella pagina, foglio e memoria se l'ultimo elenco riuscito e' piu' vecchio di `cancella_dopo_giorni`.

Succede in due modi: all'inizio di ogni avvio, anche se poi la casella non si apre (password cambiata, permesso tolto), e con
un'attivita' giornaliera di Windows, separata, per quando il programma non viene piu' avviato (--attiva-pulizia).
"""
import hashlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from xml.sax.saxutils import escape

from .memoria import file_memoria


class ErrorePulizia(Exception):
    """Un file non si e' potuto cancellare, o l'attivita' di Windows non si e' potuta creare."""


def pulisci(c, adesso=None) -> list[Path]:
    giorni = c.get("cancella_dopo_giorni", 0)
    risultati = [Path(c.get("uscita", "uscita")) / f"{c['modo']}.{x}" for x in ("html", "xlsx")]
    memoria = file_memoria(c)
    # Conta la data di pagina e foglio. La memoria da sola conta solo se loro non ci sono.
    date = [f.stat().st_mtime for f in risultati if f.exists()] or [f.stat().st_mtime for f in [memoria] if f.exists()]
    if not giorni or not date or (adesso or time.time()) - max(date) <= giorni * 86400:
        return []
    tolti, rimasti = [], []
    for f in [*risultati, memoria]:
        try:
            if f.exists():
                f.unlink()
                tolti.append(f)
        except OSError:
            rimasti.append(f.name)
    if rimasti:
        raise ErrorePulizia(f"Da cancellare ma in uso da un altro programma: {', '.join(rimasti)}. Chiudilo: si riprova al prossimo avvio.")
    return tolti


def nome_attivita(configurazione) -> str:
    return "Elenco dalla posta - pulizia " + hashlib.sha256(str(Path(configurazione).resolve()).lower().encode()).hexdigest()[:8]


def attivita(configurazione, cartella) -> str:
    """Ogni giorno alle 12, o appena il computer si accende, anche a batteria. Con i permessi normali di chi la crea."""
    programma = Path(__file__).resolve().parent.parent / "avvia.py"
    senza_finestra = Path(sys.executable).with_name("pythonw.exe")
    python = senza_finestra if senza_finestra.exists() else Path(sys.executable)
    argomenti = f'"{programma}" "{Path(configurazione).resolve()}" --pulisci'
    return f"""<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
<Triggers><CalendarTrigger><StartBoundary>2026-01-01T12:00:00</StartBoundary><ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger></Triggers>
<Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
<Settings><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><StartWhenAvailable>true</StartWhenAvailable><ExecutionTimeLimit>PT5M</ExecutionTimeLimit></Settings>
<Actions Context="Author"><Exec><Command>{escape(str(python))}</Command><Arguments>{escape(argomenti)}</Arguments><WorkingDirectory>{escape(str(cartella))}</WorkingDirectory></Exec></Actions>
</Task>"""


def attiva(configurazione, cartella) -> str:
    nome = nome_attivita(configurazione)
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "attivita.xml"
        f.write_text(attivita(configurazione, cartella), "utf-16")
        try:
            r = subprocess.run(["schtasks", "/Create", "/TN", nome, "/XML", str(f), "/F"], capture_output=True)
        except OSError as e:
            raise ErrorePulizia("L'attivita' giornaliera si crea solo su Windows.") from e
    if r.returncode:
        raise ErrorePulizia(f"Windows non ha creato l'attivita' (codice {r.returncode}).")
    return nome
