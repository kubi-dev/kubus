"""Mini podcast do nauki ze słuchawek: polski → chiński (wolno, normalnie) → pauza na powtórzenie,
potem przypomnienia w stylu Pimsleura (polski → pauza, w której sam mówisz → chiński jako potwierdzenie).

Odcinek lekcji (lekcje/NN/podcast.mp3):
  1. nowy zwrot: PL, ZH wolno, pauza, ZH normalnie, pauza
  2. 4 zwroty później przypomnienie: PL, pauza (mówisz sam), ZH, krótka pauza
  3. na końcu wszystkie zwroty jeszcze raz w trybie przypomnienia, w losowej kolejności
Odcinek zbiorczy (podcast/wszystko.mp3): wszystkie zwroty z dotychczasowych lekcji, tylko tryb przypomnienia, dwa przejścia.

Polski lektor: Google TTS (tl=pl), pliki lekcje/NN/audio/pl-<klucz>.mp3. Sklejanie: dekodowanie do PCM (ffmpeg), cisza jako zera,
jedno kodowanie do mp3 64 kb/s mono. Gotowy odcinek nie jest budowany ponownie, jeśli jego opis (manifest) się nie zmienił.
"""
import hashlib, json, pathlib, random, subprocess, sys, time, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent
RATE = 24000                      # Hz, jak pliki z Google TTS
TTS_PL = "https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=pl&q={q}"
PRZERWA = 0.5                     # s, odstęp między polskim a chińskim
PAUZA_POWTORZ = (1.3, 0.8)        # pauza na powtórzenie za lektorem: mnożnik długości nagrania + stała (s)
PAUZA_PRZYPOMNIJ = (1.6, 1.2)     # pauza, w której sam mówisz zanim usłyszysz odpowiedź
ODSTEP_PRZYPOMNIENIA = 4          # po ilu nowych zwrotach wraca przypomnienie
_pcm_cache = {}

def _key(text): return hashlib.md5(text.encode("utf-8")).hexdigest()[:10]

def po_polsku(p):
    """Polska część pola "znaczenie" ("noodles · makaron" -> "makaron")."""
    return p["znaczenie"].split("·")[-1].strip()

def ensure_pl(lesson_dir, text):
    dest = lesson_dir / "audio" / f"pl-{_key(text)}.mp3"
    if dest.exists(): return dest
    subprocess.run(["curl", "-sf", "-A", "Mozilla/5.0", "-o", str(dest), TTS_PL.format(q=urllib.parse.quote(text))], check=True)
    if dest.stat().st_size < 500: dest.unlink(); raise RuntimeError(f"zły plik audio PL dla {text!r}")
    print(f"  audio PL: {text} -> {dest.name}"); time.sleep(0.4)
    return dest

def pcm(path):
    """Plik mp3 -> surowe PCM s16le mono 24 kHz (cache w pamięci)."""
    path = pathlib.Path(path)
    if path not in _pcm_cache:
        _pcm_cache[path] = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"],
                                          check=True, capture_output=True).stdout
    return _pcm_cache[path]

def cisza(sek): return bytes(int(sek * RATE) * 2)
def dlugosc(buf): return len(buf) / 2 / RATE

def pauza(buf, param): return cisza(param[0] * dlugosc(buf) + param[1])

# ---- składanie ----
def nowy(seg, z):
    """PL, ZH wolno, pauza, ZH normalnie, pauza."""
    seg += [z["pl"], cisza(PRZERWA), z["slow"], pauza(z["slow"], PAUZA_POWTORZ), z["zh"], pauza(z["zh"], PAUZA_POWTORZ), cisza(0.4)]

def przypomnij(seg, z, dluzej=0.0):
    """PL, pauza (mówisz sam), ZH, krótka pauza na powtórzenie."""
    seg += [z["pl"], pauza(z["zh"], (PAUZA_PRZYPOMNIJ[0], PAUZA_PRZYPOMNIJ[1] + dluzej)), z["zh"], pauza(z["zh"], (1.1, 0.5)), cisza(0.4)]

def zapisz(seg, dest):
    dane = b"".join(seg)
    dest.parent.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-i", "-", "-codec:a", "libmp3lame", "-b:a", "64k", str(dest)],
                   input=dane, check=True)
    return dlugosc(dane)

def _zwroty(lesson_dir, pozycje):
    out = []
    for p in pozycje:
        if not p.get("audio"): continue
        k = p["audio"]
        out.append({"znaki": p["znaki"], "polski": po_polsku(p), "pl": pcm(ensure_pl(lesson_dir, po_polsku(p))),
                    "zh": pcm(lesson_dir / "audio" / f"{k}.mp3"), "slow": pcm(lesson_dir / "audio" / f"{k}-slow.mp3")})
    return out

