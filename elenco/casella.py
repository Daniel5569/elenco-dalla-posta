"""Legge una casella IMAP in SOLA LETTURA.

La cartella si apre con EXAMINE (il server stesso rifiuta le modifiche) e le mail si leggono con BODY.PEEK
(non diventano "gia' lette"). In piu' ogni comando passa da una lista chiusa: quelli che modificano non partono.
"""
import email
import email.policy
import imaplib
import re
from datetime import date, datetime, timedelta, timezone
from email.utils import getaddresses, parsedate_to_datetime

from .mail import Mail, da_messaggio
from .motori import _certificati

PERMESSI = {"CAPABILITY", "LOGIN", "EXAMINE", "LIST", "LOGOUT", "NOOP"}
MESI_IMAP = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
LOCALI = {"localhost", "127.0.0.1", "::1"}


class ComandoVietato(Exception):
    """Il programma ha provato a usare un comando che non e' di sola lettura."""


class _SolaLettura:
    def _command(self, name, *args):
        if name == "UID":
            sotto = str(args[0]).upper()
            testo = " ".join(a.decode() if isinstance(a, bytes) else str(a) for a in args[1:]).upper()
            if sotto == "SEARCH" or (sotto == "FETCH" and not re.search(r"BODY\[|RFC822(?!\.SIZE)", testo)):
                return super()._command(name, *args)
            raise ComandoVietato(f"UID {sotto}")
        if name not in PERMESSI:
            raise ComandoVietato(name)
        return super()._command(name, *args)


class _Cifrata(_SolaLettura, imaplib.IMAP4_SSL):
    pass


class _InChiaro(_SolaLettura, imaplib.IMAP4):
    pass


def _collega(server, porta, tls):
    if tls:
        # Senza questo contesto imaplib cifra ma NON controlla di parlare col server giusto.
        return _Cifrata(server, porta, ssl_context=_certificati(), timeout=60)
    if server not in LOCALI:
        raise ValueError("Senza cifratura si puo' leggere solo un server di prova su questo computer.")
    return _InChiaro(server, porta, timeout=60)


def _fra_virgolette(nome):
    return '"' + nome.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _cartella_inviata(c):
    """La cartella della posta inviata si riconosce dal segno \\Sent, qualunque sia il suo nome."""
    for riga in c.list()[1]:
        testo = (riga or b"").decode("ascii", "replace") if isinstance(riga, bytes) else ""
        m = re.match(r'\(([^)]*)\)\s+(?:"[^"]*"|NIL)\s+(.+)$', testo)
        if m and "\\sent" in m[1].lower():
            return m[2].strip().strip('"')
    return None


def scarica(server, utente, password, giorni, oggi: date, porta=993, tls=True, arrivo="INBOX", inviata=None) -> list[Mail]:
    dal = oggi - timedelta(days=giorni)
    cerca = f"{dal.day:02d}-{MESI_IMAP[dal.month - 1]}-{dal.year}"
    c = _collega(server, porta, tls)
    try:
        c.login(utente, password)
        inviata = inviata or _cartella_inviata(c)
        if not inviata:
            # Senza la posta inviata non si sa a cosa abbiamo gia' risposto: l'elenco sarebbe sbagliato.
            raise ValueError("Non trovo la cartella della posta inviata: scrivi il suo nome nella configurazione.")
        tutte = []
        for cartella in (arrivo, inviata):
            esito, dati = c.select(_fra_virgolette(cartella), readonly=True)
            if esito != "OK":
                raise ValueError(f"Cartella non trovata: {cartella}")
            numeri = c.uid("SEARCH", None, "SINCE", cerca)[1][0].split()
            for i in range(0, len(numeri), 20):
                esito, pezzi = c.uid("FETCH", b",".join(numeri[i:i + 20]).decode(), "(UID INTERNALDATE BODY.PEEK[])")
                arrivate = [p for p in pezzi if isinstance(p, tuple)]
                if esito != "OK" or len(arrivate) != len(numeri[i:i + 20]):
                    raise ValueError("Il server non ha dato tutte le mail chieste: elenco non preparato.")
                tutte += [_mail(p, cartella) for p in arrivate]
        return tutte
    finally:
        try:
            c.logout()
        except (imaplib.IMAP4.error, OSError):
            pass


def _mail(pezzo, cartella):
    t = imaplib.Internaldate2tuple(pezzo[0])
    return da_grezzo(pezzo[1], datetime(*t[:6]) if t else datetime(1970, 1, 1), cartella)


def da_grezzo(grezza: bytes, del_server: datetime, cartella) -> Mail:
    m = email.message_from_bytes(grezza, policy=email.policy.default)
    try:
        quando = parsedate_to_datetime(str(m["Date"]))
    except (TypeError, ValueError):
        quando = del_server  # data mancante o rotta: vale quella del server
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=timezone.utc)
    return da_messaggio(m, quando, cartella)


def indirizzi(valori) -> list[tuple[str, str]]:
    return [(n, i.lower()) for n, i in getaddresses([str(v) for v in valori if v]) if i]
