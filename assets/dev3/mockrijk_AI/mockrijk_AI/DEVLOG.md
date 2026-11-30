# Devlog v3.0 – Tsundere leert praten

Dit devlog gaat over de weg naar MockRijk v7: van een idee ("ik wil een AI in de pet") tot een werkende
engine met spraak. Ik beschrijf vooral waar ik vastliep, waarom dat gebeurde en hoe ik eruit kwam.
De periode loopt van 17 tot en met 27 november.

---

## Het begin – 17 november: hoe ik bij deze opdracht kwam

**Wat er al was.** Ian had de MockRijk-omgeving al gebouwd, met daarin de pet-pagina
(`MockRijk_Pet_Only_Light.html`): een klein figuurtje dat je kunt aanklikken en dat met vaste zinnen
reageert. Mijn taak was die pet uitbreiden met AI, zodat hij een vraag van een medewerker echt begrijpt
en naar de goede O&P-dienst verwijst.

**De opdracht.** Op 17 november heb ik voor mezelf opgeschreven wat de AI moet kunnen:

1. een bericht omzetten naar JSON, zodat de rest van de code ermee kan rekenen,
2. uit een bericht de belangrijke gegevens halen, zoals sleutelwoorden,
3. aan het eind, na de Python-code, de uitkomst omzetten naar gewone mensentaal.

**Wat ik niet wist: de STM.** Een teamgenoot van Ian stelde voor om een *Sentence Transformer Model*
(STM) te gebruiken. Dat kende ik niet, dus daar ben ik eerst in gedoken.

Een STM leest een zin en zet die om in een rij getallen (een *embedding*). Die getallen staan voor de
*betekenis* van de zin. Zinnen die ongeveer hetzelfde betekenen, krijgen getallen die dicht bij elkaar
liggen, ook als ze andere woorden gebruiken. Voorbeeld:

- "mijn team werkt slecht samen"
- "er is veel ruzie op mijn afdeling"

Er zit geen enkel gedeeld trefwoord in, maar een STM ziet dat ze over hetzelfde gaan. Dat is precies
waar de pet tekort schoot: die werkte alleen op trefwoorden, dus wie het net anders zei, kreeg geen goed
antwoord. Je kunt zo ook de omschrijving van elke dienst omzetten en kijken welke dienst het dichtst bij
de vraag ligt.

Een STM is iets anders dan een taalmodel zoals ChatGPT of Ollama. Een STM schrijft geen tekst, het
*vergelijkt* alleen betekenis. Dat onderscheid had ik toen nog niet helemaal scherp, en dat gaf later
een fout (zie dag 2).

---

## Dag 1 – 24 november: eerst snappen, dan pas bouwen

**Het plan.** Met de STM erbij kwam ik op vier onderdelen:

1. de STM die de betekenis van een vraag herkent en aan een dienst koppelt,
2. iets dat uit een bericht de belangrijke gegevens haalt, zoals trefwoorden,
3. die gegevens netjes als JSON doorgeven,
4. aan het eind de uitkomst van de Python-code omzetten naar gewone mensentaal.

**Wat lastig was.** Ik wist niet waar dit in Ians project moest. De codebase was groot en ik
had geen idee welke bestanden ik zou raken. Als ik meteen was gaan bouwen, had ik dingen kapotgemaakt
die ik niet begreep.

**Mijn keuze.** Ik heb deze dag bewust niets gebouwd. Ik heb alleen uitgezocht *waar* het zou moeten
komen en *hoeveel* bestanden het zou worden. Daaruit kwam deze volgorde:

```
vraag -> STM (herkent behoefte) -> koppelen aan de dienstenlijst -> Python-ranking -> LLM (zegt het in gewone taal)
```

**Waarom deze volgorde?** De belangrijkste beslissing (welke dienst past) moet in gewone Python-code
vallen, niet in de LLM. Een taalmodel kan een dienst verzinnen die niet bestaat. Python kan dat niet:
die kiest alleen uit de lijst. De LLM mag dus alleen het *besluit verwoorden*, niet het besluit nemen.