def _manifest_ok(dest, manifest_path, opis):
    if dest.exists() and manifest_path.exists():
        try: return json.loads(manifest_path.read_text(encoding="utf-8")).get("opis") == opis
        except Exception: return False
    return False

def tytul_do_tts(tytul):
    """"Lekcja 2 · Jedzenie i napoje" -> "Lekcja druga. Jedzenie i napoje." (Google TTS czyta "2" jako "dwa")."""
    return tytul.replace("·", ".").strip() + "."

def _odcinek_nauki(d, zw, tytul_tts, koniec_tts):
    """Schemat odcinka lekcji: tytuł, każdy zwrot nowy (z przypomnieniem 4 zwroty później), na końcu wszystko w losowej kolejności."""
    seg = [pcm(ensure_pl(d, tytul_tts)), cisza(0.6),
           pcm(ensure_pl(d, "Posłuchaj i powtórz. Gdy usłyszysz tylko polski, powiedz sam po chińsku.")), cisza(1.2)]
    for i, z in enumerate(zw):
        nowy(seg, z)
        if i >= ODSTEP_PRZYPOMNIENIA: przypomnij(seg, zw[i - ODSTEP_PRZYPOMNIENIA])
    for z in zw[-ODSTEP_PRZYPOMNIENIA:]: przypomnij(seg, z)
    seg += [cisza(0.8), pcm(ensure_pl(d, "Teraz wszystko jeszcze raz. Mów sam.")), cisza(1.2)]
    kolej = zw[:]; random.Random(len(zw)).shuffle(kolej)
    for z in kolej: przypomnij(seg, z, dluzej=0.3)
    seg += [cisza(0.6), pcm(ensure_pl(d, koniec_tts))]
    return seg

def build_lesson_podcast(lesson_dir, data):
    """Odcinek lekcji. Zwraca {plik, sekund, n} albo None."""
    pozycje = [p for s in data["sekcje"] for p in s["pozycje"]]
    dest = lesson_dir / "podcast.mp3"; man = lesson_dir / "podcast.json"
    opis = {"wersja": 3, "zwroty": [(p["znaki"], po_polsku(p)) for p in pozycje if p.get("audio")], "pauzy": [PRZERWA, PAUZA_POWTORZ, PAUZA_PRZYPOMNIJ, ODSTEP_PRZYPOMNIENIA]}
    if _manifest_ok(dest, man, opis):
        return json.loads(man.read_text(encoding="utf-8"))["wynik"]
    zw = _zwroty(lesson_dir, pozycje)
    if not zw: return None
    sek = zapisz(_odcinek_nauki(lesson_dir, zw, tytul_do_tts(data["tytul"]), "Koniec lekcji."), dest)
    wynik = {"plik": "podcast.mp3", "sekund": round(sek), "n": len(zw)}
    man.write_text(json.dumps({"opis": opis, "wynik": wynik}, ensure_ascii=False), encoding="utf-8")
    print(f"  podcast: {dest.relative_to(ROOT)} {sek/60:.1f} min, {len(zw)} zwrotów")
    return wynik

def build_island_podcast(out_dir, w):
    """Odcinek wyspy (wyspy/wyspa-<id>.mp3) w schemacie odcinka lekcji: zdania wyspy po kolei, polski = pole "znaczenie".
    w = wyspa z wyspy.json po build_wyspy (każde zdanie ma "znaczenie" i klucz nagrania "audio"). Pytania nie wchodzą: to jej kwestie."""
    dest = out_dir / f"wyspa-{w['id']}.mp3"; man = out_dir / f"wyspa-{w['id']}.json"
    zd = [z for z in w["zdania"] if z.get("audio")]
    opis = {"wersja": 1, "nazwa": w["nazwa"], "zwroty": [[z["znaki"], z["znaczenie"]] for z in zd], "pauzy": [PRZERWA, list(PAUZA_POWTORZ), list(PAUZA_PRZYPOMNIJ), ODSTEP_PRZYPOMNIENIA]}
    if _manifest_ok(dest, man, opis):
        return json.loads(man.read_text(encoding="utf-8"))["wynik"]
    if not zd: return None
    zw = [{"znaki": z["znaki"], "polski": z["znaczenie"], "pl": pcm(ensure_pl(out_dir, z["znaczenie"])),
           "zh": pcm(out_dir / "audio" / f"{z['audio']}.mp3"), "slow": pcm(out_dir / "audio" / f"{z['audio']}-slow.mp3")} for z in zd]
    sek = zapisz(_odcinek_nauki(out_dir, zw, f"Wyspa. {w['nazwa']}.", "Koniec wyspy."), dest)
    wynik = {"plik": dest.name, "sekund": round(sek), "n": len(zw)}
    man.write_text(json.dumps({"opis": opis, "wynik": wynik}, ensure_ascii=False), encoding="utf-8")
    print(f"  podcast: {dest.relative_to(ROOT)} {sek/60:.1f} min, {len(zw)} zdań")
    return wynik

