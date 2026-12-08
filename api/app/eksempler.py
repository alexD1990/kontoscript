"""Eksempel-kontoutskrifter bygd på samme syntetiske datasett som ligger i databasen."""
from __future__ import annotations

import csv
import io
import random
from datetime import date, timedelta

from . import regneark
from .generator import Datasett
from .norsk import formater_konto

OVERSKRIFT = ["Dato", "Forklaring", "Rentedato", "Ut av konto", "Inn på konto", "Motkonto"]


def _fmt(nr: str, r: random.Random) -> str:
    """Bankene skriver kontonumre på ulike måter. Vi blander for å teste normaliseringen."""
    return r.choice([formater_konto(nr), formater_konto(nr), nr, f"{nr[:4]} {nr[4:6]} {nr[6:]}"])


def _kto(eier: dict, i: int = 0) -> str:
    return eier["_kontoer"][i]["kontonummer"]


def _mnd(m: int, dag: int) -> date:
    return date(2025, m, min(dag, 28))


class Utskrift:
    def __init__(self, r: random.Random):
        self.r = r
        self.rader: list[tuple] = []

    def ut(self, dato: date, tekst: str, belop: float, motkonto: str | None):
        self.rader.append((dato, tekst, -abs(belop), motkonto))

    def inn(self, dato: date, tekst: str, belop: float, motkonto: str | None):
        self.rader.append((dato, tekst, abs(belop), motkonto))

    def tabell(self) -> list[list]:
        rader = []
        for dato, tekst, belop, motkonto in sorted(self.rader, key=lambda x: x[0]):
            rentedato = dato + timedelta(days=self.r.choice([0, 0, 1]))
            rader.append([dato.strftime("%d.%m.%Y"), tekst, rentedato.strftime("%d.%m.%Y"),
                          round(-belop, 2) if belop < 0 else None,
                          round(belop, 2) if belop > 0 else None,
                          _fmt(motkonto, self.r) if motkonto and motkonto.isdigit() else motkonto])
        return rader


def lars_brukskonto(d: Datasett) -> tuple[dict, list[list]]:
    c, r = d.caser, random.Random(1)
    s = Utskrift(r)
    lars, ingrid, emma, jonas, geir = c["lars"], c["ingrid"], c["emma"], c["jonas"], c["geir"]
    store = c["store"]
    firmakonto = _kto(c["brekke_enk"])  # samme konto: ENK fram til 1. april, deretter AS
    borettslag = next(k for k in d.kontoer if any(
        e["konto_id"] == k["id"] and e["virksomhet_id"] and d.virksomheter[e["virksomhet_id"] - 1]["navn"] == "Fjellset Borettslag SA"
        for e in d.konto_eiere))["kontonummer"]

    for m in range(1, 13):
        s.inn(_mnd(m, 25), "Lønn Vestvik Industri", r.randint(46000, 51000), _kto(store["Vestvik Industri AS"]))
        s.ut(_mnd(m, 1), "Felleskostnader", 4350, borettslag)
        s.ut(_mnd(m, 20), "Strøm", r.randint(900, 3400), _kto(store["Nordlys Energi AS"]))
        s.ut(_mnd(m, 15), "Mobil og bredbånd", 649, _kto(store["Fjordnett AS"]))
        s.ut(_mnd(m, 5), "Abonnement", 129, _kto(store["Strømmeriet AS"]))
        s.ut(_mnd(m, 3), "Treningsavgift", 499, _kto(store["Bergvik Treningssenter AS"]))
        s.ut(_mnd(m, 26), "Overføring sparing", 5000, _kto(lars, 1))
        s.ut(_mnd(m, 26), "Til felleskonto", 12000, c["felleskonto"]["kontonummer"])
        s.ut(_mnd(m, 27), "Overføring", 3000, _kto(emma))
        s.ut(_mnd(m, 27), "Sparing Jonas", 500, _kto(jonas))
        if m <= 3:
            s.inn(_mnd(m, 10), "Uttak fra firma", 15000, firmakonto)
        if m >= 5:
            s.inn(_mnd(m, 20), "Lønn", 20000, firmakonto)
        if m % 3 == 0:
            s.ut(_mnd(m, 12), "Forsikring", 3450, _kto(store["Trygg Forsikring AS"]))
            s.ut(_mnd(m, 18), "Regnskapshonorar", 2500, _kto(c["ingrid_enk"]))
        if m in (2, 7, 11):
            s.inn(_mnd(m, 14), "Overføring", r.randint(800, 2500), _kto(ingrid))
        for uke in range(2):
            s.ut(_mnd(m, 6 + uke * 12), "VISA VARE Matkroken Bergvik", r.randint(350, 1900), None)
    s.ut(date(2025, 3, 2), "VISA VARE Apotekhjørnet", 289, None)
    s.inn(date(2025, 6, 30), "Styrehonorar", 8000, _kto(c["geir_as"]))
    s.inn(date(2025, 8, 2), "Tilbakebetalt lån", 10000, _kto(geir))
    s.inn(date(2025, 9, 14), "Bursdag :)", 2000, _kto(c["foreldre"][0]))
    s.ut(date(2025, 10, 9), "Faktura service", 6780, _kto(store["Kvikk Bilverksted AS"]))
    for i, venn in enumerate(c["venner"]):
        s.ut(_mnd(1 + i * 2, 8 + i), "Overføring", r.choice([250, 300, 450, 600, 800]), _kto(venn))
    for i, ukjent in enumerate(d.ukjente_kontoer[:4]):
        s.ut(_mnd(2 + i * 3, 22), "Betaling", r.choice([1500, 2400, 3990, 650]), ukjent)
    feil = _kto(c["venner"][0])
    s.ut(date(2025, 4, 11), "Overføring", 400, feil[:-1] + str((int(feil[-1]) + 1) % 10))

    meta = {"kontonummer": _kto(lars), "kontoeier": f"{lars['fornavn']} {lars['etternavn']}"}
    return meta, s.tabell()


