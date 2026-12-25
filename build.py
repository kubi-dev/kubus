#!/usr/bin/env python3
"""Buduje strony lekcji z lekcje/*/lekcja.json + wspólny index.html.
Generuje brakujące nagrania mp3 (Google TTS) do lekcje/<lekcja>/audio/
i brakujące obrazki (pole "obrazek" w lekcja.json, patrz obrazki.py) do lekcje/<lekcja>/obrazki/.
Użycie: python3 build.py              # wszystkie lekcje
        python3 build.py --no-audio   # bez pobierania audio
        python3 build.py --no-obrazki # bez pobierania obrazków
"""
import hashlib, json, pathlib, re, subprocess, sys, time, urllib.parse
import podcast

ROOT = pathlib.Path(__file__).resolve().parent
TEMPLATE = (ROOT / "template.html").read_text(encoding="utf-8")
POWTORKA = (ROOT / "powtorka.html").read_text(encoding="utf-8")
ULUBIONE = (ROOT / "ulubione.html").read_text(encoding="utf-8")
PODCAST = (ROOT / "podcast.html").read_text(encoding="utf-8")
SCENKI = (ROOT / "scenki.html").read_text(encoding="utf-8")
WYMOWA = (ROOT / "wymowa.html").read_text(encoding="utf-8")
GLOWNA = (ROOT / "glowna.html").read_text(encoding="utf-8")
LICZBY = (ROOT / "liczby.html").read_text(encoding="utf-8")
WYSPY = (ROOT / "wyspy.html").read_text(encoding="utf-8")
# Wersja do cache-bustingu wspólnych plików (hash wymowa.js + kolejka.js + lista.js + lista.css)
WERSJA = hashlib.md5(b"".join((ROOT / f).read_bytes() for f in ("wymowa.js", "kolejka.js", "lista.js", "lista.css"))).hexdigest()[:8]
# Adres workera synchronizacji (plik sync.url, jedna linia); pusty = tylko localStorage
SYNC_URL = (ROOT / "sync.url").read_text().strip() if (ROOT / "sync.url").exists() else ""
TTS = "https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=zh-CN&q={q}{slow}"
NO_AUDIO = "--no-audio" in sys.argv
NO_OBRAZKI = "--no-obrazki" in sys.argv
OBRAZEK_SZER = 640  # px; karta pokazuje max ~320 px, 2x na retinie
UA = "kubus-lekcje/1.0 (https://github.com/kubi-dev/kubus)"

def audio_key(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:10]

def fetch(url, dest):
    subprocess.run(["curl", "-sf", "-A", "Mozilla/5.0", "-o", str(dest), url], check=True)
    if dest.stat().st_size < 500 or dest.read_bytes()[:2] not in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"ID"):
        dest.unlink(); raise RuntimeError(f"zły plik audio dla {url}")

def ensure_audio(lesson_dir, text, tts=True):
    """tts=False: nagrania są gotowe (materiały dodatkowe mają nagrania z oryginału), brak pliku = błąd, bez Google TTS."""
    key = audio_key(text)
    adir = lesson_dir / "audio"; adir.mkdir(exist_ok=True)
    if not tts:
        if not (adir / f"{key}.mp3").exists(): raise RuntimeError(f"brak nagrania {adir.name}/{key}.mp3 dla {text}")
        return key
    q = urllib.parse.quote(text)
    for suffix, slow in (("", ""), ("-slow", "&ttsspeed=0.24")):
        dest = adir / f"{key}{suffix}.mp3"
        if dest.exists() or NO_AUDIO: continue
        fetch(TTS.format(q=q, slow=slow), dest); time.sleep(0.4)
        print(f"  audio: {text} -> {dest.name}")
    return key

