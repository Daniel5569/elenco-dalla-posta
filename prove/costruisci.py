"""Da un elenco scritto a mano di conversazioni alle mail vere (intestazioni, citazioni sotto, HTML, allegati, doppioni)."""
import io
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime
from html import escape

ORA = timezone(timedelta(hours=1))


def pdf(testo):
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b, invariant=1)
    for i, riga in enumerate(testo.strip().split("\n")):
        c.drawString(50, 790 - 16 * i, riga)
    c.save()
    return b.getvalue()


def scansione(testo):
    """Un PDF che contiene solo un'immagine: il testo non si puo' estrarre."""
    from PIL import Image, ImageDraw
    img = Image.new("L", (620, 400), 245)
    ImageDraw.Draw(img).multiline_text((40, 40), testo, fill=40)
    b = io.BytesIO()
    img.save(b, "PDF")
    return b.getvalue()


def _cita(stile, prima, testo):
    if prima is None or stile == "niente":
        return testo
    p, chi = prima
    if stile == "outlook":
        return (f"{testo}\n\nDa: {chi}\nInviato: {p['quando']:%d/%m/%Y %H:%M}\nA: posta\nOggetto: {p['oggetto']}\n\n{p['testo']}")
    return (f"{testo}\n\nIl giorno {p['quando']:%d %b %Y} alle ore {p['quando']:%H:%M} {chi} ha scritto:\n\n"
            + "\n".join("> " + r for r in p["testo"].split("\n")))


def costruisci(conversazioni, noi, anno=2026):
    """conversazioni: [(nome, oggetto, persone, [messaggio, ...])]; persone: {sigla: "Nome <indirizzo>"}.

    messaggio = (sigla, "gg/mm hh:mm", testo, opzioni). Opzioni: oggetto, allegati [(nome, bytes)], html, auto, senza_rif,
    stile (">", outlook, niente), pubblicita, doppia ("id" = stesso codice, "copia" = rispedita).
    Ritorna {"INBOX": [...], "Posta inviata": [...]}.
    """
    cartelle = {"INBOX": [], "Posta inviata": []}
    persone_noi = {"NOI": noi}
    for nome, oggetto, persone, messaggi in conversazioni:
        chi_e, ids, prima = {**persone_noi, **persone}, [], None
        for n, (sigla, quando, testo, *altro) in enumerate(messaggi, 1):
            o = altro[0] if altro else {}
            q = datetime.strptime(f"{quando} {anno}", "%d/%m %H:%M %Y").replace(tzinfo=ORA)
            m = EmailMessage()
            m["From"] = chi_e[sigla]
            m["To"] = o.get("a") or (noi if sigla != "NOI" else next(v for k, v in persone.items()))
            m["Subject"] = o.get("oggetto") or (oggetto if n == 1 else f"Re: {oggetto}")
            m["Date"] = format_datetime(q)
            codice = f"<{nome}.{n}@posta.example>"
            m["Message-ID"] = codice
            if ids and not o.get("senza_rif"):
                m["In-Reply-To"], m["References"] = ids[-1], " ".join(ids)
            if o.get("auto"):
                m["Auto-Submitted"] = "auto-replied"
            if o.get("pubblicita"):
                m["List-Unsubscribe"] = "<mailto:via@posta.example>"
            if o.get("html"):
                m.set_content(f"<html><body><p>{escape(testo)}</p>" + (
                    f"<blockquote>{escape(prima[0]['testo'])}</blockquote>" if prima else "") + "</body></html>", subtype="html")
            else:
                m.set_content(_cita(o.get("stile", ">"), None if o.get("auto") else prima, testo))
            for nome_file, dati in o.get("allegati", []):
                if nome_file.lower().endswith((".jpg", ".jpeg", ".png")):
                    m.add_attachment(dati, maintype="image", subtype="png" if nome_file.lower().endswith("png") else "jpeg", filename=nome_file)
                    continue
                m.add_attachment(dati, maintype="application", subtype="pdf" if nome_file.endswith("pdf") else "octet-stream", filename=nome_file)
            cartella = "Posta inviata" if sigla == "NOI" else "INBOX"
            cartelle[cartella].append((m.as_bytes(), q))
            if o.get("doppia") == "id":
                cartelle[cartella].append((m.as_bytes(), q))
            elif o.get("doppia") == "copia":
                m.replace_header("Message-ID", f"<{nome}.{n}bis@posta.example>")
                m.replace_header("Date", format_datetime(q + timedelta(minutes=7)))
                cartelle[cartella].append((m.as_bytes(), q + timedelta(minutes=7)))
            ids.append(codice)
            prima = ({"quando": q, "testo": testo, "oggetto": oggetto}, chi_e[sigla].split(" <")[0])
    for v in cartelle.values():
        v.sort(key=lambda x: x[1])
    return cartelle
