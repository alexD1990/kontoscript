'use strict';
/* Kontoscript – et lite, Excel-lignende regneark i nettleseren som beriker kontoutskrifter
   med eier av motpostkonto og relasjon til kontoeier via API-et. Ingen eksterne avhengigheter. */

const API = '/api';
const $ = (id) => document.getElementById(id);
const KJENTE_TITLER = ['Motpost eier', 'Eiertype', 'Eier-ID', 'Relasjon til kontoeier', 'Relasjonssti'];
const STATUS_TEKST = {
  ikke_funnet: '(ikke registrert)',
  ugyldig: '(ugyldig kontonr)',
  ingen_eier_pa_dato: '(ingen eier på datoen)',
};

const tilstand = { ark: [], aktiv: 0, filnavn: null, angre: [], kontoeierAuto: true };
let valg = { r1: 0, c1: 0, r2: 0, c2: 0, ar: 0, ac: 0, modus: 'celle' };
let celler = [];          // celler[r][c] -> <td>
let kolHoder = [];        // <th> per kolonne
let radHoder = [];        // <th> per rad
let redigering = null;    // {r, c, input}
let drar = null;          // pågående musemarkering

/* ------------------------------------------------------------------ modell */

function nyttArk(navn, rader) {
  return { navn: navn || 'Ark1', rader: (rader || []).map((r) => (r || []).slice()), notater: {}, stil: {}, bredder: {} };
}
const ark = () => tilstand.ark[tilstand.aktiv];
const celle = (r, c) => { const rad = ark().rader[r]; return rad ? (rad[c] ?? null) : null; };
const nokkel = (r, c) => `${r},${c}`;

function settCelle(r, c, v, a = ark()) {
  while (a.rader.length <= r) a.rader.push([]);
  const rad = a.rader[r];
  while (rad.length < c) rad.push(null);
  rad[c] = v === '' ? null : v;
}

function maksKol(a = ark()) { return a.rader.reduce((m, r) => Math.max(m, r ? r.length : 0), 0); }
function antallRader() { return Math.max(ark().rader.length + 30, 60); }
function antallKol() { return Math.max(maksKol() + 4, 14); }

function kolNavn(i) {
  let s = '';
  for (i += 1; i > 0; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + ((i - 1) % 26)) + s;
  return s;
}

function flyttNokler(obj, flytt) {
  const ny = {};
  for (const [k, v] of Object.entries(obj)) {
    const [r, c] = k.split(',').map(Number);
    const res = flytt(r, c);
    if (res) ny[nokkel(res[0], res[1])] = v;
  }
  return ny;
}

function settInnKolonner(fra, n) {
  const a = ark();
  a.rader.forEach((rad) => { if (rad && rad.length > fra) rad.splice(fra, 0, ...Array(n).fill(null)); });
  const flytt = (r, c) => [r, c >= fra ? c + n : c];
  a.notater = flyttNokler(a.notater, flytt);
  a.stil = flyttNokler(a.stil, flytt);
  const b = {};
  for (const [c, w] of Object.entries(a.bredder)) b[+c >= fra ? +c + n : c] = w;
  a.bredder = b;
}

function slettKolonner(c1, c2) {
  const a = ark(), n = c2 - c1 + 1;
  a.rader.forEach((rad) => { if (rad) rad.splice(c1, n); });
  const flytt = (r, c) => (c < c1 ? [r, c] : c > c2 ? [r, c - n] : null);
  a.notater = flyttNokler(a.notater, flytt);
  a.stil = flyttNokler(a.stil, flytt);
  const b = {};
  for (const [c, w] of Object.entries(a.bredder)) { if (+c < c1) b[c] = w; else if (+c > c2) b[+c - n] = w; }
  a.bredder = b;
}

function settInnRader(fra, n) {
  const a = ark();
  if (a.rader.length > fra) a.rader.splice(fra, 0, ...Array.from({ length: n }, () => []));
  const flytt = (r, c) => [r >= fra ? r + n : r, c];
  a.notater = flyttNokler(a.notater, flytt);
  a.stil = flyttNokler(a.stil, flytt);
}

function slettRader(r1, r2) {
  const a = ark(), n = r2 - r1 + 1;
  a.rader.splice(r1, n);
  const flytt = (r, c) => (r < r1 ? [r, c] : r > r2 ? [r - n, c] : null);
  a.notater = flyttNokler(a.notater, flytt);
  a.stil = flyttNokler(a.stil, flytt);
}

/* Overskriftsraden er første rad med minst tre utfylte tekstceller (f.eks. Dato, Forklaring, Motkonto). */
function overskriftsrad(a = ark()) {
  for (let r = 0; r < Math.min(a.rader.length, 30); r++) {
    const fylt = (a.rader[r] || []).filter((v) => v !== null && v !== undefined && v !== '');
    if (fylt.length >= 3 && fylt.every((v) => typeof v === 'string' && !/^[\d\-.,\s]/.test(v.trim()))) return r;
  }
  return -1;
}

function overskrifter() {
  const hr = overskriftsrad();
  const rad = hr >= 0 ? ark().rader[hr] || [] : [];
  return { hr, titler: rad.map((v) => (v == null ? '' : String(v))) };
}