def ensure_image(lesson_dir, p):
    """Pobiera obrazek z pola "obrazek" ({id: openverse, url: oryginał, autor, licencja, zrodlo}) i zmniejsza do JPEG.
    Zwraca ścieżkę względną w katalogu lekcji albo None."""
    o = p.get("obrazek")
    if not o or not (o.get("id") or o.get("url") or o.get("plik")): return None
    key = audio_key(p["znaki"])
    odir = lesson_dir / "obrazki"; odir.mkdir(exist_ok=True)
    dest = odir / f"{key}.jpg"
    if dest.exists(): return f"obrazki/{dest.name}"
    if o.get("plik"):  # kadr z oryginalnego materiału, plik leży w repo (nie ma skąd go pobrać)
        print(f"  ! obrazek {p['znaki']}: brak pliku obrazki/{dest.name}", file=sys.stderr); return None
    if NO_OBRAZKI: return None
    zrodla = ([f"https://api.openverse.org/v1/images/{o['id']}/thumb/"] if o.get("id") else []) + ([o["url"]] if o.get("url") else [])
    tmp = odir / f"{key}.tmp"
    for url in zrodla:
        try:
            subprocess.run(["curl", "-sfL", "-A", UA, "-o", str(tmp), url], check=True, timeout=60)
            from PIL import Image
            im = Image.open(tmp); im.load()
            if im.mode != "RGB": im = im.convert("RGB")
            if im.width > OBRAZEK_SZER: im = im.resize((OBRAZEK_SZER, round(im.height * OBRAZEK_SZER / im.width)))
            im.save(dest, "JPEG", quality=82, optimize=True)
            tmp.unlink(missing_ok=True)
            print(f"  obrazek: {p['znaki']} -> {dest.name} ({dest.stat().st_size // 1024} KB)")
            time.sleep(0.3)
            return f"obrazki/{dest.name}"
        except Exception as e:
            tmp.unlink(missing_ok=True)
            print(f"  ! obrazek {p['znaki']} z {url}: {e}", file=sys.stderr)
    return None

def build_lesson(lesson_dir):
    """Lekcja (lekcje/NN/) albo materiał dodatkowy (materialy/xxx/, pole "sciezka" np. "hsk"): ta sama strona i karty;
    materiał ma gotowe nagrania z oryginału i nie ma podcastu ani scenek."""
    data = json.loads((lesson_dir / "lekcja.json").read_text(encoding="utf-8"))
    sciezka = data.get("sciezka", "")
    for sek in data["sekcje"]:
        for p in sek["pozycje"]:
            try: p["audio"] = ensure_audio(lesson_dir, p["znaki"], tts=not sciezka)
            except Exception as e: print(f"  ! {e}", file=sys.stderr); p.pop("audio", None)
            if not p.get("doslownie") and len(p.get("polski", "").split()) > 1:
                print(f"  ! brak pola 'doslownie' (znaczenie słowo po słowie): {p['znaki']}", file=sys.stderr)
            img = ensure_image(lesson_dir, p)
            if img: p["img"] = img
            else: p.pop("img", None)
    md = [f"# {data['tytul']}", "", f"Data: {data.get('data','')}", ""]
    for sek in data["sekcje"]:
        md += [f"## {sek['nazwa']}", "", "| Znaki | Pinyin | Zapis polski | Zapis z notatek | Znaczenie |", "|---|---|---|---|---|"]
        md += [f"| {p['znaki']} | {p['pinyin']} | {p.get('polski','')} | {p.get('notatki','')} | {p['znaczenie']} |" for p in sek["pozycje"]]
        md.append("")
    (lesson_dir / "notatki.md").write_text("\n".join(md), encoding="utf-8")
    n = sum(len(s["pozycje"]) for s in data["sekcje"])
    print(f"{lesson_dir.name}: {n} pozycji")
    pod = None
    if not NO_AUDIO and not sciezka:
        try: pod = podcast.build_lesson_podcast(lesson_dir, data)
        except Exception as e: print(f"  ! podcast: {e}", file=sys.stderr)
    scenki = [] if sciezka else build_scenki(lesson_dir, data)
    data["podcast"] = pod; data["scenki"] = len([sc for sc in scenki if sc.get("podcast")])
    html = TEMPLATE.replace("{{TYTUL}}", data["tytul"]).replace("{{DATA_JSON}}", json.dumps(data, ensure_ascii=False)).replace("{{WERSJA}}", WERSJA).replace("{{SYNC_URL}}", SYNC_URL)
    (lesson_dir / "index.html").write_text(html, encoding="utf-8")
    baza = lesson_dir.relative_to(ROOT).as_posix()
    karty = [{"id": p["znaki"], "znaki": p["znaki"], "pinyin": p["pinyin"], "polski": p.get("polski", ""), "doslownie": p.get("doslownie", ""), "znaczenie": p["znaczenie"],
              "lekcja": data.get("numer", 0), "lekcjaTytul": data["tytul"], **({"sciezka": sciezka} if sciezka else {}),
              "audio": f"{baza}/audio/{p['audio']}" if p.get("audio") else "",
              "img": f"{baza}/{p['img']}" if p.get("img") else "",
              "obrazek": {k: p["obrazek"].get(k, "") for k in ("autor", "licencja", "zrodlo")} if p.get("img") else None}
             for sek in data["sekcje"] for p in sek["pozycje"]]
    return {"dir": lesson_dir.name, "baza": baza, "sciezka": sciezka, "tytul": data["tytul"], "opis": data.get("opis", ""), "data": data.get("data", ""), "n": n, "numer": data.get("numer", 0), "karty": karty, "podcast": pod, "scenki": scenki}

