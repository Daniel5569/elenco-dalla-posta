"""Da un messaggio grezzo a: chi, quando, testo scritto davvero in quella mail (senza la mail vecchia sotto), allegati."""
import hashlib
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from email.utils import getaddresses
from html.parser import HTMLParser

PREFISSI = re.compile(r"^\s*((re|r|rif|i|fw|fwd|inoltro)\s*(\[\d+\])?\s*:\s*)+", re.I)
INOLTRO = re.compile(r"^\s*(i|fw|fwd|inoltro)\s*:", re.I)
MASSIMO_ALLEGATO = 2500
LOGO = 40_000   # byte: un'immagine dentro il testo piu' piccola di cosi' e' un logo, non una foto


@dataclass
class Allegato:
    nome: str
    testo: str          # vuoto se il programma non riesce a leggerlo
    impronta: str
    dati: bytes = field(default=b"", repr=False)   # solo per foto e scansioni, che si leggono dopo e solo se servono
    foto: str = ""                                 # "letta" oppure "non letta"; vuoto se non e' una foto
    seconda: object = None                         # la seconda lettura della foto (vedi documenti.py)


@dataclass
class Mail:
    id: str
    riferimenti: list
    quando: datetime
    da_nome: str
    da: str
    a: list
    oggetto: str
    testo: str
    allegati: list = field(default_factory=list)
    automatica: bool = False
    pubblicita: bool = False
    cartella: str = ""
    nomi: dict = field(default_factory=dict)   # indirizzo -> nome scritto nei destinatari

    @property
    def oggetto_pulito(self):
        return re.sub(r"\s+", " ", PREFISSI.sub("", self.oggetto)).strip().lower()

    @property
    def e_risposta(self):
        return bool(PREFISSI.match(self.oggetto))


class _Html(HTMLParser):
    def __init__(self, tieni_citazioni):
        super().__init__(convert_charrefs=True)
        self.pezzi, self.muto, self.tieni = [], 0, tieni_citazioni

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head") or (tag == "blockquote" and not self.tieni):
            self.muto += 1
        elif tag in ("br", "p", "div", "tr", "li"):
            self.pezzi.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head") or (tag == "blockquote" and not self.tieni):
            self.muto = max(0, self.muto - 1)

    def handle_data(self, data):
        if not self.muto:
            self.pezzi.append(data)


def _corpo(m, inoltro):
    parte = m.get_body(preferencelist=("plain", "html"))
    if parte is None:
        return ""
    try:
        testo = parte.get_content()
    except (LookupError, UnicodeError):
        testo = (parte.get_payload(decode=True) or b"").decode("cp1252", "replace")
    if parte.get_content_type() == "text/html":
        h = _Html(inoltro)
        h.feed(testo)
        testo = "".join(h.pezzi)
    return testo.replace("\r\n", "\n").replace("\xa0", " ")


def solo_nuovo(testo, inoltro=False):
    """Toglie la mail vecchia riportata sotto. In un inoltro resta: e' il contenuto."""
    if inoltro or re.search(r"messaggio inoltrato|forwarded message", testo, re.I):
        return re.sub(r"\n{3,}", "\n\n", testo).strip()
    testo = re.split(r"\n\s*-{2,}\s*(?:messaggio originale|original message)\s*-{2,}", "\n" + testo, flags=re.I)[0]
    testo = re.split(r"\n\s*(?:Da|From):[^\n]*\n\s*(?:Inviato|Data|Sent|Date|A|To):", testo)[0]
    tenute, righe = [], testo.split("\n")
    for i, riga in enumerate(righe):
        due = riga + " " + (righe[i + 1] if i + 1 < len(righe) else "")
        if re.match(r"\s*(Il|On)\b.{5,200}(ha scritto|wrote):\s*$", riga) or (
                re.match(r"\s*(Il|On)\s.*\d", riga) and re.match(r"\s*(Il|On)\b.{5,250}(ha scritto|wrote):\s*$", due)):
            dopo = [r for r in righe[i + 1:] if r.strip() and not re.search(r"(ha scritto|wrote):\s*$", r)]
            if dopo and not dopo[0].lstrip().startswith(">"):
                break  # citazione senza ">": tutto quello che segue e' vecchio
            continue
        if riga.lstrip().startswith(">") or re.search(r"^\s*[^\n]{0,80}(ha scritto|wrote):\s*$", riga):
            continue
        tenute.append(riga)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(tenute)).strip()