function autoDatokolonne() {
  const { titler } = overskrifter();
  const kandidater = titler.map((t, i) => [t.toLowerCase().trim(), i]).filter(([t]) => t.includes('dato'));
  const beste = kandidater.find(([t]) => t === 'dato' || t.startsWith('bokf'))
    || kandidater.find(([t]) => !t.includes('rente')) || kandidater[0];
  return beste ? beste[1] : -1;
}

function datokolonne() {
  const v = $('datokolonne').value;
  if (v === 'auto') return autoDatokolonne();
  return v === 'ingen' ? -1 : Number(v);
}

/* ------------------------------------------------------------------ angre */

function lagreAngre() {
  tilstand.angre.push(JSON.stringify({ aktiv: tilstand.aktiv, ark: tilstand.ark }));
  if (tilstand.angre.length > 40) tilstand.angre.shift();
}

function angre() {
  const forrige = tilstand.angre.pop();
  if (!forrige) return melding('Ingenting å angre');
  const s = JSON.parse(forrige);
  tilstand.ark = s.ark;
  tilstand.aktiv = s.aktiv;
  tegnAlt();
  melding('Angret');
}

/* ------------------------------------------------------------------ visning */

function visVerdi(v) {
  if (v === null || v === undefined) return '';
  if (typeof v === 'number') {
    if (Math.abs(v) >= 1e7) return String(v);
    return v.toLocaleString('nb-NO', { minimumFractionDigits: Number.isInteger(v) ? 0 : 2, maximumFractionDigits: 2 });
  }
  return String(v);
}

const esc = (s) => String(s).replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));

function beregnBredder(a = ark()) {
  const C = maksKol(a);
  for (let c = 0; c < C; c++) {
    if (a.bredder[c]) continue;
    let maks = 0;
    for (let r = 0; r < Math.min(a.rader.length, 300); r++) {
      const v = a.rader[r] ? a.rader[r][c] : null;
      if (v !== null && v !== undefined) maks = Math.max(maks, visVerdi(v).length);
    }
    a.bredder[c] = Math.min(Math.max(maks * 7 + 14, 72), 340);
  }
}
const bredde = (c) => ark().bredder[c] || 90;

function tegn() {
  const a = ark();
  const R = antallRader(), C = antallKol(), hr = overskriftsrad(a);
  const deler = ['<colgroup><col style="width:46px">'];
  for (let c = 0; c < C; c++) deler.push(`<col style="width:${bredde(c)}px">`);
  deler.push('</colgroup><thead><tr><th class="hjorne" title="Merk alt"></th>');
  for (let c = 0; c < C; c++) deler.push(`<th data-c="${c}">${kolNavn(c)}<span class="kolonne-dra" data-c="${c}"></span></th>`);
  deler.push('</tr></thead><tbody>');
  for (let r = 0; r < R; r++) {
    deler.push(`<tr><th data-r="${r}">${r + 1}</th>`);
    const rad = a.rader[r] || [];
    for (let c = 0; c < C; c++) {
      const v = rad[c] ?? null;
      const k = nokkel(r, c);
      const kl = [];
      if (typeof v === 'number') kl.push('tall');
      if (r === hr && v !== null) kl.push('overskrift');
      if (a.stil[k]) kl.push(a.stil[k]);
      const notat = a.notater[k];
      if (notat) kl.push('notat');
      deler.push(`<td data-r="${r}" data-c="${c}"${kl.length ? ` class="${kl.join(' ')}"` : ''}${notat ? ` title="${esc(notat)}"` : ''}>${esc(visVerdi(v))}</td>`);
    }
    deler.push('</tr>');
  }
  deler.push('</tbody>');
  const tabell = $('rutenett');
  tabell.innerHTML = deler.join('');
  let total = 46;
  for (let c = 0; c < C; c++) total += bredde(c);
  tabell.style.width = `${total}px`;
  celler = [];
  tabell.querySelectorAll('tbody tr').forEach((tr, r) => { celler[r] = Array.from(tr.querySelectorAll('td')); });
  kolHoder = Array.from(tabell.querySelectorAll('thead th[data-c]'));
  radHoder = Array.from(tabell.querySelectorAll('tbody th[data-r]'));
  oppdaterValg();
}

function tegnFaner() {
  $('faner').innerHTML = tilstand.ark.map((a, i) =>
    `<div class="fane${i === tilstand.aktiv ? ' aktiv' : ''}" data-i="${i}">${esc(a.navn)}</div>`).join('');
}

function tegnDatovalg() {
  const sel = $('datokolonne'), forrige = sel.value || 'auto';
  const { titler } = tilstand.ark.length ? overskrifter() : { titler: [] };
  const auto = tilstand.ark.length ? autoDatokolonne() : -1;
  const valg = [`<option value="auto">Automatisk${auto >= 0 ? ` (${kolNavn(auto)}: ${esc(titler[auto])})` : ' (ingen funnet)'}</option>`,
    '<option value="ingen">Ingen – bruk nåværende eier</option>'];
  titler.forEach((t, i) => { if (t) valg.push(`<option value="${i}">${kolNavn(i)}: ${esc(t)}</option>`); });
  sel.innerHTML = valg.join('');
  sel.value = Array.from(sel.options).some((o) => o.value === forrige) ? forrige : 'auto';
  return sel.innerHTML;
}