**Modelkeuze.** Voor de STM koos ik `BAAI/bge-m3`. Ik had drie eisen: het moet goed Nederlands
begrijpen, het moet lokaal op een laptop draaien (geen data naar buiten) en het moet gratis zijn.
bge-m3 is meertalig en past op een laptop. Een model dat alleen Nederlands kan, viel af omdat het kleiner
en ouder is. Voor de LLM koos ik Ollama met `neural-chat`, omdat dat ook lokaal draait.

---

## Dag 2 – 26 november: bouwen, en de eerste tegenslagen

### Een aparte v7-map

**Probleem.** Ik wilde de nieuwe AI niet door de oude code heen vlechten. Als het misgaat, wil ik terug
kunnen.

**Keuze.** Alles in een eigen map (`mockrijk_AI/`) met een eigen startscript. Ik heb eerst laten zien
*wat* er in die map zou komen, en pas daarna gebouwd. Zo kon ik vooraf zien of het niet te groot werd.

**Wat fout ging.** Na het overzetten van de pet-pagina waren `style.css` en `app.js` leeg. De pagina
laadde, maar je kon nergens op klikken. De opmaak en de code stonden nog in de oude bestanden. Les: als je
een pagina verhuist, verhuis dan ook alles waar hij van afhangt, en controleer dat.

### "Error: pull model manifest: file does not exist"

**Wat er gebeurde.** Ik deed `ollama pull BAAI/bge-m3` en kreeg deze fout.

**Hoe ik het uitzocht.** Ik heb naar de foutmelding gekeken: "manifest does not exist" betekent dat Ollama
het model niet kent, niet dat mijn internet het niet deed. Toen werd het duidelijk: bge-m3 is een
Hugging Face-model. Dat haal je niet op met Ollama, maar `sentence-transformers` downloadt het zelf als je
het de eerste keer laadt.

**Les.** Ik had twee soorten modellen door elkaar gehaald. De STM (betekenis herkennen) en de LLM
(tekst schrijven) komen uit verschillende bronnen en draaien op verschillende manieren. Dit staat nu ook
duidelijk in de README, omdat de oude documentatie hier zelf fout was.

### De pet antwoordde niet

Alle servers draaiden (poort 9000 voor de pagina, 8888 voor de engine, 11434 voor Ollama), maar er kwam
geen antwoord. Ik ben stap voor stap gaan kijken: laadt de pagina? Ja. Reageert de engine? Die bleef
hangen. De oorzaak was dat de engine op Ollama wachtte en Ollama het model nog moest laden.

Dit was voor mij een belangrijk inzicht: **als één onderdeel traag of uit is, mag de hele pet niet stil
vallen.** Daar komt later de fallback uit voort (zie dag 4).

### Spraak: blijven luisteren lukte niet

**Wat ik wilde.** Ctrl+Enter = luistermodus aan, nog een keer = terug naar typen. Plus een microfoonknop.

**Wat fout ging.** De luistermodus ging steeds vanzelf weer uit. De tekstballon zei "Ik luister..." en
sprong dan terug naar typen. De microfoonknop werd niet rood.

**Hoe ik het oploste.** Ik heb het debuglog bekeken in plaats van te gokken:

```
[11:21:07] Microfoon: AAN
[11:21:07] Spraakherkenning fout: network
[11:21:08] Luister mode: AAN
```

Er zaten twee problemen door elkaar:

1. Luisteren kon alleen als het chatvenster open stond (`if (!open) return;`). Stond het dicht, dan
   gebeurde er niets.
2. Elke fout zette de luistermodus meteen uit, dus de "network"-fout gooide hem er steeds uit.

**De echte oorzaak van "network".** De spraakherkenning van de browser stuurt je stem naar servers van
Google. Zonder internet werkt het niet. En zelfs met internet: ik wil niet dat stemmen van medewerkers
naar een extern bedrijf gaan. Dat botst met mijn eis van dag 1 dat alles lokaal blijft.

**Keuze: Vosk.** Er werd ook voorgesteld om spraakherkenning via Ollama te doen, maar Ollama is een
taalmodel en doet geen spraak naar tekst. Ik heb gekozen voor Vosk: dat werkt offline, er is een klein
Nederlands model (ca. 50 MB) en het draait gewoon op de laptop. Nadeel: een extra server (poort 5555)
en een extra model om te downloaden. Daarom moest het startscript dat model ook zelf kunnen ophalen.