def build_scenki(lesson_dir, data):
    """Scenki z lekcje/NN/scenki.json: nagrania kwestii + odcinek mp3 każdej scenki. Zwraca listę do strony podcastu."""
    f = lesson_dir / "scenki.json"
    if not f.exists(): return []
    out = []
    pozycje = {p["znaki"]: p for s in data["sekcje"] for p in s["pozycje"]}
    for sc in json.loads(f.read_text(encoding="utf-8"))["scenki"]:
        for k in sc["kwestie"]:
            try: k["audio"] = ensure_audio(lesson_dir, k["znaki"])
            except Exception as e: print(f"  ! {e}", file=sys.stderr); k.pop("audio", None)
        nowe = [pozycje[n["znaki"]] for n in sc.get("nowe", []) if n["znaki"] in pozycje and pozycje[n["znaki"]].get("audio")]
        pod = None
        if not NO_AUDIO:
            try: pod = podcast.build_scene_podcast(lesson_dir, sc, nowe)
            except Exception as e: print(f"  ! scenka {sc['id']}: {e}", file=sys.stderr)
        out.append({"id": sc["id"], "tytul": sc["tytul"], "opis": sc["opis"], "role": sc.get("role", {}), "ty": sc.get("ty", "B"),
                    "kwestie": [{"kto": k["kto"], "znaki": k["znaki"], "pinyin": k["pinyin"], "wymowa": k.get("wymowa", ""), "polski": k["polski"]} for k in sc["kwestie"]],
                    "nowe": [{"znaki": n["znaki"], "pinyin": n["pinyin"], "polski": n.get("polski", ""), "znaczenie": n["znaczenie"]} for n in sc.get("nowe", [])],
                    "podcast": pod})
    return out