function tegnAlt() {
  if (!tilstand.ark.length) tilstand.ark = [nyttArk('Ark1', [])];
  tilstand.aktiv = Math.min(tilstand.aktiv, tilstand.ark.length - 1);
  beregnBredder();
  tegn();
  tegnFaner();
  tegnDatovalg();
}

/* ------------------------------------------------------------------ markering */

function norm(v = valg) {
  return { r1: Math.min(v.r1, v.r2), r2: Math.max(v.r1, v.r2), c1: Math.min(v.c1, v.c2), c2: Math.max(v.c1, v.c2) };
}

function oppdaterValg() {
  const tabell = $('rutenett');
  tabell.querySelectorAll('.valgt, .aktiv, .valgt-hode').forEach((el) => el.classList.remove('valgt', 'aktiv', 'valgt-hode'));
  const { r1, r2, c1, c2 } = norm();
  const R = celler.length, C = kolHoder.length;
  for (let r = r1; r <= Math.min(r2, R - 1); r++) {
    for (let c = c1; c <= Math.min(c2, C - 1); c++) celler[r][c].classList.add('valgt');
    radHoder[r].classList.add('valgt-hode');
  }
  for (let c = c1; c <= Math.min(c2, C - 1); c++) kolHoder[c].classList.add('valgt-hode');
  const aktiv = celler[valg.ar] && celler[valg.ar][valg.ac];
  if (aktiv) aktiv.classList.add('aktiv');

  let navn;
  if (valg.modus === 'alle') navn = 'Alt';
  else if (valg.modus === 'kolonne') navn = `${kolNavn(c1)}:${kolNavn(c2)}`;
  else if (valg.modus === 'rad') navn = `${r1 + 1}:${r2 + 1}`;
  else navn = r1 === r2 && c1 === c2 ? `${kolNavn(c1)}${r1 + 1}` : `${kolNavn(c1)}${r1 + 1}:${kolNavn(c2)}${r2 + 1}`;
  $('navneboks').value = navn;
  if (!redigering) $('formel').value = visRedigerbar(celle(valg.ar, valg.ac));

  let antall = 0, sum = 0, tall = 0;
  const maksR = Math.min(r2, ark().rader.length - 1);
  for (let r = r1; r <= maksR; r++) {
    for (let c = c1; c <= Math.min(c2, maksKol() - 1); c++) {
      const v = celle(r, c);
      if (v === null) continue;
      antall++;
      if (typeof v === 'number') { sum += v; tall++; }
    }
  }
  $('summer').textContent = antall > 1
    ? `Antall: ${antall}${tall ? `   Sum: ${sum.toLocaleString('nb-NO', { maximumFractionDigits: 2 })}` : ''}` : '';
}

function visRedigerbar(v) {
  if (v === null || v === undefined) return '';
  return typeof v === 'number' ? String(v).replace('.', ',') : String(v);
}

function velg(r1, c1, r2 = r1, c2 = c1, modus = 'celle', ar = r1, ac = c1) {
  valg = { r1, c1, r2, c2, ar, ac, modus };
  oppdaterValg();
}

function synlig(r, c) {
  const td = celler[r] && celler[r][c];
  if (!td) return;
  const boks = $('rutenettBoks');
  const hode = 23, sideHode = 46;
  if (td.offsetTop - hode < boks.scrollTop) boks.scrollTop = td.offsetTop - hode;
  else if (td.offsetTop + td.offsetHeight > boks.scrollTop + boks.clientHeight) boks.scrollTop = td.offsetTop + td.offsetHeight - boks.clientHeight;
  if (td.offsetLeft - sideHode < boks.scrollLeft) boks.scrollLeft = td.offsetLeft - sideHode;
  else if (td.offsetLeft + td.offsetWidth > boks.scrollLeft + boks.clientWidth) boks.scrollLeft = td.offsetLeft + td.offsetWidth - boks.clientWidth;
}

function mus(e) {
  const td = e.target.closest('td[data-r]');
  if (td) return { type: 'celle', r: +td.dataset.r, c: +td.dataset.c };
  const th = e.target.closest('th');
  if (!th) return null;
  if (th.classList.contains('hjorne')) return { type: 'alle' };
  if (th.dataset.c !== undefined) return { type: 'kolonne', c: +th.dataset.c };
  if (th.dataset.r !== undefined) return { type: 'rad', r: +th.dataset.r };
  return null;
}

function innenforValg(p) {
  const { r1, r2, c1, c2 } = norm();
  if (p.type === 'celle') return p.r >= r1 && p.r <= r2 && p.c >= c1 && p.c <= c2;
  if (p.type === 'kolonne') return (valg.modus === 'kolonne' || valg.modus === 'alle') && p.c >= c1 && p.c <= c2;
  if (p.type === 'rad') return (valg.modus === 'rad' || valg.modus === 'alle') && p.r >= r1 && p.r <= r2;
  return valg.modus === 'alle';
}