LICZEBNIK = ["pierwsza", "druga", "trzecia", "czwarta", "piąta", "szósta"]

def build_island_parts_podcast(out_dir, w):
    """Wyspa z polem "czesci" ([{nazwa, ikona, zdan}]): osobny odcinek na każdą część (wyspy/wyspa-<id>-<n>.mp3).
    Każde zdanie budowane z kroków (pole "kroki": krótkie kawałki od znanych słów do całego zdania): każdy krok i potem całe zdanie
    jako nowy (PL, ZH wolno, pauza, ZH, pauza), po zdaniu przypomnienie poprzedniego; na końcu zdania części po kolei z pamięci,
    dwa razy (to monolog, więc w kolejności). Zwraca listę wyników części (albo None dla części bez nagrań)."""
    wyniki, i0 = [], 0
    for n, c in enumerate(w["czesci"], 1):
        zd = [z for z in w["zdania"][i0:i0 + c["zdan"]] if z.get("audio")]; i0 += c["zdan"]
        dest = out_dir / f"wyspa-{w['id']}-{n}.mp3"; man = out_dir / f"wyspa-{w['id']}-{n}.json"
        opis = {"wersja": 2, "nazwa": w["nazwa"], "czesc": c["nazwa"],
                "zdania": [[z["znaki"], z["znaczenie"], [[k["znaki"], k["znaczenie"]] for k in z.get("kroki", []) if k.get("audio")]] for z in zd],
                "pauzy": [PRZERWA, list(PAUZA_POWTORZ), list(PAUZA_PRZYPOMNIJ)]}
        if _manifest_ok(dest, man, opis):
            wyniki.append(json.loads(man.read_text(encoding="utf-8"))["wynik"]); continue
        if not zd: wyniki.append(None); continue
        zw = lambda z: {"znaki": z["znaki"], "pl": pcm(ensure_pl(out_dir, z["znaczenie"])),
                        "zh": pcm(out_dir / "audio" / f"{z['audio']}.mp3"), "slow": pcm(out_dir / "audio" / f"{z['audio']}-slow.mp3")}
        seg = [pcm(ensure_pl(out_dir, f"Wyspa. {w['nazwa']}. Część {LICZEBNIK[n - 1]}. {c['nazwa']}.")), cisza(0.6),
               pcm(ensure_pl(out_dir, "Każde zdanie budujemy z małych kawałków. Posłuchaj i powtórz. Gdy usłyszysz tylko polski, powiedz sam po chińsku.")), cisza(1.2)]
        # kawałki: zdanie po zdaniu (pierwsze ze wstępem) i powtórka na końcu; odtwarzacz na stronie wysp gra je po kolei przez
        # Web Audio (cały odcinek naraz to ponad 100 MB po zdekodowaniu na iPhonie), strona podcastu gra cały plik
        kawalki, cale = [], []
        for i, z in enumerate(zd):
            for k in z.get("kroki", []):
                if k.get("audio"): nowy(seg, zw(k))
            cale.append(zw(z))
            seg += [cisza(0.3), pcm(ensure_pl(out_dir, "Całe zdanie.")), cisza(0.4)]
            nowy(seg, cale[-1])
            if i >= 1: przypomnij(seg, cale[i - 1])
            kawalki.append((z["znaczenie"], seg)); seg = []
        for przejscie in range(2):
            seg += [cisza(0.8), pcm(ensure_pl(out_dir, "Teraz całe zdania po kolei. Mów sam." if przejscie == 0 else "Jeszcze raz.")), cisza(1.2)]
            for z in cale: przypomnij(seg, z, dluzej=0.3)
        seg += [cisza(0.6), pcm(ensure_pl(out_dir, f"Koniec części {['pierwszej', 'drugiej', 'trzeciej', 'czwartej', 'piątej', 'szóstej'][n - 1]}."))]
        kawalki.append(("całe zdania z pamięci", seg))
        sek = zapisz([s for _, sg in kawalki for s in sg], dest)
        kaw = []
        for j, (tyt, sg) in enumerate(kawalki, 1):
            f = out_dir / f"wyspa-{w['id']}-{n}-{j}.mp3"
            kaw.append({"plik": f.name, "sekund": round(zapisz(sg, f), 1), "tytul": tyt})
        wynik = {"plik": dest.name, "sekund": round(sek), "n": len(zd), "kawalki": kaw}
        man.write_text(json.dumps({"opis": opis, "wynik": wynik}, ensure_ascii=False), encoding="utf-8")
        print(f"  podcast: {dest.relative_to(ROOT)} {sek/60:.1f} min, {len(zd)} zdań")
        wyniki.append(wynik)
    return wyniki

