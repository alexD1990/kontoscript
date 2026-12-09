# Kontoscript

Et berikelsesverktøy for kontoutskrifter. Du åpner en kontoutskrift i et Excel-lignende regneark i
nettleseren, markerer kolonnen med motkonto, høyreklikker og velger:

- **Hent motpost eier**: legger til kolonnene *Motpost eier*, *Eiertype* (Person / ENK / AS / ANS / SA)
  og *Eier-ID* (fødselsnummer eller organisasjonsnummer) rett til høyre.
- **Finn relasjon til kontoeier …**: legger i tillegg til *Relasjon til kontoeier* (f.eks. «Ektefelle»,
  «Eget foretak», «Ektefelles virksomhet (innehaver)») og *Relasjonssti*, som viser hele koblingen.

Alle data er **syntetiske**. Fødselsnumre følger Tenor-konvensjonen (måned + 80), så de kan ikke
forveksles med ekte personer.

## Slik ser det ut

### Hent motpost eier

Åpne en kontoutskrift, marker motkonto-kolonnen, høyreklikk og velg **Hent motpost eier**. Eier,
eiertype og ID legges til rett til høyre, slått opp på transaksjonsdatoen.

<img src="docs/hent-motpost-eier.gif" width="720" alt="Hent motpost eier: åpne kontoutskrift, høyreklikk på motkonto-kolonnen, eier legges til">

### Finn relasjon til kontoeier

Velg **Finn relasjon til kontoeier …**, bekreft kontoeieren (fylles ut automatisk fra utskriften) og
hvor mange ledd du vil søke. Du får relasjonen og hele koblingen. Grønt betyr kjent relasjon, blått
betyr egen konto og grått betyr at ingen relasjon er funnet.

<img src="docs/finn-relasjon.gif" width="720" alt="Finn relasjon: høyreklikk, bekreft kontoeier i dialogen, relasjon og sti legges til">

## Prøv uten å installere noe

[![Åpne i GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/alexD1990/kontoscript?quickstart=1)

Trykk på knappen (krever en GitHub-konto). Codespacet bygger og starter alt selv. Første oppstart
tar et par minutter, og deretter åpnes regnearket i en ny fane. Åpnes den ikke, finner du lenken under
fanen **Ports** (port 8000).

## Kom i gang lokalt

Krever Docker (Docker Desktop med WSL-integrasjon fungerer fint).

```bash
docker compose up --build
```

Åpne <http://localhost:8000>. Første oppstart fyller databasen automatisk med rundt 740 personer,
190 virksomheter og 1 500 kontoer.

1. Velg et eksempel i nedtrekkslisten **Eksempler …** (eller åpne din egen .xlsx/.csv, eller dra filen inn).
2. Motkonto-kolonnen blir markert automatisk. Høyreklikk på den.
3. Velg **Hent motpost eier** eller **Finn relasjon til kontoeier …**.
4. **Last ned .xlsx** gir deg filen med de nye kolonnene uthevet i grønt og merknader som Excel-kommentarer.

API-dokumentasjon med testside: <http://localhost:8000/docs>

Vil du starte med en tom database (f.eks. etter endringer i generatoren)? Kjør
`docker compose down -v && docker compose up --build`.

## Slik fungerer det

Regnearket i nettleseren gjør ingen oppslag selv. Det sender de markerte kontonumrene til API-et,
som slår dem opp i databasen og sender svarene tilbake som nye kolonner. API-et serverer også selve
nettsiden, så alt kjører i to containere.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"background": "#ffffff", "primaryColor": "#ffffff", "primaryTextColor": "#1a1a1a", "primaryBorderColor": "#217346", "textColor": "#1a1a1a", "lineColor": "#4a4a4a", "titleColor": "#1a1a1a", "clusterBkg": "#fafafa", "clusterBorder": "#9a9a9a", "edgeLabelBackground": "#ffffff", "fontFamily": "trebuchet ms, verdana, arial, sans-serif"}}}%%
flowchart LR
    subgraph ramme[" "]
        direction LR
        bruker(["👤 Bruker"])

        subgraph nettleser["Nettleser · web/"]
            ark["Regneark<br/>markering og høyreklikkmeny"]
            fil["Åpne og last ned<br/>.xlsx / .csv"]
        end

        subgraph compose["docker compose"]
            subgraph api["API-container · FastAPI · api/app/"]
                ruter["main.py<br/>HTTP-ruter /api/…"]
                tjenester["tjenester.py<br/>eier på dato og relasjonssøk"]
                norsk["norsk.py<br/>MOD11, kontonumre, datoer"]
                regneark["regneark.py<br/>xlsx / csv inn og ut"]
                generator["generator.py og eksempler.py<br/>syntetiske data"]
            end
            subgraph db["Database-container · PostgreSQL"]
                tabeller[("person · virksomhet · konto<br/>konto_eier · rolle · person_relasjon")]
            end
        end
    end

    bruker --> ark
    bruker --> fil
    ark -- "oppslag/eiere<br/>oppslag/relasjoner" --> ruter
    fil -- "fil/les · fil/skriv" --> ruter
    ruter --> tjenester
    ruter --> regneark
    ruter -- "eksempler" --> generator
    tjenester --> norsk
    tjenester -- "SQL i batch" --> tabeller
    generator -. "fyller databasen<br/>ved første oppstart" .-> tabeller

    classDef web fill:#e2efda,stroke:#217346,color:#1a1a1a
    classDef py fill:#ffffff,stroke:#217346,color:#1a1a1a
    classDef data fill:#ddebf7,stroke:#2f5597,color:#1a1a1a
    class ark,fil web
    class ruter,tjenester,norsk,regneark,generator py
    class tabeller data
    style nettleser fill:#f6faf3,stroke:#217346,color:#1a1a1a
    style compose fill:#fafafa,stroke:#6b6b6b,stroke-dasharray:5 4,color:#1a1a1a
    style api fill:#f3f9f0,stroke:#217346,color:#1a1a1a
    style db fill:#eef4fb,stroke:#2f5597,color:#1a1a1a
    linkStyle default stroke:#4a4a4a,stroke-width:1.6px,color:#1a1a1a
    style bruker fill:#ffffff,stroke:#217346,color:#1a1a1a
    style ramme fill:#ffffff,stroke:#ffffff,color:#ffffff
