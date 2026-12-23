import json
from datetime import date, datetime

import openpyxl
import pytest

from avvia import lavora
from elenco import casella, configura, documenti, sospesi, uscita
from elenco.mail import Allegato, Mail, senza_doppioni, solo_nuovo
from elenco.verifica import contiene, numeri_inventati, trova
from prove.costruisci import costruisci
from prove.server_finto import Casella, ServerFinto
from prove.sviluppo import DOCUMENTI, NOI, SOSPESI

OGGI, NOSTRI = date(2026, 12, 22), ["@collina.example"]


class Finto:
    nome = "finto"

    def __init__(self, risposta):
        self.risposta, self.visti = risposta, []

    def chiedi(self, istruzioni, testo, schema, tipo=None, immagini=()):
        self.visti.append(testo)
        r = self.risposta(testo) if callable(self.risposta) else self.risposta
        return r if isinstance(r, str) else json.dumps(r)


@pytest.fixture
def box():
    return Casella(costruisci(SOSPESI, NOI))


def scarica(server):
    return casella.scarica("127.0.0.1", "x", "prova-locale", 60, OGGI, server.porta, tls=False)


def mail(da="c@fuori.example", giorno=1, testo="ciao a tutti", **k):
    base = dict(id=f"<{da}{giorno}{testo}>", riferimenti=[], quando=datetime(2026, 12, giorno, 9), da_nome="", da=da,
                a=["info@collina.example"], oggetto="Prova", testo=testo)
    return Mail(**{**base, **k})


# --- sola lettura

def test_la_casella_resta_identica(box):
    prima = box.impronta()
    with ServerFinto(box) as s:
        lette = scarica(s)
    assert len(lette) == sum(map(len, box.cartelle.values())) and box.impronta() == prima
    assert {c.split()[0] for c in box.comandi} <= {"CAPABILITY", "LOGIN", "LIST", "EXAMINE", "UID", "LOGOUT"}


def test_controprova_chi_legge_male_cambia_la_casella(box):
    import imaplib
    prima = box.impronta()
    with ServerFinto(box) as s:
        c = imaplib.IMAP4("127.0.0.1", s.porta)
        c.login("x", "prova-locale")
        c.select("INBOX")
        c.uid("FETCH", "1:*", "(BODY[])")
        c.logout()
    assert box.impronta() != prima


@pytest.mark.parametrize("prova", [
    lambda c: c.select("INBOX"), lambda c: c.uid("STORE", "1", "+FLAGS", "\\Deleted"), lambda c: c.expunge(),
    lambda c: c.uid("COPY", "1", "Altro"), lambda c: c.uid("MOVE", "1", "Altro"), lambda c: c.append("INBOX", None, None, b"x"),
    lambda c: c.uid("FETCH", "1", "(BODY[])"), lambda c: c.uid("FETCH", "1", "(RFC822)"), lambda c: c.delete("INBOX"),
    lambda c: c.create("X"), lambda c: c.rename("A", "B"), lambda c: c.store("1", "+FLAGS", "\\Seen"), lambda c: c.close()])
def test_i_comandi_che_modificano_non_partono(box, prova):
    prima = box.impronta()
    with ServerFinto(box) as s:
        c = casella._InChiaro("127.0.0.1", s.porta)
        c.login("x", "prova-locale")
        c.select("INBOX", readonly=True)
        quanti = len(box.comandi)
        with pytest.raises(casella.ComandoVietato):
            prova(c)
        assert len(box.comandi) == quanti
        c.logout()
    assert box.impronta() == prima


def test_senza_cifratura_solo_in_locale():
    with pytest.raises(ValueError):
        casella.scarica("imap.fuori.example", "x", "y", 60, OGGI, tls=False)


def test_senza_posta_inviata_si_ferma():
    with ServerFinto(Casella({"INBOX": []})) as s, pytest.raises(ValueError, match="inviata"):
        scarica(s)


def test_nel_programma_non_c_e_niente_che_spedisce():
    from pathlib import Path
    for f in [*Path("elenco").glob("*.py"), Path("avvia.py")]:
        assert "smtplib" not in f.read_text("utf-8")


# --- mail

