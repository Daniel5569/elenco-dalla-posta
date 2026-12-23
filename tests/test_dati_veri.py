"""Quello che serve prima di leggere una casella vera."""
import json
import os
import time
from datetime import timedelta

import pytest

import avvia
from elenco import configura, memoria, pulizia, sospesi
from elenco.mail import Allegato
from elenco.motori import ErroreMotore, MotoreApi, MotoreClaude
from prove.costruisci import costruisci
from prove.modello_finto import ModelloFinto
from prove.server_finto import Casella, ServerFinto
from prove.sviluppo import NOI, SOSPESI
from tests.test_elenco import CLI, NOSTRI, OGGI, Finto, mail, voce
from tests.test_foto import Due, jpg

solo_windows = pytest.mark.skipif(os.name != "nt", reason="la memoria si cifra con Windows")


# --- modelli che rifiutano `temperature`

def test_temperature_rifiutata_si_riprova_una_volta_e_si_ricorda():
    with ModelloFinto() as s:
        m = MotoreApi(s.url, "ragiona")
        assert m.chiedi("i", "t", {}) == "{}"
        assert ["temperature" in c for c in s.ricevute] == [True, False]
        assert s.ricevute[1]["response_format"]["type"] == "json_schema"
        m.chiedi("i", "t", {})
        MotoreApi(s.url, "ragiona").chiedi("i", "t", {})
        assert ["temperature" in c for c in s.ricevute] == [True, False, False, False]


def test_temperature_e_formato_rifiutati_insieme():
    with ModelloFinto() as s:
        MotoreApi(s.url, "vecchio").chiedi("i", "t", {})
        assert [("temperature" in c, c["response_format"]["type"]) for c in s.ricevute] == [
            (True, "json_schema"), (False, "json_schema"), (False, "json_object")]


def test_se_rifiuta_anche_senza_ci_si_ferma():
    with ModelloFinto() as s:
        with pytest.raises(ErroreMotore, match="400"):
            MotoreApi(s.url, "chiuso").chiedi("i", "t", None)
        assert len(s.ricevute) == 2


# --- solo https, e niente riga di comando `claude` su caselle vere

@pytest.mark.parametrize("url", ["http://servizio.it/v1", "http://192.168.1.5:8000/v1", "http://localhost.servizio.it/v1",
                                 "http://localhost@servizio.it/v1", "ftp://127.0.0.1/v1", "servizio.it/v1", "http://[rotto/v1"])
def test_indirizzi_del_modello_rifiutati(url):
    with pytest.raises(ErroreMotore, match="https"):
        MotoreApi(url, "m")


def test_indirizzi_del_modello_accettati():
    for url in ("https://servizio.it/v1", "http://localhost:1234/v1", "http://127.0.0.1:1234/v1", "http://[::1]:1234/v1"):
        assert MotoreApi(url, "m").url == url


@pytest.mark.parametrize("k", [{"server": "imap.vera.example", "utente": "x"}, {"servizio": "microsoft", "utente": "x", "app": "a"},
                               {"server": "127.0.0.1", "servizio": "google", "utente": "x", "app": "a"}])
def test_claude_con_una_casella_vera_si_ferma_prima_di_leggere(monkeypatch, tmp_path, k):
    monkeypatch.setattr("elenco.motori.shutil.which", lambda _: "claude")
    monkeypatch.setattr(avvia, "scarica", lambda *a: pytest.fail("ha letto la casella"))
    with pytest.raises(configura.ErroreConfigurazione, match="claude"):
        avvia.lavora({"modo": "sospesi", "noi": NOSTRI, "casella": k}, OGGI, MotoreClaude(), "x", tmp_path)


@pytest.mark.parametrize("k", [{"server": "127.0.0.1", "utente": "x"}, {"servizio": "google", "utente": "x", "app": "a", "prova": "http://127.0.0.1:1"}])
def test_claude_con_una_casella_di_prova_va(monkeypatch, tmp_path, k):
    monkeypatch.setattr("elenco.motori.shutil.which", lambda _: "claude")
    monkeypatch.setattr(avvia, "scarica", lambda *a: [])
    assert avvia.lavora({"modo": "sospesi", "noi": NOSTRI, "casella": k}, OGGI, MotoreClaude(), "x", tmp_path)[0]["righe"] == []


