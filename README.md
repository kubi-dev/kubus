# Notatki z chińskiego

Strona: https://kubi-dev.github.io/kubus/

## Nowa lekcja
1. Zdjęcia notatek do `inbox/`.
2. W Claude Code: `/nowa-lekcja` (opcjonalnie numer: `/nowa-lekcja 3`).
3. Potwierdź tabelę, Claude robi build i deploy.

## Ręcznie
- `python3 build.py` — buduje wszystkie strony + nagrania mp3 + obrazki (tylko brakujące).
- `python3 obrazki.py szukaj "bowl of rice" ...` — kolaż kandydatów z Openverse (CC0 / CC BY) do `.cache/obrazki/`; `python3 obrazki.py wpisz lekcje/NN/lekcja.json "米饭=bowl-of-rice:3"` wpisuje wybór do pola `obrazek`. Build pobiera i zmniejsza obrazek do `obrazki/`. Robi to skill `/nowa-lekcja`.
- `./serwuj.sh` — podgląd lokalny na http://localhost:8765/
- `./deploy.sh "opis"` — commit + push, GitHub Pages odświeża w ~1 min.

## Dźwięk i mikrofon
Strony nie używają elementu `<audio>`: mp3 gra `wymowa.js` przez jeden `AudioContext` na stronę (`Wymowa.graj(url)`,
`Wymowa.preload(url)`); martwy kontekst po uśpieniu karty (zegar stoi) jest wymieniany przy następnym dotknięciu.
Sesja audio (`navigator.audioSession.type`): `playback` bezczynnie, `play-and-record` od naciśnięcia mikrofonu do końca
nasłuchu (ustawiane przed `recognition.start()`, inaczej na iOS mikrofon Web Speech nagrywa ciszę). Po `onstart`
`getUserMedia` nagrywa równolegle: w dzienniku widać poziom nagrania, a gdy Web Speech nic nie zwróci mimo głosu,
tekst rozpoznaje Whisper (worker `/wymowa`). Domyślny silnik to tylko-Whisper (`chmura`, gdy strona ma adres workera i klucz), bo Web Speech
na iOS zgaduje krótkie słowa (nagranie 愿意 puszczone do mikrofonu: Web Speech 1 na 3, Whisper 3 na 3). Web Speech: `?silnik=auto`, powrót: `?silnik=chmura`.
Silnik chmura prosi o mikrofon (`getUserMedia`) od razu w geście, przed budzeniem kontekstu. Gdy mikrofon nie ruszy w 5 s albo start
się nie uda, strona sama wysyła dziennik mikrofonu do workera (`/dziennik`, KV „dziennik:”, 7 dni), razem z tym, czy mikrofon ruszył
później. Sprawdzanie: `npx wrangler kv key list --namespace-id 7448e16e7ce244db8bb779f8cdc58a08 --prefix dziennik: --remote` (z `worker/`).
Każda strona przy wyjściu (inna karta, inna strona, blokada telefonu) zwalnia mikrofon i granie i zamyka swój kontekst, a przy
wejściu (też z bfcache i z innej karty) zapisuje `playback` od nowa; kontekst powstaje w pierwszym geście. Sesja audio iOS jest wspólna
dla stron i kart, więc żadna strona nie polega na tym, co zostawiła poprzednia. Uśpiony kontekst w geście jest wymieniany, nie budzony
(resume() na iPhonie potrafi nie wrócić). Nagranie z samych zer (telefon nie dał dźwięku z mikrofonu) = komunikat, nowy kontekst przy
następnym naciśnięciu i dziennik do workera (KV „dziennik:”, powód `cisza`).

## Trener tonów
Po każdym wyniku mikrofonu (poza idealnym) strona rysuje wykres tonów sylaba po sylabie: kontur celu na górze, usłyszany na dole,
złe sylaby na czerwono. Liczone w przeglądarce z `pinyin-pro` (tony usłyszane wynikają ze znaków zwróconych przez rozpoznawanie:
homofon z innym tonem = zły ton), bez żadnego requestu. Przycisk „Spytaj trenera” wysyła do workera (`POST /trener`, Claude Opus 5)
mały JSON z celem, usłyszanym tekstem i sylabami; wraca diagnoza po polsku, wskazówka przez polski przykład z życia i ćwiczenie
(słowo z tym samym tonem, zapis polski w konwencji notatek, nagranie wolno przez `GET /tts`, własny mikrofon). Licznik wpadek per ton
w `localStorage kubus.tony`. Worker potrzebuje sekretu `ANTHROPIC_API_KEY` (`npx wrangler secret put ANTHROPIC_API_KEY`).