```

- **Batch-oppslag:** alle markerte rader sendes i ett kall. Unike kontonumre slås opp i én spørring.
- **Normalisering:** `1234.56.78903`, `1234 56 78903`, `12345678903`, norsk IBAN og tall der Excel har
  fjernet en ledende null tolkes likt. Kontrollsifferet (MOD11) sjekkes, og ugyldige numre merkes for seg.
- **Eier på transaksjonsdato:** en konto kan skifte eier. Datokolonnen (finnes automatisk, kan
  overstyres i verktøylinjen) brukes til å finne hvem som eide kontoen *da* transaksjonen skjedde.
- **Felleskontoer:** flere eiere vises som `Ingrid Brekke / Lars Brekke`.
- **Relasjoner:** et bredde-først-søk ut fra kontoeieren gjennom familierelasjoner og roller i
  virksomheter (innehaver, daglig leder, styreleder, styremedlem, deltaker, reell rettighetshaver),
  opptil 3 ledd. Korteste vei vinner.
- **Kjøre på nytt:** kjører du berikelsen på nytt, gjenbrukes kolonnene i stedet for å lage duplikater.
  **Angre** (Ctrl+Z) fungerer også.

## Eksempeldataene

Eksemplene er bygget rundt familien Brekke, slik at du kan se alle typer treff:

| Motpart i utskriften | Hva verktøyet skal finne |
|---|---|
| Lars' egen sparekonto, felleskonto med Ingrid | Egen konto (felles med Ingrid Brekke) |
| Ingrid, Emma, Jonas, Geir, Arne | Ektefelle, Barn, Søsken, Forelder |
| Ingrid Brekke Regnskap (ENK) | Ektefelles virksomhet (innehaver), 2 ledd |
| Firmakontoen 9645.31.09612 | **Eier skifter 1. april 2025**: før det «Lars Brekke Snekker (ENK)» → *Eget foretak*, etter det «Brekke Snekkerservice AS» → *Kontoeier er daglig leder …* |
| Brekke Eiendom AS (broren Geirs AS) | Kontoeier er styremedlem |
| Strøm, mobil, trening, borettslag o.l. | Funnet, men ingen kjent relasjon |
| Fire betalinger til ukjente kontoer | (ikke registrert) |
| Én tastefeil i et kontonummer | (ugyldig kontonr) |
| Kortkjøp uten motkonto | tomt |

Den andre utskriften er driftskontoen til Brekke Snekkerservice AS. Der vises relasjoner sett fra
selskapet, f.eks. «Daglig leder … hos kontoeier», «Styremedlems barn» (Emmas sommerjobb) og
«Daglig leders virksomhet (styremedlem)».

## API

| Metode | Sti | Hva |
|---|---|---|
| POST | `/api/oppslag/eiere` | `{"elementer": [{"verdi": "1234.56.78903", "dato": "10.01.2025"}]}` → eier per rad |
| POST | `/api/oppslag/relasjoner` | Som over, pluss `"kontoeier"` (kontonr, org.nr eller fnr) og `"maks_ledd"` (1–3) |
| POST | `/api/fil/les?filnavn=x.xlsx` | Rå filinnhold i body → celler som JSON |
| POST | `/api/fil/skriv` | Celler som JSON → .xlsx |
| GET | `/api/eksempler` | Liste over eksempel-kontoutskrifter |
| GET | `/api/eksempler/{navn}?format=json\|xlsx\|csv` | Ett eksempel |

## Mappestruktur

```
db/schema.sql            tabeller (kjøres første gang Postgres starter)
api/app/main.py          FastAPI-ruter
api/app/tjenester.py     eieroppslag og relasjonssøk
api/app/norsk.py         MOD11, normalisering av kontonumre, datoer
api/app/generator.py     syntetiske data (fast frø, alltid samme datasett)
api/app/eksempler.py     eksempel-kontoutskrifter
api/app/regneark.py      xlsx/csv inn og ut
api/app/db.py            databasekobling og automatisk seeding
web/                     regnearket (ren HTML/CSS/JS, ingen avhengigheter)
```

## Kjente begrensninger og mulige neste steg

- Relasjonsgrafen tar ikke hensyn til dato (en rolle som startet i april regnes som en relasjon også i
  januar). Eierskap til kontoer *er* datostyrt.
- Regnearket tegner alle rader. Det holder fint for vanlige kontoutskrifter, men for titusenvis av
  rader bør rutenettet virtualiseres.
- Formler støttes ikke (verdier fra .xlsx leses som beregnede verdier).
- Mulige utvidelser: flere relasjonstyper (felles adresse, samme regnskapsfører), filtrering og
  sortering i regnearket, og en adapter mot en ekte datakilde bak samme API.
