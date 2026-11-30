# MockRijk v7 – Tsundere en de AI-engine

Dit is de enige handleiding voor v7. Alles wat eerder verspreid stond in losse bestanden
(`ENGINE_AI_ARCHITECTUUR.md`, `README_V7.md`, `V7_QUICKSTART.md`, `V7_ARCHITECTURE.md`, `V7_OVERVIEW.txt`,
`V7_HANDOFF.txt`, `V7_BUILD_REPORT.txt`, `V7_TEXT_ENGINE_COMPLETE.md`, `ENGINE_v7_README.md`,
`TESTING_GUIDE.md`, `UI_STRUCTURE.md`, `UI_EXTRACTION_COMPLETE.md`, `VOSK_FIX_SUMMARY.md`,
`VOSK_NETWORKFIX.md`) staat hier nu in één document. De oude bestanden staan in `docs/archief_v7/`,
alleen nog ter naslag: een deel ervan klopt niet meer (zie [hoofdstuk 13](#13-wat-er-veranderd-is-ten-opzichte-van-de-oude-documenten)).

> **Wil je Tsundere alleen maar starten?** Lees dan [STARTEN.md](STARTEN.md): wat je moet installeren
> en waar je op klikt, op één pagina.

**Inhoud**

1. [Wat is het?](#1-wat-is-het)
2. [Snel starten](#2-snel-starten)
3. [Hoe een vraag door het systeem gaat](#3-hoe-een-vraag-door-het-systeem-gaat)
4. [De bestanden](#4-de-bestanden)
5. [Wat als iets niet werkt? (fallback)](#5-wat-als-iets-niet-werkt-fallback)
6. [Modellen en hardware](#6-modellen-en-hardware)
7. [Instellingen (`config.json`)](#7-instellingen-configjson)
8. [API](#8-api)
9. [De interface](#9-de-interface)
10. [Spraak (Vosk)](#10-spraak-vosk)
11. [Aanpassen en uitbreiden](#11-aanpassen-en-uitbreiden)
12. [Testen en problemen oplossen](#12-testen-en-problemen-oplossen)
13. [Wat er veranderd is ten opzichte van de oude documenten](#13-wat-er-veranderd-is-ten-opzichte-van-de-oude-documenten)
14. [De map meenemen naar een andere computer](#14-de-map-meenemen-naar-een-andere-computer)

---

## 1. Wat is het?

Tsundere is een kleine digitale assistent (een "pet" in de browser) die medewerkers van de rijksoverheid
helpt de juiste O&P-dienst te vinden. Je typt of spreekt een vraag in, en Tsundere wijst je de weg naar
bijvoorbeeld teamcoaching, loopbaanbegeleiding of P-Direkt.

Het belangrijkste ontwerpprincipe:

> **De AI herkent en formuleert. De Python-code beslist.**

- Een Sentence Transformer (STM, `BAAI/bge-m3`) herkent wat iemand nodig heeft.
- Gewone Python-code rekent uit welke diensten passen en in welke volgorde.
- Pas helemaal aan het eind zet een taalmodel (LLM via Ollama) dat besluit om in vriendelijk Nederlands.
- Het taalmodel mag zelf geen diensten kiezen of verzinnen.

Valt de AI weg (Ollama uit, STM niet geïnstalleerd), dan blijft alles werken op vaste trefwoorden en een
standaardantwoord. Je krijgt dan minder slimme, maar wel correcte antwoorden.

---

## 2. Snel starten

### Eenmalig installeren

1. **Python 3** (ontwikkeld met 3.12). Een virtuele omgeving (`.venv`) naast of boven deze map wordt
   automatisch gebruikt.
2. **Python-pakketten:**
   ```
   pip install -r requirements_ai.txt
   ```
   Let op: `sentence-transformers` haalt ook `torch` binnen. Dat is een grote download.
3. **Ollama** installeren via <https://ollama.com> en een model ophalen:
   ```
   ollama pull neural-chat
   ```
   Ollama draait daarna op de achtergrond op poort 11434.

Het STM-model (`BAAI/bge-m3`, ca. 2 GB) en het Vosk-spraakmodel (ca. 40 MB) worden bij de eerste start
vanzelf gedownload. Daarvoor is dus één keer internet nodig.

### Starten

Dubbelklik **`start_all_ai.bat`**. Dat script:

1. stopt oude processen op poort 8888, 5555 en 9000;
2. start drie vensters: **Engine** (8888), **Vosk** (5555) en **Web** (9000);
3. wacht tot de engine reageert en laat de status van alle onderdelen zien;
4. opent <http://localhost:9000/MockRijk_Pet_Only_Light.html>.

Alleen de engine nodig? Gebruik `start_engine.bat`.

Handmatig (bijvoorbeeld op Mac of Linux), elk in een eigen terminal, vanuit de map `mockrijk_AI`:

```
python engine.py
python vosk_server.py
python -m http.server 9000
```

en open daarna <http://localhost:9000/MockRijk_Pet_Only_Light.html>.

### Gebruiken

- Klik op Tsundere om het invoerveld te openen.
- Typ een vraag en druk op **Enter**, of druk op **Ctrl+Enter** (of de microfoonknop) om in te spreken.
- De knop met het vergrootglas rechtsboven opent het debugpaneel: daar zie je per vraag wat de engine
  heeft herkend en besloten.
- **Escape** sluit het invoerveld.

De eerste vraag kan wat langer duren: het STM-model laadt op de achtergrond en Ollama moet het taalmodel
nog in het geheugen zetten.

---

## 3. Hoe een vraag door het systeem gaat

```
 Browser (app.js)                          Engine (engine.py, poort 8888)
 ----------------                          ------------------------------
 tekst of spraak ---(Vosk, poort 5555)--> tekst
 tekst + context ------------------------> 1. Interpretatie  (regels; optioneel LLM)
                                           2. Regels         (altijd)
                                           3. STM            (optioneel)
                                           4. Beslissing     (Python, altijd hetzelfde resultaat)
                                           5. Antwoord       (LLM, optioneel; anders sjabloon)
 tekstballon + debug <-------------------- JSON-antwoord
```

| Stap | Wie | Wat gebeurt er |
|---|---|---|
| 1. Interpretatie | `rules.py` (standaard) of LLM | Het bericht wordt opgeknipt in losse behoeften. Standaard doet de LLM hier **niets** (`llm_interpretatie: false`); zet je dit op `true`, dan leidt de LLM ook behoeften, context en een vervolgvraag af. Dat kost een extra LLM-aanroep (op CPU ca. 15 s). De LLM noemt hier nooit diensten. |
| 2. Regels | `rules.py` | Zoekt de trefwoorden uit `catalogue.py` in de tekst. Werkt altijd. |
| 3. STM | `ai_stm.py` | Vergelijkt de betekenis van de vraag met de omschrijving van elke dienst, zoekt de beste dienst per losse behoefte en schat in of het om een individu, team of organisatie gaat. |
| 4. Beslissing | `pipeline.py` | Combineert regels en STM tot één score per dienst, kiest de aanbevelingen en hun volgorde, bepaalt of er te weinig informatie is en of het antwoord kort of uitgebreid moet. |
| 5. Antwoord | `ai_llm.py` (Ollama) | Zet het besluit om in gewone taal, in de stijl van Tsundere. Krijgt alleen de uitkomst van stap 4. Noemt het antwoord de aanbevolen dienst niet, dan valt de engine terug op een sjabloon. |

### De rekenregels

- **Score per dienst:** met STM `min(1, STM-score + rules_boost × regelscore)`. Zonder STM alleen de
  regelscore: 0,5 bij één trefwoord, 0,75 bij twee, 0,875 bij drie, enzovoort.
- **Sterkte:** `sterk` vanaf 0,60, `redelijk` vanaf 0,45, daaronder `zwak`.
- **Welke diensten?** De beste dienst, plus diensten die er niet meer dan `recommend_window` (0,12)
  onder zitten, tot maximaal 3. Heeft de vraag meerdere losse behoeften, dan mag er per behoefte een
  extra dienst bij als die goed genoeg scoort.
- **Te weinig informatie** wordt gemeld als het bericht erg kort is (minder dan 3 woorden), geen dienst
  hoog genoeg scoort, de beste match zwak is, of de LLM de vraag onduidelijk vindt. Tsundere stelt dan een
  vervolgvraag, en de interface stuurt bij het volgende bericht de vorige tekst mee.
- **Kort of uitgebreid:** `uitgebreid` voor managers (`context.rol`), lange vragen (25 woorden of meer) of
  vragen met meerdere behoeften en meerdere diensten. Anders `kort`.

Alle drempels staan in `config.json` en zijn startwaarden: stel ze bij aan de hand van echte vragen.

---

## 4. De bestanden

Alles staat in `mockrijk_AI/`. De engine heeft niets nodig van buiten deze map.

| Bestand | Rol |
|---|---|
| `engine.py` | De webserver (Flask, poort 8888). Bewust dun: laadt de onderdelen en geeft verzoeken door aan de pipeline. |
| `pipeline.py` | Het hart: de vijf stappen, de beslisregels en het reserve-antwoord (sjabloon). |
| `rules.py` | Herkenning op trefwoorden. Werkt altijd, ook zonder AI. |
| `ai_stm.py` | De Sentence Transformer. Laadt op de achtergrond. |
| `ai_llm.py` | Praat met Ollama. Bevat ook de vaste veiligheidsregels voor het taalmodel. |
| `catalogue.py` | De lijst met diensten: naam, omschrijving, trefwoorden en vervolgactie. |
| `config.json` | Onderdelen aan/uit, modellen, drempels. |
| `prompts/tsundere_system.txt` | De persoonlijkheid van Tsundere. Wordt bij elke vraag opnieuw gelezen, dus je kunt hem aanpassen zonder herstart. |
| `MockRijk_Pet_Only_Light.html` | De pagina zelf (alleen opmaak, geen logica). |
| `app.js` | Alles wat de pagina doet: chatten, spraak opnemen, voorlezen, debugpaneel. |
| `style.css` | Uiterlijk en animaties van Tsundere. |
| `vosk_server.py` | Spraak naar tekst (poort 5555). |
| `start_all_ai.bat` | Start alles in één keer (Windows). |
| `start_engine.bat` | Start alleen de engine (Windows). |
| `requirements_ai.txt` | De Python-pakketten. |

**Veiligheidsregels** tegen verzonnen diensten, prijzen, telefoonnummers of beschikbaarheid staan in de
code (`HARDE_REGELS` in `ai_llm.py`), niet in het persoonlijkheidsbestand. Zo kan iemand die alleen de
persoonlijkheid aanpast ze niet per ongeluk weghalen.

---

## 5. Wat als iets niet werkt? (fallback)

| Situatie | Wat de engine doet |
|---|---|
| STM niet geïnstalleerd of nog aan het laden | Draait op alleen de regels; STM doet mee zodra het geladen is |
| Ollama niet bereikbaar | Antwoord via sjabloon; na 30 seconden wordt het opnieuw geprobeerd |
| Ollama is traag (time-out) | Sjabloonantwoord, maar Ollama wordt niet als "offline" gemarkeerd |
| LLM geeft onbruikbare JSON bij interpretatie | Interpretatie via de regels |
| LLM-antwoord noemt de aanbevolen dienst niet, of praat over "de gegevens"/"JSON" | Sjabloonantwoord |
| `use_stm` en `use_llm` allebei `false` | Alleen regels en sjabloon |
| Gewenst Ollama-model niet geïnstalleerd | Het eerste model dat wel geïnstalleerd is |

In het antwoord staat onder `modules.notities` altijd waarom er is teruggevallen. In de interface zie je
die als "Let op" in het debugpaneel.

---

## 6. Modellen en hardware

| Onderdeel | Model | Opmerking |
|---|---|---|
| Sentence Transformer | `BAAI/bge-m3` (meertalig) | Via Hugging Face, ca. 2 GB, eenmalige download. Instelbaar via `stm_model`. **Niet** via Ollama. |
| Taalmodel | `neural-chat` via Ollama | Instelbaar via `ollama_model`. Hoe goed het Nederlands is, verschilt per model: `llama3.1` of `qwen2.5` zijn het proberen waard. |
| Spraak | Vosk `vosk-model-small-nl-0.22` | Ca. 40 MB, wordt automatisch gedownload. Een groter Nederlands Vosk-model verstaat beter. |

**Hardware (indicatief, niet gemeten):**

| Onderdeel | Geheugen / schijf |
|---|---|
| bge-m3 op CPU | enkele GB RAM, ca. 2 GB schijf |
| 7B-model in Ollama | ca. 5–6 GB RAM of VRAM, ca. 4 GB schijf |
| Vosk klein model | enkele honderden MB RAM, ca. 40 MB schijf |

16 GB RAM is comfortabel, 8 GB is krap. Een GPU is niet nodig maar maakt Ollama veel sneller. Zonder GPU
kan een antwoord tientallen seconden duren; een kleiner model of `use_llm: false` helpt dan.

---

## 7. Instellingen (`config.json`)

| Sleutel | Betekenis | Standaard |
|---|---|---|
| `use_stm`, `use_llm` | Onderdelen aan of uit | `true` |
| `llm_interpretatie` | `false`: LLM alleen voor het antwoord. `true`: LLM leest ook de vraag | `false` |
| `stm_model` | Naam van de Sentence Transformer | `BAAI/bge-m3` |
| `ollama_url`, `ollama_model` | Waar Ollama draait en welk model | `http://localhost:11434`, `neural-chat` |
| `ollama_timeout_s` | Hoe lang we op Ollama wachten | `90` |
| `rules_boost` | Hoe zwaar trefwoorden meetellen bovenop de STM-score | `0.2` |
| `thresholds.min_score` | Minimale score voor een aanbeveling (met STM) | `0.30` |
| `thresholds.min_score_rules_only` | Idem, zonder STM | `0.5` |
| `thresholds.weak_score` / `strong_score` | Grens tussen zwak/redelijk/sterk | `0.45` / `0.60` |
| `thresholds.recommend_window` | Hoeveel lager dan de beste dienst een andere dienst nog mee mag | `0.12` |
| `thresholds.max_recommendations` | Maximaal aantal aanbevelingen | `3` |
| `thresholds.multi_need_min` | Minimale score voor een extra dienst per losse behoefte | `0.45` |
| `thresholds.min_words` | Korter dan dit = "erg kort" | `3` |
| `long_question_words` | Vanaf zoveel woorden een uitgebreid antwoord | `25` |

Ontbreekt een sleutel, dan gebruikt de engine de standaardwaarde uit `pipeline.py`. Wil je een ander
configuratiebestand gebruiken, zet dan de omgevingsvariabele `MOCKRIJK_CONFIG` op het pad ervan.

---

## 8. API

| Van | Naar | Hoe |
|---|---|---|
| Browser | Webserver (9000) | Gewone statische bestanden |
| Browser | Vosk (5555) | `POST /api/transcribe`, multipart, veld `file` = WAV 16 kHz mono |
| Browser | Engine (8888) | `POST /api/process`, JSON |
| Engine | Ollama (11434) | `POST /api/generate` en `GET /api/tags` |
| Engine | STM | In hetzelfde Python-proces |

### `POST /api/process`

```json
{
  "text": "ons team werkt slecht samen",
  "context": {"functie": "teamleider", "ministerie": "BZK", "afdeling": "HR", "rol": "manager"},
  "previous_text": ""
}
```

- `context` levert MockRijk zelf aan (in de pagina: `window.MOCKRIJK_CONTEXT = {...}`). De AI hoeft dat
  niet te raden.
- `previous_text` stuurt de interface alleen mee als het vorige antwoord een vervolgvraag was. De engine
  bekijkt dan de oude en nieuwe tekst samen.

Antwoord (ingekort):

```json
{
  "status": "ok",                 // ok | no_match
  "modus": "uitgebreid",          // kort | uitgebreid
  "scope": "team",                // individu | team | organisatie
  "onvoldoende_info": false,
  "reden": [],
  "vervolgvraag": "",
  "extractie": {"bron": "regels", "behoeften": ["..."], "sleutelwoorden": ["team"], "context": "", "betrokkenen": "team"},
  "recommendations": [{"id": "teamcoaching", "name": "Dag(deel) teamcoaching", "category": "...", "action": "...",
                       "score": 0.75, "sterkte": "sterk", "behoefte": null, "keyword_hits": ["team"]}],
  "ai_response": "tekst voor de gebruiker",
  "modules": {"regels": true, "stm": true, "llm_interpretatie": false, "llm_antwoord": true, "notities": []},
  "timing_ms": {"interpretatie": 0, "stm": 0, "antwoord": 0, "totaal": 0},
  "debug": {"...": "alle tussenstappen"}
}
```

Voor oudere koppelingen zitten ook `matched_service`, `service_id`, `confidence` en `action` erin (de
eerste aanbeveling).

### Overige endpoints

- `GET /api/health` – staat de STM klaar, is Ollama bereikbaar, welk model, welk `engine.py`-bestand draait.
- `GET /api/debug/last` – de volledige debug-JSON van de laatste vraag.

De engine slaat **niets** op schijf op. De JSON is alleen bedoeld om te communiceren en mee te kijken.

---

## 9. De interface

De pagina bestaat uit drie bestanden: `MockRijk_Pet_Only_Light.html` (opmaak), `style.css` (uiterlijk) en
`app.js` (gedrag). Er zijn geen externe bibliotheken.

**Tsundere's gezichten.** Het gezicht laat zien wat er gebeurt:

| Situatie | Gezicht | Naam in `app.js` |
|---|---|---|
| Niets aan de hand | `0_0` | `idle` |
| Je opent het invoerveld | `^_^` | `happy` |
| Ze wacht op de engine (blijft staan tot het antwoord er is) | `o_o` | `thinking` |
| Sterke match gevonden (`sterkte: "sterk"`) | `¬ᴗ¬` stiekem trots | `proud` |
| Wel een dienst gevonden, maar niet zeker | `^_^` | `happy` |
| Te weinig informatie (`onvoldoende_info`), geen dienst, of Vosk verstond je niet | `?_?` | `confused` |
| Engine, Vosk of microfoon werkt niet (ze zakt wat in en wordt grijzer) | `T_T` | `sad` |
| Je drukt op de microfoon (heel even) | `O_O` | `surprised` |
| De microfoon staat aan (rode rand die zacht pulseert) | `•_•` | `listening` |
| Ze leest het antwoord voor | `0ᴗ0` | `talking` |
| Je sluit het invoerveld | `-_-` | `sleepy` |

Het gezicht hangt af van wat de engine teruggeeft (`onvoldoende_info` en `sterkte`), niet van de tekst van
het antwoord. Welk gezicht ze trekt, staat ook in het debugpaneel (`Gezicht: ...`). Als het invoerveld
dicht is, knippert ze af en toe of valt ze even in slaap. Een gezicht toevoegen: zet het in `expressions`
in `app.js`, en eventueel een animatie in `moodClass` en `style.css`.

**Knoppen**

| Knop | Wat |
|---|---|
| Tsundere zelf | Invoerveld open/dicht |
| 🎤 / Ctrl+Enter | Spraak opnemen (nog een keer = stoppen en versturen) |
| 🔊 / 🔈 | Antwoorden voorlezen aan/uit (wordt onthouden in de browser) |
| 🔍 rechtsboven | Debugpaneel: per vraag de herkende behoeften, het besluit, de tijden en de volledige JSON |
| ⌨ | Overzicht van de sneltoetsen |

**Voorlezen** gebeurt door de browser zelf (Web Speech API), met een Nederlandse stem als die op de
computer staat.

**Context meegeven:** zet in de pagina `window.MOCKRIJK_CONTEXT = { functie, ministerie, afdeling, rol }`
voordat `app.js` laadt. Met `rol: "manager"` krijg je uitgebreidere antwoorden.

De `?v=7` achter `app.js` en `style.css` in de HTML zorgen dat de browser geen oude versie uit
zijn cache gebruikt. Verhoog het getal als je die bestanden aanpast en de browser blijft de oude laten zien.

---

## 10. Spraak (Vosk)

```
Microfoon -> MediaRecorder (webm/opus) -> in de browser omgezet naar WAV 16 kHz mono
          -> POST naar Vosk (poort 5555) -> tekst -> wordt als gewone vraag verstuurd
```

- De browser zet de opname zelf om naar WAV (functie `toWav16k` in `app.js`). Dat was nodig omdat Vosk
  geen webm kan lezen; dit was de oorzaak van de eerdere "NetworkError".
- De Vosk-server staat CORS toe (`flask-cors`), anders mag de pagina op poort 9000 niet praten met
  poort 5555.
- Het model wordt gezocht in (onder andere) `mockrijk_AI/models/`, de map erboven, `~/.vosk/models` en
  `~/Downloads`. Je kunt ook de omgevingsvariabele `VOSK_MODEL` op een modelmap zetten. Niets gevonden?
  Dan downloadt de server het kleine Nederlandse model naar `mockrijk_AI/models/`.
- Een microfoon werkt in de browser alleen op `localhost` of via `https`.

---

## 11. Aanpassen en uitbreiden

| Wil je... | Doe dit |
|---|---|
| een dienst toevoegen of wijzigen | Pas `catalogue.py` aan (id, naam, categorie, omschrijving, trefwoorden, actie). Herstart de engine: de STM rekent de diensten bij het laden opnieuw door. |
| de toon van Tsundere veranderen | Pas `prompts/tsundere_system.txt` aan. Geen herstart nodig. |
| een ander taalmodel | `ollama pull <model>` en zet `ollama_model` in `config.json`. |
| een ander STM-model | Zet `stm_model` in `config.json`. |
| de engine sneller maken | Kleiner Ollama-model, GPU, of `use_llm: false`. |
| de bestaande MockRijk-herkenning gebruiken | Vervang `rules.score()` en `rules.interpret()` door functies met dezelfde invoer en uitvoer. De rest blijft werken. |
| gesprekken opslaan | Zit er bewust niet in. De pipeline geeft JSON terug; de omliggende applicatie kan daaruit opslaan wat nodig is. |

### Trefwoorden: let op

Trefwoorden zijn stukjes woorden: `"samenwerk"` vindt ook "samenwerking" en "samenwerken". Een kort
trefwoord dat binnen een langer gevonden trefwoord valt, telt niet dubbel (`"baan"` telt niet mee als
`"loopbaan"` al gevonden is). Kies trefwoorden dus niet te kort, anders matchen ze overal op.

---

## 12. Testen en problemen oplossen

### Snel controleren

```
curl.exe http://localhost:8888/api/health
```

PowerShell:

```
Invoke-RestMethod -Uri http://localhost:8888/api/process -Method Post -ContentType "application/json" -Body '{"text":"ik heb een vraag over mijn salaris"}'
```

Goede testsituaties: zonder Ollama, zonder STM, een vraag met twee behoeften ("ik heb stress en mijn
team werkt slecht samen"), een te korte vraag (dan hoort er een vervolgvraag te komen), en een
managervraag met `rol: "manager"`.

### Veelvoorkomende problemen

| Wat je ziet | Oorzaak en oplossing |
|---|---|
| "Ik kan mijn engine niet bereiken (poort 8888)" | Het Engine-venster draait niet of is gecrasht. Kijk daar naar de foutmelding. |
| Antwoorden zijn kort en standaard ("Dat klinkt als iets voor ...") | Ollama is niet bereikbaar of te traag. Start Ollama, controleer `ollama list`, of verhoog `ollama_timeout_s`. |
| De eerste vraag duurt heel lang | Normaal: STM en het Ollama-model laden nog. |
| STM laadt niet | `sentence-transformers` niet geïnstalleerd, of geen internet bij de eerste download. Zie `stm_error` in `/api/health`. |
| "Spraakserver niet bereikbaar" | Het Vosk-venster draait niet, of poort 5555 is bezet/geblokkeerd. |
| Vosk draait maar "GEEN model" | Download mislukt. Haal `vosk-model-small-nl-0.22` handmatig op bij alphacephei.com en pak het uit in `mockrijk_AI/models/`. |
| "Geen toegang tot de microfoon" | Browser heeft geen toestemming, of de pagina staat niet op `localhost`/`https`. |
| Pagina laadt zonder opmaak | Open de pagina via `http://localhost:9000/...`, niet door het bestand te dubbelklikken, en vanuit de map `mockrijk_AI`. |
| Aanpassingen in `app.js` zijn niet te zien | Browsercache. Verhoog `?v=` in de HTML of druk Ctrl+F5. |
| Een poort is al in gebruik | `start_all_ai.bat` ruimt oude processen zelf op. Handmatig: `netstat -ano \| findstr 8888`. |

---

## 13. Wat er veranderd is ten opzichte van de oude documenten

De oude documenten zijn in verschillende fases geschreven en spreken elkaar soms tegen. Dit is de stand
van zaken:

- **Er zijn twee v7-onderdelen.**
  - `mockrijk_AI/` (dit document) is wat `start_all_ai.bat` start en wat de Tsundere-interface gebruikt.
  - `tbb/v7/` is een los Python-pakket met een eigen opbouw (embedding → matching → ranking → LLM, met
    "policy arms" als `neutral` en `helpful`). Het is te gebruiken via `python -m tbb.v7 compare "..."`
    en via `POST /v7/compare` op de v4-server (poort 8000), en schrijft tussenstappen weg naar
    `data/extractions/<datum>/`. De huidige interface praat **niet** met `tbb/v7`, maar met `engine.py`.
- **`BAAI/bge-m3` haal je niet op met `ollama pull`.** Het is een Hugging Face-model dat
  `sentence-transformers` zelf downloadt. Alleen het taalmodel gaat via Ollama.
- **Spraak is terug.** `V7_TEXT_ENGINE_COMPLETE.md` en `ENGINE_v7_README.md` zeiden dat Vosk eruit was;
  inmiddels werkt Vosk weer, met de CORS- en WAV-oplossing uit hoofdstuk 10.
- **`index_new.html` en `start_engine_v7.bat` bestaan niet meer.** De pagina is
  `MockRijk_Pet_Only_Light.html`, het startscript `start_all_ai.bat` (eerder `start_all_v7.bat`).
  De oude testpagina `test_speech.html` is verwijderd: die werkte niet meer met de huidige `app.js`.
- **De diensten staan in `catalogue.py`**, niet in `engine.py`. Het zijn er 10.
- **De interface roept `/api/process` aan op poort 8888**, niet meer `/v7/compare` op poort 8000.
- **Beweringen als "production-ready"** in de oude bouwverslagen zijn niet getest en kloppen niet: er is
  geen inlog, geen rate limiting en alles draait alleen op `localhost`. Dit is een prototype.

---

## 14. De map meenemen naar een andere computer

Kort antwoord: **de code in `mockrijk_AI/` is zelfstandig** – hij gebruikt niets uit `tbb/` of andere
mappen van het project. Kopieer je alleen deze map, dan werkt hij, mits de nieuwe computer het volgende
heeft:

| Nodig | Waarom | Zonder dit... |
|---|---|---|
| Python 3 (bij voorkeur 3.12) op het PATH, of een `.venv` in of naast de map | Om de servers te draaien | ...start er niets. |
| `pip install -r requirements_ai.txt` | Flask, Sentence Transformers, Vosk, ... | `start_all_ai.bat` installeert zelf alleen `vosk flask flask-cors requests`. **Niet** `sentence-transformers`: dan draait de engine wel, maar zonder STM (alleen trefwoorden). |
| Ollama geïnstalleerd en een model gepulled | Voor de natuurlijke antwoorden | ...krijg je sjabloonantwoorden. |
| Eén keer internet | Download van bge-m3 (ca. 2 GB) en het Vosk-model (ca. 40 MB) | ...geen STM en geen spraak, tot je de modellen handmatig neerzet. |
| Windows | De `.bat`-bestanden zijn alleen voor Windows | Op Mac/Linux start je de drie onderdelen met de hand (zie hoofdstuk 2). |
| Vrije poorten 8888, 5555, 9000 (en 11434 voor Ollama) | De onderdelen praten via deze poorten | ...start een onderdeel niet. |
| Browser op **dezelfde** computer | `app.js` praat met `http://localhost:8888` en `:5555`, en de engine luistert alleen op `127.0.0.1` | Vanaf een andere computer in het netwerk werkt het niet zonder aanpassingen (adressen in `app.js`, `host` in `engine.py`/`vosk_server.py`, en `https` voor de microfoon). |

Wat je **niet** hoeft mee te nemen: de map `__pycache__` (wordt vanzelf opnieuw aangemaakt).

Wil je de modellen niet opnieuw downloaden (bijvoorbeeld op een computer zonder internet), kopieer dan
ook de Hugging Face-cache (`%USERPROFILE%\.cache\huggingface`), de Ollama-modellen
(`%USERPROFILE%\.ollama\models`) en een Vosk-model in `mockrijk_AI/models/`.
