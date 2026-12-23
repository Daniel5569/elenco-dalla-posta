"""Un piccolo server IMAP in locale, con caselle in memoria. Le modifiche (STORE, EXPUNGE, FETCH senza PEEK dopo SELECT)
funzionano davvero: cosi' "la casella e' rimasta identica" vuol dire qualcosa. Registra ogni comando ricevuto."""
import hashlib
import json
import re
import socketserver
import threading
from datetime import datetime


class Casella:
    def __init__(self, cartelle):
        """cartelle: {nome: [(bytes, datetime)]}. La cartella "Posta inviata" porta il segno \\Sent."""
        self.cartelle = {n: [{"uid": i, "flags": set() if n == "INBOX" and i % 3 == 0 else {"\\Seen"}, "data": q, "raw": r}
                             for i, (r, q) in enumerate(v, 1)] for n, v in cartelle.items()}
        self.comandi = []

    def impronta(self):
        dati = {n: [[m["uid"], sorted(m["flags"]), str(m["data"]), hashlib.sha256(m["raw"]).hexdigest()] for m in v]
                for n, v in self.cartelle.items()}
        return hashlib.sha256(json.dumps(dati, sort_keys=True).encode()).hexdigest()


def _numeri(s, mail):
    scelti = set()
    for p in s.split(","):
        a, _, b = p.partition(":")
        fine = max([m["uid"] for m in mail], default=0)
        a, b = int(a), (fine if b == "*" else int(b)) if b else int(a)
        scelti |= set(range(a, b + 1))
    return [m for m in mail if m["uid"] in scelti]


class _Voce(socketserver.StreamRequestHandler):
    def di(self, s):
        self.wfile.write(s if isinstance(s, bytes) else (s + "\r\n").encode())

    def handle(self):
        box, aperta, sola = self.server.casella, None, True
        self.di("* OK server finto pronto")
        while riga := self.rfile.readline():
            tag, _, resto = riga.decode().strip().partition(" ")
            comando = resto.split(" ")[0].upper()
            arg = resto[len(comando) + 1:]
            if comando == "UID":
                sotto, _, arg = arg.partition(" ")
                comando = "UID " + sotto.upper()
            box.comandi.append("LOGIN" if comando == "LOGIN" else f"{comando} {arg}".strip())
            if comando == "CAPABILITY":
                self.di("* CAPABILITY IMAP4rev1")
            elif comando == "LOGIN":
                if arg.split(" ")[-1].strip('"') != self.server.password:
                    self.di(f"{tag} NO accesso negato")
                    continue
            elif comando == "LIST":
                for n in box.cartelle:
                    self.di(f'* LIST ({chr(92)}HasNoChildren{" " + chr(92) + "Sent" if "nviata" in n else ""}) "/" "{n}"')
            elif comando in ("SELECT", "EXAMINE"):
                nome = arg.strip('"')
                if nome not in box.cartelle:
                    self.di(f"{tag} NO non esiste")
                    continue
                aperta, sola = box.cartelle[nome], comando == "EXAMINE"
                self.di(f"* {len(aperta)} EXISTS")
                self.di(f"{tag} OK [{'READ-ONLY' if sola else 'READ-WRITE'}] fatto")
                continue
            elif comando == "UID SEARCH":
                m = re.search(r"SINCE (\S+)", arg)
                dal = datetime.strptime(m[1], "%d-%b-%Y").date() if m else None
                self.di("* SEARCH " + " ".join(str(x["uid"]) for x in aperta if not dal or x["data"].date() >= dal))
            elif comando == "UID FETCH":
                numeri, _, cosa = arg.partition(" ")
                for x in _numeri(numeri, aperta):
                    if "BODY[" in cosa.upper() and not sola:
                        x["flags"].add("\\Seen")
                    testa = f'* {aperta.index(x) + 1} FETCH (UID {x["uid"]} INTERNALDATE "{x["data"]:%d-%b-%Y %H:%M:%S +0100}" BODY[] {{{len(x["raw"])}}}\r\n'
                    self.di(testa.encode() + x["raw"] + b")\r\n")
            elif comando in ("UID STORE", "EXPUNGE", "CLOSE"):
                if sola:
                    self.di(f"{tag} NO cartella aperta in sola lettura")
                    continue
                if comando == "UID STORE":
                    for x in _numeri(arg.split(" ")[0], aperta):
                        x["flags"] |= set(re.findall(r"\\\w+", arg))
                else:
                    aperta[:] = [x for x in aperta if "\\Deleted" not in x["flags"]]
            elif comando == "LOGOUT":
                self.di("* BYE ciao")
                self.di(f"{tag} OK fatto")
                return
            elif comando != "NOOP":
                self.di(f"{tag} BAD comando sconosciuto")
                continue
            self.di(f"{tag} OK fatto")


class ServerFinto(socketserver.ThreadingTCPServer):
    allow_reuse_address = daemon_threads = True

    def __init__(self, casella, password="prova-locale"):
        super().__init__(("127.0.0.1", 0), _Voce)
        self.casella, self.password, self.porta = casella, password, self.server_address[1]

    def __enter__(self):
        threading.Thread(target=self.serve_forever, args=(0.01,), daemon=True).start()
        return self

    def __exit__(self, *_):
        self.shutdown()
        self.server_close()
