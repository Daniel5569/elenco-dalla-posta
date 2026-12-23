"""Legge il file di configurazione. La password non puo' starci: arriva solo dalla variabile d'ambiente."""
import os
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

from .accesso import LOCALI


class ErroreConfigurazione(Exception):
    pass


def _cerca_segreti(d):
    for k, v in d.items():
        if isinstance(v, dict):
            _cerca_segreti(v)
        elif any(p in k.lower() for p in ("password", "chiave", "token")):
            raise ErroreConfigurazione(f"Togli '{k}' dal file: password e chiavi vanno solo nelle variabili d'ambiente.")


def leggi(file) -> dict:
    c = tomllib.loads(Path(file).read_text("utf-8-sig"))
    _cerca_segreti(c)
    for campo in ("modo", "noi", "casella"):
        if campo not in c:
            raise ErroreConfigurazione(f"Nel file manca '{campo}'.")
    if c["modo"] not in ("sospesi", "documenti"):
        raise ErroreConfigurazione("'modo' deve essere sospesi oppure documenti.")
    if c["modo"] == "documenti" and not c.get("cliente"):
        raise ErroreConfigurazione("Per i documenti serve almeno un [[cliente]].")
    for campo in ("utente", "app") if c["casella"].get("servizio") else ("utente", "server"):
        if not c["casella"].get(campo):
            raise ErroreConfigurazione(f"In [casella] manca '{campo}'.")
    for campo, base in (("ricorda_giorni", 30), ("cancella_dopo_giorni", 15)):
        if type(c.setdefault(campo, base)) is not int or not 0 <= c[campo] <= 365:
            raise ErroreConfigurazione(f"'{campo}' deve essere un numero intero di giorni da 0 (spento) a 365.")
    return c


def casella_vera(c) -> bool:
    """Di prova e' solo una casella che sta su questo computer."""
    k = c["casella"]
    return urlsplit(k.get("prova", "")).hostname not in LOCALI if k.get("servizio") else k["server"] not in LOCALI


def segreto_app():
    """Google da' un "client secret" anche ai programmi da computer. Microsoft, per questi programmi, no."""
    return os.environ.get("POSTA_SEGRETO_APP") or None


def password():
    p = os.environ.get("POSTA_PASSWORD")
    if not p:
        raise ErroreConfigurazione("Manca la variabile d'ambiente POSTA_PASSWORD.")
    return p
