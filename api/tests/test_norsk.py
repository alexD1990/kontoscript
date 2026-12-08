"""Kjør med:  cd api && python -m pytest tests"""
from datetime import date

from app.generator import lag_datasett
from app.norsk import (gyldig_fnr, gyldig_kontonummer, gyldig_orgnr, normaliser_konto, tolk_dato,
                       tolk_id)


def test_normaliser_konto_formater():
    d = lag_datasett()
    nr = d.kontoer[0]["kontonummer"]
    for variant in (nr, f"{nr[:4]}.{nr[4:6]}.{nr[6:]}", f"{nr[:4]} {nr[4:6]} {nr[6:]}", int(nr), float(nr)):
        assert normaliser_konto(variant) == (nr, "ok")


def test_ugyldig_og_tom():
    assert normaliser_konto(None)[1] == "tom"
    assert normaliser_konto("  ")[1] == "tom"
    assert normaliser_konto("abc")[1] == "ugyldig"
    nr = lag_datasett().kontoer[0]["kontonummer"]
    feil = nr[:-1] + str((int(nr[-1]) + 1) % 10)
    assert normaliser_konto(feil)[1] == "ugyldig"


def test_generert_data_har_gyldige_kontrollsiffer():
    d = lag_datasett()
    assert all(gyldig_fnr(p["fnr"]) for p in d.personer)
    assert all(gyldig_orgnr(v["orgnr"]) for v in d.virksomheter)
    assert all(gyldig_kontonummer(k["kontonummer"]) for k in d.kontoer)


def test_tolk_id_prioriterer_kontoformat():
    d = lag_datasett()
    nr = d.caser["lars"]["_kontoer"][0]["kontonummer"]
    assert tolk_id(f"{nr[:4]}.{nr[4:6]}.{nr[6:]}")[0] == ("konto", nr)
    orgnr = d.caser["brekke_as"]["orgnr"]
    assert tolk_id(f"Brekke Snekkerservice AS (org.nr {orgnr})")[0] == ("orgnr", orgnr)


def test_tolk_dato():
    assert tolk_dato("10.01.2025") == date(2025, 1, 10)
    assert tolk_dato("2025-01-10") == date(2025, 1, 10)
    assert tolk_dato(45667) == date(2025, 1, 10)  # Excel-serienummer
    assert tolk_dato("i går") is None
