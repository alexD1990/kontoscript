"""Oppslagslogikk: hvem eier en konto på en gitt dato, og hvordan henger eieren sammen med kontoeieren."""
from __future__ import annotations

from datetime import date
from typing import Protocol

from .norsk import formater_konto, normaliser_konto, tolk_dato, tolk_id


class Db(Protocol):
    def hent(self, sql: str, params: tuple = ()) -> list[dict]: ...


TYPE_PERSON = "Person"

# ---------------------------------------------------------------- eieroppslag

EIER_SQL = """
SELECT k.kontonummer, k.bank, k.kontotype, ke.gyldig_fra, ke.gyldig_til,
       p.id AS person_id, p.fnr, p.fornavn || ' ' || p.etternavn AS person_navn,
       v.id AS virksomhet_id, v.orgnr, v.navn AS virksomhet_navn, v.orgform
FROM konto k
JOIN konto_eier ke ON ke.konto_id = k.id
LEFT JOIN person p ON p.id = ke.person_id
LEFT JOIN virksomhet v ON v.id = ke.virksomhet_id
WHERE k.kontonummer = ANY(%s)
ORDER BY k.kontonummer, ke.gyldig_fra
"""


def _gyldig(rad: dict, dato: date) -> bool:
    return rad["gyldig_fra"] <= dato and (rad["gyldig_til"] is None or rad["gyldig_til"] > dato)


def _eier(rad: dict) -> dict:
    if rad["person_id"] is not None:
        return {"node": ("P", rad["person_id"]), "type": TYPE_PERSON, "navn": rad["person_navn"], "id": rad["fnr"]}
    return {"node": ("V", rad["virksomhet_id"]), "type": rad["orgform"], "navn": rad["virksomhet_navn"],
            "id": rad["orgnr"]}


def finn_eiere(db: Db, elementer: list[dict]) -> list[dict]:
    """elementer: [{"verdi": <kontonummer i fritt format>, "dato": <valgfri dato>}]

    Returnerer én rad per element i samme rekkefølge. Status: ok | ikke_funnet | ugyldig | tom |
    ingen_eier_pa_dato.
    """
    tolket = []
    for e in elementer:
        nr, status = normaliser_konto(e.get("verdi"))
        tolket.append((nr, status, tolk_dato(e.get("dato"))))
    unike = sorted({nr for nr, status, _ in tolket if status == "ok"})
    per_konto: dict[str, list[dict]] = {}
    if unike:
        for rad in db.hent(EIER_SQL, (unike,)):
            per_konto.setdefault(rad["kontonummer"].strip(), []).append(rad)

    ut = []
    for nr, status, dato in tolket:
        svar = {"status": status, "kontonummer": formater_konto(nr) if nr else None, "eiere": [],
                "bank": None, "kontotype": None, "merknad": None}
        if status != "ok":
            if status == "ugyldig":
                svar["merknad"] = "Ugyldig kontonummer (kontrollsiffer eller format)"
            ut.append(svar)
            continue
        rader = per_konto.get(nr)
        if not rader:
            svar.update(status="ikke_funnet", merknad="Kontonummeret finnes ikke i registeret")
            ut.append(svar)
            continue
        svar.update(bank=rader[0]["bank"], kontotype=rader[0]["kontotype"])
        if dato:
            aktuelle = [r for r in rader if _gyldig(r, dato)]
        else:
            aktuelle = [r for r in rader if r["gyldig_til"] is None] or [rader[-1]]
        if not aktuelle:
            svar.update(status="ingen_eier_pa_dato",
                        merknad=f"Ingen registrert eier {dato.strftime('%d.%m.%Y')}")
        else:
            svar["eiere"] = [_eier(r) for r in aktuelle]
            if len({r["gyldig_fra"] for r in rader}) > 1 or any(r["gyldig_til"] for r in rader):
                svar["merknad"] = "Kontoen har skiftet eier" + ("" if dato else " (viser nåværende eier)")
        ut.append(svar)
    return ut


# ---------------------------------------------------------------- relasjonsgraf

RELASJON_SQL = """
SELECT r.person_id, r.relatert_person_id, r.relasjon, p.fornavn || ' ' || p.etternavn AS navn
FROM person_relasjon r JOIN person p ON p.id = r.relatert_person_id
WHERE r.person_id = ANY(%s) AND r.gyldig_til IS NULL
"""
ROLLE_FRA_PERSON_SQL = """
SELECT r.person_id, r.virksomhet_id, r.rolle, r.gyldig_til, v.navn
FROM rolle r JOIN virksomhet v ON v.id = r.virksomhet_id
WHERE r.person_id = ANY(%s)
ORDER BY r.gyldig_til NULLS FIRST
"""
ROLLE_FRA_VIRKSOMHET_SQL = """
SELECT r.person_id, r.virksomhet_id, r.rolle, r.gyldig_til, p.fornavn || ' ' || p.etternavn AS navn
FROM rolle r JOIN person p ON p.id = r.person_id
WHERE r.virksomhet_id = ANY(%s)
ORDER BY r.gyldig_til NULLS FIRST
"""