# --- non rimandare al modello le conversazioni gia' lette

FRASE = "Mandatemi il preventivo del tetto"


def conf(tmp_path, porta, **k):
    return {"modo": "sospesi", "noi": NOSTRI, "ricorda_giorni": 30, "memoria": str(tmp_path / "m"),
            "casella": {"server": "127.0.0.1", "utente": "x", "cifrata": False, "porta": porta}, **k}


class ModelloSospesi(Finto):
    """Cita la prima riga del primo messaggio, come farebbe un modello."""
    def __init__(self):
        super().__init__(lambda t: {"sospesi": [voce(1, next(r for r in t.split("\n\n", 1)[1].split("\n") if len(r) > 8))]})


@solo_windows
def test_il_giorno_dopo_non_si_rimanda_niente_e_i_giorni_vanno_avanti(tmp_path):
    m = ModelloSospesi()
    with ServerFinto(Casella(costruisci(SOSPESI, NOI))) as s:
        c = conf(tmp_path, s.porta)
        oggi, _ = avvia.lavora(c, OGGI, m, "prova-locale", tmp_path / "u")
        quante = len(m.visti)
        domani, _ = avvia.lavora(c, OGGI + timedelta(days=1), m, "prova-locale", tmp_path / "u")
    assert quante > 3 and len(m.visti) == quante
    assert domani["gia_lette"] == quante and oggi["gia_lette"] == 0
    togli = lambda d, giorni: [{**r, "giorni": r["giorni"] - giorni} for r in d["righe"]]
    assert togli(domani, 1) == togli(oggi, 0)


def ricorda(tmp_path, oggi=OGGI, giorni=30, **k):
    return memoria.Memoria(tmp_path / "memoria.bin", giorni, oggi, **k)


def leggi(tmp_path, messaggi, motore, oggi=OGGI, **k):
    r = ricorda(tmp_path, oggi, **k)
    d = sospesi.prepara(motore, messaggi, NOSTRI, oggi, ricordo=r)
    r.salva()
    return d


@solo_windows
def test_se_la_conversazione_cambia_si_rilegge_solo_quella(tmp_path):
    m = Finto(lambda t: {"sospesi": [voce(1, FRASE)]})
    a, b = mail(testo=FRASE), mail(da="d@altri.example", testo=FRASE + " grande", oggetto="Altro")
    leggi(tmp_path, [a, b], m)
    assert len(m.visti) == 2
    risposta = mail(da="info@collina.example", giorno=3, a=["c@fuori.example"], oggetto="Re: Prova", testo="Ecco il preventivo", riferimenti=[a.id])
    leggi(tmp_path, [a, risposta, b], m)
    assert len(m.visti) == 3 and "Ecco il preventivo" in m.visti[2]


@solo_windows
def test_istruzioni_o_modello_diversi_fanno_rileggere(tmp_path, monkeypatch):
    m = Finto(lambda t: {"sospesi": [voce(1, FRASE)]})
    leggi(tmp_path, [mail(testo=FRASE)], m)
    m.nome = "un altro"
    leggi(tmp_path, [mail(testo=FRASE)], m)
    assert len(m.visti) == 2
    monkeypatch.setattr(memoria, "PROGRAMMA", "versione nuova")
    leggi(tmp_path, [mail(testo=FRASE)], m)
    assert len(m.visti) == 3


@solo_windows
def test_quello_che_si_conserva_e_cifrato_minimo_e_sparisce(tmp_path):
    m = Finto(lambda t: {"sospesi": [voce(1, FRASE)]})
    f = tmp_path / "memoria.bin"
    leggi(tmp_path, [mail(testo=FRASE + "\nIl mio telefono e' 06 5550199", da_nome="Carla Fuori")], m)
    assert FRASE.encode() not in f.read_bytes()
    dentro = json.dumps(memoria.apri(f))
    assert FRASE in dentro  # la frase che si vede gia' nella pagina
    assert "5550199" not in dentro and "Carla" not in dentro and "fuori.example" not in dentro  # il resto della mail no
    leggi(tmp_path, [], m)  # la conversazione non c'e' piu' nella casella, o nel periodo
    assert not f.exists()


