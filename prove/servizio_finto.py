"""Un finto Microsoft e un finto Google in locale: accesso OAuth con PKCE, e la posta di una Casella letta con le stesse
richieste di Microsoft Graph e Gmail API. Scritto leggendo la documentazione: dove quella vera si comporta diversamente
da come c'e' scritto, questo server non se ne accorge. Registra ogni richiesta."""
import base64
import hashlib
import json
import secrets
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlencode, urlsplit

import httpx

CARTELLE = {"inbox": "INBOX", "INBOX": "INBOX", "sentitems": "Posta inviata", "SENT": "Posta inviata"}
A_PAGINA = 7  # poche mail per pagina, cosi' le pagine successive si provano davvero


class _Voce(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def di(self, stato, corpo=b"", **testate):
        dati = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()
        self.send_response(stato)
        for a, b in {"Content-Length": str(len(dati)), **testate}.items():
            self.send_header(a.replace("_", "-"), b)
        self.end_headers()
        self.wfile.write(dati)

    def do_GET(self):
        s, u = self.server, urlsplit(self.path)
        q = {a: b[0] for a, b in parse_qs(u.query).items()}
        s.richieste.append(("GET", u.path))
        if u.path.endswith(("/authorize", "/auth")):
            if q["code_challenge_method"] != "S256" or q["client_id"] != "app-finta":
                return self.di(400)
            if s.rifiuta:
                return self.di(302, Location=q["redirect_uri"] + "?" + urlencode({"error": "consent_required", "state": q["state"]}))
            codice = secrets.token_urlsafe(8)
            s.codici[codice] = q
            return self.di(302, Location=q["redirect_uri"] + "?" + urlencode({"code": codice, "state": q["state"]}))
        if self.headers.get("Authorization") != f"Bearer {s.permesso}":
            return self.di(401)
        if s.occupato:
            s.occupato -= 1
            return self.di(429, Retry_After="3")
        if u.path == "/gmail/v1/users/me/profile":
            return self.di(200, {"emailAddress": s.account})
        pezzi = [unquote(p) for p in u.path.split("/")]
        if u.path.startswith("/v1.0/me/mailFolders/") and pezzi[-1] == "messages":
            dal = datetime.fromisoformat(q["$filter"].removeprefix("receivedDateTime ge "))
            trovate, inizio = self.cerca(pezzi[-2], dal), int(q.get("$skip", 0))
            fine = {"@odata.nextLink": f"http://{self.headers['Host']}{u.path}?" + urlencode({**q, "$skip": inizio + A_PAGINA})}
            return self.di(200, {"value": [{"id": i, "receivedDateTime": f"{m['data'].astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"}
                                           for i, m in trovate[inizio:inizio + A_PAGINA]], **(fine if len(trovate) > inizio + A_PAGINA else {})})
        if u.path.startswith("/v1.0/me/messages/") and pezzi[-1] == "$value":
            return self.di(200, self.una(pezzi[-2])["raw"])
        if u.path == "/gmail/v1/users/me/messages":
            dal = datetime.fromtimestamp(int(q["q"].removeprefix("after:")), timezone.utc)
            trovate, inizio = self.cerca(q["labelIds"], dal), int(q.get("pageToken", 0))
            if not trovate:
                return self.di(200, {"resultSizeEstimate": 0})
            return self.di(200, {"messages": [{"id": i, "threadId": i} for i, _ in trovate[inizio:inizio + A_PAGINA]],
                                 **({"nextPageToken": str(inizio + A_PAGINA)} if len(trovate) > inizio + A_PAGINA else {})})
        if u.path.startswith("/gmail/v1/users/me/messages/") and q.get("format") == "raw":
            m = self.una(pezzi[-1])
            return self.di(200, {"id": pezzi[-1], "raw": base64.urlsafe_b64encode(m["raw"]).rstrip(b"=").decode(),
                                 "internalDate": str(int(m["data"].timestamp() * 1000))})
        self.di(404)

    def cerca(self, cartella, dal):
        nome = CARTELLE[cartella]
        return [(f"{nome}/{m['uid']}=", m) for m in self.server.casella.cartelle[nome] if m["data"] >= dal]

    def una(self, codice):
        nome, _, uid = codice.rstrip("=").rpartition("/")
        return next(m for m in self.server.casella.cartelle[nome] if m["uid"] == int(uid))

    def do_POST(self):
        s, u = self.server, urlsplit(self.path)
        q = {a: b[0] for a, b in parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).items()}
        s.richieste.append(("POST", u.path))
        if not u.path.endswith("/token"):
            return self.di(405)
        if q["grant_type"] == "authorization_code":
            chiesto = s.codici.pop(q["code"], None)  # ogni codice vale una volta
            sfida = base64.urlsafe_b64encode(hashlib.sha256(q["code_verifier"].encode()).digest()).rstrip(b"=").decode()
            if not chiesto or chiesto["code_challenge"] != sfida or chiesto["redirect_uri"] != q["redirect_uri"]:
                return self.di(400, {"error": "invalid_grant"})
        elif q["refresh_token"] != s.lungo:
            return self.di(400, {"error": "invalid_grant"})
        s.permesso, s.lungo = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
        chi = base64.urlsafe_b64encode(json.dumps({"preferred_username": s.account}).encode()).rstrip(b"=").decode()
        self.di(200, {"access_token": s.permesso, "refresh_token": s.lungo, "token_type": "Bearer", "expires_in": 3599,
                      "scope": s.concessi or q.get("scope") or chiesto["scope"], "id_token": f"x.{chi}.x"})


class ServizioFinto(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, casella, account="elenco@collina.example"):
        super().__init__(("127.0.0.1", 0), _Voce)
        self.casella, self.account, self.richieste, self.codici = casella, account, [], {}
        self.permesso = self.lungo = secrets.token_urlsafe(16)
        self.concessi, self.rifiuta, self.occupato = None, False, 0
        self.url = f"http://127.0.0.1:{self.server_address[1]}"

    def __enter__(self):
        threading.Thread(target=self.serve_forever, args=(0.01,), daemon=True).start()
        return self

    def __exit__(self, *_):
        self.shutdown()
        self.server_close()


def persona(url):
    """Fa la parte di chi clicca "Accetto" nel browser."""
    threading.Thread(target=lambda: httpx.get(url, follow_redirects=True), daemon=True).start()