## Linia głosu (wysokość dźwięku)
Przy każdym mikrofonie, od naciśnięcia do puszczenia, działa ekran mówienia: strona znika pod warstwą w kolorze tła
z „dziurą” na guzik (guzik się nie rusza), a tuż nad guzikiem (pod nim, gdy nad nim brak miejsca; górne 110 px ekranu zostają wolne na dymek przeglądarki „strona używa mikrofonu”, a gdy brak miejsca, blok traci wykres, nie wymowę) jest blok: polska wymowa,
melodia sylab słowami z notatek („Cooo? · końcówka”, tony z pinyinu karty, dwa 3. tony pod rząd jak 你好), znaczenie,
szara linia lektora i twoja niebieska rysowana na żywo. Strony podają treść w `Wymowa.bind(..., { ekran })`; powtórka,
karta „powiedz po chińsku”: tylko znaczenie i wykres (`bezWymowy`), bo wymowa zdradziłaby odpowiedź. Po puszczeniu
wraca zwykły ekran, a pod wynikiem jest ten sam wykres (obie linie rozciągnięte na całą szerokość, liczy się kształt). Wysokość liczy `wymowa.js` w przeglądarce (YIN na 16 kHz, ramka 25 ms co 10 ms),
z tego samego nagrania getUserMedia co Whisper; linię lektora z mp3 karty (strony podają `audio` w `Wymowa.bind`).
Każda ramka daje kilku kandydatów (dołki YIN), a `linia()` wybiera z nich ciągłą ścieżkę (Viterbi: głębokie dołki, bez skoków).
Pojedyncza ramka, zwłaszcza pierwsza po wejściu głosu, często myli się o oktawę. Stary pomiar poprawiał każdą ramkę względem
poprzedniej, więc zły początek przesuwał całą linię o oktawę: na próbach usera z 19.10.2026 było to 20% ramek i 7 z 51 startów.
Nowy pomiar porównany z Praatem: 0,1% ramek z błędem ponad 2 półtony, 0 złych startów, u lektora 0,0%. Ocena tonów na nagraniach lektora
bez zmian (zero fałszywych „źle”, ok. 64% podmienionych tonów wyłapane). Całych kawałków nie przesuwamy o oktawę, bo 4. ton lektorki naprawdę tyle spada.
Półtony względem środka głosu mówiącego, więc niski męski głos i wysoki lektorki dają porównywalne kształty.
Twój zwykły głos: `localStorage kubus.wymowa.glosy`, mediana z ostatnich 9 prób (stała linia od pierwszej chwili mówienia). Uczy się z mowy
(lekcje, powtórka) i z „Aaaa” zwykle (`zwykly` w `Wymowa.bind`); inne ćwiczenia melodii (`tylkoGlos`) nie, bo są celowo wysoko albo nisko.
Stary klucz `kubus.wymowa.glos` (wysokie ćwiczenia i linie o oktawę obok wywindowały go ze 100 do ok. 230 Hz) jest kasowany.

## Podcast
Strona `podcast/`: odcinek do każdej lekcji (`lekcje/NN/podcast.mp3`) i zbiorczy ze wszystkich zwrotów (`podcast/wszystko.mp3`).
Buduje `podcast.py` (wołany z `build.py`): polski lektor (Google TTS `tl=pl`, pliki `audio/pl-*.mp3`) + istniejące mp3 chińskie
(wolne i normalne) + cisza, sklejone przez ffmpeg. Schemat jak u Pimsleura: nowy zwrot = polski, chiński wolno, pauza, chiński
normalnie, pauza; 4 zwroty później i na końcu odcinka przypomnienie = polski, pauza (mówisz sam), chiński. Odcinek zbiorczy to
same przypomnienia, dwa przejścia w losowej kolejności. Manifest (`podcast.json`, `wszystko.json`) pomija przebudowę, gdy nic się
nie zmieniło. Odtwarzacz zapamiętuje miejsce i tempo (`localStorage kubus.podcast.*`).

Pierwszy na stronie jest odcinek „Powtórka na dziś”: każdy zwrot z dzisiejszej powtórki raz (ocenione dziś i te, które czekają),
w losowej kolejności: polski, pauza (mówisz sam), chiński, pauza (powtarzasz). Układa się sam przy pierwszym wejściu danego dnia
i zostaje bez zmian do końca dnia (`localStorage kubus.podcast.dzis`). Zwroty wybiera `kolejka.js`, wspólne z powtórką, z uwzględnieniem
filtra lekcji z powtórki. `podcast.build_zwroty` przygotowuje gotowe kawałki zwrotów (`podcast/zwroty/<lekcja albo materiał>.mp3`,
gołe ramki mp3 bez rezerwy bitów, więc łączy się je samym doklejaniem bajtów), a worker (`/podcast`) skleja z nich jeden plik.
Jeden plik z workera, bo ma grać przy zablokowanym ekranie. Wymaga klucza synchronizacji.