def build_podcast(lessons, wyspy=(), karty=()):
    """Strona podcast/index.html: powtórka na dziś (składana na stronie z kawałków zwrotów) + odcinek zbiorczy + odcinki wysp + odcinki lekcji (mp3 buduje podcast.py)."""
    odcinki = []
    wsz = None
    if not NO_AUDIO:
        try: wsz = podcast.build_all_podcast(lessons)
        except Exception as e: print(f"  ! podcast wszystko: {e}", file=sys.stderr)
    if wsz: odcinki.append({"id": "wszystko", "tytul": "Wszystko do tej pory", "src": f"{wsz['plik']}?v={wsz['sekund']}", "sekund": wsz["sekund"], "n": wsz["n"], "data": ""})
    odcinki += wyspy
    for l in sorted(lessons, key=lambda l: -l["numer"]):
        if l.get("podcast"):
            odcinki.append({"id": l["dir"], "tytul": l["tytul"], "src": f"../lekcje/{l['dir']}/{l['podcast']['plik']}?v={l['podcast']['sekund']}", "sekund": l["podcast"]["sekund"], "n": l["podcast"]["n"], "data": l["data"]})
    zwroty = {}
    if not NO_AUDIO:
        try: zwroty = podcast.build_zwroty(karty)
        except Exception as e: print(f"  ! podcast zwroty: {e}", file=sys.stderr)
    talia = [{"id": k["id"], "lekcja": k["lekcja"], **({"sciezka": k["sciezka"]} if k.get("sciezka") else {}), "mp3": zwroty.get(k["id"])} for k in karty]
    out = ROOT / "podcast"; out.mkdir(exist_ok=True)
    html = (PODCAST.replace("{{ODCINKI_JSON}}", json.dumps(odcinki, ensure_ascii=False)).replace("{{TALIA_JSON}}", json.dumps(talia, ensure_ascii=False))
            .replace("{{WERSJA}}", WERSJA).replace("{{SYNC_URL}}", SYNC_URL))
    (out / "index.html").write_text(html, encoding="utf-8")
    print(f"podcast: {len(odcinki)} odcinków")
    # strona scenek: pogrupowane lekcjami, od najnowszej
    lek = [{"dir": l["dir"], "tytul": l["tytul"], "scenki": l["scenki"]} for l in sorted(lessons, key=lambda l: -l["numer"]) if l.get("scenki")]
    out = ROOT / "scenki"; out.mkdir(exist_ok=True)
    (out / "index.html").write_text(SCENKI.replace("{{SCENKI_JSON}}", json.dumps(lek, ensure_ascii=False)), encoding="utf-8")
    print(f"scenki: {sum(len(l['scenki']) for l in lek)} scenek")

def slowka_przed_zdaniami(karty):
    """Karta-słówko z lekcji idzie tuż przed pierwszą kartę z lekcji, która je zawiera (周末 przed 你周末过得好吗？), bo powtórka
    wydaje nowe karty w kolejności talii. Bez tego słówka dopisane na końcu lekcji przychodziły dni po zdaniach. Materiały
    dodatkowe (HSK) bez zmian: idą na końcu i powtórka i tak losuje ich kolejność."""
    czyste = lambda k: re.sub(r"[。？！，、…?!,. A-Za-z]", "", k["znaki"])
    lekcje = [k for k in karty if not k.get("sciezka")]
    wynik, dane = [], set()
    def wstaw(k):
        if k["id"] in dane: return
        dane.add(k["id"])
        z = czyste(k)
        for w in lekcje:  # najpierw słówka zawarte w tej karcie (rekurencyjnie: 有 przed 有空 przed 今晚有空吗？)
            cw = czyste(w)
            if cw and cw != z and cw in z: wstaw(w)
        wynik.append(k)
    for k in lekcje: wstaw(k)
    return wynik + [k for k in karty if k.get("sciezka")]

