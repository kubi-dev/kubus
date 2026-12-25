# kubus-sync

Cloudflare Worker: synchronizacja postępu powtórek (KV) + rozpoznawanie mowy (Whisper, Workers AI).

- `GET/PUT /stan` — stan powtórek (jeden blob JSON, scalanie per karta po czasie zmiany). W blobie też `ulubione` (gwiazdki z powtórki), scalane tak samo.
- `GET/PUT /wyspy` — postęp strony wysp (`{idWyspy: {opanowana, z}}`), osobny klucz KV `wyspy`, scalanie per wyspa po czasie zmiany `z`.
- `POST /wymowa?cel=<zwrot z karty>&strona=<ścieżka>` — body: plik WAV (16 kHz mono) → `{"text": "..."}`. Model `@cf/openai/whisper-large-v3-turbo`, język zh,
  podpowiedź (`initial_prompt`) = zwrot z karty. Każda próba zostaje 7 dni w KV pod `nagranie:<czas>` (WAV + metadane cel/text/strona/ms):
  `npx wrangler kv key list --namespace-id <id STAN> --prefix nagranie: --remote`, pobranie: `npx wrangler kv key get <klucz> ... --remote > plik.wav`.
  Z `&zapis=1&ocena=<ocena tonów>` (strona tonów, ćwiczenie melodii) bez Whispera: tylko zapis próby, w metadanych `ocena`
  (np. `2ok 4zle1` = drugi ton dobrze, czwarty źle, wyszedł jak pierwszy), odpowiedź `{"ok": true}`.
  Silnik "chmura": strony nagrywają mikrofon przez getUserMedia na wspólnym AudioContext strony (tym samym,
  który gra mp3 — nigdy nie zamykanym) i wysyłają WAV tutaj. Zapasowy wobec silnika "system" (Web Speech), który na iOS zawodzi.

- `POST /dziennik?powod=<powód>&strona=<ścieżka>` — body: tekst (UA + ostatnie 80 linii dziennika mikrofonu). Strony wysyłają go same,
  gdy mikrofon nie ruszy (limit 5 s albo błąd startu). Zostaje 7 dni w KV pod `dziennik:<czas>`:
  `npx wrangler kv key list --namespace-id <id STAN> --prefix dziennik: --remote`.
- `POST /wynik` — body: JSON `{cel, text, poziom, ocena, silnik, strona, ms}`. Strony wysyłają go same po każdej próbie z mikrofonem
  (oba silniki: chmura i rozpoznawanie z telefonu; na stronie tonów `ocena` tonów zamiast `text`/`poziom`). Bez nagrania, na stałe,
  w KV pod `wynik:<czas>`; wszystko jest w metadanych, więc sama lista kluczy daje wyniki:
  `npx wrangler kv key list --namespace-id <id STAN> --prefix wynik: --remote`. `poziom`: exact | tones | close | bad | none.

- `POST /trener` — body: JSON `{cel:{znaki,pinyin}, uslyszane:{znaki,pinyin}, poziom, sylaby:[{znak,cel,celTon,usl,uslTon}]}` → `{diagnoza, wskazowka, cwiczenie:{znaki,pinyin,polski,wymowa,ton}}`.
  Claude Opus 5 przez `@anthropic-ai/sdk` (structured output, fallbacki `default`). Sekret `ANTHROPIC_API_KEY`.
- `GET /tts?q=<znaki>&slow=1` — mp3 z Google TTS (zh-CN), proxy z CORS i cache 30 dni; nagrania ćwiczeń trenera.
- `POST /podcast` — body: `{czesci: [[plik, od, ile], …]}` → `{id, bajtow}`. Skleja odcinek „Powtórka na dziś” z kawałków mp3
  spod `ZWROTY_URL` (`wrangler.toml`), zostaje 7 dni w KV pod `podcast:<id>`. `GET /podcast?id=<id>&k=<TOKEN>` oddaje mp3 z obsługą `Range`.
  Do lokalnego testu serwer plików musi umieć HTTP/1.1 z keep-alive (`python3 -m http.server` zrywa połączenia z workerem).

## Pierwsze wdrożenie
```sh
cd worker
npx wrangler login
npx wrangler kv namespace create STAN      # wklej "id" do wrangler.toml
npx wrangler secret put TOKEN              # długi losowy klucz, np. openssl rand -hex 24
npx wrangler secret put ANTHROPIC_API_KEY  # klucz Anthropic (trener wymowy)
npx wrangler deploy                        # wypisze adres https://kubus-sync.<konto>.workers.dev
```
Adres workera wpisz do pliku `sync.url` w katalogu głównym repo (build.py wstawia go do strony powtórek).
Klucz podajesz stronie raz, linkiem: `https://kubi-dev.github.io/kubus/powtorka/?k=<TOKEN>` (zapisuje się w przeglądarce).

## Aktualizacja
```sh
cd worker && npx wrangler deploy
```
