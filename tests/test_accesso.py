from datetime import date

import httpx
import pytest

from elenco import accesso, casella, casella_api, configura
from prove.costruisci import costruisci
from prove.server_finto import Casella, ServerFinto
from prove.servizio_finto import ServizioFinto, persona
from prove.sviluppo import DOCUMENTI, NOI, SOSPESI

OGGI = date(2026, 12, 22)
pytestmark = pytest.mark.skipif(__import__("os").name != "nt", reason="il permesso si cifra con Windows")


@pytest.fixture
def finto():
    with ServizioFinto(Casella(costruisci(SOSPESI + DOCUMENTI, NOI))) as s:
        yield s


def conf(s, nome, tmp_path, **k):
    return {"servizio": nome, "app": "app-finta", "utente": s.account, "prova": s.url, "permesso": str(tmp_path), **k}


@pytest.mark.parametrize("nome", ["microsoft", "google"])
def test_giro_completo_uguale_a_imap_e_casella_identica(finto, tmp_path, nome):
    k, prima = conf(finto, nome, tmp_path), finto.casella.impronta()
    accesso.collega(k, persona, 20)
    lette = casella_api.scarica(k, accesso.gettone(k), 60, OGGI)
    assert finto.casella.impronta() == prima
    with ServerFinto(Casella(costruisci(SOSPESI + DOCUMENTI, NOI))) as i:
        imap = casella.scarica("127.0.0.1", "x", "prova-locale", 60, OGGI, i.porta, tls=False)
    chiave = lambda m: (m.id, m.quando, m.testo, [a.impronta for a in m.allegati])
    assert sorted(map(chiave, lette)) == sorted(map(chiave, imap)) and len(lette) > 7  # piu' di una pagina
    assert {m for m, _ in finto.richieste} == {"GET", "POST"} and all(p.endswith("/token") for m, p in finto.richieste if m == "POST")


def test_il_permesso_salvato_e_cifrato_e_si_rinnova(finto, tmp_path):
    k = conf(finto, "microsoft", tmp_path)
    accesso.collega(k, persona, 20)
    primo = finto.lungo
    assert primo.encode() not in accesso.file_permesso(k).read_bytes()
    accesso.gettone(k)
    assert finto.lungo != primo
    accesso.gettone(k)  # funziona solo se quello nuovo e' stato salvato


@pytest.mark.parametrize("concessi, errore", [
    ("https://graph.microsoft.com/Mail.Read https://graph.microsoft.com/Mail.Send", "mail.send"),
    ("https://graph.microsoft.com/Mail.ReadWrite", "non e' stato dato"), ("openid profile", "non e' stato dato")])
def test_permessi_diversi_dalla_sola_lettura_fermano(finto, tmp_path, concessi, errore):
    finto.concessi, k = concessi, conf(finto, "microsoft", tmp_path)
    with pytest.raises(accesso.ErroreAccesso, match=errore):
        accesso.collega(k, persona, 20)
    assert not accesso.file_permesso(k).exists()


@pytest.mark.parametrize("nome", ["microsoft", "google"])
def test_account_sbagliato(finto, tmp_path, nome):
    with pytest.raises(accesso.ErroreAccesso, match="account"):
        accesso.collega(conf(finto, nome, tmp_path, utente="altro@collina.example"), persona, 20)


def test_accesso_rifiutato_scaduto_o_mai_dato(finto, tmp_path):
    k = conf(finto, "microsoft", tmp_path)
    with pytest.raises(accesso.ErroreAccesso, match="--collega"):
        accesso.gettone(k)
    with pytest.raises(accesso.ErroreAccesso, match="in tempo"):
        accesso.collega(k, lambda url: None, 0)
    accesso.collega(k, persona, 20)
    finto.lungo = "revocato"
    with pytest.raises(accesso.ErroreAccesso, match="invalid_grant"):
        accesso.gettone(k)
    finto.rifiuta = True
    with pytest.raises(accesso.ErroreAccesso, match="amministratore"):
        accesso.collega(k, persona, 20)


def test_una_risposta_con_stato_falso_non_conta(finto, tmp_path):
    def falsa(url):
        ritorno = httpx.URL(url).params["redirect_uri"]

        def fai():
            assert httpx.get(ritorno + "/?code=rubato&state=falso").status_code == 400
            httpx.get(url, follow_redirects=True)
        __import__("threading").Thread(target=fai, daemon=True).start()
    accesso.collega(conf(finto, "microsoft", tmp_path), falsa, 20)
    assert finto.lungo


@pytest.mark.parametrize("prova", [
    lambda c: c.post(c.api + "/messages/1/reply"), lambda c: c.patch(c.api + "/messages/1", json={"isRead": True}),
    lambda c: c.delete(c.api + "/messages/1"), lambda c: c.put(c.api + "/x"), lambda c: c.get("https://altrove.example/v1.0/me/x"),
    lambda c: c.get(c.api + "/../../users/altro/messages"), lambda c: c.stream("POST", c.api + "/sendMail").__enter__()])
def test_parte_solo_get_e_solo_verso_il_servizio(finto, prova):
    prima, quante = finto.casella.impronta(), len(finto.richieste)
    with casella_api._SoloGet(finto.url + "/v1.0/me", finto.permesso) as c, pytest.raises(casella.ComandoVietato):
        prova(c)
    assert len(finto.richieste) == quante and finto.casella.impronta() == prima


def test_servizio_occupato_si_aspetta_e_poi_ci_si_ferma(finto, tmp_path):
    k, pause = conf(finto, "google", tmp_path), []
    finto.occupato = 2
    assert casella_api.scarica(k, finto.permesso, 60, OGGI, pause.append) and pause == [3, 3]
    finto.occupato = 99
    with pytest.raises(ValueError, match="429"):
        casella_api.scarica(k, finto.permesso, 60, OGGI, pause.append)


def test_prova_solo_su_questo_computer_e_configurazione(tmp_path):
    with pytest.raises(accesso.ErroreAccesso):
        accesso.servizio({"servizio": "google", "prova": "https://fuori.example"})
    f = tmp_path / "c.toml"
    f.write_text('modo="sospesi"\nnoi=["a"]\n[casella]\nservizio="microsoft"\nutente="x"', "utf-8")
    with pytest.raises(configura.ErroreConfigurazione, match="app"):
        configura.leggi(f)
    assert all(s[c].startswith("https://") for s in accesso.SERVIZI.values() for c in ("entra", "gettone", "api"))