def build_powtorka(lessons):
    """Talia do powtórek ze wszystkich lekcji, potem materiały dodatkowe (pierwsze wystąpienie znaków wygrywa, więc karta z lekcji
    ma pierwszeństwo przed tą samą z materiału) + strona powtorka/index.html."""
    seen, karty = set(), []
    for l in sorted(lessons, key=lambda l: (bool(l["sciezka"]), l["numer"])):
        for k in l["karty"]:
            klucz = re.sub(r"[。？！，、…?!,. ]", "", k["id"])  # 我喜欢你！ i 我喜欢你。 to ta sama karta
            if klucz in seen: continue
            seen.add(klucz); karty.append(k)
    karty = slowka_przed_zdaniami(karty)
    out = ROOT / "powtorka"; out.mkdir(exist_ok=True)
    (out / "karty.json").write_text(json.dumps(karty, ensure_ascii=False, indent=1), encoding="utf-8")
    html = POWTORKA.replace("{{KARTY_JSON}}", json.dumps(karty, ensure_ascii=False)).replace("{{WERSJA}}", WERSJA).replace("{{SYNC_URL}}", SYNC_URL)
    (out / "index.html").write_text(html, encoding="utf-8")
    print(f"powtorka: {len(karty)} kart")
    # strona ulubionych: lista zwrotów oznaczonych gwiazdką w powtórce (ta sama talia, ten sam stan)
    out = ROOT / "ulubione"; out.mkdir(exist_ok=True)
    html = ULUBIONE.replace("{{KARTY_JSON}}", json.dumps(karty, ensure_ascii=False)).replace("{{WERSJA}}", WERSJA).replace("{{SYNC_URL}}", SYNC_URL)
    (out / "index.html").write_text(html, encoding="utf-8")
    return karty

STRONY_WYMOWY = {
    # katalog: (klucze z wymowa.json, tytuł, nagłówek, wstęp, link w nagłówku)
    "tony": (("wysoko_nisko", "wstep", "tony", "trudne_tony", "zmiany_tonow", "zdania", "pary_tonow", "minimalne_pary_tonow"), "Tony", "Tony dla Polaka",
             "Tu ćwiczysz tylko melodię słowa, a telefon rysuje ją jako linię. Wszystkie słowa na tej stronie mają dźwięki, które masz z polskiego, więc jak coś nie wychodzi, to melodia, nie dźwięk. Dotknij słowa, żeby je usłyszeć. Przytrzymaj 🎤 i mów: twoja linia rysuje się na linii lektora. Puść i zobacz, który kawałek wyszedł.",
             '<a href="../dzwieki/">dźwięki →</a>'),
    "dzwieki": (("dzwieki", "koniec"), "Dźwięki", "Dźwięki trudne dla Polaka",
                "Najpierw tony (osobna strona), teraz dźwięki, których polski nie ma. Jedna grupa naraz: jak to zrobić po polsku, para słów różniących się tylko tym dźwiękiem, mikrofon.",
                '<a href="../tony/">← tony</a>'),
}

def build_wymowa(lessons):
    """Strony tony/ i dzwieki/ z jednego szablonu wymowa.html. Dane w wymowa.json (źródło prawdy); każda strona dostaje tylko swoje
    klucze i własne nagrania mp3 (wolno i normalnie) w <strona>/audio/. Słowa znane z lekcji dostają numer lekcji (znaczek L1, L2…)."""
    f = ROOT / "wymowa.json"
    if not f.exists(): return
    dane = json.loads(f.read_text(encoding="utf-8"))
    lekcja = {}
    for l in sorted(lessons, key=lambda l: l["numer"]):
        for k in l["karty"]: lekcja.setdefault(k["id"], l["numer"])
    def slowa(data):
        for k in ("wstep", "tony", "zmiany_tonow", "zdania", "pary_tonow", "koniec"):
            for t in data.get(k, []): yield from t["slowa"]
        for t in data.get("trudne_tony", []):
            for k in t["kroki"]: yield from k.get("slowa", [])
        for p in data.get("minimalne_pary_tonow", []): yield p["a"]; yield p["b"]
        for g in data.get("dzwieki", []):
            for p in g.get("pary", []): yield p["a"]; yield p["b"]
            yield from g.get("slowa", [])
    for tryb, (klucze, tytul, naglowek, wstep, link) in STRONY_WYMOWY.items():
        data = {k: dane.get(k, []) for k in klucze}
        out = ROOT / tryb; out.mkdir(exist_ok=True)
        audio, n = {}, 0
        for s in slowa(data):
            n += 1
            if s["znaki"] in lekcja: s["lekcja"] = lekcja[s["znaki"]]
            else: s.pop("lekcja", None)
            if s["znaki"] in audio: continue
            try: audio[s["znaki"]] = ensure_audio(out, s["znaki"])
            except Exception as e: print(f"  ! {e}", file=sys.stderr)
        data["audio"] = audio; data["tryb"] = tryb
        html = (WYMOWA.replace("{{DATA_JSON}}", json.dumps(data, ensure_ascii=False)).replace("{{WERSJA}}", WERSJA).replace("{{SYNC_URL}}", SYNC_URL)
                .replace("{{TYTUL}}", tytul).replace("{{NAGLOWEK}}", naglowek).replace("{{WSTEP}}", wstep).replace("{{LINK}}", link))
        (out / "index.html").write_text(html, encoding="utf-8")
        print(f"{tryb}: {n} słów, {len(audio)} nagrań")