def build_all_podcast(lessons):
    """Odcinek zbiorczy z całej talii (lessons: wynik build_lesson z build.py, z listą "karty")."""
    out = ROOT / "podcast"; out.mkdir(exist_ok=True)
    dest = out / "wszystko.mp3"; man = out / "wszystko.json"
    seen, zw_meta = set(), []
    for l in sorted(lessons, key=lambda l: l["numer"]):
        for k in l["karty"]:
            if k["id"] in seen or not k["audio"]: continue
            seen.add(k["id"]); zw_meta.append((l["dir"], k))
    opis = {"wersja": 3, "zwroty": [(k["znaki"], k["znaczenie"].split("·")[-1].strip()) for _, k in zw_meta], "pauzy": [PAUZA_PRZYPOMNIJ]}
    if _manifest_ok(dest, man, opis):
        return json.loads(man.read_text(encoding="utf-8"))["wynik"]
    zw = []
    for d, k in zw_meta:
        ld = ROOT / "lekcje" / d; base = pathlib.Path(k["audio"]).name
        pl = k["znaczenie"].split("·")[-1].strip()
        zw.append({"znaki": k["znaki"], "polski": pl, "pl": pcm(ensure_pl(ld, pl)), "zh": pcm(ld / "audio" / f"{base}.mp3"), "slow": None})
    if not zw: return None
    ld0 = ROOT / "lekcje" / zw_meta[0][0]
    seg = [pcm(ensure_pl(ld0, f"Wszystko do tej pory. {len(zw)} zwrotów. Usłyszysz polski, powiedz sam po chińsku, potem posłuchaj odpowiedzi.")), cisza(1.2)]
    for przejscie in range(2):
        kolej = zw[:]; random.Random(len(zw) * 7 + przejscie).shuffle(kolej)
        for z in kolej: przypomnij(seg, z, dluzej=0.5)
        if przejscie == 0: seg += [cisza(0.8), pcm(ensure_pl(ld0, "Drugie przejście.")), cisza(1.0)]
    seg += [cisza(0.6), pcm(ensure_pl(ld0, "Koniec."))]
    sek = zapisz(seg, dest)
    wynik = {"plik": "wszystko.mp3", "sekund": round(sek), "n": len(zw)}
    man.write_text(json.dumps({"opis": opis, "wynik": wynik}, ensure_ascii=False), encoding="utf-8")
    print(f"  podcast: podcast/wszystko.mp3 {sek/60:.1f} min, {len(zw)} zwrotów")
    return wynik

KBPS_ZWROT = 48                    # kb/s kawałków zwrotów; przy 24 kHz ramka mp3 ma równo 144 bajty

def _mp3_do_sklejania(dane):
    """PCM -> gołe ramki mp3 (bez nagłówka Xing, ID3 i rezerwy bitów), więc kawałki można łączyć samym doklejaniem bajtów."""
    return subprocess.run(["ffmpeg", "-v", "error", "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-i", "-", "-codec:a", "libmp3lame", "-b:a", f"{KBPS_ZWROT}k",
                           "-reservoir", "0", "-write_xing", "0", "-id3v2_version", "0", "-f", "mp3", "-"], input=dane, check=True, capture_output=True).stdout