---

## Dag 3 – 27 november ('s nachts): Vosk wil niet, en ik moet terug naar klein

### "Vosk niet bereikbaar"

Dit was het probleem waar ik het langst mee bezig ben geweest.

**Wat ik zag.**

```
[01:13:42] Audio opgenomen: 53816 bytes
[01:13:42] Sending audio to Vosk server on port 5555...
[01:13:42] Vosk error: NetworkError when attempting to fetch resource.
```

**Wat ik eerst dacht.** Dat de Vosk-server niet draaide. Soms was dat ook zo: als het venster dicht was,
was hij weg. Maar ook met een draaiende server bleef de fout komen. Bij een test vanaf de opdrachtprompt
reageerde Vosk wél. Dus de server werkte, maar de browser kon er niet bij.

**Waar ik vastliep.** Het woord "NetworkError" stuurde me de verkeerde kant op. Ik zocht naar een
netwerkprobleem, maar dat was het niet. Hier kwam ik zelf niet uit en heb ik een AI-assistent laten
meekijken. Toen bleek dat er twee oorzaken waren:

1. **CORS.** De pagina draait op poort 9000 en Vosk op 5555. Voor de browser zijn dat twee verschillende
   websites, en die mogen niet zomaar met elkaar praten. De Vosk-server moest dat expliciet toestaan
   (`flask-cors`).
2. **Het verkeerde audioformaat.** In de code stond `new Blob(audioChunks, { type: 'audio/wav' })`. Dat
   *zegt* dat het WAV is, maar de browser neemt op in WebM. Een label veranderen verandert het bestand niet.
   Vosk kan geen WebM lezen.

**De keuze voor de oplossing.** Er waren twee opties:

- `ffmpeg` installeren op de server om WebM om te zetten. Werkt, maar dan moet iedereen die het project
  gebruikt nóg een programma installeren.
- De browser zelf laten omzetten naar WAV van 16 kHz mono, wat Vosk verwacht.

Ik koos de tweede (`toWav16k` in `app.js`): geen extra installatie, en de server blijft simpel.

**Nog een valkuil: de cache.** Na een aanpassing zag ik soms nog de oude foutmelding, omdat de browser
de oude `app.js` bewaarde. Nu staat er een versienummer achter het script (`app.js?v=...`) en weet ik
dat Ctrl+F5 de cache leegt.

### Het startscript

`start_all_v7.bat` startte de servers, maar de browser opende op `http://127.0.0.1:5555` (de Vosk-server)
in plaats van op de pet-pagina. En je kon niet zien of alles echt draaide. Nu wacht het script tot elk
onderdeel antwoordt, laat het de status zien en opent het pas daarna de goede pagina. Oude processen op
dezelfde poorten worden eerst opgeruimd, anders krijg je "poort al in gebruik".

### Stoppen en opnieuw kijken

Rond half twee 's nachts merkte ik dat het project uit de hand liep. Er kwamen steeds nieuwe bestanden
bij: een nieuwe HTML-pagina (`index_new.html`), een nieuw startscript, losse documentatie. Spraak was er
even helemaal uit gehaald. En de pet zelf, waar het allemaal om ging, opende geen tekstvak meer als je
erop klikte.

**Wat ik toen deed.** Ik heb het doel opnieuw opgeschreven en alles wat er niet bij hoorde eruit gehaald:

- het moet werken in de bestaande pet-pagina, niet in een nieuwe pagina,
- CSS hoort in `style.css` en JavaScript in `app.js`, niet door de HTML heen,
- geen documentatie zolang de code nog verandert,
- klein en simpel houden.

**Les.** Meer bouwen is niet hetzelfde als vooruitgang. Het snelst kwam ik verder door eerst iets terug te
draaien en daarna één ding tegelijk te doen.

### De knoppen

Er stond ineens een losse knop met een "D" in beeld waar ik niet om had gevraagd. Ik heb precies
vastgelegd wat waar hoort:

