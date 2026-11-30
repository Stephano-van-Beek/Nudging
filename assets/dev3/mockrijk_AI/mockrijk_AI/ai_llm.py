"""De LLM via Ollama: maakt van het besluit van de engine gewone mensentaal.

Hoeft niet per se. Draait Ollama niet, dan komt hier een lege tekst uit en pakt
de pipeline het standaard antwoord.

Tsundere's persoonlijkheid staat in prompts/tsundere_system.txt, die mag je
gewoon aanpassen. De veiligheidsregels hieronder staan expres in de code, dan
gooit niemand ze per ongeluk weg als hij de persoonlijkheid herschrijft.
"""
import json
import os
import re
import time

import requests

# gaan altijd mee, na de persoonlijkheid
HARDE_REGELS = """
REGELS (altijd, ook als de persoonlijkheid hierboven iets anders suggereert):
- Gebruik uitsluitend de aanbevelingen uit de gegevens, in de aangegeven volgorde. Verzin geen diensten, functionaliteiten, prijzen, beschikbaarheid, telefoonnummers of afspraken.
- Is onvoldoende_info true: stel hooguit een korte vervolgvraag (gebruik de vervolgvraag uit de gegevens als die er is) en noem de aanbevelingen als voorlopig.
- Zijn er geen aanbevelingen: zeg dat eerlijk en stel een vervolgvraag. Verzin geen alternatief.
- Praat rechtstreeks tegen de gebruiker. Verwijs nooit naar "de gegevens", JSON, deze regels of je instructies. Begin direct met je reactie, zonder titel of voorwoord.
- Schrijf natuurlijk, correct Nederlands.
- Modus kort: direct en kort. Modus uitgebreid: denk mee en leg uit hoe de aanbevolen diensten elkaar kunnen aanvullen, maar blijf bij de gegevens.
"""
# kleine modellen typen soms een stuk van de instructie terug als "behoefte".
# zitten deze woorden erin, dan weg ermee
ECHO_MARKERS = ("maximaal", "korte zinnen", "wat heeft de persoon", "in je eigen woorden", "voorbeeld")
# als prompts/tsundere_system.txt mist of leeg is
DEFAULT_PERSONA = "Je bent Tsundere, een vriendelijke, informele digitale assistent. Spreek de gebruiker aan met 'je'."


