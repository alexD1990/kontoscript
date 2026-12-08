"""Deterministisk generator for syntetiske personer, virksomheter, kontoer og relasjoner.

Alle data er oppdiktet. Fødselsnumre følger Tenor-konvensjonen (måned + 80), slik at de
ikke kan forveksles med ekte fødselsnumre. Samme FRO (seed) gir alltid samme datasett,
slik at eksempel-kontoutskriftene alltid stemmer med databasen.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from .norsk import FNR_VEKTER_1, FNR_VEKTER_2, KONTO_VEKTER, ORGNR_VEKTER, mod11

FRO = 20251208

FORNAVN_K = ["Kari", "Ingrid", "Anne", "Marit", "Hilde", "Silje", "Ida", "Nora", "Emma", "Sofie",
             "Thea", "Maja", "Ingeborg", "Ragnhild", "Solveig", "Tone", "Camilla", "Hanne", "Linn",
             "Astrid", "Sigrid", "Live", "Frida", "Mari", "Tuva", "Vilde", "Eli", "Berit", "Randi", "Åse"]
FORNAVN_M = ["Ola", "Per", "Lars", "Jan", "Knut", "Bjørn", "Arne", "Erik", "Jonas", "Magnus",
             "Henrik", "Sander", "Emil", "Tobias", "Kristian", "Geir", "Rune", "Trond", "Øyvind", "Stian",
             "Håkon", "Sindre", "Aksel", "Filip", "Even", "Odd", "Terje", "Svein", "Morten", "Eirik"]
ETTERNAVN = ["Hansen", "Johansen", "Olsen", "Larsen", "Andersen", "Pedersen", "Nilsen", "Kristiansen",
             "Jensen", "Karlsen", "Johnsen", "Pettersen", "Eriksen", "Berg", "Haugen", "Hagen",
             "Johannessen", "Andreassen", "Jacobsen", "Dahl", "Jørgensen", "Halvorsen", "Henriksen",
             "Lund", "Sørensen", "Moen", "Gundersen", "Iversen", "Strand", "Solberg", "Bakke",
             "Lie", "Rønning", "Fjeld", "Myhre", "Aune", "Holm", "Brekke", "Vik", "Nygård"]
GATER = ["Storgata", "Kirkeveien", "Skolegata", "Fjordveien", "Bjørkeveien", "Granlia", "Bekkeveien",
         "Sjøgata", "Furuveien", "Lyngveien", "Elvegata", "Torggata", "Bakkeveien", "Rosenlund"]
STEDER = [("6100", "Bergvik"), ("6101", "Bergvik"), ("6110", "Austvik"), ("6120", "Nordstrand"),
          ("6130", "Lillevik"), ("6140", "Fjellset"), ("6150", "Holmøy"), ("6160", "Sørli")]
BANKER = [("9601", "Fjordbanken"), ("9612", "Fjordbanken"), ("9624", "Nordlys Sparebank"),
          ("9638", "Kystbanken"), ("9645", "Vestvik Sparebank"), ("9659", "Bergvik Sparebank")]
ENK_BRANSJER = ["Snekker", "Rørlegger", "Elektro", "Regnskap", "Frisør", "Maling", "Rådgivning",
                "Foto", "Transport", "Hagestell", "Grafisk", "Massasje", "Bygg", "Tannhelse", "IT"]
AS_BRANSJER = ["Bygg", "Eiendom", "Holding", "Invest", "Consulting", "Transport", "Elektro",
               "Maskin", "Handel", "Regnskap", "Utvikling", "Service", "Marine", "Data", "Mat"]
STORE_AS = [("Matkroken AS", "Dagligvare"), ("Nordlys Energi AS", "Strøm"), ("Fjordnett AS", "Telekom"),
            ("Trygg Forsikring AS", "Forsikring"), ("Byhus Eiendom AS", "Utleie"),
            ("Kvikk Bilverksted AS", "Bilverksted"), ("Bergvik Treningssenter AS", "Trening"),
            ("Apotekhjørnet AS", "Apotek"), ("Strømmeriet AS", "Strømmetjenester"),
            ("Kystline Bygg AS", "Bygg"), ("Vestvik Industri AS", "Industri"),
            ("Bergvik Rør og Varme AS", "VVS"), ("Nordvik Logistikk AS", "Logistikk"),
            ("Havbris Restaurant AS", "Restaurant"), ("Lillevik Barnehage AS", "Barnehage")]

STICHTAG = date(2025, 1, 1)  # referansedato for alder i genereringen


@dataclass
class Datasett:
    personer: list[dict] = field(default_factory=list)
    virksomheter: list[dict] = field(default_factory=list)
    kontoer: list[dict] = field(default_factory=list)
    konto_eiere: list[dict] = field(default_factory=list)
    roller: list[dict] = field(default_factory=list)
    relasjoner: list[dict] = field(default_factory=list)
    caser: dict = field(default_factory=dict)       # navngitte personer/virksomheter til eksemplene
    ukjente_kontoer: list[str] = field(default_factory=list)  # gyldige, men ikke registrert


class Generator:
    def __init__(self, fro: int = FRO):
        self.r = random.Random(fro)
        self.d = Datasett()
        self._brukte: set[str] = set()

    # ---------- identifikatorer ----------
    def _unik(self, lag) -> str:
        while True:
            v = lag()
            if v and v not in self._brukte:
                self._brukte.add(v)
                return v

    def _fnr(self, fdato: date) -> str:
        def lag():
            ind = self.r.randint(0, 499) if fdato.year < 2000 else self.r.randint(500, 999)
            base = f"{fdato.day:02d}{fdato.month + 80:02d}{fdato.year % 100:02d}{ind:03d}"
            k1 = mod11(base, FNR_VEKTER_1)
            if k1 is None:
                return None
            k2 = mod11(base + str(k1), FNR_VEKTER_2)
            return None if k2 is None else f"{base}{k1}{k2}"
        return self._unik(lag)

    def _orgnr(self) -> str:
        def lag():
            base = str(self.r.choice((8, 9))) + "".join(str(self.r.randint(0, 9)) for _ in range(7))
            k = mod11(base, ORGNR_VEKTER)
            return None if k is None else base + str(k)
        return self._unik(lag)

    def _kontonr(self, regnr: str | None = None) -> str:
        def lag():
            reg = regnr or self.r.choice(BANKER)[0]
            base = reg + "".join(str(self.r.randint(0, 9)) for _ in range(6))
            k = mod11(base, KONTO_VEKTER)
            return None if k is None else base + str(k)
        return self._unik(lag)

    def _dato(self, fra: date, til: date) -> date:
        return fra + timedelta(days=self.r.randint(0, max(0, (til - fra).days)))

    def _adresse(self):
        postnr, sted = self.r.choice(STEDER)
        return f"{self.r.choice(GATER)} {self.r.randint(1, 120)}", postnr, sted

    # ---------- entiteter ----------
    def person(self, kjonn: str | None = None, etternavn: str | None = None,
               fodt_fra: date = date(1950, 1, 1), fodt_til: date = date(2000, 12, 31),
               adresse=None, fornavn: str | None = None) -> dict:
        kjonn = kjonn or self.r.choice("KM")
        fdato = self._dato(fodt_fra, fodt_til)
        adr, postnr, sted = adresse or self._adresse()
        p = {"id": len(self.d.personer) + 1, "fnr": self._fnr(fdato),
             "fornavn": fornavn or self.r.choice(FORNAVN_K if kjonn == "K" else FORNAVN_M),
             "etternavn": etternavn or self.r.choice(ETTERNAVN), "fodselsdato": fdato,
             "adresse": adr, "postnr": postnr, "poststed": sted, "kjonn": kjonn}
        self.d.personer.append(p)
        return p

    def virksomhet(self, navn: str, orgform: str, bransje: str, stiftet: date,
                   opphort: date | None = None) -> dict:
        adr, postnr, sted = self._adresse()
        v = {"id": len(self.d.virksomheter) + 1, "orgnr": self._orgnr(), "navn": navn,
             "orgform": orgform, "bransje": bransje, "stiftet": stiftet, "opphort": opphort,
             "adresse": adr, "postnr": postnr, "poststed": sted}
        self.d.virksomheter.append(v)
        return v

    def konto(self, kontotype: str, opprettet: date, eiere: list[tuple[str, dict]],
              gyldig_fra: date | None = None, gyldig_til: date | None = None) -> dict:
        regnr, bank = self.r.choice(BANKER)
        k = {"id": len(self.d.kontoer) + 1, "kontonummer": self._kontonr(regnr), "bank": bank,
             "kontotype": kontotype, "opprettet": opprettet}
        self.d.kontoer.append(k)
        for typ, eier in eiere:
            self.eier(k, typ, eier, gyldig_fra or opprettet, gyldig_til)
        return k

    def eier(self, konto: dict, typ: str, eier: dict, fra: date, til: date | None = None):
        self.d.konto_eiere.append({
            "id": len(self.d.konto_eiere) + 1, "konto_id": konto["id"],
            "person_id": eier["id"] if typ == "person" else None,
            "virksomhet_id": eier["id"] if typ == "virksomhet" else None,
            "gyldig_fra": fra, "gyldig_til": til})

    def rolle(self, person: dict, virksomhet: dict, rolle: str, fra: date,
              til: date | None = None, andel: float | None = None):
        self.d.roller.append({"id": len(self.d.roller) + 1, "person_id": person["id"],
                              "virksomhet_id": virksomhet["id"], "rolle": rolle,
                              "eierandel": andel, "gyldig_fra": fra, "gyldig_til": til})

    def relasjon(self, a: dict, b: dict, a_til_b: str, b_til_a: str, fra: date | None = None):
        """a_til_b: hva b er for a (f.eks. 'barn')."""
        for p, q, rel in ((a, b, a_til_b), (b, a, b_til_a)):
            self.d.relasjoner.append({"id": len(self.d.relasjoner) + 1, "person_id": p["id"],
                                      "relatert_person_id": q["id"], "relasjon": rel,
                                      "gyldig_fra": fra, "gyldig_til": None})

    @staticmethod
    def voksen_fra(p: dict) -> date:
        f = p["fodselsdato"]
        return date(f.year + 18, f.month, min(f.day, 28))

    def personlige_kontoer(self, p: dict) -> list[dict]:
        alder = (STICHTAG - p["fodselsdato"]).days // 365
        start = max(self.voksen_fra(p), date(2005, 1, 1)) if alder >= 18 else p["fodselsdato"]
        if alder < 18:
            if self.r.random() < 0.6:
                return [self.konto("Sparekonto barn", self._dato(start, date(2024, 6, 1)), [("person", p)])]
            return []
        kontoer = [self.konto("Brukskonto", self._dato(start, date(2023, 12, 31)), [("person", p)])]
        if self.r.random() < 0.75:
            kontoer.append(self.konto("Sparekonto", self._dato(start, date(2024, 6, 1)), [("person", p)]))
        if alder < 34 and self.r.random() < 0.5:
            kontoer.append(self.konto("BSU", self._dato(start, date(2024, 6, 1)), [("person", p)]))
        return kontoer

    # ---------- husholdninger ----------
    def husholdning(self, voksen1: dict | None = None, partner: str | None = None,
                    antall_barn: int | None = None) -> dict:
        adr = self._adresse()
        a = voksen1 or self.person(adresse=adr)
        h = {"voksne": [a], "barn": []}
        partner = partner if partner is not None else (
            self.r.choice(["ektefelle", "ektefelle", "ektefelle", "samboer", "samboer"])
            if self.r.random() < 0.7 else "")
        if partner:
            b_kjonn = "M" if a["kjonn"] == "K" else "K"
            b_etternavn = a["etternavn"] if partner == "ektefelle" and self.r.random() < 0.7 else None
            fa = a["fodselsdato"]
            b = self.person(kjonn=b_kjonn, etternavn=b_etternavn, adresse=adr,
                            fodt_fra=max(date(1945, 1, 1), fa - timedelta(days=365 * 6)),
                            fodt_til=min(date(2001, 12, 31), fa + timedelta(days=365 * 6)))
            self.relasjon(a, b, partner, partner, fra=self._dato(max(self.voksen_fra(a), self.voksen_fra(b)), date(2023, 1, 1)))
            h["voksne"].append(b)
        eldst = min(p["fodselsdato"] for p in h["voksne"])
        if antall_barn is None:
            antall_barn = self.r.choice([0, 1, 2, 2, 3]) if eldst.year < 1997 else 0
        for _ in range(antall_barn):
            fra = date(eldst.year + 24, 1, 1)
            til = min(date(eldst.year + 40, 12, 31), date(2024, 6, 30))
            if fra > til:
                break
            barn = self.person(etternavn=h["voksne"][0]["etternavn"], fodt_fra=fra, fodt_til=til,
                               adresse=adr)
            for forelder in h["voksne"]:
                self.relasjon(forelder, barn, "barn", "forelder", fra=barn["fodselsdato"])
            for sosken in h["barn"]:
                self.relasjon(sosken, barn, "søsken", "søsken", fra=barn["fodselsdato"])
            h["barn"].append(barn)
        for p in h["voksne"] + h["barn"]:
            p["_kontoer"] = self.personlige_kontoer(p)
        if len(h["voksne"]) == 2 and self.r.random() < 0.4:
            a, b = h["voksne"]
            start = max(self.voksen_fra(a), self.voksen_fra(b), date(2008, 1, 1))
            felles = self.konto("Felleskonto", self._dato(start, date(2024, 1, 1)), [("person", a), ("person", b)])
            h["felleskonto"] = felles
        return h

    # ---------- virksomheter ----------
    def enk(self, innehaver: dict, bransje: str | None = None, stiftet: date | None = None,
            opphort: date | None = None) -> dict:
        bransje = bransje or self.r.choice(ENK_BRANSJER)
        stiftet = stiftet or self._dato(max(self.voksen_fra(innehaver), date(2000, 1, 1)), date(2024, 6, 1))
        v = self.virksomhet(f"{innehaver['fornavn']} {innehaver['etternavn']} {bransje}", "ENK",
                            bransje, stiftet, opphort)
        self.rolle(innehaver, v, "innehaver", stiftet, opphort, 100)
        v["_kontoer"] = [self.konto("Driftskonto", stiftet, [("virksomhet", v)], gyldig_til=opphort)]
        return v

    def aksjeselskap(self, navn: str, bransje: str, eiere: list[tuple[dict, float]],
                     daglig_leder: dict, styreleder: dict, styremedlemmer: list[dict],
                     stiftet: date | None = None, antall_kontoer: int = 1) -> dict:
        stiftet = stiftet or self._dato(date(1995, 1, 1), date(2024, 6, 1))
        v = self.virksomhet(navn, "AS", bransje, stiftet)
        tidligst = lambda p: max(stiftet, self.voksen_fra(p))
        self.rolle(daglig_leder, v, "daglig leder", tidligst(daglig_leder))
        self.rolle(styreleder, v, "styreleder", tidligst(styreleder))
        for m in styremedlemmer:
            self.rolle(m, v, "styremedlem", tidligst(m))
        for p, andel in eiere:
            if andel >= 25:
                self.rolle(p, v, "reell rettighetshaver", tidligst(p), andel=andel)
        v["_kontoer"] = [self.konto("Driftskonto", stiftet, [("virksomhet", v)])]
        for _ in range(antall_kontoer - 1):
            v["_kontoer"].append(self.konto(self.r.choice(["Skattetrekkskonto", "Sparekonto bedrift"]),
                                            self._dato(stiftet, date(2024, 6, 1)), [("virksomhet", v)]))
        return v

    # ---------- hele datasettet ----------
    def lag(self) -> Datasett:
        r = self.r
        husholdninger = [self.husholdning() for _ in range(230)]
        voksne = [p for h in husholdninger for p in h["voksne"]
                  if p["fodselsdato"] < date(1998, 1, 1)]

        # Store, "anonyme" selskaper som typisk dukker opp som motpart i kontoutskrifter
        store = {}
        for navn, bransje in STORE_AS:
            leder, styre = r.sample(voksne, 2)
            store[navn] = self.aksjeselskap(navn, bransje, [], leder, styre, r.sample(voksne, 2),
                                            stiftet=self._dato(date(1990, 1, 1), date(2015, 1, 1)),
                                            antall_kontoer=2)

        # Enkeltpersonforetak
        for p in r.sample(voksne, 75):
            self.enk(p)

        # Små og familieeide aksjeselskap
        for h in r.sample([h for h in husholdninger if h["voksne"][0] in voksne], 70):
            a = h["voksne"][0]
            partner = h["voksne"][1] if len(h["voksne"]) > 1 else None
            navn = f"{a['etternavn']} {r.choice(AS_BRANSJER)} AS"
            if any(v["navn"] == navn for v in self.d.virksomheter):
                navn = f"{a['etternavn']} & {r.choice(ETTERNAVN)} {r.choice(AS_BRANSJER)} AS"
            eiere = [(a, 100.0)] if not partner or r.random() < 0.5 else [(a, 50.0), (partner, 50.0)]
            styre = [partner] if partner and r.random() < 0.6 else []
            self.aksjeselskap(navn, navn.split()[-2], eiere, a, r.choice([a, a, partner or a]),
                              [m for m in styre if m is not None], antall_kontoer=r.choice([1, 1, 2]))

        # Ansvarlige selskap med 2-3 deltakere
        for _ in range(8):
            deltakere = r.sample(voksne, r.choice([2, 3]))
            stiftet = self._dato(date(2005, 1, 1), date(2023, 1, 1))
            v = self.virksomhet(" & ".join(p["etternavn"] for p in deltakere) + " ANS", "ANS",
                                r.choice(ENK_BRANSJER), stiftet)
            for p in deltakere:
                self.rolle(p, v, "deltaker", max(stiftet, self.voksen_fra(p)), andel=round(100 / len(deltakere), 2))
            self.konto("Driftskonto", stiftet, [("virksomhet", v)])

        # Samvirke / borettslag
        for navn in ("Bergvik Boligbyggelag SA", "Fjellset Borettslag SA", "Kystfisk SA"):
            v = self.virksomhet(navn, "SA", "Samvirke", self._dato(date(1980, 1, 1), date(2010, 1, 1)))
            leder = r.choice(voksne)
            self.rolle(leder, v, "styreleder", max(v["stiftet"], self.voksen_fra(leder)))
            self.konto("Driftskonto", v["stiftet"], [("virksomhet", v)])

        # ENK som er gjort om til AS: kontoen bytter eier på en bestemt dato
        for p in r.sample(voksne, 8):
            byttedato = self._dato(date(2023, 1, 1), date(2025, 6, 1))
            gammel = self.enk(p, stiftet=self._dato(date(2010, 1, 1), date(2020, 1, 1)), opphort=byttedato)
            ny = self.aksjeselskap(f"{p['etternavn']} {gammel['bransje']} AS", gammel["bransje"],
                                   [(p, 100.0)], p, p, [], stiftet=byttedato)
            self.eier(gammel["_kontoer"][0], "virksomhet", ny, byttedato)

        # Tidligere daglige ledere (avsluttede roller)
        for v in r.sample([v for v in self.d.virksomheter if v["orgform"] == "AS"], 20):
            p = r.choice(voksne)
            fra = max(v["stiftet"], self.voksen_fra(p))
            self.rolle(p, v, "daglig leder", fra, self._dato(fra, date(2023, 1, 1)))

        self._lag_caser(store, voksne)

        # Gyldige kontonumre som ikke er registrert på noen (motparter vi ikke kjenner)
        self.d.ukjente_kontoer = [self._kontonr() for _ in range(12)]
        return self.d

    def _lag_caser(self, store: dict, voksne: list[dict]):
        """Konstruerer to familier med kjent struktur som eksempel-kontoutskriftene bygger på."""
        r = self.r
        # Hovedperson: Lars Brekke, gift med Ingrid, to barn (ett voksent), bror Geir.
        forelder_h = self.husholdning(
            voksen1=self.person(kjonn="M", fornavn="Arne", etternavn="Brekke",
                                fodt_fra=date(1948, 1, 1), fodt_til=date(1952, 12, 31)),
            partner="ektefelle", antall_barn=0)
        lars = self.person(kjonn="M", fornavn="Lars", etternavn="Brekke",
                           fodt_fra=date(1978, 3, 1), fodt_til=date(1978, 9, 30))
        geir = self.person(kjonn="M", fornavn="Geir", etternavn="Brekke",
                           fodt_fra=date(1981, 1, 1), fodt_til=date(1981, 12, 31))
        for barn in (lars, geir):
            for f in forelder_h["voksne"]:
                self.relasjon(f, barn, "barn", "forelder", fra=barn["fodselsdato"])
        self.relasjon(lars, geir, "søsken", "søsken", fra=geir["fodselsdato"])
        geir["_kontoer"] = self.personlige_kontoer(geir)

        h = self.husholdning(voksen1=lars, partner="ektefelle", antall_barn=0)
        ingrid = h["voksne"][1]
        ingrid.update(fornavn="Ingrid", kjonn="K", etternavn="Brekke")
        emma = self.person(kjonn="K", fornavn="Emma", etternavn="Brekke",
                           fodt_fra=date(2003, 2, 1), fodt_til=date(2003, 10, 1))
        jonas = self.person(kjonn="M", fornavn="Jonas", etternavn="Brekke",
                            fodt_fra=date(2012, 1, 1), fodt_til=date(2012, 12, 1))
        for barn in (emma, jonas):
            for f in (lars, ingrid):
                self.relasjon(f, barn, "barn", "forelder", fra=barn["fodselsdato"])
        self.relasjon(emma, jonas, "søsken", "søsken", fra=jonas["fodselsdato"])
        emma["_kontoer"] = self.personlige_kontoer(emma)
        jonas["_kontoer"] = [self.konto("Sparekonto barn", date(2013, 1, 15), [("person", jonas)])]
        if "felleskonto" not in h:
            h["felleskonto"] = self.konto("Felleskonto", date(2010, 5, 3), [("person", lars), ("person", ingrid)])
        if len(lars["_kontoer"]) < 2:
            lars["_kontoer"].append(self.konto("Sparekonto", date(2009, 2, 1), [("person", lars)]))

        # Lars' snekkerfirma: ENK fram til 1. april 2025, deretter AS med samme driftskonto.
        bytte = date(2025, 4, 1)
        brekke_enk = self.enk(lars, "Snekker", stiftet=date(2014, 8, 1), opphort=bytte)
        brekke_as = self.aksjeselskap("Brekke Snekkerservice AS", "Snekker", [(lars, 70.0), (ingrid, 30.0)],
                                      lars, lars, [ingrid], stiftet=bytte)
        self.eier(brekke_enk["_kontoer"][0], "virksomhet", brekke_as, bytte)
        # Geir har et eget AS der Lars sitter i styret
        geir_as = self.aksjeselskap("Brekke Eiendom AS", "Eiendom", [(geir, 100.0)], geir, geir, [lars],
                                    stiftet=date(2016, 3, 1), antall_kontoer=1)
        # Ingrid har et ENK
        ingrid_enk = self.enk(ingrid, "Regnskap", stiftet=date(2019, 1, 1))
        # Arbeidsgiver
        arbeidsgiver = store["Vestvik Industri AS"]

        # Tilfeldige, urelaterte privatpersoner (Lars sender penger til venner o.l.)
        lars_nettverk = {p["id"] for p in (lars, ingrid, emma, jonas, geir, *forelder_h["voksne"])}
        venner = [p for p in voksne if p["id"] not in lars_nettverk and p.get("_kontoer")][:6]
        kunder = [p for p in voksne if p["id"] not in lars_nettverk and p.get("_kontoer")][6:20]

        self.d.caser = {
            "lars": lars, "ingrid": ingrid, "emma": emma, "jonas": jonas, "geir": geir,
            "foreldre": forelder_h["voksne"], "felleskonto": h["felleskonto"],
            "brekke_enk": brekke_enk, "brekke_as": brekke_as, "geir_as": geir_as,
            "ingrid_enk": ingrid_enk, "arbeidsgiver": arbeidsgiver, "store": store,
            "venner": venner, "kunder": kunder, "byttedato": bytte,
        }


def lag_datasett(fro: int = FRO) -> Datasett:
    return Generator(fro).lag()


# ---------- SQL ----------
def _sql_verdi(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, date):
        return f"'{v.isoformat()}'"
    return "'" + str(v).replace("'", "''") + "'"


TABELLER = {
    "person": ("personer", ["id", "fnr", "fornavn", "etternavn", "fodselsdato", "adresse", "postnr", "poststed"]),
    "virksomhet": ("virksomheter", ["id", "orgnr", "navn", "orgform", "bransje", "stiftet", "opphort", "adresse", "postnr", "poststed"]),
    "konto": ("kontoer", ["id", "kontonummer", "bank", "kontotype", "opprettet"]),
    "konto_eier": ("konto_eiere", ["id", "konto_id", "person_id", "virksomhet_id", "gyldig_fra", "gyldig_til"]),
    "rolle": ("roller", ["id", "person_id", "virksomhet_id", "rolle", "eierandel", "gyldig_fra", "gyldig_til"]),
    "person_relasjon": ("relasjoner", ["id", "person_id", "relatert_person_id", "relasjon", "gyldig_fra", "gyldig_til"]),
}


def til_sql(d: Datasett) -> str:
    deler = ["BEGIN;"]
    for tabell, (attr, kolonner) in TABELLER.items():
        rader = getattr(d, attr)
        for i in range(0, len(rader), 500):
            verdier = ",\n".join("(" + ", ".join(_sql_verdi(rad[k]) for k in kolonner) + ")"
                                 for rad in rader[i:i + 500])
            deler.append(f"INSERT INTO {tabell} ({', '.join(kolonner)}) VALUES\n{verdier};")
        deler.append(f"SELECT setval(pg_get_serial_sequence('{tabell}', 'id'), {max(len(rader), 1)});")
    deler.append("COMMIT;")
    return "\n".join(deler)
