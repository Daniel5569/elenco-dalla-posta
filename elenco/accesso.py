"""Il permesso OAuth di sola lettura per Microsoft e Google: la persona entra nella pagina del suo servizio, il programma
riceve un permesso e non vede mai la password.

Codice di autorizzazione con PKCE (S256), risposta su un indirizzo di questo computer. Il permesso che dura (refresh token)
si salva cifrato con l'account Windows di chi usa il computer: copiato altrove non si apre.

PROVATO SOLO CON UN SERVIZIO FINTO (prove/servizio_finto.py), mai con Microsoft o Google veri.
"""
import base64
import ctypes
import hashlib
import json
import os
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

LOCALI = {"localhost", "127.0.0.1", "::1"}


class ErroreAccesso(Exception):
    """Non c'e' il permesso di leggere la posta, o il permesso non e' quello giusto."""


# `api`: l'unico posto a cui il programma manda il permesso. `ammessi`: se il servizio ne concede altri, ci si ferma.
SERVIZI = {
    "microsoft": {
        "entra": "https://login.microsoftonline.com/{organizzazione}/oauth2/v2.0/authorize",
        "gettone": "https://login.microsoftonline.com/{organizzazione}/oauth2/v2.0/token",
        "api": "https://graph.microsoft.com/v1.0/me",
        "chiede": "openid profile offline_access https://graph.microsoft.com/Mail.Read",
        "serve": "mail.read",
        "ammessi": {"mail.read", "openid", "profile", "offline_access", "email", "user.read"},
        "ritorno": "localhost", "altro": {},
    },
    "google": {
        "entra": "https://accounts.google.com/o/oauth2/v2/auth",
        "gettone": "https://oauth2.googleapis.com/token",
        "api": "https://gmail.googleapis.com/gmail/v1/users/me",
        "chiede": "https://www.googleapis.com/auth/gmail.readonly",
        "serve": "gmail.readonly",
        "ammessi": {"gmail.readonly"},
        "ritorno": "127.0.0.1", "altro": {"access_type": "offline", "prompt": "consent"},
    },
}


def servizio(k: dict) -> dict:
    """Gli indirizzi del servizio scritto in [casella]. `prova` li sposta su un server finto, solo su questo computer."""
    if k["servizio"] not in SERVIZI:
        raise ErroreAccesso(f"'servizio' deve essere uno di: {', '.join(SERVIZI)}.")
    s = {**SERVIZI[k["servizio"]], "nome": k["servizio"]}
    organizzazione = k.get("organizzazione", "organizations")
    for campo in ("entra", "gettone", "api"):
        s[campo] = s[campo].format(organizzazione=organizzazione)
        if k.get("prova"):
            if urlsplit(k["prova"]).hostname not in LOCALI:
                raise ErroreAccesso("'prova' puo' indicare solo un server su questo computer.")
            s[campo] = k["prova"].rstrip("/") + urlsplit(s[campo]).path
    return s


# --- dove si tiene il permesso

class _Blocco(ctypes.Structure):
    _fields_ = [("n", ctypes.c_uint32), ("p", ctypes.POINTER(ctypes.c_char))]


def _windows(dati: bytes, cifra: bool) -> bytes:
    if os.name != "nt":
        raise ErroreAccesso("Il permesso si conserva solo su Windows, cifrato con l'account di chi usa il computer.")
    ingresso, uscita = _Blocco(len(dati), ctypes.create_string_buffer(dati, len(dati))), _Blocco()
    funzione = ctypes.windll.crypt32.CryptProtectData if cifra else ctypes.windll.crypt32.CryptUnprotectData
    if not funzione(ctypes.byref(ingresso), None, None, None, None, 1, ctypes.byref(uscita)):
        raise ErroreAccesso("Il permesso salvato non si apre con questo account Windows: rifai il collegamento con --collega.")
    try:
        return ctypes.string_at(uscita.p, uscita.n)
    finally:
        ctypes.windll.kernel32.LocalFree(uscita.p)


def file_permesso(k) -> Path:
    base = Path(k.get("permesso") or Path(os.environ.get("LOCALAPPDATA", ".")) / "elenco-dalla-posta")
    chi = hashlib.sha256(f"{k['servizio']}|{k['app']}|{k['utente'].lower()}".encode()).hexdigest()[:16]
    return base / f"permesso-{chi}.bin"


def _salva(k, permesso: dict):
    f = file_permesso(k)
    f.parent.mkdir(parents=True, exist_ok=True)
    nuovo = f.with_suffix(".tmp")
    nuovo.write_bytes(_windows(json.dumps(permesso).encode(), True))
    nuovo.replace(f)  # mai mezzo file: senza permesso si deve rifare il collegamento a mano


# --- il collegamento, una volta sola