def build_zwroty(karty):
    """Kawałki do odcinka „Powtórka na dziś”: każdy zwrot z talii jako gotowe PL, pauza (mówisz sam), ZH, pauza na powtórzenie.
    Jeden plik na lekcję albo materiał (podcast/zwroty/<katalog>.mp3 + .json), więc nowa karta zmienia tylko plik swojej lekcji.
    Zwraca {id karty: [plik?v=hash, początek w bajtach, długość w bajtach]}; z tego strona podcastu układa odcinek, a worker go skleja."""
    out = ROOT / "podcast" / "zwroty"; out.mkdir(parents=True, exist_ok=True)
    grupy, wynik = {}, {}
    for k in karty:
        if k["audio"]: grupy.setdefault(pathlib.Path(k["audio"]).parent.parent, []).append(k)
    for kat, ks in grupy.items():
        dest = out / f"{kat.name}.mp3"; man = out / f"{kat.name}.json"
        opis = {"wersja": 1, "zwroty": [[k["id"], po_polsku(k), k["audio"]] for k in ks], "pauzy": list(PAUZA_PRZYPOMNIJ), "kbps": KBPS_ZWROT}
        if not _manifest_ok(dest, man, opis):
            dane, miejsca = b"", {}
            for k in ks:
                seg = []
                przypomnij(seg, {"pl": pcm(ensure_pl(ROOT / kat, po_polsku(k))), "zh": pcm(ROOT / f"{k['audio']}.mp3")}, dluzej=0.5)
                mp3 = _mp3_do_sklejania(b"".join(seg))
                miejsca[k["id"]] = [len(dane), len(mp3)]; dane += mp3
            dest.write_bytes(dane)
            man.write_text(json.dumps({"opis": opis, "wynik": {"plik": f"{dest.name}?v={hashlib.md5(dane).hexdigest()[:8]}", "miejsca": miejsca}}, ensure_ascii=False), encoding="utf-8")
            print(f"  zwroty: {dest.relative_to(ROOT)} {len(ks)} zwrotów, {len(dane) // 1024} KB")
        w = json.loads(man.read_text(encoding="utf-8"))["wynik"]
        for i, m in w["miejsca"].items(): wynik[i] = [w["plik"], *m]
    return wynik

def build_scene_podcast(lesson_dir, sc, nowe_pozycje=None):
    """Odcinek scenki (lekcje/NN/scenka-<id>.mp3). sc = scenka z scenki.json z polem "audio" (klucz mp3) w każdej kwestii.
    Struktura: cała rozmowa, po kolei (PL, ZH wolno, pauza, ZH, pauza), potem user gra swoją rolę
    (słyszy kwestie drugiej osoby, po polskiej podpowiedzi mówi swoją, słyszy odpowiedź). Nowe słowa są w lekcji, nie tutaj."""
    dest = lesson_dir / f"scenka-{sc['id']}.mp3"; man = lesson_dir / f"scenka-{sc['id']}.json"
    opis = {"wersja": 3, "kwestie": [(k["kto"], k["znaki"], k["polski"]) for k in sc["kwestie"]], "ty": sc.get("ty", "B"), "pauzy": [PAUZA_POWTORZ, PAUZA_PRZYPOMNIJ]}
    # stare odcinki (wersja 2, z czytanym opisem na początku) zostają, dopóki scenka się nie zmieni
    stary = {"wersja": 2, "opis": sc["opis"], **{k: v for k, v in opis.items() if k != "wersja"}}
    jak_json = lambda o: json.loads(json.dumps(o, ensure_ascii=False))  # krotki -> listy, jak w zapisanym pliku
    if _manifest_ok(dest, man, jak_json(opis)) or _manifest_ok(dest, man, jak_json(stary)):
        return json.loads(man.read_text(encoding="utf-8"))["wynik"]
    kw = []
    for k in sc["kwestie"]:
        if not k.get("audio"): continue
        kw.append({"kto": k["kto"], "pl": pcm(ensure_pl(lesson_dir, k["polski"])), "zh": pcm(lesson_dir / "audio" / f"{k['audio']}.mp3"), "slow": pcm(lesson_dir / "audio" / f"{k['audio']}-slow.mp3")})
    if not kw: return None
    ty = sc.get("ty", "B"); role = sc.get("role", {})
    mow = lambda t: [pcm(ensure_pl(lesson_dir, t)), cisza(1.0)]
    seg = []
    for k in kw: seg += [k["zh"], cisza(0.7)]
    seg += [cisza(0.5)] + mow("Po kolei.")
    for k in kw: nowy(seg, k)
    seg += [cisza(0.5)] + mow(f"Teraz ty jesteś {role.get(ty, ty)}.")
    for k in kw:
        if k["kto"] == ty: seg += [k["pl"], pauza(k["zh"], PAUZA_PRZYPOMNIJ), k["zh"], cisza(0.6)]
        else: seg += [k["zh"], cisza(0.8)]
    sek = zapisz(seg, dest)
    wynik = {"plik": dest.name, "sekund": round(sek), "n": len(kw)}
    man.write_text(json.dumps({"opis": opis, "wynik": wynik}, ensure_ascii=False), encoding="utf-8")
    print(f"  podcast: {dest.relative_to(ROOT)} {sek/60:.1f} min, {len(kw)} kwestii")
    return wynik
