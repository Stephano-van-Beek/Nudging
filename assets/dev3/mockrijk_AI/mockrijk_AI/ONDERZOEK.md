# Onderzoek – welke AI voor Tsundere?

Voordat ik ging bouwen, heb ik uitgezocht welke modellen ik voor Tsundere kon gebruiken. Dit document laat
zien welke opties ik heb bekeken, waar ik op heb gelet en waarom ik uiteindelijk voor deze keuzes ging.
Het gaat over drie onderdelen:

1. de **Sentence Transformer (STM)**: herkent wat iemand bedoelt;
2. het **taalmodel (LLM)**: zet het besluit om in gewone taal;
3. de **spraak (voice AI)**: zet ingesproken tekst om naar tekst en leest het antwoord voor.

---

## Mijn eisen

Deze eisen gelden voor alle drie de onderdelen:

| Eis | Waarom |
|---|---|
| **Lokaal** | Vragen en stemmen van medewerkers mogen niet naar een extern bedrijf. |
| **Goed Nederlands** | Medewerkers van de rijksoverheid stellen hun vragen in het Nederlands. |
| **Gratis en open source** | Het is een prototype; geen abonnementen of API-sleutels. |
| **Draait op een laptop** | Geen dure GPU of server nodig. |
| **Makkelijk mee te geven** | Iemand anders moet het met `STARTEN.md` aan de praat kunnen krijgen. |

---

## 1. Sentence Transformer (STM)

### Wat is het?

Een STM zet een zin om in een rij getallen (een *embedding*) die staat voor de betekenis. Zinnen met
dezelfde betekenis liggen dicht bij elkaar, ook als ze andere woorden gebruiken. "Mijn team werkt slecht
samen" en "er is veel ruzie op mijn afdeling" hebben geen gedeeld trefwoord, maar een STM ziet dat ze over
hetzelfde gaan. Dat was precies het probleem van de oude pet: die werkte alleen op trefwoorden.

Een STM is **geen** taalmodel: het schrijft geen tekst, het vergelijkt alleen betekenis. Dat onderscheid
had ik eerst niet scherp (zie de `ollama pull BAAI/bge-m3`-fout in `DEVLOG.md`).

### Vergeleken opties

| Model | Talen | Grootte | Nederlands | Oordeel |
|---|---|---|---|---|
| **BAAI/bge-m3** | 100+ talen | ca. 2 GB | Goed | **Gekozen** |
| intfloat/multilingual-e5 | Meertalig | ca. 1–2 GB | Goed | Goed alternatief |
| bge-small-en-v1.5 | Alleen Engels | Klein | Slecht | Valt af: geen Nederlands |
| BERTje / Dutch-BERT | Alleen Nederlands | Klein | Redelijk | Valt af: kleiner en ouder, niet meertalig |

### Waarom bge-m3?

- **Meertalig en goed in Nederlands**, zonder dat ik iets hoef bij te trainen.
- **Lange teksten:** het kan tot 8192 tokens lezen, dus ook een lange vraag van een manager past erin.
- **Lokaal en gratis:** het draait via `sentence-transformers` op de laptop. Na de eerste download is er
  geen internet meer nodig.
- **Nadeel:** het is groot (ca. 2 GB) en de eerste keer laden duurt even. Daarom blijven de trefwoorden in
  `rules.py` als vangnet bestaan zolang de STM nog laadt.

### Belangrijk geleerd

bge-m3 is een **Hugging Face-model** en haal je **niet** op met Ollama. `sentence-transformers` downloadt het
zelf de eerste keer.

---

## 2. Taalmodel (LLM)

### Wat doet het?

Het taalmodel neemt **geen** beslissing. De Python-code kiest de dienst; het taalmodel verwoordt dat besluit
alleen in vriendelijk Nederlands, in de stijl van Tsundere. Een taalmodel kan namelijk diensten, prijzen of
telefoonnummers verzinnen. Python kan dat niet: die kiest alleen uit de lijst in `catalogue.py`.

### Vergeleken opties (via Ollama)

| Model | Grootte | Nederlands | Snelheid op CPU | Oordeel |
|---|---|---|---|---|
| **neural-chat** | 7B (ca. 4 GB) | Goed | Redelijk | **Gekozen** |
| mistral | 7B | Goed | Redelijk | Goed alternatief |
| openhermes | 7B | Redelijk | Redelijk | Reserve |
| llama2 | 7B / 13B | Redelijk | Traag | Valt af: te zwaar zonder GPU |