def _testo_allegato(nome, dati):
    basso = nome.lower()
    try:
        if basso.endswith(".pdf") or dati[:5] == b"%PDF-":
            import pdfplumber
            with pdfplumber.open(io.BytesIO(dati)) as pdf:
                return "\n".join(p.extract_text() or "" for p in pdf.pages[:3])
        if basso.endswith((".xlsx", ".xlsm")):
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(dati), read_only=True, data_only=True)
            return "\n".join(" ".join(str(v) for v in r if v is not None)
                             for ws in wb for r in ws.iter_rows(max_row=40, values_only=True))
        if basso.endswith(".zip"):
            return "Contiene: " + ", ".join(zipfile.ZipFile(io.BytesIO(dati)).namelist()[:40])
        if basso.endswith((".txt", ".csv", ".xml")):
            return dati.decode("utf-8", "replace")
    except Exception:  # un allegato rotto non deve fermare l'elenco: resta "non leggibile"
        return ""
    return ""


def da_messaggio(m, quando, cartella="") -> Mail:
    oggetto = re.sub(r"\s+", " ", str(m["Subject"] or "")).strip()
    mittente = (getaddresses([str(m["From"] or "")]) or [("", "")])[0]
    allegati = []
    veri = list(m.iter_attachments())
    # Le foto messe dentro il testo (il telefono fa spesso cosi') non risultano allegati: si cercano a parte.
    dentro = [p for p in m.walk() if p.get_content_maintype() == "image" and not any(p is v for v in veri)]
    for p in veri + dentro:
        dati = p.get_payload(decode=True) or b""
        immagine = p.get_content_maintype() == "image"
        if immagine and p.get("Content-ID") and p.get_content_disposition() != "attachment" and len(dati) < LOGO:
            continue  # il logo nella firma
        nome = p.get_filename() or "senza nome"
        testo = _testo_allegato(nome, dati).strip()[:MASSIMO_ALLEGATO]
        foto = not testo and (immagine or dati[:5] == b"%PDF-" or dati[:3] == b"\xff\xd8\xff" or dati[:4] == b"\x89PNG")
        allegati.append(Allegato(nome, testo, hashlib.sha256(dati).hexdigest(), dati if foto else b"", "non letta" if foto else ""))
    auto = str(m["Auto-Submitted"] or "no").lower() != "no" or bool(m["X-Autoreply"] or m["X-Autorespond"])
    return Mail(
        id=str(m["Message-ID"] or "").strip() or "senza-id-" + hashlib.sha256(m.as_bytes()).hexdigest()[:16],
        riferimenti=re.findall(r"<[^<>\s]+>", f"{m['References'] or ''} {m['In-Reply-To'] or ''}"),
        quando=quando, da_nome=mittente[0], da=mittente[1].lower(),
        a=[i.lower() for _, i in getaddresses([str(m[k]) for k in ("To", "Cc") if m[k]]) if i],
        oggetto=oggetto, testo=solo_nuovo(_corpo(m, bool(INOLTRO.match(oggetto))), bool(INOLTRO.match(oggetto))),
        nomi={i.lower(): n for n, i in getaddresses([str(m[k]) for k in ("To", "Cc") if m[k]]) if n},
        allegati=allegati, automatica=auto, cartella=cartella,
        pubblicita=not auto and (bool(m["List-Unsubscribe"]) or bool(re.match(r"no-?reply|newsletter", mittente[1], re.I))))


def senza_doppioni(mail: list[Mail]) -> tuple[list[Mail], int]:
    """Doppia = stesso codice, oppure stesso mittente, oggetto, testo e allegati entro due giorni. Resta la prima."""
    tenute, viste, uguali = [], set(), {}
    for m in sorted(mail, key=lambda x: x.quando):
        chiave = (m.da, m.oggetto_pulito, re.sub(r"\s+", " ", m.testo), tuple(a.impronta for a in m.allegati))
        prima = uguali.get(chiave)
        if m.id in viste or (prima and (m.quando - prima).total_seconds() < 172800):
            continue
        viste.add(m.id)
        uguali[chiave] = m.quando
        tenute.append(m)
    return tenute, len(mail) - len(tenute)
