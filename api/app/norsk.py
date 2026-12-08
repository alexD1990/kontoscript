"""Norske identifikatorer: kontrollsiffer (MOD11), normalisering og datoparsing."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

KONTO_VEKTER = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)
ORGNR_VEKTER = (3, 2, 7, 6, 5, 4, 3, 2)
FNR_VEKTER_1 = (3, 7, 6, 1, 8, 9, 4, 5, 2)
FNR_VEKTER_2 = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)


def mod11(siffer: str, vekter: tuple[int, ...]) -> int | None:
    """Kontrollsiffer etter MOD11, eller None hvis tallserien ikke kan ha et gyldig siffer."""
    k = 11 - sum(int(s) * v for s, v in zip(siffer, vekter)) % 11
    if k == 11:
        return 0
    if k == 10:
        return None
    return k


def gyldig_kontonummer(nr: str) -> bool:
    return len(nr) == 11 and nr.isdigit() and mod11(nr[:10], KONTO_VEKTER) == int(nr[10])


def gyldig_orgnr(nr: str) -> bool:
    return len(nr) == 9 and nr.isdigit() and mod11(nr[:8], ORGNR_VEKTER) == int(nr[8])


def gyldig_fnr(nr: str) -> bool:
    if len(nr) != 11 or not nr.isdigit():
        return False
    dag, mnd = int(nr[:2]), int(nr[2:4])
    if dag > 40:          # D-nummer
        dag -= 40
    if mnd > 80:          # syntetisk (Tenor)
        mnd -= 80
    elif mnd > 40:        # syntetisk (NAV)
        mnd -= 40
    if not (1 <= dag <= 31 and 1 <= mnd <= 12):
        return False
    k1 = mod11(nr[:9], FNR_VEKTER_1)
    if k1 is None or k1 != int(nr[9]):
        return False
    k2 = mod11(nr[:10], FNR_VEKTER_2)
    return k2 is not None and k2 == int(nr[10])


def formater_konto(nr: str) -> str:
    return f"{nr[:4]}.{nr[4:6]}.{nr[6:]}" if len(nr) == 11 else nr


def normaliser_konto(verdi) -> tuple[str | None, str]:
    """Returnerer (kontonummer, status). status: ok | tom | ugyldig.

    Godtar '1234.56.78903', '1234 56 78903', '12345678903', norsk IBAN
    ('NO93 8601 1117 947') og tall der Excel har spist en ledende null.
    """
    if verdi is None:
        return None, "tom"
    if isinstance(verdi, float) and verdi.is_integer():
        verdi = int(verdi)
    tekst = str(verdi).strip().upper()
    if not tekst:
        return None, "tom"
    kompakt = re.sub(r"[\s.\-]", "", tekst)
    if kompakt.startswith("NO") and len(kompakt) == 15 and kompakt[2:].isdigit():
        kompakt = kompakt[4:]
    if not kompakt.isdigit():
        return None, "ugyldig"
    if len(kompakt) == 10:
        kompakt = "0" + kompakt
    if not gyldig_kontonummer(kompakt):
        return kompakt if len(kompakt) == 11 else None, "ugyldig"
    return kompakt, "ok"


def tolk_id(verdi) -> list[tuple[str, str]]:
    """Tolker en fritekst-ID for en kontoeier. Returnerer mulige tolkninger i prioritert rekkefølge:
    [('konto'|'orgnr'|'fnr', verdi), ...]. Et 11-sifret tall kan være gyldig både som
    fødselsnummer og kontonummer; skrevet med punktum (1234.56.78903) tolkes det først som konto.
    """
    if verdi is None:
        return []
    tekst = str(verdi).strip()
    # Tillat f.eks. "Brekke Snekkerservice AS (org.nr 912345678)"
    funn = re.findall(r"\d[\d .]{7,}\d", tekst)
    if len(funn) == 1 and not re.fullmatch(r"[\d\s.\-]+", tekst):
        tekst = funn[0]
    kompakt = re.sub(r"[\s.\-]", "", tekst)
    kandidater = []
    if len(kompakt) == 9 and gyldig_orgnr(kompakt):
        kandidater.append(("orgnr", kompakt))
    konto, status = normaliser_konto(tekst)
    som_konto = [("konto", konto)] if status == "ok" else []
    som_fnr = [("fnr", kompakt)] if gyldig_fnr(kompakt) else []
    if re.fullmatch(r"\d{4}\.\d{2}\.\d{5}", tekst):
        kandidater += som_konto + som_fnr
    else:
        kandidater += som_fnr + som_konto
    return kandidater


EXCEL_EPOKE = date(1899, 12, 30)


def tolk_dato(verdi) -> date | None:
    """Tolker datoer slik de typisk står i kontoutskrifter. Ukjent format gir None."""
    if verdi is None or verdi == "":
        return None
    if isinstance(verdi, datetime):
        return verdi.date()
    if isinstance(verdi, date):
        return verdi
    if isinstance(verdi, (int, float)) and 20000 < verdi < 80000:  # Excel-serienummer
        return EXCEL_EPOKE + timedelta(days=int(verdi))
    tekst = str(verdi).strip()
    if re.fullmatch(r"\d{5}(\.0+)?", tekst):
        return tolk_dato(float(tekst))
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d.%m.%y", "%d/%m/%Y", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(tekst, fmt).date()
        except ValueError:
            pass
    return None
