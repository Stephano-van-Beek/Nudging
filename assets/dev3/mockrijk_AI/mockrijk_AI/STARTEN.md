# Tsundere starten

Een korte handleiding om Tsundere op je eigen Windows-computer aan de praat te krijgen.
Wil je weten hoe alles werkt? Lees dan [README.md](README.md).

## Stap 1 – Eenmalig installeren

Dit hoef je maar één keer te doen.

**Python**

1. Download Python van <https://www.python.org/downloads/>.
2. Zet bij het installeren een vinkje bij **"Add python.exe to PATH"**. Doe je dat niet, dan werkt
   het startscript niet.

**Ollama** (het taalmodel waarmee Tsundere praat)

1. Download Ollama van <https://ollama.com> en installeer het.
2. Open een opdrachtprompt (Windows-toets, typ `cmd`, Enter) en typ:
   ```
   ollama pull neural-chat
   ```
   Dit downloadt ongeveer 4 GB. Wacht tot het klaar is.

**De Python-pakketten**

1. Open de map `mockrijk_AI` in Verkenner.
2. Klik in de adresbalk bovenin, typ `cmd` en druk op Enter. Er opent een opdrachtprompt in deze map.
3. Typ:
   ```
   pip install -r requirements_ai.txt
   ```
   Ook dit duurt even (een paar GB).

## Stap 2 – Starten

Dubbelklik op **`start_all_ai.bat`** in de map `mockrijk_AI`.

Dan gebeurt er het volgende:

1. Er openen drie zwarte vensters: **Engine**, **Vosk** en **Web**. Laat ze openstaan; als je ze
   sluit, stopt Tsundere.
2. Het startscript wacht tot alles draait en laat de status zien.
3. Je browser opent vanzelf op
   **<http://localhost:9000/MockRijk_Pet_Only_Light.html>**.
   Gebeurt dat niet, plak dat adres dan zelf in je browser.

De allereerste keer worden nog twee modellen gedownload (ongeveer 2 GB). Je hebt dan dus internet nodig
en moet even geduld hebben. Ook de eerste vraag kan wat langer duren.

## Stap 3 – Gebruiken

- **Klik op Tsundere** om het invoerveld te openen.
- **Typ je vraag** en druk op Enter, bijvoorbeeld: *"Mijn team werkt slecht samen"*.
- **Inspreken:** klik op 🎤 of druk op Ctrl+Enter. Nog een keer drukken = stoppen en versturen.
  De browser vraagt de eerste keer om toegang tot je microfoon.
- **🔍 rechtsboven** laat zien wat er achter de schermen gebeurt.

## Stoppen

Sluit de drie zwarte vensters (Engine, Vosk en Web).

## Werkt iets niet?

| Wat je ziet | Wat je kunt doen |
|---|---|
| Het startscript zegt dat `python` niet gevonden is | Python opnieuw installeren, met het vinkje bij "Add to PATH". |
| "Ik kan mijn engine niet bereiken" | Kijk in het venster **Engine** of daar een foutmelding staat. |
| Tsundere geeft alleen korte standaardzinnen | Ollama draait niet. Start Ollama via het Startmenu en probeer het opnieuw. |
| "Spraakserver niet bereikbaar" | Het venster **Vosk** is gesloten of gecrasht. Start `start_all_ai.bat` opnieuw. |
| De browser opent niet | Ga zelf naar <http://localhost:9000/MockRijk_Pet_Only_Light.html>. |

Meer hulp staat in [README.md](README.md), hoofdstuk 12.
