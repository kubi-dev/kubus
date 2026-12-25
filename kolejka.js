// Wspólne reguły powtórki: scalanie stanu, daty i wybór kart na dziś. Ładują to powtorka/ i podcast/ (odcinek „na dziś”),
// więc obie strony mają zawsze te same zwroty.
const DZIEN = 24 * 3600 * 1000;
// nowe karty z materiałów dodatkowych (HSK) dziennie, oprócz naszych; gdy naszych nowych brakuje, HSK dopełnia do limitu
const HSK_DZIENNIE = 5;
// najwięcej różnych kart dziennie (zaległe + nowe); na stałe w kodzie na prośbę usera, celowo bez pola w ⚙
const LIMIT_DZIENNY = 105;

function scal(a, b) {
  // nowsza wersja karty wygrywa (pole z = czas zmiany); to samo w workerze
  const out = { karty: Object.assign({}, a.karty), ustawienia: a.ustawienia, dzien: a.dzien, ulubione: Object.assign({}, a.ulubione || {}) };
  for (const k in (b.karty || {})) { const x = out.karty[k], y = b.karty[k]; if (!x || (y.z || 0) > (x.z || 0)) out.karty[k] = y; }
  for (const k in (b.ulubione || {})) { const x = out.ulubione[k], y = b.ulubione[k]; if (!x || (y.z || 0) > (x.z || 0)) out.ulubione[k] = y; }
  if (b.ustawienia && (b.ustawienia.z || 0) > (a.ustawienia.z || 0)) out.ustawienia = b.ustawienia;
  if (b.dzien && b.dzien.data > (a.dzien.data || "")) out.dzien = b.dzien;
  else if (b.dzien && b.dzien.data === a.dzien.data) out.dzien = { data: a.dzien.data, nowe: Math.max(a.dzien.nowe || 0, b.dzien.nowe || 0), hsk: Math.max(a.dzien.hsk || 0, b.dzien.hsk || 0) };
  return out;
}

function dzis() { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime(); }
function dataStr(t) { const d = new Date(t); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); }
// Termin liczony w dniach, nie w milisekundach: termin to północ lokalna z dnia oceny, a po zmianie strefy czasowej
// (podróż na zachód) jutrzejsza północ wypadała przed końcem dzisiejszego dnia i wszystkie karty na jutro robiły się na dziś.
function zaIleDni(s) { return Math.round((s.termin - dzis()) / DZIEN); }
// „Nie wiem” odsyła kartę na koniec sesji najwyżej tyle razy, żeby dziś zobaczyć ją najwyżej 3 razy;
// po trzecim „nie wiem” karta czeka do jutra (także po przeładowaniu strony i w nowej sesji tego dnia).
const NIE_WIEM_MAX = 3;
function wyczerpanaDzis(s) { return !!s && s.nwDzien === dataStr(dzis()) && (s.nwIle || 0) >= NIE_WIEM_MAX; }
function ocenionaDzis(s) { return (s.z || 0) >= dzis(); }

// Limit dzienny: liczą się różne karty ocenione dziś (pole z, więc wspólnie dla urządzeń). Najpierw najdłużej zaległe,
// nowe tylko na wolne miejsca, więc przy dużych zaległościach nowych nie ma. Karta oceniona dziś „nie wiem” wraca zawsze.
// dodatkoweNowe, dodatkoweZalegle: ponad limit, z guzików na ekranie końca.
// stan.dzien z innego dnia jest zerowany w miejscu. Zwraca karty {id, k, typ}: zalegle, nowe; czeka = ile zaległych zostaje na kolejne dni.
function wybierzNaDzis(talia, stan, f, dodatkoweNowe, dodatkoweZalegle) {
  const karty = talia.filter(k => !f || String(k.lekcja) === f);
  const wszystkieZalegle = [], nasze = [], hsk = [];
  for (const k of karty) for (const typ of ["B", "A"]) {
    const id = k.id + "|" + typ, s = stan.karty[id] || null;
    if (!s) (k.sciezka ? hsk : nasze).push({ id, k, typ });
    else if (zaIleDni(s) <= 0 && !wyczerpanaDzis(s)) wszystkieZalegle.push({ id, k, typ, s });
  }
  const wolne = Math.max(0, LIMIT_DZIENNY - Object.values(stan.karty).filter(ocenionaDzis).length);
  const stare = wszystkieZalegle.filter(c => !ocenionaDzis(c.s)).sort((a, b) => a.s.termin - b.s.termin);
  const wybraneStare = stare.slice(0, wolne + (dodatkoweZalegle || 0));
  const zalegle = wszystkieZalegle.filter(c => ocenionaDzis(c.s)).concat(wybraneStare).map(({ id, k, typ }) => ({ id, k, typ }));
  const czeka = stare.length - wybraneStare.length;
  const miejsceNaNowe = Math.max(0, wolne - wybraneStare.length) + (dodatkoweNowe || 0);
  const d = dataStr(dzis());
  if (stan.dzien.data !== d) stan.dzien = { data: d, nowe: 0, hsk: 0 };
  // najpierw nasze (po kolei z lekcji), potem HSK: 5 dziennie + to, czego zabrakło z naszych; HSK losowo, bo kolejne zwroty
  // często powtarzają ten sam schemat (losowanie stałe w ciągu dnia, para B+A jednego zwrotu zostaje razem)
  const limNasze = Math.min(miejsceNaNowe, Math.max(0, stan.ustawienia.nowe - stan.dzien.nowe) + (dodatkoweNowe || 0));
  const wybrane = nasze.slice(0, limNasze);
  const limHsk = Math.min(miejsceNaNowe - wybrane.length, Math.max(0, HSK_DZIENNIE + (limNasze - wybrane.length) - (stan.dzien.hsk || 0)));
  const poZwrocie = new Map();
  for (const c of hsk) { if (!poZwrocie.has(c.k.id)) poZwrocie.set(c.k.id, []); poZwrocie.get(c.k.id).push(c); }
  const grupy = [...poZwrocie.values()];
  let ziarno = [...d].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) >>> 0, 7);
  const los = () => ((ziarno = (ziarno * 1664525 + 1013904223) >>> 0) / 4294967296);
  for (let i = grupy.length - 1; i > 0; i--) { const j = Math.floor(los() * (i + 1)); [grupy[i], grupy[j]] = [grupy[j], grupy[i]]; }
  // Zwrot z HSK wchodzi w całości (obie karty), nigdy połowa: limit kart zaokrąglony w górę do pełnego zwrotu.
  // Zwroty, którym brakuje drugiej karty (połowy z dni, gdy limit dzielił parę), idą pierwsze.
  grupy.sort((a, b) => (a.length === 1 ? 0 : 1) - (b.length === 1 ? 0 : 1));
  const wybraneHsk = [];
  for (const g of grupy) { if (wybraneHsk.length >= limHsk) break; wybraneHsk.push(...g); }
  const nowe = wybrane.concat(wybraneHsk);
  return { zalegle, nowe, czeka };
}

// Wszystkie zwroty (nie karty) z dzisiejszej powtórki: ocenione już dziś i te, które jeszcze czekają. Każdy zwrot raz.
function zwrotyNaDzis(talia, stan, f) {
  const { zalegle, nowe } = wybierzNaDzis(talia, stan, f);
  const ids = new Set(zalegle.concat(nowe).map(c => c.k.id));
  return talia.filter(k => (!f || String(k.lekcja) === f)
    && (ids.has(k.id) || ["A", "B"].some(typ => { const s = stan.karty[k.id + "|" + typ]; return s && ocenionaDzis(s); })));
}