- **linksonder:** sneltoetsen (Ctrl+Enter = luisteren),
- **rechtsboven:** wat de AI denkt en doet, met tijd en datum (het debugpaneel).

Ik zie dat debugpaneel als een gereedschap voor mezelf. Zonder dat paneel had ik de "network"-fout en de
Vosk-fout nooit kunnen vinden. Daarom moeten ook de foutmeldingen van de microfoon daarin komen.

### "De AI is te simpel"

Toen alles weer werkte, bleek de AI alleen nog op trefwoorden te werken. Als ik zei "ik heb een probleem
met mijn team", kwam er een standaardzin terug. Ik had het zó klein gemaakt dat het doel van dag 1 eruit
was. Dus weer uitbreiden, maar nu stap voor stap en op de juiste plek.

---

## Dag 4 – 27 november: de engine robuust maken

### Een pipeline die altijd antwoord geeft

Het inzicht van dag 2 (de pet mag niet stilvallen) heb ik hier uitgewerkt. Elke stap heeft een
terugvaloptie:

| Stap | Als het niet werkt |
|---|---|
| Trefwoorden (`rules.py`) | Werkt altijd, geen AI nodig |
| STM | Engine draait door op alleen trefwoorden; de STM doet mee zodra hij geladen is |
| Ollama | Antwoord via een vast sjabloon |

**Waarom trefwoorden blijven.** Ik had ze kunnen weggooien nu er een STM is. Maar de STM moet bij de
eerste keer 2 GB downloaden en laden. In die tijd, of op een computer zonder dat model, moet de pet nog
steeds iets zinnigs zeggen. De trefwoorden zijn het vangnet.

**Problemen die ik tegenkwam en hoe ik ze heb afgevangen:**

- **Ollama uit = elke vraag wacht op een time-out.** Opgelost met een pauze: na een mislukte poging
  probeert de engine het pas na 30 seconden opnieuw. Ondertussen komt het sjabloonantwoord meteen.
- **Traag is niet hetzelfde als uit.** Een time-out betekent soms alleen dat het model nog laadt. Dan
  markeer ik Ollama niet als offline, anders zou hij onterecht 30 seconden overgeslagen worden.
- **De LLM noemde soms de verkeerde dienst, of begon over "de JSON" en "de gegevens".** Daarom controleert
  de code het antwoord (`answer_ok`): staat de aanbevolen dienst er niet in, dan wordt het sjabloon gebruikt.
- **De LLM kan prijzen, telefoonnummers of diensten verzinnen.** De regels daartegen (`HARDE_REGELS`) staan
  in de code en niet in het persoonlijkheidsbestand van Tsundere. Wie de toon van de pet aanpast, kan zo
  niet per ongeluk de veiligheidsregels weghalen.
- **"Loopbaan" telde dubbel**, want het trefwoord "baan" zit erin. Nu telt een kort trefwoord niet mee
  als het binnen een langer gevonden trefwoord valt.
- **Eén bericht, twee vragen.** "Ik heb stress en mijn team werkt slecht samen" gaat over twee dingen. Het
  bericht wordt nu opgeknipt in losse behoeften, en elke behoefte krijgt een eigen dienst.

**Getallen in een bestand.** Alle drempels (wanneer is een match sterk, wanneer is er te weinig informatie)
staan in `config.json`. Het zijn startwaarden. Ik weet nog niet of ze goed zijn; dat moet blijken uit echte
vragen. Daarom wil ik ze kunnen aanpassen zonder de code te veranderen.

### Opruimen en meegeven

Er lagen zes losse documenten uit verschillende fases die elkaar tegenspraken. Er stond bijvoorbeeld nog
`ollama pull BAAI/bge-m3` in (zie dag 2), een verwijzing naar `index_new.html` die niet meer bestaat, en
de bewering dat het "production-ready" was. Dat klopt niet: er is geen inlog en het draait alleen op
`localhost`. Het is een prototype.

Ik heb er één handleiding van gemaakt (`README.md`), plus een korte `STARTEN.md` voor iemand die het
alleen wil gebruiken. De oude documenten staan in `docs/archief_v7/`, met een briefje waarom ze verouderd
zijn. Ook `test_speech.html` is weg: die werkte niet meer met de nieuwe `app.js`, en een kapotte testpagina
is erger dan geen testpagina.