def _chiedi_gettone(s, dati) -> dict:
    try:
        r = httpx.post(s["gettone"], data=dati, timeout=60, follow_redirects=False)
        d = r.json()
    except (httpx.HTTPError, ValueError) as e:
        raise ErroreAccesso(f"Il servizio non risponde ({type(e).__name__}).") from e
    if r.status_code != 200 or not d.get("access_token"):
        # Si scrive solo il codice dell'errore: la descrizione puo' contenere dati dell'account.
        raise ErroreAccesso(f"Il servizio ha rifiutato il permesso ({str(d.get('error', r.status_code))[:60]}): rifai il collegamento con --collega.")
    return d


def _controlla_permessi(s, concessi: str):
    dati = {p.rstrip("/").rsplit("/", 1)[-1].lower() for p in (concessi or "").split()}
    if s["serve"] not in dati:
        raise ErroreAccesso("Il permesso di leggere la posta non e' stato dato: nella pagina va lasciata la spunta.")
    if di_troppo := dati - s["ammessi"]:
        raise ErroreAccesso("Il servizio ha dato permessi oltre la sola lettura, mi fermo: " + ", ".join(sorted(di_troppo)))


def _account(s, d) -> str:
    """Chi e' entrato davvero. Microsoft lo scrive nell'id_token, ricevuto direttamente dal servizio; Google lo dice l'API."""
    if s["nome"] == "google":
        r = httpx.get(s["api"] + "/profile", headers={"Authorization": f"Bearer {d['access_token']}"}, timeout=60)
        return str(r.json().get("emailAddress", "")) if r.status_code == 200 else ""
    try:
        corpo = d["id_token"].split(".")[1]
        return str(json.loads(base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4))).get("preferred_username", ""))
    except (KeyError, IndexError, ValueError):
        return ""


class _Ritorno(BaseHTTPRequestHandler):
    def do_GET(self):
        q = {a: b[0] for a, b in parse_qs(urlsplit(self.path).query).items()}
        giusta = secrets.compare_digest(q.get("state", ""), self.server.stato) and ("code" in q or "error" in q)
        if giusta:
            self.server.risposta = q
        self.send_response(200 if giusta else 400)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(("<p>Fatto. Puoi chiudere questa pagina." if giusta else "<p>Richiesta non riconosciuta.").encode())

    def log_message(self, *_):
        pass  # nel registro finirebbe il codice di accesso


def collega(k, apri=webbrowser.open, attesa=300, segreto=None):
    """Apre la pagina del servizio e salva il permesso. `segreto`: Google lo pretende anche per i programmi da computer."""
    s = servizio(k)
    verifica, stato = secrets.token_urlsafe(64), secrets.token_urlsafe(24)
    sfida = base64.urlsafe_b64encode(hashlib.sha256(verifica.encode()).digest()).rstrip(b"=").decode()
    with HTTPServer(("127.0.0.1", 0), _Ritorno) as ascolto:
        ascolto.stato, ascolto.risposta, ascolto.timeout = stato, None, 1
        ritorno = f"http://{s['ritorno']}:{ascolto.server_address[1]}"
        apri(s["entra"] + "?" + urlencode({
            "client_id": k["app"], "response_type": "code", "redirect_uri": ritorno, "scope": s["chiede"], "state": stato,
            "code_challenge": sfida, "code_challenge_method": "S256", "login_hint": k["utente"], **s["altro"]}))
        fine = time.monotonic() + attesa
        while ascolto.risposta is None:
            if time.monotonic() > fine:
                raise ErroreAccesso("Nessuno ha completato l'accesso in tempo.")
            ascolto.handle_request()
    if "error" in ascolto.risposta:
        raise ErroreAccesso(f"Accesso non concesso ({ascolto.risposta['error'][:60]}). Su Microsoft spesso deve approvare l'amministratore.")
    dati = {"grant_type": "authorization_code", "code": ascolto.risposta["code"], "redirect_uri": ritorno,
            "client_id": k["app"], "code_verifier": verifica}
    d = _chiedi_gettone(s, {**dati, "client_secret": segreto} if segreto else dati)
    _controlla_permessi(s, d.get("scope", ""))
    if _account(s, d).lower() != k["utente"].lower():
        raise ErroreAccesso("L'account con cui sei entrato non e' quello scritto nella configurazione.")
    if not d.get("refresh_token"):
        raise ErroreAccesso("Il servizio non ha dato un permesso che dura: togli il programma dalle app collegate e riprova.")
    _salva(k, {"refresh_token": d["refresh_token"]})


def gettone(k, segreto=None) -> str:
    """Un permesso fresco per la lettura di oggi."""
    s, f = servizio(k), file_permesso(k)
    if not f.exists():
        raise ErroreAccesso("Questa casella non e' ancora collegata: lancia una volta il programma con --collega.")
    vecchio = json.loads(_windows(f.read_bytes(), False))["refresh_token"]
    dati = {"grant_type": "refresh_token", "refresh_token": vecchio, "client_id": k["app"], "scope": s["chiede"]}
    d = _chiedi_gettone(s, {**dati, "client_secret": segreto} if segreto else dati)
    _controlla_permessi(s, d.get("scope", ""))
    if d.get("refresh_token", vecchio) != vecchio:  # Microsoft ne da' uno nuovo ogni volta
        _salva(k, {"refresh_token": d["refresh_token"]})
    return d["access_token"]
