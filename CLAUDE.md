# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Strona do nauki chińskiego dla Polaka: statyczny HTML na GitHub Pages (https://kubi-dev.github.io/kubus/) plus Cloudflare Worker. Szczegóły działania stron (dźwięk i mikrofon na iOS, trener tonów, podcast, scenki, tony i dźwięki, powtórki) są w `README.md`; przeczytaj właściwy dział, zanim coś zmienisz w danym obszarze.

## Polecenia

- `python3 build.py` buduje wszystkie strony i pobiera tylko brakujące nagrania (Google TTS) i obrazki. `--no-obrazki` pomija obrazki. Nie używaj `--no-audio` przed deployem: pomija składanie podcastów i zostawia pustą listę odcinków na stronach `podcast/` i `scenki/` (pełny build i tak pobiera tylko brakujące nagrania). Linie z `!` to błędy (zwykle chwilowe z TTS): uruchom ponownie.
- `./serwuj.sh` to podgląd na http://localhost:8765/ (mikrofon wymaga http, nie file://).
- `./deploy.sh "opis"` robi `git add -A`, commit i push; GitHub Pages odświeża stronę po ~1 min.
- `python3 zapis.py sprawdz` pokazuje karty, których zapis polski różni się od słownika sylab (`zapis.json`); `python3 zapis.py wpisz` je poprawia (potem `scenki.py wymowa` dla lekcji ze scenkami i build); `python3 zapis.py zapisz "znaki" "pinyin"` daje zapis nowej karty.
- `python3 scenki.py sprawdz lekcje/NN-slug` to druga automatyczna kontrola: pokrycie dialogu znanym słownictwem ≥ 75% i zgodność pola `wymowa` z kartami. Testów ani lintera nie ma.
- Worker: `cd worker && npx wrangler deploy` (endpointy i pierwsze wdrożenie w `worker/README.md`).
- Build wymaga `curl`, `ffmpeg` (podcast) i Pillow (obrazki).

## Sesja w chmurze (telefon, aplikacja Claude, claude.ai/code)

Gdy `CLAUDE_CODE_REMOTE=true`, sesja działa na gałęzi `claude/...`, a strona odświeża się tylko z `main`. Hook `.claude/hooks/chmura-start.sh` instaluje na starcie ffmpeg i Pillow. Deploy w chmurze: po buildzie `git add -A && git commit -m "opis"`, potem `git pull --rebase origin main` i `git push origin HEAD:main` (nie samo `./deploy.sh`, bo pcha gałąź sesji). Zdjęć notatek dołączonych do wiadomości nie ma jako plików: karty przepisz z obrazu, katalog `zdjecia/` zostaw pusty i napisz to userowi. Na końcu podaj link do zmienionej strony.

## Architektura

**Źródła prawdy (edytuj tylko je):** `lekcje/NN-slug/lekcja.json`, `lekcje/NN-slug/scenki.json`, `materialy/*/lekcja.json` (z gotowymi `audio/` i `obrazki/`, bo tych nie da się pobrać ponownie), `wymowa.json`, `liczby.json`, `wyspy.json`, `zapis.json`, szablony `*.html` w katalogu głównym, `wymowa.js`, `kolejka.js`, `lista.js`, `lista.css`, skrypty `.py`.

**Wszystko inne generuje `build.py`** i jest commitowane, bo GitHub Pages serwuje repo wprost: każdy `index.html` (główny, `lekcje/*/`, `powtorka/`, `ulubione/`, `podcast/`, `scenki/`, `tony/`, `dzwieki/`, `liczby/`, `wyspy/`), `notatki.md`, `powtorka/karty.json`, katalogi `audio/` i `obrazki/`, pliki `*.mp3` i ich manifesty (`podcast.json`, `scenka-*.json`, `wszystko.json`). Nie poprawiaj ich ręcznie: zmień szablon lub dane i przebuduj.

**Jak działa build:** szablony mają znaczniki `{{DATA_JSON}}`, `{{KARTY_JSON}}`, `{{SYNC_URL}}`, `{{WERSJA}}` itd., a build wstrzykuje dane jako JSON prosto w stronę (strony nie pobierają danych w runtime). `{{WERSJA}}` to hash `wymowa.js` + `kolejka.js` + `lista.js` + `lista.css` do cache-bustingu, więc po zmianie tych plików zawsze przebuduj. Nazwa nagrania to md5 znaków, więc zmiana znaków w karcie oznacza nowe nagranie.