def build_liczby():
    """Strona liczby/ (szablon liczby.html, dane liczby.json): lista liczb z nagraniem i mikrofonem plus odliczanie po kolei.
    Nagrania (wolno i normalnie) z Google TTS do liczby/audio/."""
    f = ROOT / "liczby.json"
    if not f.exists(): return
    data = json.loads(f.read_text(encoding="utf-8"))
    out = ROOT / "liczby"; out.mkdir(exist_ok=True)
    audio = {}
    for g in data["grupy"]:
        for s in g["liczby"]:
            if s["znaki"] in audio: continue
            try: audio[s["znaki"]] = ensure_audio(out, s["znaki"])
            except Exception as e: print(f"  ! {e}", file=sys.stderr)
    data["audio"] = audio
    html = LICZBY.replace("{{DATA_JSON}}", json.dumps(data, ensure_ascii=False)).replace("{{WERSJA}}", WERSJA).replace("{{SYNC_URL}}", SYNC_URL)
    (out / "index.html").write_text(html, encoding="utf-8")
    print(f"liczby: {len(audio)} nagrań")

def build_wyspy(karty):
    """Strona wyspy/ (szablon wyspy.html, dane wyspy.json): wyspy językowe Szechtmana, czyli krótkie monologi o sobie na tematy,
    które padają w każdej rozmowie, plus mosty (jak wrócić na swoją wyspę) i koła ratunkowe. Zdanie podane samymi znakami
    bierze pinyin, zapis polski i znaczenie z talii (karta wygrywa, pole "lekcja" daje znaczek). Nagrania do wyspy/audio/."""
    f = ROOT / "wyspy.json"
    if not f.exists(): return []
    data = json.loads(f.read_text(encoding="utf-8"))
    norm = lambda z: re.sub(r"[。？！，、…?!,. ]", "", z)
    talia = {norm(k["id"]): k for k in karty}
    out = ROOT / "wyspy"; out.mkdir(exist_ok=True)
    audio = {}
    zdania = [z for w in data["wyspy"] for z in w["pytania"] + w["zdania"]] + data["mosty"] + data["ratunek"]
    zdania += [k for w in data["wyspy"] for z in w["zdania"] for k in z.get("kroki", [])]  # kroki budowania zdania (odcinki części)
    for z in zdania:
        k = talia.get(norm(z["znaki"]))
        if k:
            for pole in ("pinyin", "polski"): z[pole] = k[pole]
            z["znaczenie"] = k["znaczenie"].split(" · ")[-1]  # karta: "angielski · polski"
            z["lekcja"] = k.get("lekcja")
        elif not all(z.get(p) for p in ("pinyin", "polski", "znaczenie")):
            print(f"  ! wyspy: {z['znaki']} nie ma w talii i brak pinyin/polski/znaczenie", file=sys.stderr)
        if z["znaki"] in audio: continue
        try: audio[z["znaki"]] = ensure_audio(out, z["znaki"])
        except Exception as e: print(f"  ! {e}", file=sys.stderr)
    data["audio"] = audio
    odcinki = []
    for w in data["wyspy"]:
        ze_krokami = w["zdania"] + [k for z in w["zdania"] for k in z.get("kroki", [])]
        for z in ze_krokami:
            if z["znaki"] in audio: z["audio"] = audio[z["znaki"]]
        pod = None
        if w.get("czesci"):  # wyspa w częściach: odcinek na część, zdania budowane z kroków; na stronie odcinek po swoich zdaniach
            czesci = []
            if not NO_AUDIO:
                try: czesci = podcast.build_island_parts_podcast(out, w)
                except Exception as e: print(f"  ! wyspa {w['id']}: {e}", file=sys.stderr)
            for n, (c, p) in enumerate(zip(w["czesci"], czesci), 1):
                c["podcast"] = p
                if p: odcinki.append({"id": f"wyspa-{w['id']}-{n}", "tytul": f"{w['ikona']} Wyspa: {w['nazwa']} · {n}. {c['nazwa']}", "src": f"../wyspy/{p['plik']}?v={p['sekund']}", "sekund": p["sekund"], "n": p["n"], "data": ""})
        elif not NO_AUDIO:
            try: pod = podcast.build_island_podcast(out, w)
            except Exception as e: print(f"  ! wyspa {w['id']}: {e}", file=sys.stderr)
        for z in ze_krokami: z.pop("audio", None)
        w["podcast"] = pod
        if pod: odcinki.append({"id": "wyspa-" + w["id"], "tytul": f"{w['ikona']} Wyspa: {w['nazwa']}", "src": f"../wyspy/{pod['plik']}?v={pod['sekund']}", "sekund": pod["sekund"], "n": pod["n"], "data": ""})
    html = WYSPY.replace("{{DATA_JSON}}", json.dumps(data, ensure_ascii=False)).replace("{{WERSJA}}", WERSJA).replace("{{SYNC_URL}}", SYNC_URL)
    (out / "index.html").write_text(html, encoding="utf-8")
    print(f"wyspy: {len(data['wyspy'])} wysp, {len(audio)} nagrań, {len(odcinki)} odcinków")
    return odcinki

