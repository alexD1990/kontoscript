"""Lesing og skriving av regneark (xlsx/csv) til et enkelt JSON-format: [{navn, rader: [[...]]}]."""
from __future__ import annotations

import csv
import io
from datetime import date, datetime

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


def _til_json(v):
    if isinstance(v, datetime):
        return v.strftime("%d.%m.%Y" if (v.hour, v.minute, v.second) == (0, 0, 0) else "%d.%m.%Y %H:%M")
    if isinstance(v, date):
        return v.strftime("%d.%m.%Y")
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return int(v)
    return v


def les(innhold: bytes, filnavn: str) -> list[dict]:
    navn = filnavn.lower()
    if navn.endswith((".xlsx", ".xlsm")):
        wb = load_workbook(io.BytesIO(innhold), data_only=True, read_only=True)
        ark = []
        for ws in wb.worksheets:
            rader = [[_til_json(c) for c in rad] for rad in ws.iter_rows(values_only=True)]
            while rader and all(c in (None, "") for c in rader[-1]):
                rader.pop()
            ark.append({"navn": ws.title, "rader": rader})
        return ark
    if navn.endswith((".csv", ".txt", ".tsv")):
        for koding in ("utf-8-sig", "cp1252"):
            try:
                tekst = innhold.decode(koding)
                break
            except UnicodeDecodeError:
                continue
        try:
            dialekt = csv.Sniffer().sniff(tekst[:4096], delimiters=";,\t|")
        except csv.Error:
            dialekt = None
        leser = csv.reader(io.StringIO(tekst), dialekt) if dialekt else csv.reader(io.StringIO(tekst), delimiter=";")
        rader = list(leser)
        return [{"navn": filnavn.rsplit(".", 1)[0][:31] or "Ark1", "rader": [[_tall(c) for c in r] for r in rader]}]
    raise ValueError("Støtter bare .xlsx og .csv")


def _tall(c: str):
    """CSV-celler: '1 234,50' -> 1234.5. Kontonumre o.l. (lange sifferrekker) beholdes som tekst."""
    t = c.strip()
    if not t:
        return None
    kompakt = t.replace(" ", "").replace(" ", "")
    if kompakt.replace("-", "", 1).isdigit() and len(kompakt) <= 8:
        return int(kompakt)
    if kompakt.count(",") == 1 and kompakt.replace(",", "").replace(".", "").replace("-", "", 1).isdigit():
        kompakt = kompakt.replace(".", "").replace(",", ".")
        try:
            return float(kompakt)
        except ValueError:
            pass
    return t


GRONN = PatternFill("solid", fgColor="E2EFDA")


def skriv(ark: list[dict], uthevet: dict | None = None, notater: dict | None = None) -> bytes:
    """uthevet: {arknavn: {"kolonner": [indekser], "overskriftsrad": indeks}}
    notater: {arknavn: {"rad,kolonne": tekst}} blir til Excel-kommentarer."""
    wb = Workbook()
    wb.remove(wb.active)
    for a in ark:
        ws = wb.create_sheet(a.get("navn") or f"Ark{len(wb.worksheets) + 1}")
        for rad in a["rader"]:
            ws.append([None if v == "" else v for v in rad])
        info = (uthevet or {}).get(ws.title, {})
        hrad = info.get("overskriftsrad")
        if hrad is not None:
            for c in ws[hrad + 1]:
                c.font = Font(bold=True)
        for k in info.get("kolonner", []):
            for rad in ws.iter_rows(min_col=k + 1, max_col=k + 1, min_row=(hrad or 0) + 1):
                for c in rad:
                    c.fill = GRONN
        for nokkel, tekst in (notater or {}).get(ws.title, {}).items():
            r, c = (int(x) for x in nokkel.split(","))
            kommentar = Comment(str(tekst), "Kontoscript")
            kommentar.width, kommentar.height = 320, 90
            ws.cell(row=r + 1, column=c + 1).comment = kommentar
        for i, kol in enumerate(ws.columns, start=1):
            bredde = max((len(str(c.value)) for c in kol if c.value is not None), default=8)
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, bredde + 2), 60)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