POSSESSIV = {"ektefelle": "Ektefelles", "samboer": "Samboers", "barn": "Barns", "forelder": "Forelders",
             "søsken": "Søskens", "innehaver": "Innehavers", "daglig leder": "Daglig leders",
             "styreleder": "Styreleders", "styremedlem": "Styremedlems", "deltaker": "Deltakers",
             "reell rettighetshaver": "Reell rettighetshavers"}
ROLLE_REKKEFOLGE = ["innehaver", "daglig leder", "styreleder", "deltaker", "styremedlem", "reell rettighetshaver"]


def _tidligere(gyldig_til: date | None, dato: date | None) -> bool:
    return gyldig_til is not None and (dato is None or gyldig_til <= dato)


def _sorter_roller(roller: list[tuple[str, date | None]], dato: date | None) -> list[tuple[str, bool]]:
    """Aktive roller først, deretter i fast rekkefølge. Én oppføring per rolle."""
    beste: dict[str, bool] = {}
    for rolle, til in roller:
        tidligere = _tidligere(til, dato)
        beste[rolle] = beste.get(rolle, True) and tidligere
    return sorted(beste.items(), key=lambda x: (x[1], ROLLE_REKKEFOLGE.index(x[0])))


def _roller_tekst(roller, dato: date | None) -> str:
    return ", ".join(r + (" (tidligere)" if t else "") for r, t in _sorter_roller(roller, dato))


class Graf:
    """Bredde-først-søk utover fra kontoeieren. Kanter lastes fra databasen ett ledd om gangen."""

    def __init__(self, db: Db, start: list[tuple[str, int]], navn: dict, maks_ledd: int):
        self.db = db
        self.navn = dict(navn)
        self.forelder: dict[tuple, tuple | None] = {n: None for n in start}
        self.kant: dict[tuple, dict] = {}
        self.ledd: dict[tuple, int] = {n: 0 for n in start}
        frontier = list(start)
        for nivaa in range(1, maks_ledd + 1):
            frontier = self._utvid(frontier, nivaa)
            if not frontier:
                break

    def _legg_til(self, fra, til, kant, nivaa, neste):
        if til in self.forelder:
            return
        self.forelder[til] = fra
        self.kant[til] = kant
        self.ledd[til] = nivaa
        neste.append(til)

    def _utvid(self, frontier, nivaa):
        neste: list[tuple] = []
        personer = [i for t, i in frontier if t == "P"]
        virksomheter = [i for t, i in frontier if t == "V"]
        if personer:
            for r in self.db.hent(RELASJON_SQL, (personer,)):
                til = ("P", r["relatert_person_id"])
                self.navn.setdefault(til, r["navn"])
                self._legg_til(("P", r["person_id"]), til, {"type": "familie", "relasjon": r["relasjon"]}, nivaa, neste)
            grupper: dict[tuple, list] = {}
            for r in self.db.hent(ROLLE_FRA_PERSON_SQL, (personer,)):
                til = ("V", r["virksomhet_id"])
                self.navn.setdefault(til, r["navn"])
                grupper.setdefault((("P", r["person_id"]), til), []).append((r["rolle"], r["gyldig_til"]))
            for (fra, til), roller in grupper.items():
                self._legg_til(fra, til, {"type": "rolle_i", "roller": roller}, nivaa, neste)
        if virksomheter:
            grupper = {}
            for r in self.db.hent(ROLLE_FRA_VIRKSOMHET_SQL, (virksomheter,)):
                til = ("P", r["person_id"])
                self.navn.setdefault(til, r["navn"])
                grupper.setdefault((("V", r["virksomhet_id"]), til), []).append((r["rolle"], r["gyldig_til"]))
            for (fra, til), roller in grupper.items():
                self._legg_til(fra, til, {"type": "har_rolle", "roller": roller}, nivaa, neste)
        return neste

    def sti(self, node) -> list[tuple[tuple, dict | None]]:
        steg = []
        while node is not None:
            steg.append((node, self.kant.get(node)))
            node = self.forelder[node]
        return list(reversed(steg))