def build_index(lessons, materialy, karty):
    """Strona główna (glowna.html): linki + wyszukiwarka po polsku we wszystkich zwrotach (ta sama talia i karta co ulubione/)."""
    items = "\n".join(
        f'    <a class="card-link" href="lekcje/{l["dir"]}/"><div class="t">{l["tytul"]}</div><div class="m">{l["data"]} · {l["n"]} pozycji</div></a>'
        for l in sorted(lessons, key=lambda l: l["numer"]))
    mat = "\n".join(
        f'    <a class="card-link" href="{l["baza"]}/"><div class="t">{l["tytul"]}</div><div class="m">{l["n"]} pozycji · {l["opis"]}</div></a>'
        for l in sorted(materialy, key=lambda l: l["numer"]))
    html = (GLOWNA.replace("{{LEKCJE}}", items).replace("{{MATERIALY}}", mat).replace("{{KARTY_JSON}}", json.dumps(karty, ensure_ascii=False))
            .replace("{{WERSJA}}", WERSJA).replace("{{SYNC_URL}}", SYNC_URL))
    (ROOT / "index.html").write_text(html, encoding="utf-8")

if __name__ == "__main__":
    dirs = sorted(p for p in (ROOT / "lekcje").iterdir() if (p / "lekcja.json").exists())
    lessons = [build_lesson(d) for d in dirs]
    materialy = [build_lesson(d) for d in sorted(p for p in (ROOT / "materialy").glob("*") if (p / "lekcja.json").exists())]
    karty = build_powtorka(lessons + materialy)
    build_index(lessons, materialy, karty)
    wyspy = build_wyspy(karty)
    build_podcast(lessons, wyspy, karty)
    build_wymowa(lessons)
    build_liczby()
    print("index.html OK")