## Scenki
`lekcje/NN/scenki.json`: 1–2 mini dialogi (dwie osoby, jedna to Kubi) z poznanego słownictwa, pisane skillem `/scenka`.
`python3 scenki.py sprawdz lekcje/NN` pilnuje, że ≥ 75% znaków dialogu jest ze słownictwa do tej lekcji włącznie, a reszta jest
w polu `nowe`; `python3 scenki.py wpisz lekcje/NN` dopisuje `nowe` do `lekcja.json` (sekcja „Ze scenek”, pole `"auto": "scenka"`,
strona lekcji pokazuje znaczek „✦ ze scenki”), więc trafiają do kart, powtórek i podcastu. `build.py` nagrywa kwestie i składa odcinek
`lekcje/NN/scenka-<id>.mp3`: tytuł i opis po polsku, cała rozmowa, po kolei (polski, chiński wolno, pauza, chiński, pauza), na końcu
user gra swoją rolę (słyszy kwestie drugiej osoby, po polskiej podpowiedzi mówi swoją, słyszy odpowiedź). Strona `scenki/` grupuje
scenki lekcjami, z dialogiem (znaki, pinyin, polski). Strona lekcji linkuje do swojego odcinka podcastu i scenek.

## Wyspy
Strona `wyspy/` (szablon `wyspy.html`, dane `wyspy.json`): „wyspy językowe” Borisa Szechtmana. Wyspa to krótki monolog o sobie
na temat, który padnie w każdej rozmowie (kim jestem, Chiang Mai, Nimman i kawiarnie, praca, co lubię, nauka chińskiego), z pytaniami, które go
wywołują. Do tego mosty (jak przerzucić rozmowę na swoją wyspę) i koła ratunkowe. Zdanie podane w `wyspy.json` samymi znakami
bierze pinyin, zapis i znaczenie z talii (znaczek L1/L3); nowe zdania mają te pola w `wyspy.json` (zapis z `zapis.py zapisz`)
i nie trafiają do talii. Ćwiczenie: „ze znaczeniem”, potem „z pamięci”; wyspa przejdzie z pamięci bez podpowiedzi =
opanowana (`localStorage kubus.wyspy` i worker `GET/PUT /wyspy`, osobny klucz KV `wyspy`, ten sam adres i klucz co powtórka;
nowsza zmiana wyspy wygrywa).
Każda wyspa ma odcinek podcastu `wyspy/wyspa-<id>.mp3` (`podcast.build_island_podcast`) w schemacie odcinka lekcji, tylko ze zdań
„Twoja wyspa” (pytania to jej kwestie), polski lektor czyta pole `znaczenie`. Odcinki są na stronie `podcast/` po odcinku zbiorczym,
a karta wyspy ma guzik „🎧 podcast” z linkiem do nich.
Wyspa z polem `czesci` (`[{nazwa, ikona, zdan}]`, np. „Mój weekend”: do świąt, do książki, reszta) ma zamiast tego odcinek na część
(`wyspy/wyspa-<id>-<n>.mp3`, `podcast.build_island_parts_podcast`): każde zdanie budowane z pola `kroki` (krótkie kawałki od słów
z kart do całego zdania, każdy z pinyin/polski/znaczenie), potem „całe zdanie”, przypomnienie poprzedniego, na końcu zdania części
po kolei z pamięci dwa razy. Kroki są tylko w odcinkach. Na stronie wysp nagłówek części stoi przed jej zdaniami, a odtwarzacz odcinka
zaraz po nich (▶/⏸, ⏮ ⏭ po zdaniach, pasek, miejsce w `localStorage kubus.wyspy.odt.<id>-<n>`). Bez `<audio>` (strona ma `wymowa.js`):
odcinek jest też pocięty na kawałki zdanie po zdaniu (`wyspa-<id>-<n>-<k>.mp3`, lista `kawalki` w wyniku), które grają po kolei
przez `Wymowa.graj` z `od` (sekunda startu, wznowienie po pauzie); cały plik po zdekodowaniu miałby na iPhonie ponad 100 MB.
Granie zatrzymuje się przy innym ▶, mikrofonie i wyjściu ze strony/blokadzie ekranu (jak każde granie z `wymowa.js`), dlatego pod
odtwarzaczem jest link do tego samego odcinka na stronie `podcast/` (gra przy zablokowanym ekranie).
Why: 2026-12-13 user: zdania po 10 słów, a zna półtora, więc trzeba je budować krok po kroku z małych kawałków.
Tryby na stronie (przełącznik na karcie wyspy, tylko gdy wyspa ma kroki): 🌱 początkujący pokazuje przed każdym zdaniem jego kroki
(wcięte wiersze) i „ćwicz” przechodzi kroki, potem całe zdanie; 💪 pro pokazuje i ćwiczy same zdania. Opanowana tylko z pamięci w pro.
Bez wyboru usera wyspa z krokami jeszcze nieopanowana jest w trybie początkującym, reszta w pro (`localStorage kubus.wyspy.tryb`).
Każda nowa wyspa dostaje kroki i `czesci` (zasada w `CLAUDE.md`: kroki to coraz dłuższe zdania, nie słówka). Why: 2026-12-19 wyspa „Ona jest w Chinach” od razu dawała długie zdania.