### Waarom Ollama met neural-chat?

- **Ollama kende ik al** uit Dev 02, waar we het met Qwen3 hebben gebruikt.
- **Lokaal:** de vraag van de medewerker gaat niet naar een externe dienst.
- **Uitwisselbaar:** het model staat in `config.json` (`ollama_model`). Een ander model proberen is
  `ollama pull <model>` en één regel aanpassen. `llama3.1` en `qwen2.5` zijn het proberen waard.
- **Nadeel:** zonder GPU duurt een antwoord 15 tot 50 seconden. Daarom is er een sjabloonantwoord als
  Ollama te traag of uit is.

---

## 3. Spraak (voice AI)

### Spraak naar tekst

| Optie | Lokaal? | Nederlands | Grootte | Oordeel |
|---|---|---|---|---|
| Web Speech API (browser) | **Nee**, stuurt audio naar Google | Goed | 0 | Eerst geprobeerd, valt af |
| Spraak via Ollama | – | – | – | Kan niet: Ollama doet geen spraak naar tekst |
| Whisper (OpenAI, open source) | Ja | Zeer goed | Groot, traag op CPU | Geprobeerd, te zwaar voor dit prototype |
| **Vosk** (`vosk-model-small-nl-0.22`) | **Ja** | Redelijk | ca. 40–50 MB | **Gekozen** |

**Waarom niet de Web Speech API?** Die was het makkelijkst, want hij zit al in de browser. Maar hij gaf steeds
de fout `network`: de browser stuurt je stem naar servers van Google. Zonder internet werkt het niet, en ik wil
niet dat stemmen van medewerkers naar een extern bedrijf gaan.

**Waarom niet Whisper?** Whisper verstaat Nederlands erg goed, maar de goede modellen zijn groot en traag zonder
GPU. Bovenop bge-m3 (2 GB) en neural-chat (4 GB) werd de laptop dan te zwaar belast.

**Waarom Vosk?**

- volledig **offline**;
- een **klein Nederlands model** (ca. 40–50 MB) dat het startscript zelf kan downloaden;
- draait snel op een gewone CPU;
- **nadeel:** het verstaat minder goed dan Whisper, en het is een extra server (poort 5555).

Wat ik daarna nog moest oplossen: Vosk kan geen WebM lezen, en de browser neemt op in WebM. De browser zet de
opname nu zelf om naar WAV van 16 kHz mono (`toWav16k` in `app.js`), zodat er geen extra programma zoals
`ffmpeg` nodig is.

### Tekst naar spraak (voorlezen)

| Optie | Lokaal? | Oordeel |
|---|---|---|
| **Browser (`speechSynthesis`)** | Ja, met de stemmen van Windows | **Gekozen**: geen installatie nodig |
| Een aparte lokale stem-engine | Ja | Uitgesteld: nog een server en een model erbij |
| Cloud-TTS | Nee | Valt af: tekst gaat naar buiten |

Voorlezen heb ik bewust uitgesteld tot de rest stabiel was. Nu leest de browser het antwoord voor (bijvoorbeeld
met de stem *Microsoft Frank – Dutch*). Je kunt het aan- en uitzetten met 🔊.

---

## Samenvatting van de keuzes

| Onderdeel | Keuze | Belangrijkste reden |
|---|---|---|
| Betekenis herkennen | BAAI/bge-m3 | Meertalig, goed Nederlands, lokaal |
| Antwoord verwoorden | Ollama + neural-chat | Lokaal, kende ik uit Dev 02, makkelijk te wisselen |
| Spraak naar tekst | Vosk (klein NL-model) | Offline en licht |
| Voorlezen | Browser `speechSynthesis` | Niets extra te installeren |
| Beslissing | Python (`pipeline.py`) | Controleerbaar en kan geen diensten verzinnen |

## Hulp van een AI-assistent

Bij het vergelijken van de opties heb ik een AI-assistent (GitHub Copilot) gebruikt. Niet alles wat die zei
klopte. Hij raadde bijvoorbeeld `ollama pull BAAI/bge-m3` aan, maar dat werkt niet. Ook gaf hij voor
bge-m3 en neural-chat soms verkeerde groottes. Ik heb de keuzes daarom zelf getest. Wat niet werkte, staat in
`DEVLOG.md`.