function markerFraMus(p, utvid) {
  const R = antallRader() - 1, C = antallKol() - 1;
  if (p.type === 'alle') return velg(0, 0, R, C, 'alle', 0, 0);
  if (p.type === 'kolonne') {
    const fra = utvid && valg.modus === 'kolonne' ? valg.ac : p.c;
    return velg(0, fra, R, p.c, 'kolonne', 0, fra);
  }
  if (p.type === 'rad') {
    const fra = utvid && valg.modus === 'rad' ? valg.ar : p.r;
    return velg(fra, 0, p.r, C, 'rad', fra, 0);
  }
  if (utvid) return velg(valg.ar, valg.ac, p.r, p.c, 'celle', valg.ar, valg.ac);
  return velg(p.r, p.c);
}

/* ------------------------------------------------------------------ redigering */

function tolkInndata(tekst) {
  const t = tekst.trim();
  if (t === '') return null;
  if (/^-?\d{1,3}([  ]\d{3})+(,\d+)?$/.test(t) || /^-?\d{1,8}([.,]\d+)?$/.test(t)) {
    const n = Number(t.replace(/[  ]/g, '').replace(',', '.'));
    if (!Number.isNaN(n)) return n;
  }
  return t;
}

function startRedigering(start) {
  if (redigering) return;
  const { ar: r, ac: c } = valg;
  const td = celler[r] && celler[r][c];
  if (!td) return;
  const input = document.createElement('input');
  input.className = 'redigering';
  input.value = start !== undefined ? start : visRedigerbar(celle(r, c));
  td.appendChild(input);
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
  redigering = { r, c, input };
  input.addEventListener('input', () => { $('formel').value = input.value; });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === 'Tab') {
      e.preventDefault();
      fullforRedigering(true);
      flytt(e.key === 'Enter' ? (e.shiftKey ? -1 : 1) : 0, e.key === 'Tab' ? (e.shiftKey ? -1 : 1) : 0, false);
    } else if (e.key === 'Escape') {
      e.preventDefault();
      fullforRedigering(false);
    }
    e.stopPropagation();
  });
  input.addEventListener('blur', () => fullforRedigering(true));
}

function fullforRedigering(lagre) {
  if (!redigering) return;
  const { r, c, input } = redigering;
  redigering = null;
  if (lagre) {
    const ny = tolkInndata(input.value);
    if (ny !== celle(r, c)) {
      lagreAngre();
      settCelle(r, c, ny);
    }
  }
  input.remove();
  const forHr = overskriftsrad();
  tegn();
  if (forHr !== overskriftsrad() || r === forHr) tegnDatovalg();
  $('rutenettBoks').focus();
}

function flytt(dr, dc, utvid) {
  const R = antallRader() - 1, C = antallKol() - 1;
  if (utvid) {
    const r2 = Math.min(Math.max(valg.r2 + dr, 0), R), c2 = Math.min(Math.max(valg.c2 + dc, 0), C);
    velg(valg.ar, valg.ac, r2, c2, 'celle', valg.ar, valg.ac);
    synlig(r2, c2);
  } else {
    const r = Math.min(Math.max(valg.ar + dr, 0), R), c = Math.min(Math.max(valg.ac + dc, 0), C);
    velg(r, c);
    synlig(r, c);
  }
}

function tomValg() {
  const { r1, r2, c1, c2 } = norm();
  lagreAngre();
  for (let r = r1; r <= Math.min(r2, ark().rader.length - 1); r++) {
    for (let c = c1; c <= c2; c++) {
      if (ark().rader[r] && c < ark().rader[r].length) settCelle(r, c, null);
      delete ark().notater[nokkel(r, c)];
      delete ark().stil[nokkel(r, c)];
    }
  }
  tegn();
}

function somTsv() {
  const { r1, r2, c1, c2 } = norm();
  const R = Math.min(r2, ark().rader.length - 1), C = Math.min(c2, maksKol() - 1);
  const linjer = [];
  for (let r = r1; r <= R; r++) {
    const rad = [];
    for (let c = c1; c <= C; c++) rad.push(visRedigerbar(celle(r, c)));
    linjer.push(rad.join('\t'));
  }
  return linjer.join('\n');
}

function limInnTsv(tekst) {
  const linjer = tekst.replace(/\r/g, '').replace(/\n$/, '').split('\n');
  lagreAngre();
  linjer.forEach((linje, i) => linje.split('\t').forEach((v, j) => settCelle(valg.ar + i, valg.ac + j, tolkInndata(v))));
  beregnBredder();
  tegnAlt();
  melding(`Limte inn ${linjer.length} rader`);
}

/* ------------------------------------------------------------------ meny */