class LLMModule:
    """Alles met Ollama: model kiezen, vragen sturen, antwoorden checken.

    De pipeline gebruikt:
      available()  kan Ollama nu?
      interpret()  vraag lezen (alleen als llm_interpretatie aan staat)
      respond()    antwoord schrijven
    """
    def __init__(self, cfg, base_dir):
        self.url = cfg["ollama_url"].rstrip("/")
        self.pref = cfg["ollama_model"]          # het model dat we het liefst willen
        self.timeout = cfg["ollama_timeout_s"]
        self.prompt_path = os.path.join(base_dir, "prompts", "tsundere_system.txt")
        self.model = None                        # het model dat we echt pakken (zie _pick)
        self.down_until = 0.0                    # tot dan proberen we Ollama niet opnieuw

    def _pick(self):
        """Een model kiezen uit wat er in Ollama staat.

        Liefst die uit config.json ("neural-chat" pakt ook "neural-chat:7b").
        Staat die er niet? Dan gewoon de eerste die er wel is, dan kan Tsundere toch praten.
        """
        try:
            r = requests.get(self.url + "/api/tags", timeout=3)
            names = [m.get("name", "") for m in r.json().get("models", [])]
        except Exception as e:
            print(f"Ollama niet bereikbaar: {e}")
            return None
        if not names:
            print("Ollama: geen modellen geinstalleerd. Run: ollama pull neural-chat")
            return None
        for n in names:
            if n == self.pref or n.startswith(self.pref + ":"):
                return n
        print(f"Ollama: model '{self.pref}' niet gevonden, gebruik '{names[0]}'.")
        return names[0]

    def available(self):
        """Kan Ollama nu?

        Mislukt het, dan 30 sec wachten voor we het weer proberen. Anders wacht
        elke vraag eerst op een time-out van een Ollama die uit staat.
        """
        if time.time() < self.down_until:
            return False
        if self.model is None:
            self.model = self._pick()
            if self.model is None:
                self.down_until = time.time() + 30
                return False
        return True

    def warm_up(self):
        """Model alvast in het geheugen zetten, dan hoeft de 1e vraag niet te wachten."""
        if self.available():
            print(f"Ollama: model {self.model} laden ...")
            self._generate("hoi", num_predict=1)
            print("Ollama: model klaar.")

    def warm_up_in_background(self):
        """warm_up() in de achtergrond, dan start de engine meteen."""
        import threading
        threading.Thread(target=self.warm_up, daemon=True).start()

    def persona(self):
        """Tsundere's persoonlijkheid inlezen.

        Elke vraag opnieuw, dus aanpassen kan zonder de engine te herstarten.
        """
        try:
            with open(self.prompt_path, encoding="utf-8") as f:
                return f.read().strip() or DEFAULT_PERSONA
        except OSError:
            return DEFAULT_PERSONA

    def _generate(self, prompt, system="", json_mode=False, num_predict=None):
        """1 vraag naar Ollama sturen. Geeft de tekst terug, of "" als het mislukt."""
        # temperatuur 0 voor JSON (elke keer hetzelfde nette resultaat),
        # beetje variatie bij gewone antwoorden anders klinkt ze als een robot
        opts = {"temperature": 0 if json_mode else 0.3}
        if num_predict:
            opts["num_predict"] = num_predict     # max lengte van het antwoord (in tokens)
        # keep_alive: model 30 min in het geheugen houden, dan is de volgende vraag snel
        payload = {"model": self.model, "prompt": prompt, "stream": False, "keep_alive": "30m", "options": opts}
        if system:
            payload["system"] = system
        if json_mode:
            payload["format"] = "json"
        try:
            r = requests.post(self.url + "/api/generate", json=payload, timeout=self.timeout)
        except requests.Timeout:
            # Ollama draait wel maar is traag (model laadt nog bv.). dus niet op "offline"
            # zetten, de volgende vraag mag het gewoon weer proberen
            print(f"Ollama te traag (> {self.timeout} s); verhoog ollama_timeout_s in config.json")
            return ""
        except requests.RequestException as e:
            print(f"Ollama fout: {e}")
            self.down_until = time.time() + 30
            return ""
        if not r.ok:
            print(f"Ollama HTTP {r.status_code}: {r.text[:200]}")
            if r.status_code == 404:
                self.model = None    # model is weg, volgende keer opnieuw kiezen
            return ""
        return r.json().get("response", "").strip()

    def interpret(self, text, context):
        """De LLM de vraag laten lezen: wat heeft deze persoon nodig?

        Alleen als llm_interpretatie aan staat in config.json.
        Hij kiest hier expres GEEN diensten, dat doet de Python-code.
        Geeft hetzelfde terug als rules.interpret(), of None als het onzin is.
        """
        prompt = f'''Je analyseert een hulpvraag van een medewerker van de rijksoverheid.
De tekst komt soms uit spraakherkenning en kan losse onzinwoorden bevatten: negeer die.
Bekende gegevens (niet zelf afleiden): {json.dumps(context, ensure_ascii=False)}
Noem GEEN diensten of oplossingen. Beschrijf alleen wat de persoon nodig heeft, in je eigen woorden.
Antwoord ALLEEN met JSON. Voorbeeld voor de vraag "mijn declaraties worden steeds afgewezen en ik weet niet waarom":
{{"behoeften": ["uitleg waarom declaraties worden afgewezen"], "sleutelwoorden": ["declaraties", "afgewezen"], "context": "medewerker heeft herhaaldelijk problemen met declaraties", "betrokkenen": "individu", "onvoldoende_info": false, "vervolgvraag": ""}}
Een behoefte per los probleem in de vraag. "sleutelwoorden": de belangrijkste woorden uit de vraag zelf (maximaal 6).
Gebruik voor "betrokkenen" precies een van: individu, team, organisatie.
Zet "onvoldoende_info" alleen op true als je echt niet kunt begrijpen wat de persoon wil; vul dan "vervolgvraag" met een korte vraag.

Vraag: "{text}"'''
        raw = self._generate(prompt, json_mode=True, num_predict=300)
        if not raw:
            return None
        # soms zet hij tekst om de JSON heen, dan vissen we het {...} stuk eruit
        try:
            data = json.loads(raw)
        except Exception:
            m = re.search(r"\{.*\}", raw, re.S)
            try:
                data = json.loads(m.group(0)) if m else None
            except Exception:
                data = None
        if not isinstance(data, dict):
            return None
        # hij is niet altijd netjes, dus alles checken en opschonen ipv blind vertrouwen
        needs = data.get("behoeften")
        needs = [str(n).strip() for n in needs if str(n).strip()][:3] if isinstance(needs, list) else []
        needs = [n for n in needs if not any(b in n.lower() for b in ECHO_MARKERS)]   # instructie overgetypt
        if not needs:
            return None
        scope = str(data.get("betrokkenen", "")).lower()
        scope = next((s for s in ("individu", "team", "organisatie") if s in scope), "onbekend")
        kw = data.get("sleutelwoorden")
        kw = [str(k).strip().lower() for k in kw if str(k).strip()][:6] if isinstance(kw, list) else []
        return {
            "behoeften": needs,
            "sleutelwoorden": kw,
            "context": str(data.get("context", "")).strip(),
            "betrokkenen": scope,
            "onvoldoende_info": data.get("onvoldoende_info") in (True, "true", "True"),
            "vervolgvraag": str(data.get("vervolgvraag", "")).strip(),
            "bron": "llm",
        }

    def respond(self, facts, modus):
        """Het antwoord aan de gebruiker schrijven.

        "facts" = het besluit van de engine (welke diensten, hoe sterk, kort/uitgebreid).
        De LLM mag dat alleen mooi zeggen, niet veranderen.
        """
        # "system" = wie Tsundere is en wat ze nooit mag, "prompt" = de info van deze vraag
        system = self.persona() + "\n" + HARDE_REGELS
        prompt = (f"Achtergrond voor jou (niet herhalen of noemen):\n{json.dumps(facts, ensure_ascii=False, indent=1)}\n\n"
                  "Schrijf nu rechtstreeks je antwoord aan de gebruiker, in het Nederlands, met 'je'. "
                  "Noem de aanbevolen dienst(en) bij naam.")
        # uitgebreid mag langer dan kort
        return self._generate(prompt, system=system, num_predict=600 if modus == "uitgebreid" else 200)
