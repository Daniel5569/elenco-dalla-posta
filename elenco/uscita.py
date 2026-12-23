"""La pagina HTML e il foglio Excel. Ogni giorno si riscrive lo stesso file: non resta un archivio delle mail. Se il programma non gira piu': pulizia.py."""
from html import escape as e
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

STILE = """
:root{--c:#17211d;--g:#5c6a64;--l:#dfe5e1;--v:#1d6b4f;--r:#a4371f;--a:#8a6100;--f:#fff;--b:#f5f7f5}
*{box-sizing:border-box}body{margin:0;background:var(--b);color:var(--c);font:16px/1.5 "Segoe UI",system-ui,sans-serif}
main{max-width:1060px;margin:0 auto;padding:28px 18px 60px}h1{font-size:27px;margin:0 0 2px}h2{font-size:19px;margin:34px 0 8px}
.sotto{color:var(--g);margin:0 0 18px}.numeri{display:flex;gap:10px;flex-wrap:wrap}.numeri div{background:var(--f);border:1px solid var(--l);
border-radius:8px;padding:10px 16px}.numeri b{font-size:25px;display:block;line-height:1.2}
.avviso{background:#fff4d6;border:1px solid #ecd48c;border-radius:8px;padding:8px 14px;margin:0 0 18px}
table{width:100%;border-collapse:collapse;background:var(--f);border:1px solid var(--l)}
th{text-align:left;font-size:13px;color:var(--g);font-weight:600;padding:8px 12px;border-bottom:1px solid var(--l)}
td{padding:10px 12px;border-bottom:1px solid var(--l);vertical-align:top}td.g{font-weight:700;font-size:20px;white-space:nowrap;width:86px}
td.g small{font-weight:400;font-size:12px;color:var(--g);display:block}.frase{color:var(--g);font-size:14px}.frase:before{content:"\\201C"}.frase:after{content:"\\201D"}
.arrivato{color:var(--v)}.manca{color:var(--r);font-weight:600}.da_controllare{color:var(--a);font-weight:600}.non_dovuto{color:var(--g)}
pre{white-space:pre-wrap;font:15px/1.5 inherit;font-family:inherit;background:#eef3f0;border-radius:8px;padding:12px 14px;margin:8px 0}
section{background:var(--f);border:1px solid var(--l);border-radius:8px;padding:14px 18px;margin:12px 0}section h3{margin:0 0 6px;font-size:18px}
section table{border:0}section td{padding:6px 8px 6px 0}details{margin-top:18px}summary{cursor:pointer;color:var(--g)}
@media(max-width:640px){th{display:none}td{display:block;border:0;padding:4px 12px}tr{display:block;border-bottom:1px solid var(--l);padding:8px 0}}
"""
TITOLI = [("cliente", "preventivo", "Preventivi da richiamare"), ("cliente", None, "Aspettiamo una risposta"), ("noi", None, "Tocca a noi")]
STATI = {"arrivato": "arrivato", "manca": "manca", "non_dovuto": "non serve", "da_controllare": "da controllare"}


def _pagina(titolo, sotto, corpo, avviso):
    return (f'<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{e(titolo)}</title><style>{STILE}</style></head><body><main><h1>{e(titolo)}</h1><p class=sotto>{e(sotto)}</p>"
            + (f"<p class=avviso>{e(avviso)}</p>" if avviso else "") + corpo + "</main></body></html>")


def _gruppi(righe):
    aperte = [r for r in righe if r["stato"] == "aperto"]
    visti = set()
    for chi, tipo, titolo in TITOLI:
        scelte = [r for r in aperte if id(r) not in visti and r["chi"] == chi and tipo in (None, r["tipo"])]
        visti |= {id(r) for r in scelte}
        yield titolo, scelte
    yield "Da controllare a mano", [r for r in righe if r["stato"] == "da_controllare"]


def _tabella_sospesi(righe):
    out = "<table><tr><th>Da</th><th>Con chi</th><th>Su cosa</th></tr>"
    for r in righe:
        apri = f' · <a href="{e(r["link"])}">apri</a>' if r["link"] else ""
        out += (f'<tr><td class=g>{r["giorni"]} <small>{"giorno" if r["giorni"] == 1 else "giorni"}</small></td><td><b>{e(r["con"])}</b></td>'
                f'<td>{e(r["argomento"])}' + (f'<br><span class=frase>{e(r["frase"])}</span>' if r["frase"] else "")
                + (f'<br><span class=da_controllare>{e(r["motivo"])}</span>' if r["motivo"] else "")
                + f'<br><small>Mail del {e(r["mail_del"])}, oggetto: {e(r["oggetto"])}{apri}</small></td></tr>')
    return out + "</table>"


def html_sospesi(d, oggi, avviso=""):
    gruppi = list(_gruppi(d["righe"]))
    corpo = "<div class=numeri>" + "".join(f"<div><b>{len(r)}</b>{e(t)}</div>" for t, r in gruppi) + "</div>"
    for titolo, righe in gruppi:
        if righe:
            corpo += f"<h2>{e(titolo)}</h2>" + _tabella_sospesi(righe)
    chiuse = [r for r in d["righe"] if r["stato"] == "chiuso"]
    corpo += f"<details><summary>{len(chiuse)} conversazioni chiuse, con la frase che le chiude</summary>" + _tabella_sospesi(chiuse) + "</details>"
    corpo += f"<details><summary>{len(d['escluse'])} mail pubblicitarie o automatiche non lette</summary><ul>" + "".join(
        f"<li>{e(x['del'])}, {e(x['da'])}: {e(x['oggetto'])}</li>" for x in d["escluse"]) + "</ul></details>"
    return _pagina("In sospeso", f"Situazione al {oggi:%d/%m/%Y}, {d['conversazioni']} conversazioni lette", corpo, avviso)