function visMeny(x, y) {
  const { c1, c2 } = norm();
  const flereKol = c2 > c1 && valg.modus !== 'alle';
  const kolTekst = valg.modus === 'alle' ? '' : ` (kolonne ${kolNavn(c1)})`;
  const punkter = [
    { ikon: '🔎', tekst: `Hent motpost eier${kolTekst}`, gjor: hentEiere, utvalgt: true },
    { ikon: '🔗', tekst: 'Finn relasjon til kontoeier …', gjor: visRelasjonsdialog, utvalgt: true },
    '-',
    { ikon: '⇤', tekst: 'Sett inn kolonne til venstre', gjor: () => { lagreAngre(); settInnKolonner(c1, 1); tegnAlt(); } },
    { ikon: '⇥', tekst: 'Sett inn kolonne til høyre', gjor: () => { lagreAngre(); settInnKolonner(c2 + 1, 1); tegnAlt(); } },
    { ikon: '✕', tekst: flereKol ? `Slett kolonne ${kolNavn(c1)}–${kolNavn(c2)}` : `Slett kolonne ${kolNavn(c1)}`, gjor: () => { lagreAngre(); slettKolonner(c1, c2); tegnAlt(); } },
    { ikon: '⤒', tekst: 'Sett inn rad over', gjor: () => { lagreAngre(); settInnRader(norm().r1, 1); tegnAlt(); } },
    { ikon: '✕', tekst: 'Slett rad(er)', gjor: () => { lagreAngre(); const n = norm(); slettRader(n.r1, Math.min(n.r2, ark().rader.length - 1)); tegnAlt(); } },
    '-',
    { ikon: '⧉', tekst: 'Kopier', tast: 'Ctrl+C', gjor: () => navigator.clipboard.writeText(somTsv()).then(() => melding('Kopiert')) },
    { ikon: '⌫', tekst: 'Tøm innhold', tast: 'Delete', gjor: tomValg },
  ];
  const meny = $('meny');
  meny.innerHTML = '';
  punkter.forEach((p) => {
    if (p === '-') { meny.appendChild(document.createElement('hr')); return; }
    const d = document.createElement('div');
    d.className = `punkt${p.utvalgt ? ' utvalgt' : ''}`;
    d.innerHTML = `<span class="ikon">${p.ikon}</span><span>${esc(p.tekst)}</span>${p.tast ? `<span class="tast">${p.tast}</span>` : ''}`;
    d.addEventListener('mousedown', (e) => e.stopPropagation());
    d.addEventListener('click', () => { skjulMeny(); p.gjor(); });
    meny.appendChild(d);
  });
  meny.hidden = false;
  const { innerWidth: W, innerHeight: H } = window;
  meny.style.left = `${Math.min(x, W - meny.offsetWidth - 4)}px`;
  meny.style.top = `${Math.min(y, H - meny.offsetHeight - 4)}px`;
}
function skjulMeny() { $('meny').hidden = true; }

/* ------------------------------------------------------------------ status */

function melding(tekst, type = '') {
  const s = $('status');
  s.textContent = tekst;
  s.className = `status ${type}`;
}

async function api(sti, valg = {}) {
  const svar = await fetch(API + sti, valg);
  if (!svar.ok) {
    let tekst = `${svar.status} ${svar.statusText}`;
    try { const j = await svar.json(); tekst = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail); } catch (_) { /* ignorer */ }
    throw new Error(tekst);
  }
  return svar;
}

/* ------------------------------------------------------------------ berikelse */

/* Hvilke rader og hvilken kolonne skal slås opp? Hele kolonner hopper over alt til og med overskriftsraden. */
function kildeUtvalg() {
  const { r1, r2, c1 } = norm();
  const a = ark(), hr = overskriftsrad(a);
  const sist = a.rader.length - 1;
  let fra, til;
  if (valg.modus === 'kolonne' || valg.modus === 'alle') { fra = hr + 1; til = sist; } else { fra = r1; til = Math.min(r2, sist); }
  const rader = [];
  for (let r = fra; r <= til; r++) if (r !== hr) rader.push(r);
  return { kol: c1, rader, hr, flereKol: norm().c2 > c1 && valg.modus !== 'alle' };
}

/* Skriver nye kolonner rett til høyre for kildekolonnen. Kolonner fra en tidligere kjøring gjenbrukes. */
function skrivKolonner(kol, hr, rader, kolonner) {
  if (hr < 0) {
    settInnRader(0, 1);
    rader = rader.map((r) => r + 1);
    hr = 0;
  }
  const a = ark();
  const eksisterende = {};
  let slutt = kol + 1;
  while (KJENTE_TITLER.includes(String(celle(hr, slutt) ?? ''))) { eksisterende[celle(hr, slutt)] = slutt; slutt++; }
  const nyeIndekser = [];
  for (const k of kolonner) {
    let c = eksisterende[k.tittel];
    if (c === undefined) {
      settInnKolonner(slutt, 1);
      c = slutt++;
    }
    nyeIndekser.push(c);
    delete a.bredder[c];
    settCelle(hr, c, k.tittel);
    a.stil[nokkel(hr, c)] = 'beriket';
    rader.forEach((r, i) => {
      const v = k.verdier[i] || {};
      settCelle(r, c, v.v ?? null);
      a.stil[nokkel(r, c)] = `beriket${v.klasse ? ` ${v.klasse}` : ''}`;
      if (v.notat) a.notater[nokkel(r, c)] = v.notat; else delete a.notater[nokkel(r, c)];
    });
  }
  return nyeIndekser;
}

function elementer(kol, rader) {
  const dk = datokolonne();
  return rader.map((r) => ({ verdi: celle(r, kol), dato: dk >= 0 ? celle(r, dk) : null }));
}

