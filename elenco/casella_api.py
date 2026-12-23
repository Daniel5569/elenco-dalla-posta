"""Legge una casella Microsoft 365 / Outlook.com (Microsoft Graph) o Gmail (Gmail API) in SOLA LETTURA.

Parte solo GET, solo verso l'indirizzo del servizio. In piu' il permesso stesso non consente di modificare: Mail.Read e
gmail.readonly. Via IMAP con OAuth i permessi di sola lettura non esistono, per questo qui si usano le API.

PROVATO SOLO CON UN SERVIZIO FINTO, mai con Microsoft o Google veri.
"""
import base64
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote, urlsplit

import httpx

from .accesso import servizio
from .casella import ComandoVietato, da_grezzo

DA_RIPROVARE = {429, 500, 502, 503, 504}
MASSIMO_PAGINE = 1000


class _SoloGet(httpx.Client):
    """Un client che manda il permesso solo al servizio e non sa fare altro che leggere."""

    def __init__(self, api, permesso, dormi=time.sleep):
        super().__init__(timeout=60, follow_redirects=False, trust_env=False)
        self.api, self._permesso, self.dormi = api.rstrip("/"), permesso, dormi

    def send(self, request, **k):
        qui, la = urlsplit(self.api), urlsplit(str(request.url))
        if request.method != "GET":
            raise ComandoVietato(request.method)
        if (la.scheme, la.netloc) != (qui.scheme, qui.netloc) or not la.path.startswith(qui.path + "/") or ".." in la.path:
            raise ComandoVietato(f"indirizzo fuori dal servizio: {la.netloc}")
        request.headers["Authorization"] = f"Bearer {self._permesso}"
        return super().send(request, **k)

    def leggi(self, url, **parametri):
        for giro in range(6):
            r = self.get(url if url.startswith("http") else self.api + url, params=parametri or None)
            troppe = r.status_code == 403 and "ratelimit" in r.text.lower().replace(" ", "")  # Gmail risponde cosi' quando si va troppo veloci
            if r.status_code == 200:
                return r
            if r.status_code not in DA_RIPROVARE and not troppe:
                break
            dopo = r.headers.get("retry-after", "")
            if giro < 5:
                self.dormi(min(int(dopo), 120) if dopo.isdigit() else 2 ** (giro + 1))
        raise ValueError(f"Il servizio di posta ha risposto {r.status_code}: elenco non preparato.")


def _microsoft(c, cartella, dal):
    url, parametri = f"/mailFolders/{quote(cartella, safe='')}/messages", {
        "$select": "id,receivedDateTime", "$top": "100", "$filter": f"receivedDateTime ge {dal:%Y-%m-%dT%H:%M:%SZ}"}
    for _ in range(MASSIMO_PAGINE):
        d = c.leggi(url, **parametri).json()
        for m in d["value"]:
            yield c.leggi(f"/messages/{quote(m['id'], safe='')}/$value").content, datetime.fromisoformat(m["receivedDateTime"])
        if not (url := d.get("@odata.nextLink")):
            return
        parametri = {}  # il collegamento alla pagina dopo contiene gia' tutto
    raise ValueError("Troppe mail: riduci i giorni.")


def _google(c, cartella, dal):
    parametri = {"labelIds": cartella, "q": f"after:{int(dal.timestamp())}", "maxResults": "500"}
    for _ in range(MASSIMO_PAGINE):
        d = c.leggi("/messages", **parametri).json()
        for m in d.get("messages", []):
            x = c.leggi(f"/messages/{quote(m['id'], safe='')}", format="raw").json()
            yield (base64.urlsafe_b64decode(x["raw"] + "=" * (-len(x["raw"]) % 4)),
                   datetime.fromtimestamp(int(x["internalDate"]) / 1000, timezone.utc))
        if not d.get("nextPageToken"):
            return
        parametri["pageToken"] = d["nextPageToken"]
    raise ValueError("Troppe mail: riduci i giorni.")


LETTORI = {"microsoft": (_microsoft, "inbox", "sentitems"), "google": (_google, "INBOX", "SENT")}


def scarica(k, permesso, giorni, oggi: date, dormi=time.sleep):
    s = servizio(k)
    lettore, arrivo, inviata = LETTORI[k["servizio"]]
    dal = datetime(oggi.year, oggi.month, oggi.day, tzinfo=timezone.utc) - timedelta(days=giorni)
    with _SoloGet(s["api"], permesso, dormi) as c:
        return [da_grezzo(grezza, quando, cartella) for cartella in (k.get("arrivo", arrivo), k.get("inviata", inviata))
                for grezza, quando in lettore(c, cartella, dal)]