def html_documenti(d, oggi, avviso=""):
    voci = [v for c in d["clienti"] for v in c["voci"]]
    corpo = "<div class=numeri>" + "".join(
        f"<div><b>{sum(v['stato'] == s for v in voci)}</b>{e(t)}</div>" for s, t in STATI.items()) + "</div>"
    for c in sorted(d["clienti"], key=lambda c: -sum(v["stato"] == "manca" for v in c["voci"])):
        corpo += f"<section><h3>{e(c['cliente'])}</h3><table>"
        for v in c["voci"]:
            dove = " · ".join(x for x in (v["allegato"], f"mail del {v['mail_del']}" if v["mail_del"] else "", v["nota"]) if x)
            corpo += (f'<tr><td class={v["stato"]} style="width:130px">{STATI[v["stato"]]}</td><td>{e(v["documento"])}'
                      + (f"<br><small>{e(dove)}</small>" if dove else "")
                      + (f'<br><span class=frase>{e(v["frase"])}</span>' if v["frase"] else "") + "</td></tr>")
        corpo += "</table>" + (f'<p class=da_controllare>Prima di scrivere, apri a mano: {e(", ".join(c["da_aprire"]))}</p>' if c["da_aprire"] else "") + (f"<small>Messaggio da copiare</small><pre>{e(c['messaggio'])}</pre>" if c["messaggio"] else "") + "</section>"
    if d["senza_cliente"]:
        corpo += "<h2>Allegati da indirizzi che non conosco</h2><ul>" + "".join(
            f"<li>{e(x['del'])}, {e(x['da'])} ({e(x['indirizzo'])}): {e(x['oggetto'])}. {e(x['allegati'])}</li>" for x in d["senza_cliente"]) + "</ul>"
    return _pagina(f"Documenti di {d['mese']}", f"Situazione al {oggi:%d/%m/%Y}, {len(d['clienti'])} clienti", corpo, avviso)


def _foglio(wb, nome, testate, righe, larghezze):
    ws = wb.create_sheet(nome)
    ws.append(testate)
    for r in righe:
        ws.append([None] * len(testate))
        for k, v in enumerate(r, 1):
            c = ws.cell(ws.max_row, k)
            c.value = v
            if isinstance(v, str):
                c.data_type = "s"  # un oggetto che comincia con "=" resta testo, non diventa una formula
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if hasattr(v, "year"):
                c.number_format = "dd/mm/yyyy"
    for c in ws[1]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1D6B4F")
    for k, l in enumerate(larghezze, 1):
        ws.column_dimensions[get_column_letter(k)].width = l
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def excel_sospesi(d):
    wb = Workbook()
    wb.remove(wb.active)
    ordine = {"aperto": 0, "da_controllare": 1, "chiuso": 2}
    chi = {"noi": "noi", "cliente": "l'altra parte", "incerto": "non chiaro", "nessuno": "nessuno"}
    _foglio(wb, "In sospeso", ["Stato", "Tocca a", "Giorni", "Dal", "Con chi", "Tipo", "Su cosa", "Frase nella mail", "Oggetto", "Nota"],
            [[r["stato"].replace("_", " "), chi[r["chi"]], r["giorni"], r["dal"], r["con"], r["tipo"], r["argomento"], r["frase"], r["oggetto"], r["motivo"]]
             for r in sorted(d["righe"], key=lambda r: ordine[r["stato"]])], [15, 13, 9, 12, 26, 14, 38, 55, 38, 30])
    return wb


def excel_documenti(d):
    wb = Workbook()
    wb.remove(wb.active)
    _foglio(wb, "Documenti", ["Cliente", "Documento", "Stato", "Mail del", "Allegato", "Frase", "Nota"],
            [[c["cliente"], v["documento"], STATI[v["stato"]], v["mail_del"], v["allegato"], v["frase"], v["nota"]]
             for c in d["clienti"] for v in c["voci"]], [30, 32, 15, 12, 26, 50, 45])
    _foglio(wb, "Messaggi", ["Cliente", "Messaggio da copiare", "Prima apri a mano"], [[c["cliente"], c["messaggio"], ", ".join(c["da_aprire"])] for c in d["clienti"] if c["messaggio"] or c["da_aprire"]], [30, 80, 40])
    return wb


def scrivi(modo, d, oggi, cartella: Path, avviso=""):
    cartella.mkdir(parents=True, exist_ok=True)
    pagina, foglio = (html_sospesi, excel_sospesi) if modo == "sospesi" else (html_documenti, excel_documenti)
    (cartella / f"{modo}.html").write_text(pagina(d, oggi, avviso), "utf-8")
    foglio(d).save(cartella / f"{modo}.xlsx")
    return cartella / f"{modo}.html", cartella / f"{modo}.xlsx"