def test_toglie_la_mail_vecchia():
    assert solo_nuovo("Va bene\n\nIl giorno 3 dic 2026 alle 10 Anna ha scritto:\n\n> vecchio\n> altro") == "Va bene"
    assert solo_nuovo("Va bene\n\nDa: Anna\nInviato: ieri\nOggetto: x\n\nvecchio") == "Va bene"
    assert solo_nuovo("Va bene\n\nIl 3 dic 2026 Anna\n<a@b.example> ha scritto:\nvecchio senza segno") == "Va bene"
    assert "vecchio" in solo_nuovo("Vi giro\n\nDa: Anna\nInviato: ieri\n\nvecchio", inoltro=True)
    assert solo_nuovo("Il 14 dicembre passo da voi.\nA presto") == "Il 14 dicembre passo da voi.\nA presto"


def test_doppioni():
    a, b, dopo = mail(), mail(id="<altro>"), mail(id="<terzo>", giorno=9)
    tenute, doppie = senza_doppioni([a, a, b, dopo])
    assert [m.id for m in tenute] == [a.id, "<terzo>"] and doppie == 2


def test_oggetto_uguale_di_due_clienti_non_si_mescola():
    a, b = mail(oggetto="Preventivo"), mail(da="d@altri.example", giorno=2, oggetto="Preventivo")
    c = mail(giorno=3, oggetto="R: Preventivo", testo="va bene")
    assert [len(g) for g in sospesi.conversazioni([a, b, c], NOSTRI)] == [2, 1]


# --- in sospeso

def leggi(messaggi, s=(), chiusura=None):
    r = {"sospesi": list(s), "chiusura": chiusura}
    return sospesi.leggi_conversazione(Finto(r), messaggi, NOSTRI, OGGI)


def voce(n, frase, chi="cliente", argomento="tetto"):
    return {"chi_deve_rispondere": chi, "tipo": "preventivo", "argomento": argomento, "messaggio": n, "frase": frase}


def test_i_giorni_li_conta_il_codice_e_il_sollecito_non_azzera():
    m = [mail(da="info@collina.example", giorno=2, testo="Ecco il preventivo del tetto"), mail(da="info@collina.example", giorno=12, testo="Ha visto il preventivo?")]
    r, = leggi(m, [voce(2, "Ha visto il preventivo?")])
    assert (r["stato"], r["giorni"], r["dal"]) == ("aperto", 20, date(2026, 12, 2))


def test_frase_inventata_va_a_controllare():
    r, = leggi([mail()], [voce(1, "mandatemi il preventivo")])
    assert r["stato"] == "da_controllare"
    r, = leggi([mail()], chiusura={"messaggio": 1, "frase": "tutto a posto"})
    assert r["stato"] == "da_controllare"
    r, = leggi([mail()])
    assert r["stato"] == "da_controllare"


def test_numero_inventato_nell_argomento_non_si_mostra():
    r, = leggi([mail()], [voce(1, "ciao a tutti", argomento="tetto da 5000 euro")])
    assert r["argomento"] == "Prova"


def test_modello_rotto_non_ferma_l_elenco():
    r, = sospesi.leggi_conversazione(Finto("boh"), [mail()], NOSTRI, OGGI)
    assert r["stato"] == "da_controllare"


def test_verifica():
    assert contiene("L’ho   vista\nieri", "l'ho vista ieri") and not contiene("abc def", "de")
    assert trova("ciao a tutti", ["x", "ciao a tutti"], 1) == 1
    assert trova("ciao a tutti", ["ciao a tutti", "ciao a tutti"], 5) is None
    assert numeri_inventati("tavola 7", "tavola 17") and not numeri_inventati("tavola 7", "la tavola 7")


# --- documenti

CLI = {"nome": "Bar Uno", "referente": "Anna", "indirizzi": ["c@fuori.example"], "documenti": ["Estratto conto bancario"]}
BANCA = Allegato("s.pdf", "Estratto conto corrente dal 01/11/2026 al 30/11/2026", "x")


def test_ottobre_arrivato_puntuale_non_e_uno_sbaglio():
    ott = Allegato("s.pdf", "Estratto conto corrente ottobre 2026", "y")
    stato, nota, messaggio = doc(mail(quando=datetime(2026, 11, 5), allegati=[ott]), periodo="ottobre 2026")
    assert stato == "manca" and "ottobre" in nota and "ottobre" not in messaggio