function eierKolonner(resultater) {
  const navn = [], typer = [], ider = [];
  resultater.forEach((res) => {
    const klasse = res.status === 'ok' ? '' : `st-${res.status === 'ingen_eier_pa_dato' ? 'ikke_funnet' : res.status}`;
    const notat = [res.kontonummer && res.bank ? `${res.kontonummer} – ${res.bank}, ${res.kontotype}` : null, res.merknad]
      .filter(Boolean).join('\n');
    navn.push({ v: res.eiere.length ? res.eiere.map((e) => e.navn).join(' / ') : (STATUS_TEKST[res.status] || null), klasse, notat });
    typer.push({ v: res.eiere.map((e) => e.type).join(' / ') || null });
    ider.push({ v: res.eiere.map((e) => e.id).join(' / ') || null });
  });
  return [{ tittel: 'Motpost eier', verdier: navn }, { tittel: 'Eiertype', verdier: typer }, { tittel: 'Eier-ID', verdier: ider }];
}

function oppsummer(resultater) {
  const t = {};
  resultater.forEach((r) => { t[r.status] = (t[r.status] || 0) + 1; });
  const deler = [`${t.ok || 0} funnet`];
  if (t.ikke_funnet) deler.push(`${t.ikke_funnet} ikke registrert`);
  if (t.ingen_eier_pa_dato) deler.push(`${t.ingen_eier_pa_dato} uten eier på datoen`);
  if (t.ugyldig) deler.push(`${t.ugyldig} ugyldige`);
  if (t.tom) deler.push(`${t.tom} tomme`);
  return deler.join(', ');
}

function datoTekst() {
  const dk = datokolonne();
  if (dk < 0) return 'Ingen datokolonne: viser nåværende eier.';
  return `Eier på dato fra kolonne ${kolNavn(dk)} (${overskrifter().titler[dk] || ''}).`;
}

async function hentEiere() {
  const { kol, rader, hr, flereKol } = kildeUtvalg();
  if (!rader.length) return melding('Ingen rader å slå opp. Marker en kolonne eller noen celler med kontonumre.', 'feil');
  melding(`Slår opp ${rader.length} rader …`, 'jobber');
  try {
    const svar = await (await api('/oppslag/eiere', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ elementer: elementer(kol, rader) }),
    })).json();
    lagreAngre();
    skrivKolonner(kol, hr, rader, eierKolonner(svar.resultater));
    tegnAlt();
    melding(`Hent motpost eier, kolonne ${kolNavn(kol)}: ${oppsummer(svar.resultater)}. ${datoTekst()}${flereKol ? ' (Brukte første markerte kolonne.)' : ''}`);
  } catch (e) {
    melding(`Feil ved oppslag: ${e.message}`, 'feil');
  }
}

function visRelasjonsdialog() {
  $('dlgKontoeier').value = $('kontoeier').value;
  $('dlgDato').innerHTML = $('datokolonne').innerHTML;
  $('dlgDato').value = $('datokolonne').value;
  $('dialog').hidden = false;
  $('dlgKontoeier').focus();
}

async function finnRelasjoner(kontoeier, maksLedd) {
  const { kol, rader, hr } = kildeUtvalg();
  if (!rader.length) return melding('Ingen rader å slå opp. Marker en kolonne eller noen celler med kontonumre.', 'feil');
  melding(`Finner relasjoner for ${rader.length} rader …`, 'jobber');
  try {
    const svar = await (await api('/oppslag/relasjoner', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kontoeier, maks_ledd: maksLedd, elementer: elementer(kol, rader) }),
    })).json();
    const relasjoner = [], stier = [];
    let treff = 0;
    svar.resultater.forEach((res) => {
      let klasse = '';
      if (res.relasjon === 'Ingen kjent relasjon') klasse = 'st-ingen';
      else if (res.relasjon && res.relasjon.startsWith('Egen konto')) klasse = 'st-egen';
      else if (res.relasjon) { klasse = 'st-treff'; treff++; }
      relasjoner.push({ v: res.relasjon, klasse, notat: res.sti && res.ledd ? `${res.ledd} ledd: ${res.sti}` : null });
      stier.push({ v: res.sti });
    });
    lagreAngre();
    skrivKolonner(kol, hr, rader, [...eierKolonner(svar.resultater),
      { tittel: 'Relasjon til kontoeier', verdier: relasjoner }, { tittel: 'Relasjonssti', verdier: stier }]);
    tegnAlt();
    melding(`Relasjoner til ${svar.kontoeier.join(' / ')}: ${treff} motposter med relasjon. ${oppsummer(svar.resultater)}. ${datoTekst()}`);
  } catch (e) {
    melding(`Feil ved relasjonssøk: ${e.message}`, 'feil');
  }
}

/* ------------------------------------------------------------------ filer */

function finnKontoeier(a) {
  const grense = Math.max(overskriftsrad(a), 0) || 10;
  let funn = null;
  for (let r = 0; r < Math.min(grense, a.rader.length); r++) {
    const rad = a.rader[r] || [];
    for (let c = 0; c < rad.length - 1; c++) {
      const etikett = String(rad[c] ?? '').trim().toLowerCase().replace(/:$/, '');
      const verdi = rad[c + 1];
      if (verdi === null || verdi === undefined || verdi === '') continue;
      if (etikett === 'kontonummer' || etikett === 'konto') return String(verdi);
      if (!funn && /org\.?\s*nr|organisasjonsnummer|fødselsnummer|kontoeier/.test(etikett) && /\d{9}/.test(String(verdi).replace(/[\s.]/g, ''))) funn = String(verdi);
    }
  }
  return funn;
}

