"""Kontoscript API: bindeleddet mellom regnearket i nettleseren og databasen."""
from __future__ import annotations

from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import eksempler, regneark, tjenester
from .generator import lag_datasett

WEB = Path(__file__).resolve().parent.parent / "web"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@asynccontextmanager
async def levetid(app: FastAPI):
    from .db import koble_til
    app.state.db = koble_til()
    yield
    app.state.db.lukk()


app = FastAPI(title="Kontoscript", version="0.1.0", lifespan=levetid)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@lru_cache(maxsize=1)
def datasett():
    return lag_datasett()


class Element(BaseModel):
    verdi: str | int | float | None = Field(None, description="Kontonummer i fritt format")
    dato: str | int | float | None = Field(None, description="Transaksjonsdato (dd.mm.åååå, åååå-mm-dd eller Excel-serienummer)")


class EierForesporsel(BaseModel):
    elementer: list[Element]


class RelasjonForesporsel(BaseModel):
    kontoeier: str = Field(..., description="Kontonummer, org.nr eller fødselsnummer til eieren av kontoutskriften")
    elementer: list[Element]
    maks_ledd: int = Field(2, ge=1, le=3)


class Ark(BaseModel):
    navn: str
    rader: list[list]


class SkrivForesporsel(BaseModel):
    filnavn: str = "beriket.xlsx"
    ark: list[Ark]
    uthevet: dict = {}
    notater: dict = {}


@app.get("/api/helse")
def helse(request: Request):
    n = request.app.state.db.hent("SELECT count(*) AS n FROM konto")[0]["n"]
    return {"status": "ok", "kontoer": n}


@app.post("/api/oppslag/eiere")
def oppslag_eiere(f: EierForesporsel, request: Request):
    """Hvem eier hvert kontonummer (på transaksjonsdatoen, hvis oppgitt)?"""
    if len(f.elementer) > 20000:
        raise HTTPException(413, "Maks 20 000 rader per kall")
    res = tjenester.finn_eiere(request.app.state.db, [e.model_dump() for e in f.elementer])
    return {"resultater": tjenester.offentlig(res)}


@app.post("/api/oppslag/relasjoner")
def oppslag_relasjoner(f: RelasjonForesporsel, request: Request):
    """Eier av hvert kontonummer + hvordan eieren henger sammen med kontoeieren."""
    if len(f.elementer) > 20000:
        raise HTTPException(413, "Maks 20 000 rader per kall")
    try:
        svar = tjenester.finn_relasjoner(request.app.state.db, f.kontoeier,
                                         [e.model_dump() for e in f.elementer], f.maks_ledd)
    except ValueError as e:
        raise HTTPException(400, str(e))
    svar["resultater"] = tjenester.offentlig(svar["resultater"])
    return svar


@app.post("/api/fil/les")
async def fil_les(request: Request, filnavn: str):
    """Leser en opplastet .xlsx/.csv (rå body) og returnerer cellene som JSON."""
    innhold = await request.body()
    try:
        return {"ark": regneark.les(innhold, filnavn)}
    except Exception as e:
        raise HTTPException(400, f"Kunne ikke lese filen: {e}")


@app.post("/api/fil/skriv")
def fil_skriv(f: SkrivForesporsel):
    data = regneark.skriv([a.model_dump() for a in f.ark], f.uthevet, f.notater)
    navn = f.filnavn if f.filnavn.endswith(".xlsx") else f.filnavn + ".xlsx"
    return Response(data, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{navn}"'})


@app.get("/api/eksempler")
def eksempel_liste():
    return [{"navn": n, "beskrivelse": b} for n, (b, _) in eksempler.EKSEMPLER.items()]


@app.get("/api/eksempler/{navn}")
def eksempel(navn: str, format: str = "json"):
    if navn not in eksempler.EKSEMPLER:
        raise HTTPException(404, "Ukjent eksempel")
    d = datasett()
    if format == "xlsx":
        return Response(eksempler.som_xlsx(d, navn), media_type=XLSX,
                        headers={"Content-Disposition": f'attachment; filename="{navn}.xlsx"'})
    if format == "csv":
        return Response(eksempler.som_csv(d, navn), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{navn}.csv"'})
    return {"ark": eksempler.som_ark(d, navn), "filnavn": f"{navn}.xlsx"}


@app.get("/")
def forside():
    return FileResponse(WEB / "index.html")


app.mount("/", StaticFiles(directory=WEB), name="web")