@solo_windows
def test_scadenza_dalla_lettura_non_dall_ultimo_uso(tmp_path):
    m = Finto(lambda t: {"sospesi": [voce(1, FRASE)]})
    for giorno, chiamate in ((0, 1), (5, 1), (10, 1), (11, 2), (21, 2), (22, 3)):
        leggi(tmp_path, [mail(testo=FRASE)], m, OGGI + timedelta(days=giorno), giorni=10)
        assert len(m.visti) == chiamate, giorno


@solo_windows
def test_una_lettura_non_riuscita_non_si_ricorda(tmp_path):
    assert leggi(tmp_path, [mail(testo=FRASE)], Finto("boh"))["righe"][0]["stato"] == "da_controllare"
    m = Finto({"sospesi": [voce(1, FRASE)]})
    assert leggi(tmp_path, [mail(testo=FRASE)], m)["righe"][0]["stato"] == "aperto" and len(m.visti) == 1


@solo_windows
def test_memoria_rovinata_si_ricomincia(tmp_path):
    (tmp_path / "memoria.bin").write_bytes(b"non e' roba nostra")
    m = Finto({"sospesi": [voce(1, FRASE)]})
    leggi(tmp_path, [mail(testo=FRASE)], m)
    leggi(tmp_path, [mail(testo=FRASE)], m)
    assert len(m.visti) == 1


@solo_windows
def test_documenti_e_foto_non_si_rimandano_e_la_trascrizione_non_si_conserva(tmp_path):
    from elenco import documenti
    trascritta = "BANCA DEL LAGO\nEstratto conto corrente\nPeriodo dal 01/11/2026 al 30/11/2026\nSaldo 81.234,56"
    m = Due(trascritta, {"documento": CLI["documenti"][0], "date": ["dal 01/11/2026 al 30/11/2026"]})

    def giro(testo="ecco", mese=11):
        r = ricorda(tmp_path)
        posta = [mail(testo=testo, allegati=[Allegato("IMG.jpg", "", "x", jpg(), "non letta")])]
        d = documenti.prepara(m, posta, NOSTRI, [CLI], 2026, mese, ricordo=r)
        r.salva()
        return d
    prima, quante = giro(), len(m.tipi)
    assert giro() == prima and len(m.tipi) == quante == 3
    assert prima["clienti"][0]["voci"][0]["stato"] == "arrivato"
    assert "81.234,56" not in json.dumps(memoria.apri(tmp_path / "memoria.bin"))
    giro(testo="ecco, corretto")
    assert len(m.tipi) == 2 * quante


@solo_windows
def test_una_foto_non_letta_per_un_guasto_si_riprova(tmp_path):
    from elenco import documenti

    class Guasto(Due):
        rotto = True

        def chiedi(self, *a, **k):
            r = super().chiedi(*a, **k)
            if self.rotto and self.tipi[-1][0] == "foto-trascrivi":
                raise ErroreMotore("guasto")
            return r
    m = Guasto("Estratto conto corrente dal 01/11/2026 al 30/11/2026", {"documento": CLI["documenti"][0], "date": ["30/11/2026"]})
    stati = []
    for m.rotto in (True, False):
        r = ricorda(tmp_path)
        posta = [mail(testo="Estratto conto corrente", allegati=[Allegato("IMG.jpg", "", "x", jpg(), "non letta")])]
        stati.append(documenti.prepara(m, posta, NOSTRI, [CLI], 2026, 11, ricordo=r)["clienti"][0]["voci"][0]["stato"])
        r.salva()
    assert stati == ["da_controllare", "arrivato"]


def test_giorni_scritti_male_rifiutati(tmp_path):
    f = tmp_path / "c.toml"
    base = 'modo="sospesi"\nnoi=["a"]\n{}\n[casella]\nserver="x"\nutente="y"'
    f.write_text(base.format(""), "utf-8")
    c = configura.leggi(f)
    assert (c["ricorda_giorni"], c["cancella_dopo_giorni"]) == (30, 15)
    for riga in ('ricorda_giorni="30"', "ricorda_giorni=-1", "cancella_dopo_giorni=true", "cancella_dopo_giorni=1.5"):
        f.write_text(base.format(riga), "utf-8")
        with pytest.raises(configura.ErroreConfigurazione, match="giorni"):
            configura.leggi(f)