**Talia kart:** `build_powtorka` składa karty ze wszystkich lekcji po numerze lekcji, potem z materiałów dodatkowych (`materialy/`, druga ścieżka, np. HSK); przy powtórzonych znakach (bez interpunkcji) wygrywa pierwsze wystąpienie, więc karta z lekcji wygrywa z materiałem. Ta sama talia zasila powtórkę, ulubione i wyszukiwarkę na stronie głównej. `id` karty to jej znaki, a postęp powtórek i ulubione są zapisane po `id`, więc zmiana znaków w `lekcja.json` gubi postęp tej karty.

**Wspólny JS:** `wymowa.js` (odtwarzanie mp3 przez jeden `AudioContext` na stronę, mikrofon: domyślnie Whisper w workerze, Web Speech tylko z wyboru albo bez klucza, trener tonów) ładują wszystkie strony, więc poprawki audio i mikrofonu rób tylko tam i sprawdzaj wszystkie strony. `kolejka.js` wybiera karty na dziś dla powtórki i dla odcinka „Powtórka na dziś” w podcaście, więc reguły limitu zmieniaj tylko tam. `lista.js` + `lista.css` to lista zwrotów z wyszukiwarką i karta zwrotu (strona główna, ulubione).

**Worker (`worker/`):** synchronizacja postępu w KV (`/stan`), rozpoznawanie mowy Whisper (`/wymowa`), trener tonów przez Claude (`/trener`), proxy TTS (`/tts`), sklejanie odcinka „Powtórka na dziś” (`/podcast`). Adres workera jest w `sync.url`, build wstawia go do stron.

**Skille:** `/nowa-lekcja` (zdjęcia notatek z `inbox/`, potem `lekcja.json`, build i deploy) i `/scenka` (dialogi do lekcji, akcept dialogu przed budowaniem). Kroki i zasady w `.claude/skills/*/SKILL.md`.

## Pytania o chiński: najpierw karty

Gdy user pyta o cokolwiek po chińsku (słowo, zwrot, wymowę, „jak się mówi X”), najpierw sprawdź, co jest na kartach, dopiero potem odpowiadaj albo szukaj w internecie.

- Karty z lekcji: `lekcje/*/lekcja.json` (pole `polski` to zapis wymowy, `doslownie` to znaczenie słowo po słowie, `znaczenie` to tłumaczenie, `nazwa` sekcji np. „Chcę / nie chcę”). Wszystkie karty naraz: `powtorka/karty.json` (generowany przez `build.py`).
- Szukaj po polskim znaczeniu i po nazwach sekcji, nie tylko po znakach. Jedno polskie słowo może mieć kilka chińskich odpowiedników (np. „chcę”: 想 w lekcji 2, 愿意 w lekcji 3, 要 tylko na stronie wymowy). Gdy pasuje kilka, pokaż wszystkie albo zapytaj, o które chodzi.
- `wymowa.json` (strony tony/dźwięki) to przykłady do ćwiczeń wymowy, nie karty z lekcji. Nie traktuj ich jako pierwszego źródła.
- W odpowiedzi używaj słowa i zapisu dokładnie takiego, jak na karcie.
- User nie czyta znaków ani pinyinu. Gdy wymieniasz karty w odpowiedzi, zawsze pisz polskie znaczenie i zapis polski z karty (np. „Ile to kosztuje? (czy-ka tło-szał ćhien)”), nigdy same znaki.

## Nowe karty (lekcje i materiały): bez dubli i bez zbędnych

Zanim dodasz kartę, porównaj ją z całą talią (`powtorka/karty.json`) po znaczeniu i po schemacie, nie tylko po znakach. Nie dodawaj:

- kart, które już właściwie są, tylko trochę inne: to samo pytanie z dodanym słowem (这个多少钱 przy 多少钱), inny sposób powiedzenia tego samego (再见 przy 拜拜 i 下次见, 我会说一点中文 przy 我刚学中文), ten sam schemat z innym rzeczownikiem (医院在哪里 przy 厕所在哪里, 我喜欢看电影 przy 我喜欢看书);
- pytań o godzinę i odpowiedzi z godziną (现在几点, 三点, 几点见): nikt o to nie pyta w dobie smartfonów.
- kart, które załatwia aplikacja albo które się nie przydadzą: taksówka, dworzec, zgubiłem się, zakupy w juanach, pogoda, „halo” przez telefon. Karty mają być użyteczne do rozmowy z dziewczynami w Chiang Mai (poznawanie, randka, small talk, WeChat), nie słownik turysty.