def _kantetikett(kant: dict, dato) -> str:
    if kant["type"] == "familie":
        return kant["relasjon"]
    if kant["type"] == "rolle_i":
        return _roller_tekst(kant["roller"], dato) + " i"
    return "har " + _roller_tekst(kant["roller"], dato)


def _hovedrolle(kant: dict, dato) -> str:
    if kant["type"] == "familie":
        return kant["relasjon"]
    return _sorter_roller(kant["roller"], dato)[0][0]


def beskriv(graf: Graf, node, dato: date | None = None) -> tuple[str, str, int]:
    """Returnerer (kort relasjon, full sti, antall ledd)."""
    steg = graf.sti(node)
    ledd = len(steg) - 1
    sti = graf.navn[steg[0][0]]
    for n, kant in steg[1:]:
        sti += f" → ({_kantetikett(kant, dato)}) {graf.navn[n]}"
    kanter = [k for _, k in steg[1:]]
    if ledd == 1:
        k = kanter[0]
        if k["type"] == "familie":
            kort = k["relasjon"].capitalize()
        elif k["type"] == "rolle_i":
            kort = "Eget foretak" if _hovedrolle(k, dato) == "innehaver" else f"Kontoeier er {_roller_tekst(k['roller'], dato)}"
        else:
            kort = f"{_roller_tekst(k['roller'], dato).capitalize()} hos kontoeier"
    else:
        a, b = kanter[0], kanter[-1]
        start = POSSESSIV.get(_hovedrolle(a, dato), "Indirekte")
        if b["type"] == "familie":
            kort = f"{start} {b['relasjon']}"
        elif b["type"] == "rolle_i":
            kort = f"{start} virksomhet ({_roller_tekst(b['roller'], dato)})"
        else:
            kort = f"{_roller_tekst(b['roller'], dato).capitalize()} i {graf.navn[steg[1][0]]}"
        if ledd > 2:
            kort += f" ({ledd} ledd)"
    return kort, sti, ledd


def _finn_kontoeier(db: Db, kontoeier: str) -> tuple[list[tuple], dict]:
    kandidater = tolk_id(kontoeier)
    if not kandidater:
        raise ValueError("Kontoeier må være et kontonummer, et organisasjonsnummer eller et fødselsnummer")
    for typ, verdi in kandidater:
        if typ == "fnr":
            rader = db.hent("SELECT id, fornavn || ' ' || etternavn AS navn FROM person WHERE fnr = %s", (verdi,))
            noder = {("P", r["id"]): r["navn"] for r in rader}
        elif typ == "orgnr":
            rader = db.hent("SELECT id, navn FROM virksomhet WHERE orgnr = %s", (verdi,))
            noder = {("V", r["id"]): r["navn"] for r in rader}
        else:
            eiere = finn_eiere(db, [{"verdi": verdi}])[0]["eiere"]
            noder = {e["node"]: e["navn"] for e in eiere}
        if noder:
            return list(noder), noder
    return [], {}


def finn_relasjoner(db: Db, kontoeier: str, elementer: list[dict], maks_ledd: int = 2) -> dict:
    start, navn = _finn_kontoeier(db, kontoeier)
    if not start:
        raise ValueError("Fant ikke kontoeieren i registeret")
    graf = Graf(db, start, navn, max(1, min(maks_ledd, 3)))
    resultater = finn_eiere(db, elementer)
    for res, element in zip(resultater, elementer):
        res.update(relasjon=None, sti=None, ledd=None)
        if not res["eiere"]:
            continue
        egne = [e for e in res["eiere"] if e["node"] in start]
        if egne:
            andre = [e["navn"] for e in res["eiere"] if e["node"] not in start]
            res.update(relasjon="Egen konto" + (f" (felles med {', '.join(andre)})" if andre else ""), ledd=0,
                       sti=" / ".join(e["navn"] for e in res["eiere"]))
            continue
        kandidater = [e["node"] for e in res["eiere"] if e["node"] in graf.ledd]
        if not kandidater:
            res.update(relasjon="Ingen kjent relasjon")
            continue
        beste = min(kandidater, key=lambda n: graf.ledd[n])
        kort, sti, ledd = beskriv(graf, beste, tolk_dato(element.get("dato")))
        if len(res["eiere"]) > 1:
            kort += " (felleskonto)"
        res.update(relasjon=kort, sti=sti, ledd=ledd)
    return {"kontoeier": [navn[n] for n in start], "resultater": resultater}


def offentlig(resultater: list[dict]) -> list[dict]:
    """Fjerner interne grafnøkler før svaret sendes ut."""
    for r in resultater:
        for e in r["eiere"]:
            e.pop("node", None)
    return resultater
