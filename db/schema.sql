-- Kontoscript: syntetisk register over personer, virksomheter, kontoer og relasjoner.
-- Kjøres automatisk av Postgres-containeren første gang databasen opprettes.

CREATE TABLE person (
    id          SERIAL PRIMARY KEY,
    fnr         CHAR(11) NOT NULL UNIQUE,   -- syntetisk (måned + 80, som Tenor-testdata)
    fornavn     TEXT NOT NULL,
    etternavn   TEXT NOT NULL,
    fodselsdato DATE NOT NULL,
    adresse     TEXT,
    postnr      CHAR(4),
    poststed    TEXT
);

CREATE TABLE virksomhet (
    id        SERIAL PRIMARY KEY,
    orgnr     CHAR(9) NOT NULL UNIQUE,
    navn      TEXT NOT NULL,
    orgform   TEXT NOT NULL CHECK (orgform IN ('ENK', 'AS', 'ANS', 'SA')),
    bransje   TEXT,
    stiftet   DATE NOT NULL,
    opphort   DATE,
    adresse   TEXT,
    postnr    CHAR(4),
    poststed  TEXT
);

CREATE TABLE konto (
    id          SERIAL PRIMARY KEY,
    kontonummer CHAR(11) NOT NULL UNIQUE,
    bank        TEXT NOT NULL,
    kontotype   TEXT NOT NULL,
    opprettet   DATE NOT NULL
);

-- Hvem eide kontoen når. En konto kan ha flere eiere samtidig (felleskonto)
-- og kan skifte eier over tid.
CREATE TABLE konto_eier (
    id            SERIAL PRIMARY KEY,
    konto_id      INT NOT NULL REFERENCES konto(id),
    person_id     INT REFERENCES person(id),
    virksomhet_id INT REFERENCES virksomhet(id),
    gyldig_fra    DATE NOT NULL,
    gyldig_til    DATE,
    CHECK ((person_id IS NULL) <> (virksomhet_id IS NULL))
);
CREATE INDEX ON konto_eier (konto_id);
CREATE INDEX ON konto_eier (person_id);
CREATE INDEX ON konto_eier (virksomhet_id);

-- Roller en person har i en virksomhet.
CREATE TABLE rolle (
    id            SERIAL PRIMARY KEY,
    person_id     INT NOT NULL REFERENCES person(id),
    virksomhet_id INT NOT NULL REFERENCES virksomhet(id),
    rolle         TEXT NOT NULL CHECK (rolle IN (
                    'innehaver', 'daglig leder', 'styreleder', 'styremedlem',
                    'deltaker', 'reell rettighetshaver')),
    eierandel     NUMERIC(5,2),
    gyldig_fra    DATE NOT NULL,
    gyldig_til    DATE
);
CREATE INDEX ON rolle (person_id);
CREATE INDEX ON rolle (virksomhet_id);

-- Familierelasjoner. Lagres i begge retninger (Ola->Kari 'ektefelle', Kari->Ola 'ektefelle';
-- forelder->barn 'barn', barn->forelder 'forelder').
CREATE TABLE person_relasjon (
    id                 SERIAL PRIMARY KEY,
    person_id          INT NOT NULL REFERENCES person(id),
    relatert_person_id INT NOT NULL REFERENCES person(id),
    relasjon           TEXT NOT NULL CHECK (relasjon IN (
                         'ektefelle', 'samboer', 'barn', 'forelder', 'søsken')),
    gyldig_fra         DATE,
    gyldig_til         DATE
);
CREATE INDEX ON person_relasjon (person_id);