Why: 2026-11-12 HSK 1 · krok 2 dostał 30 kart, z czego 8 trzeba było usunąć; user wcześniej prosił, żeby nie dodawać prawie takich samych kart, i był wściekły.

## Wyspy: dwa tryby, nowa wyspa zawsze dla początkującego

Strona `wyspy/` ma na każdej wyspie przełącznik 🌱 początkujący / 💪 pro. Początkujący: każde zdanie budowane krok po kroku z pola `kroki` (coraz dłuższe zdania od krótkiego, które user zna z talii, do całego). Pro: same zdania.

- Każdą nową wyspę (i nowe zdania na wyspie) robisz od razu z `kroki` w każdym zdaniu i z polem `czesci` (choćby jedna część), żeby był odcinek budowania zdań. Wyjątek: user powie inaczej albo zna już prawie wszystkie słowa z wyspy (sprawdź w `powtorka/karty.json`), wtedy powiedz mu, że bez kroków i czemu.
- Kroki to ZDANIA, nie pojedyncze słowa: zaczynasz od krótkiego zdania, które user prawie zna (z talii, `powtorka/karty.json`), i każdy kolejny krok to to samo zdanie dłuższe o jeden kawałek, aż do całego (我们聊吧 → 我们微信聊吧 → 我们先微信聊吧 → 好的，那我们先微信聊吧). Bez kroków z samym słowem („rzeczy”, „i jeszcze”, „albo”) i bez żonglowania kawałkami w innej kolejności niż w zdaniu. Krótkie zdanie ma 1 krok, długie 2–3. Każdy krok ma `znaki`, `pinyin`, `polski` (z `python3 zapis.py zapisz`), `znaczenie`.
  Why: 2026-12-19 kroki ze słówek (东西 „rzeczy”, 还 „i jeszcze”) user: „nie żongluj słowami, tylko buduj zdania”.
- Strona sama wybiera tryb: wyspa z krokami jeszcze nieopanowana startuje w trybie początkującym, opanowana w pro; wybór usera zostaje w `localStorage kubus.wyspy.tryb`.

Why: 2026-12-19 user o wyspie „Ona jest w Chinach”: „nie uczy mnie stopniowo tylko od razu wpierdala całe długie zdania, których nie znam”.

## Zanim zmienisz dźwięk albo mikrofon

`wymowa.js` ma za sobą kilkadziesiąt poprawek pod iOS i kilka cofniętych. Zanim coś w nim zmienisz:

- Przeczytaj `git log -- wymowa.js` (szczególnie revert-y: 41e4d05, e32521d), komentarz na górze `wymowa.js` i dział „Dźwięk i mikrofon” w `README.md`. Sprawdź, czy to, co chcesz zrobić, nie było już próbowane.
- Stałe zasady, za którymi stoją zepsute wdrożenia: każda strona działa niezależnie od tego, skąd user przyszedł (sesja audio iOS jest wspólna dla stron i kart): przy wyjściu zamyka mikrofon i swój AudioContext, przy wejściu ustawia sesję od nowa (4191348). Uśpiony kontekst w geście wymieniaj, nie budź (826546f budził i mikrofon na tonach po powtórce nagrywał same zera). Nigdy nowy kontekst przy starcie mikrofonu ani tuż przed nim (87cc98c: mikrofon nagrywa ciszę). Bez elementu `<audio>`; `navigator.audioSession` tylko w istniejących punktach `ustawSesje`.
- Napisz userowi prostymi słowami, co zmiana zmienia w obecnym działaniu, jakie przepływy dotyka (wszystkie strony, przejścia między stronami w obie strony, np. powtórka → tony i tony → powtórka, linkiem i przez kartę przeglądarki, powrót z tła, pierwsza i kolejna karta powtórki) i co może zepsuć. Każde z tych przejść sprawdź przed wdrożeniem. Why: 2026-10-24 sprawdzone tylko tony → powtórka, a powtórka → tony nagrywała ciszę; user: „by każda jebana strona działała niezależnie od tego, jak w nią wejdę”.
- Test na komputerze (headless Chrome) nie zastępuje iPhone'a. Mów to wprost.