# --- cancellare pagina e foglio se il programma non gira piu'

def invecchia(f, giorni):
    quando = time.time() - giorni * 86400
    os.utime(f, (quando, quando))


@pytest.fixture
def lasciati(tmp_path):
    """Una configurazione e quello che resta sul computer dopo l'ultimo giro."""
    u, m = tmp_path / "uscita", tmp_path / "memoria"
    u.mkdir()
    f = tmp_path / "c.toml"
    f.write_text(f'modo="sospesi"\nnoi=["a"]\nuscita="{u.as_posix()}"\nmemoria="{m.as_posix()}"\ncancella_dopo_giorni=10\n'
                 '[casella]\nserver="127.0.0.1"\nporta=9\ncifrata=false\nutente="x"', "utf-8")
    c = configura.leggi(f)
    memoria.file_memoria(c).parent.mkdir(parents=True)
    file = [u / "sospesi.html", u / "sospesi.xlsx", memoria.file_memoria(c)]
    for x in file:
        x.write_text("dati")
    (u / "documenti.html").write_text("di un'altra modalita'")
    (u / "appunti.txt").write_text("di una persona")
    for x in u.iterdir():
        invecchia(x, 11)
    return f, c, file, u


def lancia(monkeypatch, *argomenti):
    monkeypatch.setattr("sys.argv", ["avvia.py", *map(str, argomenti)])
    avvia.main()


def test_pulisci_cancella_solo_i_suoi_file_e_solo_se_vecchi(lasciati, monkeypatch):
    f, c, file, u = lasciati
    invecchia(file[0], 9)
    lancia(monkeypatch, f, "--pulisci")
    assert all(x.exists() for x in file)  # l'ultimo giro e' di 9 giorni fa: non e' ancora ora
    for x in file:
        invecchia(x, 11)
    lancia(monkeypatch, f, "--pulisci")
    assert not any(x.exists() for x in file)
    assert sorted(x.name for x in u.iterdir()) == ["appunti.txt", "documenti.html"]
    lancia(monkeypatch, f, "--pulisci")  # niente da fare: nessun errore


def test_se_la_casella_non_si_apre_piu_i_file_vecchi_spariscono_lo_stesso(lasciati, monkeypatch):
    """Il cliente ferma tutto cambiando la password: il programma parte ogni mattina e non riesce mai a leggere."""
    f, _, file, _ = lasciati
    monkeypatch.setenv("POSTA_PASSWORD", "vecchia")
    monkeypatch.setenv("MOTORE", "api")
    monkeypatch.setenv("MODELLO_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("MODELLO_NOME", "m")
    for x in file:
        invecchia(x, 11)
    with pytest.raises(SystemExit, match="NON preparato"):
        lancia(monkeypatch, f)
    assert not any(x.exists() for x in file)


def test_zero_giorni_vuol_dire_spento(lasciati):
    _, c, file, _ = lasciati
    for x in file:
        invecchia(x, 999)
    assert pulizia.pulisci({**c, "cancella_dopo_giorni": 0}) == [] and all(x.exists() for x in file)


@solo_windows
def test_file_aperto_in_excel_si_dice_e_gli_altri_spariscono(lasciati, monkeypatch):
    f, _, file, _ = lasciati
    for x in file:
        invecchia(x, 11)
    with open(file[1]), pytest.raises(SystemExit, match="sospesi.xlsx"):
        lancia(monkeypatch, f, "--pulisci")
    assert [x.exists() for x in file] == [False, True, False]


def test_attivita_di_windows_scritta_bene(lasciati):
    import xml.etree.ElementTree as E
    f, _, _, _ = lasciati
    r = E.fromstring(pulizia.attivita(f, r"C:\Cartella & <strana>"))
    q = lambda nome: r.find(f".//{{http://schemas.microsoft.com/windows/2004/02/mit/task}}{nome}").text
    assert f'"{f.resolve()}" --pulisci' in q("Arguments") and q("WorkingDirectory") == r"C:\Cartella & <strana>"
    assert (q("StartWhenAvailable"), q("DisallowStartIfOnBatteries"), q("RunLevel")) == ("true", "false", "LeastPrivilege")