def snekker_driftskonto(d: Datasett) -> tuple[dict, list[list]]:
    c, r = d.caser, random.Random(2)
    s = Utskrift(r)
    lars, ingrid, emma = c["lars"], c["ingrid"], c["emma"]
    store = c["store"]
    for i, kunde in enumerate(c["kunder"]):
        s.inn(_mnd(1 + (i * 7) % 12, 3 + i), f"Innbetaling faktura {1041 + i}", r.randint(4000, 65000), _kto(kunde))
    s.inn(date(2025, 5, 19), "Innbetaling faktura 1060", 85000, _kto(c["geir_as"]))
    s.inn(date(2025, 9, 8), "Innbetaling faktura 1071", 132500, _kto(store["Byhus Eiendom AS"]))
    s.inn(date(2025, 11, 3), "Innbetaling faktura 1079", 47800, _kto(store["Kystline Bygg AS"]))
    for m in range(1, 13):
        s.ut(_mnd(m, 9), "Materialer", r.randint(8000, 42000), _kto(store["Kystline Bygg AS"]))
        s.ut(_mnd(m, 18), "Regnskap", 2500, _kto(c["ingrid_enk"]))
        s.ut(_mnd(m, 15), "Mobil", 549, _kto(store["Fjordnett AS"]))
        if m <= 3:
            s.ut(_mnd(m, 10), "Uttak", 15000, _kto(lars))
        if m >= 5:
            s.ut(_mnd(m, 20), "Lønn", 20000, _kto(lars))
        if m in (2, 6, 10):
            s.ut(_mnd(m, 24), "Frakt", r.randint(1800, 5200), _kto(store["Nordvik Logistikk AS"]))
    for m in (6, 7):
        s.ut(_mnd(m, 20), "Lønn sommerjobb", 14500, _kto(emma))
    s.ut(date(2025, 4, 2), "Bilverksted", 11250, _kto(store["Kvikk Bilverksted AS"]))
    s.ut(date(2025, 8, 21), "Rørdeler", 6420, _kto(store["Bergvik Rør og Varme AS"]))
    s.inn(date(2025, 12, 1), "Innbetaling", 3500, _kto(ingrid))
    for i, ukjent in enumerate(d.ukjente_kontoer[4:8]):
        s.ut(_mnd(1 + i * 3, 27), "Betaling leverandør", r.randint(1000, 9000), ukjent)
    s.ut(date(2025, 10, 30), "VISA Byggmakker", 2399, None)
    meta = {"kontonummer": _kto(c["brekke_enk"]), "kontoeier": f"{c['brekke_as']['navn']} (org.nr {c['brekke_as']['orgnr']})"}
    return meta, s.tabell()


EKSEMPLER = {
    "kontoutskrift_lars_brekke_2025": ("Privatperson: brukskonto 2025", lars_brukskonto),
    "kontoutskrift_brekke_snekkerservice_2025": ("Virksomhet: driftskonto 2025", snekker_driftskonto),
}


def som_ark(d: Datasett, navn: str) -> list[dict]:
    _, lag = EKSEMPLER[navn]
    meta, tabell = lag(d)
    rader = [["Kontoutskrift"], ["Kontonummer:", formater_konto(meta["kontonummer"])],
             ["Kontoeier:", meta["kontoeier"]], ["Periode:", "01.01.2025 - 31.12.2025"], [],
             OVERSKRIFT, *tabell]
    return [{"navn": "Kontoutskrift", "rader": rader}]


def som_xlsx(d: Datasett, navn: str) -> bytes:
    return regneark.skriv(som_ark(d, navn), {"Kontoutskrift": {"overskriftsrad": 5, "kolonner": []}})


def som_csv(d: Datasett, navn: str) -> bytes:
    _, lag = EKSEMPLER[navn]
    _, tabell = lag(d)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(OVERSKRIFT)
    for rad in tabell:
        w.writerow(["" if v is None else (str(v).replace(".", ",") if isinstance(v, float) else v) for v in rad])
    return buf.getvalue().encode("utf-8-sig")