function apneArk(arkListe, filnavn) {
  tilstand.ark = arkListe.map((a) => nyttArk(a.navn, a.rader));
  tilstand.aktiv = 0;
  tilstand.angre = [];
  tilstand.filnavn = filnavn;
  $('filnavn').textContent = filnavn;
  $('datokolonne').value = 'auto';
  tegnAlt();
  const eier = finnKontoeier(ark());
  if (eier && (tilstand.kontoeierAuto || !$('kontoeier').value)) { $('kontoeier').value = eier; tilstand.kontoeierAuto = true; }
  const hr = overskriftsrad();
  const motkonto = overskrifter().titler.findIndex((t) => /motkonto|motpost|til\s*konto|fra\s*konto|mottaker.*konto/i.test(t));
  if (motkonto >= 0) {
    velg(0, motkonto, antallRader() - 1, motkonto, 'kolonne', 0, motkonto);
    melding(`Åpnet ${filnavn}. Kolonne ${kolNavn(motkonto)} (${overskrifter().titler[motkonto]}) er markert – høyreklikk for å berike.`);
  } else {
    velg(Math.max(hr, 0), 0);
    melding(`Åpnet ${filnavn}`);
  }
  $('rutenettBoks').focus();
}

async function apneFil(fil) {
  melding(`Leser ${fil.name} …`, 'jobber');
  try {
    const svar = await (await api(`/fil/les?filnavn=${encodeURIComponent(fil.name)}`, { method: 'POST', body: fil })).json();
    apneArk(svar.ark, fil.name);
  } catch (e) {
    melding(`Kunne ikke åpne filen: ${e.message}`, 'feil');
  }
}

async function apneEksempel(navn) {
  melding('Henter eksempel …', 'jobber');
  try {
    const svar = await (await api(`/eksempler/${encodeURIComponent(navn)}`)).json();
    apneArk(svar.ark, svar.filnavn);
  } catch (e) {
    melding(`Kunne ikke hente eksempel: ${e.message}`, 'feil');
  }
}

async function lastNed() {
  if (!tilstand.ark.length) return;
  const uthevet = {}, notater = {};
  const navnBrukt = new Set();
  const arkUt = tilstand.ark.map((a) => {
    let navn = (a.navn || 'Ark').slice(0, 31);
    while (navnBrukt.has(navn)) navn = `${navn.slice(0, 28)}_${navnBrukt.size}`;
    navnBrukt.add(navn);
    const hr = overskriftsrad(a);
    const kolonner = [];
    if (hr >= 0) (a.rader[hr] || []).forEach((v, c) => { if (KJENTE_TITLER.includes(v)) kolonner.push(c); });
    uthevet[navn] = { overskriftsrad: hr >= 0 ? hr : null, kolonner };
    notater[navn] = a.notater;
    return { navn, rader: a.rader.map((r) => (r || []).map((v) => (v === undefined ? null : v))) };
  });
  const filnavn = (tilstand.filnavn || 'kontoutskrift').replace(/\.(xlsx|xlsm|csv|txt)$/i, '') + '_beriket.xlsx';
  try {
    const svar = await api('/fil/skriv', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filnavn, ark: arkUt, uthevet, notater }),
    });
    const url = URL.createObjectURL(await svar.blob());
    const lenke = document.createElement('a');
    lenke.href = url;
    lenke.download = filnavn;
    lenke.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    melding(`Lastet ned ${filnavn}`);
  } catch (e) {
    melding(`Kunne ikke lagre: ${e.message}`, 'feil');
  }
}

/* ------------------------------------------------------------------ hendelser */

