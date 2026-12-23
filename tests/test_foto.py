import io
import json
from datetime import datetime
from email.message import EmailMessage

import pytest
from PIL import Image

from elenco import documenti
from elenco.casella import da_grezzo
from elenco.mail import Allegato
from elenco.motori import impronta
from tests.test_elenco import CLI, NOSTRI, mail

DOC = "Estratto conto bancario"


def jpg(lato=300):
    import random
    im = Image.frombytes("L", (lato, lato), random.Random(1).randbytes(lato * lato))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=95)
    return b.getvalue()


class Due:
    """Un modello finto: `trascritto` e' la prima lettura, `seconda` la seconda, `voce` quello che dice sulle mail."""
    nome = "finto"

    def __init__(self, trascritto, seconda, voce=None):
        self.trascritto, self.seconda, self.voce, self.tipi = trascritto, seconda, voce or {}, []

    def chiedi(self, istruzioni, testo, schema, tipo=None, immagini=()):
        self.tipi.append((tipo, len(immagini)))
        if tipo == "foto-trascrivi":
            return self.trascritto
        if tipo == "foto-documento":
            return json.dumps(self.seconda)
        return json.dumps({"voci": [{"documento": DOC, "stato": "arrivato", "messaggio": 1, "allegato": "IMG.jpg", "frase": "Estratto conto corrente",
                                     "periodo": None, **self.voce}]})


NOVEMBRE = "BANCA DEL LAGO\nEstratto conto corrente\nPeriodo dal 01/11/2026 al 30/11/2026"


def leggi(trascritto=NOVEMBRE, documento=DOC, date=("dal 01/11/2026 al 30/11/2026",), dati=None, voce=None, testo="ecco", **k):
    motore = Due(trascritto, {"documento": documento, "date": list(date)}, voce)
    a = Allegato("IMG.jpg", "", "x", dati or jpg(), "non letta")
    d = documenti.leggi_cliente(motore, CLI, [mail(testo=testo, allegati=[a])], NOSTRI, set(), 2026, 11, **k)
    return d["voci"][0]["stato"], d["voci"][0]["nota"], motore.tipi, d


def test_le_due_letture_coincidono():
    stato, _, tipi, _ = leggi()
    assert stato == "arrivato" and tipi[:2] == [("foto-trascrivi", 1), ("foto-documento", 1)]


@pytest.mark.parametrize("k, nota", [
    (dict(documento="altro"), "stesso documento"), (dict(date=["dal 01/10/2026 al 31/10/2026"]), "stessa data"),
    (dict(date=[]), "non si legge"), (dict(trascritto=NOVEMBRE.replace("/11/", "/10/")), "stessa data"),
    (dict(documento=None), "va aperta"), (dict(trascritto="[?] [?]"), "va aperta"), (dict(dati=b"\xff\xd8\xffrotta"), "va aperta")])
def test_se_non_coincidono_decide_una_persona(k, nota):
    # la frase sta anche nella mail, cosi' il dubbio viene solo dalla foto
    stato, perche, _, _ = leggi(testo="Estratto conto corrente di novembre 2026", voce={"periodo": "novembre 2026"}, **k)
    assert stato == "da_controllare" and nota in perche


def test_ottobre_in_foto_batte_novembre_nella_mail():
    stato, nota, _, _ = leggi(NOVEMBRE.replace("01/11", "01/10").replace("30/11", "31/10"), date=["dal 01/10/2026 al 31/10/2026"],
                              testo="Estratto conto corrente di novembre", voce={"periodo": "novembre"})
    assert stato == "manca" and "ottobre" in nota


def test_la_prima_non_lo_vede_la_seconda_si():
    assert leggi(voce={"stato": "non_arrivato", "frase": None})[0] == "da_controllare"
    assert leggi(voce={"stato": "non_arrivato", "frase": None}, documento="altro")[0] == "manca"


def test_la_penna_non_conferma_una_data_stampata():
    assert leggi("BANCA DEL LAGO\nEstratto conto corrente\n[a mano: 30/11/2026]", date=["30/11/2026"])[0] == "da_controllare"


def test_foto_spente_non_partono():
    stato, _, tipi, _ = leggi(testo="Estratto conto corrente", leggi_le_foto=False)
    assert stato == "arrivato" and all(n == 0 for _, n in tipi)


def test_date_degli_scontrini():
    assert documenti.mesi_nel_testo("14/11/26 06:50", 2026) == {(2026, 11)} == documenti.mesi_nel_testo("14 nov 2026", 2026)
    assert not documenti.mesi_nel_testo("IBAN 11.12.13.14, tel 06/12/34/56", 2026)


def test_foto_dentro_il_testo_si_vede_il_logo_no():
    m = EmailMessage()
    m["From"], m["Date"] = "a@b.example", "Tue, 01 Dec 2026 09:00:00 +0100"
    m.set_content("ecco")
    m.add_alternative("<img src=cid:uno><img src=cid:due>", subtype="html")
    corpo = m.get_payload()[1]
    corpo.add_related(jpg(300), "image", "jpeg", cid="<uno>", filename="IMG_1.jpg", disposition="inline")
    corpo.add_related(jpg(40), "image", "jpeg", cid="<due>", filename="logo.jpg", disposition="inline")
    letta = da_grezzo(m.as_bytes(), datetime(2026, 12, 1), "INBOX")
    assert [(a.nome, a.foto) for a in letta.allegati] == [("IMG_1.jpg", "non letta")]


def test_foto_diverse_hanno_impronte_diverse():
    assert impronta("t", "x", [b"1"]) != impronta("t", "x", [b"2"]) and impronta("t", "x") == impronta("t", "x", ())


def test_piu_scontrini_in_una_foto():
    tre = "Estratto conto corrente\n05-11-2026 07:58\n17-11-2026 18:20\n27-11-2026 11:12"
    date = ["05-11-2026", "17-11-2026"]
    assert leggi(tre, date=date, voce={"periodo": "05-11-2026, 17-11-2026, 27-11-2026"})[0] == "arrivato"
    assert leggi(tre, date=date, voce={"periodo": "05-11-2026, 18-11-2026"})[0] == "da_controllare"  # una non esiste