def doc(m, da_ignoto=False, **k):
    v = {"documento": "Estratto conto bancario", "stato": "arrivato", "messaggio": 1, "allegato": "s.pdf",
         "frase": "Estratto conto corrente", "periodo": None, **k}
    d = documenti.leggi_cliente(Finto({"voci": [v]}), CLI, [m], NOSTRI, {m.da} if da_ignoto else set(), 2026, 11)
    return d["voci"][0]["stato"], d["voci"][0]["nota"], d["messaggio"]


def test_documento_arrivato_e_mese():
    assert doc(mail(allegati=[BANCA]), periodo="dal 01/11/2026 al 30/11/2026")[0] == "arrivato"
    ott = Allegato("s.pdf", "Estratto conto corrente ottobre 2026", "y")
    stato, nota, messaggio = doc(mail(allegati=[ott]), periodo="ottobre 2026")
    assert stato == "manca" and "ottobre 2026" in nota and "ottobre 2026" in messaggio
    assert doc(mail(allegati=[ott]))[0] == "da_controllare"


def test_documento_dichiarato_ma_senza_prova():
    assert doc(mail(testo="Estratto conto corrente in allegato"))[0] == "manca"
    assert doc(mail(allegati=[BANCA]), frase="Estratto della carta")[0] == "da_controllare"
    assert doc(mail(allegati=[BANCA]), allegato="altro.pdf")[0] == "da_controllare"
    assert doc(mail(allegati=[BANCA]), periodo="novembre 2026")[0] == "da_controllare"
    assert doc(mail(allegati=[BANCA]), da_ignoto=True)[0] == "da_controllare"
    nostra = mail(da="info@collina.example", allegati=[BANCA])
    v = documenti.Voce(documento="x", stato="arrivato", messaggio=1, allegato="s.pdf", frase="Estratto conto corrente")
    assert documenti.controlla(v, [nostra, mail()], NOSTRI, set(), 2026, 11)["stato"] == "da_controllare"


def test_allegato_illeggibile_non_attribuito_si_segnala():
    m = mail(allegati=[BANCA, Allegato("IMG_1.pdf", "", "z")])
    v = {"documento": "Estratto conto bancario", "stato": "arrivato", "messaggio": 1, "allegato": "s.pdf", "frase": "Estratto conto corrente"}
    d = documenti.leggi_cliente(Finto({"voci": [v]}), CLI, [m], NOSTRI, set(), 2026, 11)
    assert d["da_aprire"] == ["IMG_1.pdf (mail del 01/12/2026)"]


def test_voce_dimenticata_dal_modello():
    d = documenti.leggi_cliente(Finto({"voci": []}), CLI, [mail()], NOSTRI, set(), 2026, 11)
    assert d["voci"][0]["stato"] == "da_controllare"


def test_mesi():
    assert documenti.mesi_nel_testo("dal 01/11/2026 al 30/11/2026", 2026) == {(2026, 11)}
    assert documenti.mesi_nel_testo("Ottobre 2025 e 2026-11-30", 2026) == {(2025, 10), (2026, 11)}


# --- uscita e configurazione

def test_pagina_e_foglio_non_eseguono_niente(tmp_path):
    m = mail(oggetto='=HYPERLINK("http://x")', testo="<script>alert(1)</script> ciao")
    r = leggi([m], [voce(1, "<script>alert(1)</script> ciao", argomento="=1+1")])
    h, x = uscita.scrivi("sospesi", {"righe": r, "conversazioni": 1, "escluse": []}, OGGI, tmp_path)
    assert "<script>" not in h.read_text("utf-8")
    ws = openpyxl.load_workbook(x).active
    assert all(c.data_type != "f" for riga in ws for c in riga)


def test_password_nel_file_rifiutata(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('modo="sospesi"\nnoi=["a"]\n[casella]\nserver="x"\npassword="y"', "utf-8")
    with pytest.raises(configura.ErroreConfigurazione, match="password"):
        configura.leggi(f)


@pytest.mark.parametrize("modo", ["sospesi", "documenti"])
def test_giro_completo(tmp_path, modo):
    configurazione = {"modo": modo, "noi": NOSTRI, "cliente": [CLI], "casella": {"server": "127.0.0.1", "utente": "x", "cifrata": False}}
    with ServerFinto(Casella(costruisci(SOSPESI + DOCUMENTI, NOI))) as s:
        configurazione["casella"]["porta"] = s.porta
        d, file = lavora(configurazione, OGGI, Finto({"sospesi": [], "voci": []}), "prova-locale", tmp_path)
    assert all(f.exists() for f in file) and d["lette"] > 10