function koble() {
  const boks = $('rutenettBoks');

  boks.addEventListener('mousedown', (e) => {
    if (e.target.classList.contains('kolonne-dra')) return startKolonneDra(e);
    if (e.target.classList.contains('redigering')) return;
    const p = mus(e);
    if (!p) return;
    if (e.button === 2 && innenforValg(p)) return;      // høyreklikk i markeringen beholder den
    if (redigering) fullforRedigering(true);
    markerFraMus(p, e.shiftKey);
    drar = e.button === 0 ? p.type : null;
    boks.focus();
    e.preventDefault();
  });
  boks.addEventListener('mouseover', (e) => {
    if (!drar) return;
    const p = mus(e);
    if (!p) return;
    if (drar === 'celle' && p.type === 'celle') velg(valg.ar, valg.ac, p.r, p.c, 'celle', valg.ar, valg.ac);
    else if (drar === 'kolonne' && (p.type === 'kolonne' || p.type === 'celle')) markerFraMus({ type: 'kolonne', c: p.c }, true);
    else if (drar === 'rad' && (p.type === 'rad' || p.type === 'celle')) markerFraMus({ type: 'rad', r: p.r }, true);
  });
  window.addEventListener('mouseup', () => { drar = null; });
  boks.addEventListener('dblclick', (e) => { if (mus(e)?.type === 'celle') startRedigering(); });
  boks.addEventListener('contextmenu', (e) => {
    const p = mus(e);
    if (!p) return;
    e.preventDefault();
    if (!innenforValg(p)) markerFraMus(p, false);
    visMeny(e.clientX, e.clientY);
  });

  boks.addEventListener('keydown', (e) => {
    if (redigering) return;
    const ctrl = e.ctrlKey || e.metaKey;
    const piler = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };
    if (piler[e.key]) { e.preventDefault(); flytt(...piler[e.key], e.shiftKey); return; }
    if (e.key === 'PageDown' || e.key === 'PageUp') { e.preventDefault(); flytt(e.key === 'PageDown' ? 20 : -20, 0, e.shiftKey); return; }
    if (e.key === 'Enter') { e.preventDefault(); flytt(e.shiftKey ? -1 : 1, 0, false); return; }
    if (e.key === 'Tab') { e.preventDefault(); flytt(0, e.shiftKey ? -1 : 1, false); return; }
    if (e.key === 'F2') { e.preventDefault(); startRedigering(); return; }
    if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); tomValg(); return; }
    if (ctrl && e.key.toLowerCase() === 'z') { e.preventDefault(); angre(); return; }
    if (ctrl && e.key.toLowerCase() === 'a') { e.preventDefault(); markerFraMus({ type: 'alle' }); return; }
    if (e.key === 'Escape') { skjulMeny(); return; }
    if (!ctrl && !e.altKey && e.key.length === 1) { e.preventDefault(); startRedigering(e.key); }
  });

  document.addEventListener('keydown', (e) => {
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && e.key.toLowerCase() === 's') { e.preventDefault(); lastNed(); }
    if (ctrl && e.key.toLowerCase() === 'o') { e.preventDefault(); $('filvelger').click(); }
    if (e.key === 'Escape') { skjulMeny(); $('dialog').hidden = true; }
  });
  document.addEventListener('copy', (e) => {
    if (redigering || document.activeElement !== boks) return;
    e.clipboardData.setData('text/plain', somTsv());
    e.preventDefault();
    melding('Kopiert');
  });
  document.addEventListener('paste', (e) => {
    if (redigering || document.activeElement !== boks) return;
    e.preventDefault();
    limInnTsv(e.clipboardData.getData('text/plain'));
  });
  document.addEventListener('mousedown', () => skjulMeny());
  boks.addEventListener('scroll', skjulMeny);

  $('formel').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      lagreAngre();
      settCelle(valg.ar, valg.ac, tolkInndata($('formel').value));
      tegn();
      boks.focus();
    } else if (e.key === 'Escape') {
      $('formel').value = visRedigerbar(celle(valg.ar, valg.ac));
      boks.focus();
    }
  });

  $('faner').addEventListener('click', (e) => {
    const f = e.target.closest('.fane');
    if (!f) return;
    tilstand.aktiv = +f.dataset.i;
    velg(0, 0);
    tegnAlt();
  });

  $('btnApne').addEventListener('click', () => $('filvelger').click());
  $('filvelger').addEventListener('change', (e) => { if (e.target.files[0]) apneFil(e.target.files[0]); e.target.value = ''; });
  $('btnLagre').addEventListener('click', lastNed);
  $('btnAngre').addEventListener('click', angre);
  $('eksempler').addEventListener('change', (e) => { if (e.target.value) apneEksempel(e.target.value); e.target.value = ''; });
  $('kontoeier').addEventListener('input', () => { tilstand.kontoeierAuto = false; });
  $('datokolonne').addEventListener('change', () => boks.focus());

  ['dragover', 'drop'].forEach((t) => boks.addEventListener(t, (e) => {
    e.preventDefault();
    if (t === 'drop' && e.dataTransfer.files[0]) apneFil(e.dataTransfer.files[0]);
  }));

  $('dlgAvbryt').addEventListener('click', () => { $('dialog').hidden = true; boks.focus(); });
  $('relasjonSkjema').addEventListener('submit', (e) => {
    e.preventDefault();
    const eier = $('dlgKontoeier').value.trim();
    $('kontoeier').value = eier;
    $('datokolonne').value = $('dlgDato').value;
    $('dialog').hidden = true;
    boks.focus();
    finnRelasjoner(eier, Number($('dlgLedd').value));
  });
}

function startKolonneDra(e) {
  e.preventDefault();
  e.stopPropagation();
  const c = +e.target.dataset.c;
  const startX = e.clientX, startB = bredde(c);
  const col = $('rutenett').querySelectorAll('col')[c + 1];
  const flytt = (m) => {
    const b = Math.max(30, startB + m.clientX - startX);
    ark().bredder[c] = b;
    col.style.width = `${b}px`;
  };
  const slipp = () => { window.removeEventListener('mousemove', flytt); window.removeEventListener('mouseup', slipp); tegn(); };
  window.addEventListener('mousemove', flytt);
  window.addEventListener('mouseup', slipp);
}

async function start() {
  koble();
  tegnAlt();
  try {
    const helse = await (await api('/helse')).json();
    $('apiStatus').classList.add('ok');
    $('apiStatus').title = `API ok – ${helse.kontoer} kontoer i databasen`;
  } catch (e) {
    $('apiStatus').title = `Ingen kontakt med API: ${e.message}`;
    melding('Ingen kontakt med API-et. Kjører docker compose?', 'feil');
  }
  try {
    const liste = await (await api('/eksempler')).json();
    $('eksempler').innerHTML = '<option value="">Eksempler …</option>'
      + liste.map((x) => `<option value="${esc(x.navn)}">${esc(x.beskrivelse)}</option>`).join('');
  } catch (_) { /* API nede – meldingen over holder */ }
  $('rutenettBoks').focus();
}

start();