Na później (sugestie z filmu o wyspach, https://www.youtube.com/watch?v=iYh_9t8MEWg, przegląd wysp z userem 2026-12-03):
- Historie: 2–3 zabawne albo ciekawe opowieści z Tajlandii lub podróży, po 4–6 krótkich zdań; według filmu dają najlepsze rozmowy.
- Podróże: gdzie byłem i dokąd chcę pojechać (most: „Mogę podróżować” z wyspy Praca).
- Polska: skąd dokładnie jestem i jak tam jest (teraz jedno zdanie „Jestem z Polski”).
- Nauka chińskiego: czemu naprawdę się uczę i jak (od kiedy, z kim, ile dziennie); skromna odpowiedź na komplement.
- Praca nad wyspą według filmu: mówić o temacie po polsku na głos, z tego tekst, tłumaczenie, nagranie; ćwiczyć: słuchać
  z tłumaczeniem, bez tłumaczenia, w tle, powtarzać na głos rytm i akcent, mówić z pamięci z polskiego i wracać później.
- Mosty i koła ratunkowe nie były przeglądane z userem.

## Tony i dźwięki
Dwie osobne strony z jednego szablonu `wymowa.html`: `tony/` (tylko melodia słowa; WSZYSTKIE słowa mają dźwięki, które Polak ma
z polskiego: m n l f s sz dz dź ś ł j oraz b d g = polskie p t k, bez wydechu/ü/e/-ng/twardego y/er, żeby uczyć jednej rzeczy naraz)
i `dzwieki/` (dźwięki, których polski nie ma, jedna grupa naraz, na końcu liczby 1–10 jako „wszystko razem”).
Dane w `wymowa.json` (źródło prawdy, edytuj tu):
`wstep` (zasada, znaczki nad literami), `tony` (5 kart: co robi głos, polska sytuacja, ćwiczenie „powiedz po polsku… teraz tak samo…”,
błąd Polaków, słowa), `zmiany_tonow` (dwa/trzy niskie, 不, 一, lekkie końcówki), `zdania` (polski nacisk, pytanie bez podnoszenia
głosu, ręka), `koniec` (liczby 1–10, strona dźwięków), `pary_tonow` (20 par 1–4 × 1–4 plus 4 z lekkim tonem, kolejność od najtrudniejszych dla Polaka),
`minimalne_pary_tonow` (te same litery, inny ton), `dzwieki` (grupy od najtrudniejszej: wydech p/b t/d k/g i c/z ch/zh q/j, ü/u,
twarde „y” po z c s zh ch sh r, e, -n/-ng, r, ukryte litery -ian -iu -ui -un -ong, er, „masz za darmo”: trzy szeregi, h, ł, aj/ej/ał/oł).
Każdy wpis: `znaki`, `pinyin`, `polski` (zapis wg konwencji notatek), `znaczenie`; build dopisuje `lekcja`, gdy słowo jest w lekcjach
(znaczek L1/L2/L3). `build.py` (`build_wymowa`, tabela `STRONY_WYMOWY`) nagrywa mp3 (wolno i normalnie) do `tony/audio/` i `dzwieki/audio/` i składa obie strony.
Strona: każde słowo ▶ i 🎤, siatka par tonów, pary słów obok siebie, ćwiczenia „Który ton?” (pojedyncze słowa, ton z pinyinu
w danych; po odpowiedzi to słowo z mikrofonem), „Które słowo?” (pary tonów i dźwięków), „Powiedz to”.
Na `dzwieki/` mikrofon rozpoznaje słowa jak w lekcjach (rozpoznanie drugiego słowa z pary = osobny komunikat, „Powiedz to” tylko
słowa z ≥ 2 znaków, bo pojedyncze telefon rozpoznaje losowo).

Na `tony/` mikrofon słucha tylko melodii (`Wymowa.bind(..., { tylkoGlos, tony })`): nagranie bez Whispera, ocena w przeglądarce
z linii głosu (`ocenTony` w `wymowa.js`), więc działa też na pojedynczych sylabach i bez klucza workera. Linia dzielona na sylaby
(cięcie w przerwie w głosie, bez przerwy w szczycie po 2. tonie albo w dołku po 3. i 4., inaczej po czasie; lekka końcówka liczy się
za pół), z każdej sylaby środek w półtonach i kształt: równo, w górę, dołek / nisko, w dół. Ocena łagodna: „źle” tylko przy wyraźnie
innym kształcie, z polskim słowem z notatek („ma być „Cooo?”, wyszło jak „Aaaa” u lekarza”); lekkiej końcówki nie ocenia. Tony do
powiedzenia z pinyinu słowa ze zmianami (`Wymowa.tonyMowione`: dwa 3. pod rząd = 2. i 3.; z trzech pierwsze może być 2. albo 3.).
Sprawdzone na nagraniach lektora ze strony (213 sylab, zero „źle”) i na tych samych nagraniach z podmienionym celem (wykrywa ok. 60%
złych tonów; prawie nigdy: 3. powiedziany zamiast 4. i, w słowach, 4. zamiast 3.). Karty tonów: najpierw polskie słowo z notatek do mikrofonu
na wzorze melodii (`po_polsku` w `wymowa.json`, `Wymowa.wzorTonu`), potem chińskie słowa tak samo; pod znakami melodia każdej sylaby.
Wynik: wykres (skala z linii na wykresie, źle powiedziana sylaba na pomarańczowo) i sylaby ze znaczkiem. Próba z oceną idzie do
workera (`/wymowa?zapis=1&ocena=`, KV „nagranie:”, 7 dni) do sprawdzania oceny na prawdziwym głosie.
Sekcja „Wysoko i nisko” na początku (`wysoko_nisko` w `wymowa.json`): czym jest wysoko i nisko (tylko na polskich słowach z notatek: koniec „Cooo?” = wysoko, koniec „Noooo…” = nisko, „poproszę bułkę” = zwykle),
„Aaaa” na trzech wysokościach (zwykle / wysoko ≥ 3,5 półtona / nisko ≤ −2 półtony względem zwykłego głosu) i „Start od razu na górze”
(„Hej!”, „Heeej!”, „Nie!”: wydech „hhh” przed słowem, usłyszeć koniec „Cooo?” w głowie; mikrofon łapie podjeżdżanie od dołu, `startGlosu`).
Na końcu sekcji gierka „wyżej / niżej” (`gierka` w `wymowa.json`, `gierka()` w `wymowa.html`): tylko duży napis „↑ wyżej” / „↓ niżej”,
bez wyznaczonych wysokości; w tle napisu przygaszona linia głosu z ostatnich 3 s i kropka tam, gdzie głos jest teraz (środek = głos na starcie, ±12 półtonów). Liczy się ruch głosu od miejsca, w którym był przy poleceniu: o 2,5 półtona w tę stronę
(mediana z ostatnich 250 ms) = „✓”, potem następne polecenie losowo (dalej niż 9 półtonów od startu = w drugą stronę). Ten sam mikrofon
co reszta (`Wymowa.bind` z `naZywo`: bez ekranu mówienia, co klatkę głos na żywo, `maxMs: 30000`), próba idzie do KV jak inne ćwiczenia melodii. Bez zapamiętanego zwykłego głosu „wysoko”, „nisko” i „Start od razu na górze” nie oceniają, tylko odsyłają do „Aaaa” zwykle.
Sekcja „Nie!” z góry, „Noooo…” z dołu (`trudne_tony` w `wymowa.json`): kroki po polsku („Cooo? Nie!”, „Nie!”, „Nie! Noooo…”,
„Noooo…”, wzór z punktów `wzor`/`ramki` przez `Wymowa.wzorLinii`), potem chińskie pary 2-4 / 4-3 i pojedyncze słowa. Mikrofon z opcją
`wysokosc` ocenia oprócz kształtu wysokość względem twojego zwykłego głosu (`Wymowa.wysokoscTonow`): 4. ton ma zacząć ≥ 4 półtony
nad zwykłym głosem (po 2. tonie: nie niżej niż 3 półtony pod końcem „Cooo?”), spaść ≥ 5 półtonów i nie iść najpierw w górę; 3. ton
zaczyna zwykłym głosem albo niżej (po 4.: na dole), bez podskoku przed zejściem. Wykres: środkowa kreska = twój zwykły głos.
Sprawdzone na nagraniach lektora (52 słowa, 1 fałszywe „źle”) i na próbach usera z 19.10.2026 (płaskie „Nie!” i „Noooo…” z podskokiem wyłapane).
Licznik wpadek per ton/grupa w `localStorage kubus.wymowa.stat.<strona>`, lista „co ci najczęściej ucieka” linkuje do sekcji.
Treść powstała z badania (tony i dźwięki trudne dla Polaków, metody ćwiczeń) i została sprawdzona pod kątem chińskiego i prostego polskiego.

## Liczby
Strona `liczby/` z szablonu `liczby.html`, dane w `liczby.json` (źródło prawdy: grupy 0–10, 11–20, dziesiątki do 100; każda liczba: `liczba`,
`znaki`, `pinyin`, `polski` ze słownika sylab `zapis.py zapisz`, `znaczenie`). `build_liczby` nagrywa mp3 (wolno i normalnie, Google TTS) do `liczby/audio/`.
Na górze „Odliczaj”: liczba po liczbie od 1 (1–10, 11–20, 10–100 co dziesięć), wymowa ukryta do „podpowiedzi” albo pierwszej pomyłki,
dobrze = po 1,5 s następna, źle = ta sama jeszcze raz. Pod spodem lista: każda liczba ▶ i 🎤. Mikrofon jak w lekcjach (Whisper z celem);
cyfry w wyniku („4”, „100”) strona zamienia na znaki przed porównaniem. Karty z liczbami 1–10 zostają w talii (materiał HSK 1 · krok 2).

## Materiały dodatkowe (HSK)
Druga ścieżka słówek obok lekcji: `materialy/<slug>/lekcja.json` w tym samym formacie co lekcja, plus `"sciezka": "hsk"`, `"opis"`
i `"zrodlo"` (link do oryginału na stronie). Build robi z niej stronę jak lekcję (bez podcastu i scenek) i dokłada karty do talii
po lekcjach; zwrot, który jest już na karcie z lekcji, zostaje tylko na stronie materiału. Nagrania i obrazki pochodzą z oryginału
i leżą w repo (`audio/`, `obrazki/`, pole `obrazek.plik`), build niczego nie pobiera z Google TTS: brak pliku = błąd `!`.
`materialy/hsk1/`: 64 zwroty HSK 1 z filmu https://www.youtube.com/watch?v=6ozVFwyxvio (Andy and Sarah Mandarin). Na każdy zwrot
w filmie jest kobieta mówiąca normalnie i mężczyzna mówiący wolno: `<klucz>.mp3` = kobieta, `<klucz>-slow.mp3` („wolniej”) = mężczyzna.
Obrazki to kadry z filmu z rozmytym miejscem na napisy (chiński na obrazku zdradzałby odpowiedź na karcie).
Wyjątek: sekcja „Ty jesteś…” (你很漂亮。, 你很苗条。, 你很性感。) była w filmie o „niej” (她很…); nagrania tych trzech kart
są z Google TTS (pobrane raz ręcznie przez `ensure_audio`, leżą w repo), obrazki zostały z filmu.
`materialy/hsk1-krok2/`: 45 kart ułożone ręcznie (słowa HSK 1: liczby, rozmowa, gdy nie rozumiesz, z dziewczyną; bez dubli talii, bez godzin, bez taksówek i zakupów). Bez obrazków;
nagrania z Google TTS pobrane raz ręcznie przez `ensure_audio(..., tts=True)` i leżą w repo, więc nowa karta tutaj wymaga tego samego kroku.

Nagranie karty 操 (lekcja 5) jest z Google TTS dla znaku 肏 (cào, ton opadający), bo TTS czyta samo 操 jako cāo; plik leży w repo pod kluczem 操, build go nie nadpisuje. `wymowa.js` ustawia w pinyin-pro 操 = cào (cel i tony pod mikrofonem).

## Zapis polski (słownik sylab)
`zapis.json`: każda sylaba pinyin -> zapis po polsku (z lekkim tonem osobno: 了 la, 们 men) i kilka wyjątków według ucha (什么 szen-ma,
的/得 da, 哪儿 nar). Odtwarza zapis wszystkich kart z lekcji i słów ze stron tonów i dźwięków. `python3 zapis.py sprawdz` pokazuje karty
niezgodne ze słownikiem, `wpisz` je poprawia, `zapisz "znaki" "pinyin"` daje zapis nowej karty. Sprawdzone na nagraniach HSK (pomiar
samogłosek obu lektorów i ucho usera, 2026-10-18): lekkie e = „a”, -en = „en” (很 chen, 人 żen, 吻 łen, 春 czhłen; wcześniej „yn”), -eng = „ang” (朋友 phang-joł, 生 szang, 冷 lang; wcześniej „yng”), 而/二 = „ar”. Wyjątek według ucha usera (2026-10-27): feng = „fung” (风景 fung-dzing; wcześniej „fang”).

## Powtórki
- Nowe karty dziennie: najpierw z lekcji, po kolei (słówko z lekcji `build.py` stawia tuż przed pierwszą kartą, która je zawiera, `slowka_przed_zdaniami`) (ustawienie „Nowych kart dziennie”, domyślnie 10), do tego 5 z materiałów dodatkowych (`HSK_DZIENNIE` w `kolejka.js`). Gdy nowych z lekcji brakuje, materiały dopełniają do limitu. Materiały idą w losowej kolejności (ziarno = data, więc w ciągu dnia ta sama), bo kolejne zwroty często powtarzają ten sam schemat. Zwrot z materiałów wchodzi zawsze w całości (obie karty): limit kart jest zaokrąglany w górę do pełnego zwrotu, a zwroty z jedną kartą (połówki z czasu, gdy limit dzielił parę, do 2026-10-30) idą pierwsze. Licznik dnia: `dzien.nowe` (lekcje) i `dzien.hsk` (materiały).
- Limit kart dziennie (`LIMIT_DZIENNY` = 105 w `kolejka.js`, na stałe w kodzie na prośbę usera, bez pola w ustawieniach; od 2026-12-22, bo po paru dniach przerwy wychodziło 205 kart naraz): liczą się różne karty ocenione dziś (pole `z`), powtórne „nie wiem” się nie liczą. Najpierw wchodzą najdłużej zaległe, nowe tylko na wolne miejsca, więc przy dużych zaległościach nowych nie ma. Reszta zaległych czeka na kolejne dni; na ekranie końca jest guzik „jeszcze 20 zaległych”.
- Odstępy (funkcja `ocen` w `powtorka.html`): nowa karta i karta po „nie wiem”: trudno i dobrze 1 dzień, łatwo 3 dni. Karta po przerwie: trudno zawsze przynajmniej dzień dłużej niż dotąd, dobrze dłużej niż trudno, łatwo dłużej niż dobrze. Mnożnik karty (`ef`, start 2,5, dno 1,3) karany najwyżej raz dziennie (`kara` = data kary): „nie wiem” −0,2, „trudno” −0,15, kolejne pomyłki tego dnia nic nie odejmują; „łatwo” +0,15. „Nie wiem” odsyła kartę na koniec sesji, ale najwyżej dwa razy dziennie, czyli karta jest dziś najwyżej 3 razy: po trzecim „nie wiem” tego dnia (`nwDzien`, `nwIle`, `NIE_WIEM_MAX`) czeka do jutra, także po przeładowaniu strony i w nowej sesji (od 2026-11-01). Przycisk „jeszcze raz dziś” odsyła kartę na koniec sesji bez zmiany jej stanu. Przycisk „jutro” (jak „Again” w Anki bez powtórki tego samego dnia) daje przerwę 1 dzień, karę jak „nie wiem” (raz dziennie) i serię od zera, ale karta nie wraca dziś, a jutrzejsze „dobrze” daje już 3 dni; dodany 2026-10-30, bo po poprawce z 2026-10-26 („trudno” zawsze co najmniej dzień dłużej, tak jak w Anki) żaden przycisk poza pierwszym razem nie dawał „jutro”. Do 2026-10-26 „dobrze” przy 1 dniu i mnożniku 1,3 dawało znowu 1 dzień (zaokrąglenie), a „trudno” przy 1 dniu zawsze 1 dzień, więc karty utykały na „jutro”; jednorazowa naprawa (`naprawZablokowane`, znacznik `kubus.powtorka.naprawa-1` w localStorage, po pierwszej synchronizacji) dała kartom z co najmniej 3 udanymi odpowiedziami z rzędu i mnożnikiem na dnie mnożnik 2,0.
- Termin karty porównywany w dniach (`zaIleDni`, zaokrąglenie), nie w milisekundach: do 2026-11-14 po zmianie strefy czasowej na zachodnią (np. Tajlandia → Polska) wszystkie karty na jutro robiły się na dziś.
- Strona `powtorka/` (SM-2 jak w Anki). Karta A: obrazek + polskie znaczenie, mówisz po chińsku (mikrofon). Karta B: audio po chińsku, wybierasz znaczenie, po dojrzeniu karty wpisujesz; obrazek pokazuje się po odsłonięciu.
- Znaczenie słowo po słowie (pole `doslownie` w `lekcja.json`, tylko pozycje dłuższe niż jedno słowo) stoi małymi literami pod zapisem polskim na każdej karcie: w powtórce razem z wymową (karta A: po podpowiedzi albo odsłonięciu, miejsce zarezerwowane, żeby guzik nie skakał), na karcie z wyszukiwarki i ulubionych, na stronie lekcji. Jedno polskie słowo na każde słowo z zapisu polskiego, nawias to słówko gramatyczne: `móc · całować · ty · (pytanie)`.
- Gwiazdka ☆ na karcie (w powtórce, na stronie lekcji, na karcie z wyszukiwarki) dodaje zwrot do ulubionych. Strona `ulubione/` to ściąga na rozmowę: lista po polsku (z wyszukiwarką), dotknięcie otwiera kartę ze znakami, pinyin, zapisem polskim, nagraniem i mikrofonem. Ulubione są w tym samym stanie co postęp (pole `ulubione`), więc synchronizują się między urządzeniami.
- Strona główna ma tę samą wyszukiwarkę po wszystkich zwrotach z lekcji (ta sama talia co powtórka): wpisanie tekstu chowa linki i pokazuje pasujące zwroty, dotknięcie otwiera tę samą kartę co w ulubionych. Lista i karta to wspólny moduł `lista.js` + `lista.css` (`Lista.start({karty, baza, filtr, bezZapytania, …})`), używany przez `glowna.html` i `ulubione.html`.
- Postęp w `localStorage` + synchronizacja przez Cloudflare Worker (`worker/`, opis w `worker/README.md`). Adres workera w pliku `sync.url`, klucz podajesz stronie linkiem `powtorka/?k=<klucz>`.

## Struktura
```
template.html            szablon strony lekcji
obrazki.py               szukanie obrazków do kart (Openverse)
powtorka.html            szablon strony powtórek
podcast.html             szablon strony podcastu
scenki.html              szablon strony scenek
wymowa.html              szablon stron tony/ i dzwieki/
wymowa.json              treść obu stron (źródło prawdy)
zapis.json, zapis.py     słownik zapisu polskiego (sylaba -> zapis) i sprawdzanie/poprawianie kart
materialy/<slug>/        materiały dodatkowe (druga ścieżka, np. HSK): lekcja.json + gotowe audio/ i obrazki/ z oryginału
podcast.py               składanie odcinków mp3 (polski → chiński → pauza)
scenki.py                sprawdzanie i wpisywanie scenek (dialogów) do lekcji
ulubione.html            szablon strony ulubionych zwrotów
glowna.html              szablon strony głównej (linki + wyszukiwarka po wszystkich zwrotach)
lista.js, lista.css      wspólny moduł listy zwrotów z wyszukiwarką i karty zwrotu (strona główna, ulubione)
kolejka.js               wspólny wybór kart na dziś i scalanie postępu (powtórka, podcast)
wymowa.js                wspólny moduł: odtwarzanie mp3 (Web Audio) + sprawdzanie wymowy (mikrofon)
worker/                  Cloudflare Worker synchronizacji postępu
build.py                 generator
lekcje/NN-slug/
  lekcja.json            dane (źródło prawdy, edytuj tu)
  scenki.json            dialogi do lekcji (skill /scenka)
  podcast.mp3, scenka-*.mp3  odcinki podcastu (buduje podcast.py)
  zdjecia/               zdjęcia notatek
  audio/                 mp3 generowane z Google TTS
  obrazki/               obrazki kart (pobrane wg pola "obrazek" w lekcja.json, zmniejszone do 640 px)
  index.html, notatki.md wygenerowane
powtorka/                wygenerowana strona powtórek + karty.json
podcast/                 wygenerowana strona podcastu + wszystko.mp3 + zwroty/ (kawałki do odcinka na dziś)
scenki/                  wygenerowana strona scenek
tony/, dzwieki/          wygenerowane strony tonów i dźwięków + audio/
ulubione/                wygenerowana strona ulubionych
index.html               wygenerowana strona główna
```