**De vraag die ik mezelf stelde:** kan ik deze map aan een vriend geven en werkt het dan? Om dat te kunnen
zeggen, heb ik nagekeken dat de engine niets nodig heeft van buiten de map. Daarna heb ik opgeschreven wat
er wél apart geïnstalleerd moet worden (Python, Ollama, de pakketten) en wat er de eerste keer gedownload
wordt. Het startscript heet nu `start_all_ai.bat`, zodat de naam zegt wat het doet.

### Het gezicht van Tsundere

Tsundere had al gezichtjes (`0_0`, `^_^`, `o_o`, ...), maar ze deden weinig. Het denkgezicht stond er
bijvoorbeeld maar 0,75 seconde, terwijl een antwoord via Ollama soms 15 seconden duurt. Dan kijkt ze dus
al lang weer gewoon terwijl ze nog bezig is, en lijkt het alsof ze vastgelopen is.

**Wat ik veranderd heb.** Het gezicht volgt nu wat er echt gebeurt:

| Situatie | Gezicht |
|---|---|
| Je opent het invoerveld | `^_^` blij |
| Ze wacht op de engine | `o_o` denken, **tot het antwoord er is** |
| Ze vond een sterke match | `¬ᴗ¬` stiekem trots (het is tenslotte een tsundere) |
| Ze vond iets, maar niet zeker | `^_^` blij |
| Ze snapt de vraag niet en stelt een vervolgvraag | `?_?` verward |
| Engine of spraakserver niet bereikbaar | `T_T` verdrietig, en ze zakt wat in |
| De microfoon staat aan | `•_•` luisteren, met een rand die zacht "ademt" |
| Ze leest het antwoord voor | `0ᴗ0` praten |

**Waarom het gezicht uit de engine komt.** Ik laat het gezicht afhangen van wat de engine teruggeeft
(`onvoldoende_info` en `sterkte`), niet van de tekst van het antwoord. De engine weet zeker of de match
sterk was; de tekst kan van de LLM komen en is dus minder betrouwbaar. Zo betekent het gezicht ook
echt iets: als ze verward kijkt, weet je dat je je vraag beter moet uitleggen.

**Een valkuil.** Een gezicht dat "blijft staan tot er iets gebeurt" kan ook blijven hangen. Als je de
microfoon aan en meteen weer uit zet zonder iets te zeggen, komt er geen antwoord, en bleef ze dus voor
altijd luisteren-kijken. Daarom zet het uitzetten van de microfoon het gezicht nu ook terug.

---

## Wat ik hiervan geleerd heb

- **Lees de foutmelding letterlijk.** "Manifest does not exist" en "network" zeiden allebei iets anders
  dan ik eerst dacht. "NetworkError" was bijvoorbeeld een CORS- en formaatprobleem.
- **Meet in plaats van gokken.** Het debugpaneel en een test vanaf de opdrachtprompt lieten zien wélk
  onderdeel het probleem was. Zo wist ik dat Vosk wel werkte, maar de browser er niet bij kon.
- **Een label is geen formaat.** `type: 'audio/wav'` op een WebM-bestand zetten maakt er geen WAV van.
- **Laat de beslissing bij code die je kunt controleren.** Python kiest de dienst, de LLM verwoordt het
  alleen. Wat de LLM zegt, wordt gecontroleerd.
- **Ga uit van uitval.** Elk onderdeel dat kan uitvallen, heeft een plan B.
- **Klein houden is een keuze die je steeds opnieuw moet maken.** Ik ben één keer te groot gegaan en één
  keer te klein. Het werkte pas toen ik het doel opschreef en per stap controleerde of het daarbij hoorde.

## Wat nog open staat

- De drempels in `config.json` testen met echte vragen van medewerkers.
- Tekst naar spraak heb ik bewust uitgesteld tot de rest stabiel was. Het is nu de simpelste versie: de
  browser leest het antwoord voor (aan/uit te zetten). Ik moet nog testen hoe goed de Nederlandse stem
  klinkt op andere computers.
- Op een andere computer testen of `STARTEN.md` echt genoeg is.
