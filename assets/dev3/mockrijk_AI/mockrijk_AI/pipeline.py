"""De pipeline: wat er met een vraag gebeurt, van binnenkomen tot antwoord.

  1. interpretatie  wat heeft de persoon nodig?           regels (standaard) of LLM
  2. regels         welke trefwoorden staan erin?          altijd
  3. STM            welke diensten passen qua betekenis?   optioneel
  4. beslissing     welke diensten, in welke volgorde?     Python, altijd hetzelfde resultaat
  5. antwoord       vertel het in gewone taal              LLM, of een sjabloon als reserve

Het idee: de AI helpt met snappen en met praten, maar welke dienst het wordt
kiest altijd deze Python-code. Dan kun je elk advies narekenen en uitleggen.
"""
import json
import time

import rules
from catalogue import SERVICE_CATALOGUE

# standaard instellingen. wat in config.json staat wint, wat daar mist komt hiervandaan.
# uitleg per instelling: README.md hoofdstuk 7
DEFAULT_CFG = {
    "use_stm": True, "use_llm": True, "llm_interpretatie": False, "stm_model": "BAAI/bge-m3",
    "ollama_url": "http://localhost:11434", "ollama_model": "neural-chat", "ollama_timeout_s": 90,
    "rules_boost": 0.2,
    "thresholds": {"min_score": 0.30, "min_score_rules_only": 0.5, "weak_score": 0.45, "strong_score": 0.60,
                   "recommend_window": 0.12, "max_recommendations": 3, "multi_need_min": 0.45, "min_words": 3},
    "long_question_words": 25,
}


def load_config(path):
    """config.json inlezen, bovenop de standaard instellingen.

    Geen config.json? Dan gewoon de standaard. Kapot (komma vergeten ofzo)? Dan
    zeggen we dat en draaien we toch door.
    """
    cfg = json.loads(json.dumps(DEFAULT_CFG))   # echte kopie, anders verander je DEFAULT_CFG zelf ook
    try:
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
        for k, v in user.items():
            # "thresholds" samenvoegen ipv vervangen, dan hoef je in config.json
            # alleen de drempels te zetten die je anders wil
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"config.json niet leesbaar, standaardwaarden gebruikt: {e}")
    return cfg


# zegt de LLM een van deze woorden, dan praat hij over z'n eigen instructies ipv
# tegen de gebruiker. dan liever het sjabloon
BAD_MARKERS = ("json", "de gegevens", "mijn instructies", "deze regels", "achtergrond voor jou", "onvoldoende_info")


def answer_ok(answer, recs):
    """Checkt of het antwoord van de LLM wel bruikbaar is.

    Hij moet minstens 1 aanbevolen dienst noemen (hele naam, of een woord van 5+
    letters eruit zoals "teamcoaching") en mag niet over z'n instructies of
    "de gegevens" beginnen.
    """
    low = answer.lower()
    if any(b in low for b in BAD_MARKERS):
        return False
    if not recs:
        return True
    for r in recs:
        words = [w for w in r["name"].lower().replace("(", " ").replace(")", " ").split() if len(w) > 4]
        if r["name"].lower() in low or any(w in low for w in words):
            return True
    return False


def fallback_answer(recs, onvoldoende, vervolgvraag, modus):
    """Plan B als de LLM er niet is of onzin teruggeeft.

    Saai maar klopt altijd: noemt precies de diensten die de engine koos.
    """
    vraag = vervolgvraag or "Kun je iets meer vertellen over wat je precies nodig hebt?"
    if not recs:
        return "Hmm, daar kan ik zo geen passende dienst bij vinden. " + vraag
    if modus == "kort" or len(recs) == 1:
        text = f"Dat klinkt als iets voor {recs[0]['name']}. {recs[0]['action']}"
    else:
        text = "Ik zie een paar diensten die kunnen helpen:\n" + "\n".join(f"- {r['name']}: {r['action']}" for r in recs)
    return text + ("\n\n" + vraag if onvoldoende else "")


class Pipeline:
    """Doet de 5 stappen voor een vraag. engine.py maakt er 1 aan bij het opstarten.

    stm en llm mogen None zijn, dan draait alles op trefwoorden en het sjabloon.
    """
    def __init__(self, cfg, stm=None, llm=None):
        self.cfg, self.stm, self.llm = cfg, stm, llm
        self.catalogue = SERVICE_CATALOGUE
        self.by_id = {s["id"]: s for s in self.catalogue}   # snel een dienst pakken via z'n id
        self.last_debug = {}    # tussenstappen van de laatste vraag (voor /api/debug/last)

    def stm_on(self):
        """Mag de STM en kan hij al? (aan in config en klaar met laden)"""
        return bool(self.cfg["use_stm"] and self.stm is not None and self.stm.available)

    def llm_on(self):
        """Mag de LLM en kan hij? (aan in config en Ollama draait)"""
        return bool(self.cfg["use_llm"] and self.llm is not None and self.llm.available())

    # ---------------------------------------------------------------- stap 4: de beslissing
    def decide(self, text, interp, rule_res, stm_res, context):
        """Hier wordt beslist welke diensten we aanraden en hoe we dat zeggen.

        Geen AI hier: zelfde vraag = altijd zelfde uitkomst.

        Wat hij doet:
          1. elke dienst krijgt 1 score (STM + trefwoorden)
          2. de beste kiezen (max 3)
          3. per dienst: hoe zeker (sterk/redelijk/zwak) en bij welk stuk van de vraag
          4. gaat het om 1 persoon, een team of de organisatie
          5. weten we genoeg of moet Tsundere iets terugvragen
          6. kort antwoorden of uitgebreid
        """
        th, boost = self.cfg["thresholds"], self.cfg["rules_boost"]   # drempels + trefwoordbonus uit config.json
        use_stm = stm_res is not None                                 # deed de STM mee?

        # 1 score per dienst. met STM: betekenis-score + klein bonusje voor trefwoorden.
        # zonder STM: alleen de trefwoorden
        rows = []
        for s in self.catalogue:
            r = rule_res[s["id"]]
            m = stm_res["similarities"][s["id"]] if use_stm else None
            score = min(1.0, m + boost * r["score"]) if use_stm else r["score"]
            rows.append({"id": s["id"], "name": s["name"], "category": s["category"], "action": s["action"],
                         "score": round(score, 3), "regels": r["score"], "stm": m, "keyword_hits": r["hits"]})
        rows.sort(key=lambda x: -x["score"])   # beste bovenaan

        # de beste dienst + alles wat er net onder zit (binnen recommend_window).
        # zonder STM ligt de lat hoger, 1 los trefwoord kan ook toeval zijn
        min_score = th["min_score"] if use_stm else th["min_score_rules_only"]
        top = rows[0]
        recs = []
        if top["score"] >= min_score:
            # bv. beste = 0,70 en window = 0,12 -> alles vanaf 0,58 mag mee
            floor = max(min_score, top["score"] - th["recommend_window"])
            recs = [dict(r) for r in rows if r["score"] >= floor][: th["max_recommendations"]]

        # meerdere problemen in 1 vraag ("stress, en mijn team werkt slecht samen")?
        # dan mag de beste dienst per probleem er ook bij, als die goed genoeg scoort
        pn_list = stm_res["per_need"] if use_stm else rules.per_need(interp["behoeften"], self.catalogue)
        pn_min = th["multi_need_min"] if use_stm else th["min_score_rules_only"]
        for pn in pn_list:
            # alleen erbij als hij goed genoeg is, er nog plek is en hij er nog niet in staat
            if (pn["score"] >= pn_min and len(recs) <= th["max_recommendations"]
                    and all(r["id"] != pn["service_id"] for r in recs)):
                extra = dict(next(r for r in rows if r["id"] == pn["service_id"]))
                # op de hele vraag misschien matig, maar op dit ene probleem juist goed
                extra["score"] = max(extra["score"], pn["score"])
                recs.append(extra)

        # per aanbeveling: hoe zeker zijn we, en bij welk stuk van de vraag hoort hij
        for r in recs:
            r["sterkte"] = ("sterk" if r["score"] >= th["strong_score"]
                            else "redelijk" if r["score"] >= th["weak_score"] else "zwak")
            hit = [pn for pn in pn_list if pn["service_id"] == r["id"]]
            r["behoefte"] = hit[0]["behoefte"] if hit else None

        # wie heeft het probleem? eerst LLM, anders STM, anders de trefwoorden
        scope = interp.get("betrokkenen")
        if scope not in ("individu", "team", "organisatie"):
            scope = stm_res["scope"]["label"] if use_stm else rules.interpret(text)["betrokkenen"]

        # weten we genoeg? komt hier een reden bij, dan vraagt Tsundere door
        words = len(text.split())
        reden = []
        if words < th["min_words"]:
            reden.append("bericht is erg kort")
        if not recs:
            reden.append("geen dienst met voldoende overeenkomst")
        elif recs[0]["sterkte"] == "zwak":
            reden.append("overeenkomst is zwak")
        if interp.get("onvoldoende_info"):
            reden.append("AI vindt de vraag onvoldoende duidelijk")

        # kort of uitgebreid? managers, lange verhalen en vragen met meerdere
        # problemen krijgen de uitgebreide versie
        rol = str(context.get("rol", "")).lower()
        if (rol in ("manager", "leidinggevende")
                or words >= self.cfg["long_question_words"]
                or (len(recs) >= 2 and len(interp["behoeften"]) >= 2)):
            modus = "uitgebreid"
        else:
            modus = "kort"
        return {"rows": rows, "recs": recs, "scope": scope, "reden": reden,
                "onvoldoende_info": bool(reden), "modus": modus, "status": "ok" if recs else "no_match"}

    # ---------------------------------------------------------------- de hele stroom
    def run(self, text, context=None, previous_text=""):
        """1 vraag verwerken en alles teruggeven (zie README.md hoofdstuk 8).

        Dit roept engine.py aan bij elke vraag. Loopt de 5 stappen af en houdt bij
        hoe lang elke stap duurt en waar hij moest terugvallen.
        """
        t0 = time.time()
        context = context if isinstance(context, dict) else {}
        # was het vorige antwoord een vervolgvraag? dan oud + nieuw samen lezen,
        # anders snapt hij "het gaat om mijn team" niet na "ik heb een probleem"
        analysis = (previous_text.strip() + ". " + text) if previous_text.strip() else text
        notes, ms = [], {}   # notes = waarom hij terugviel, ms = tijd per stap

        # 1. snappen wat er gevraagd wordt: standaard met trefwoorden. alleen als
        #    llm_interpretatie aan staat mag de LLM het eerst proberen
        t = time.time()
        interp = None
        if self.cfg.get("llm_interpretatie") and self.llm_on():
            try:
                interp = self.llm.interpret(analysis, context)
            except Exception as e:
                notes.append(f"LLM-interpretatie mislukt: {e}")
            if interp is None:
                notes.append("LLM gaf geen bruikbare interpretatie: regels gebruikt")
        if interp is None:
            interp = rules.interpret(analysis)
        ms["interpretatie"] = round((time.time() - t) * 1000)

        # 2. trefwoorden zoeken, in de vraag en in wat stap 1 eruit haalde
        needs = interp["behoeften"] or [analysis]
        kw = interp.get("sleutelwoorden") or []
        rule_res = rules.score(analysis + " " + " ".join(needs) + " " + " ".join(kw), self.catalogue)
        if not kw:   # stap 1 had geen sleutelwoorden? dan laten we zien wat de trefwoorden vonden
            interp["sleutelwoorden"] = sorted({h for r in rule_res.values() for h in r["hits"]})

        # 3. STM, als die geladen is. gaat het mis dan gewoon zonder
        t = time.time()
        stm_res = None
        if self.stm_on():
            try:
                stm_res = self.stm.analyse(analysis, needs)
            except Exception as e:
                notes.append(f"STM mislukt, regels gebruikt: {e}")
        ms["stm"] = round((time.time() - t) * 1000)

        # 4. beslissen
        d = self.decide(analysis, interp, rule_res, stm_res, context)
        recs = d["recs"]

        # 5. antwoord. de LLM krijgt alleen het besluit van stap 4, dus hij kan
        #    niks anders aanraden dan wat de engine koos
        t = time.time()
        answer, llm_answer = "", False
        if self.llm_on():
            facts = {
                "vraag": analysis, "modus": d["modus"], "betrokkenen": d["scope"],
                "gegevens_van_medewerker": context,
                "interpretatie": {"behoeften": interp["behoeften"], "context": interp["context"],
                                  "sleutelwoorden": interp.get("sleutelwoorden", [])},
                "onvoldoende_info": d["onvoldoende_info"], "reden": d["reden"],
                "vervolgvraag": interp.get("vervolgvraag", ""),
                "aanbevelingen": [{"naam": r["name"], "categorie": r["category"],
                                   "omschrijving": self.by_id[r["id"]]["description"], "actie": r["action"],
                                   "sterkte": r["sterkte"], "voor_behoefte": r["behoefte"]} for r in recs],
            }
            try:
                answer = self.llm.respond(facts, d["modus"])
                # laatste check: noemt hij wel echt de gekozen dienst?
                if answer and not answer_ok(answer, recs):
                    notes.append("LLM-antwoord klopte niet met het besluit van de engine: sjabloon gebruikt")
                    answer = ""
                llm_answer = bool(answer)
            except Exception as e:
                notes.append(f"LLM-antwoord mislukt: {e}")
            if not answer and not any("sjabloon" in n for n in notes):
                notes.append("LLM-antwoord leeg: sjabloon gebruikt")
        if not answer:
            answer = fallback_answer(recs, d["onvoldoende_info"], interp.get("vervolgvraag", ""), d["modus"])
        ms["antwoord"] = round((time.time() - t) * 1000)
        ms["totaal"] = round((time.time() - t0) * 1000)

        # dit gaat terug naar de pagina
        modules = {"regels": True, "stm": stm_res is not None, "llm_interpretatie": interp.get("bron") == "llm",
                   "llm_antwoord": llm_answer, "notities": notes}
        top = recs[0] if recs else None
        result = {
            "status": d["status"], "input": text, "modus": d["modus"], "scope": d["scope"],
            "onvoldoende_info": d["onvoldoende_info"], "reden": d["reden"],
            "vervolgvraag": interp.get("vervolgvraag", ""),
            "extractie": {   # wat er uit het bericht gehaald is (door AI of trefwoorden)
                "bron": interp.get("bron", "regels"), "behoeften": interp["behoeften"],
                "sleutelwoorden": interp.get("sleutelwoorden", []), "context": interp.get("context", ""),
                "betrokkenen": d["scope"]},
            "recommendations": [{k: r[k] for k in ("id", "name", "category", "action", "score", "sterkte", "behoefte", "keyword_hits")}
                                for r in recs],
            # oude velden (alleen de 1e aanbeveling), voor dingen die die nog verwachten
            "matched_service": top["name"] if top else None,
            "service_id": top["id"] if top else None,
            "confidence": top["score"] if top else 0,
            "action": top["action"] if top else None,
            "ai_response": answer, "modules": modules, "timing_ms": ms,
        }
        # alle tussenstappen voor het debugpaneel. wordt nergens opgeslagen
        stm_dbg = None
        if stm_res:
            best = sorted(stm_res["similarities"].items(), key=lambda kv: -kv[1])[:3]
            stm_dbg = {"top3": dict(best), "per_need": stm_res["per_need"], "scope": stm_res["scope"]}
        result["debug"] = {
            "invoer": {"text": text, "previous_text": previous_text, "context": context},
            "interpretatie": interp,
            "regels": {k: v for k, v in rule_res.items() if v["hits"]},
            "stm": stm_dbg,
            "beslissing": {"modus": d["modus"], "scope": d["scope"], "status": d["status"],
                           "onvoldoende_info": d["onvoldoende_info"], "reden": d["reden"],
                           "ranking": [{"id": r["id"], "score": r["score"], "regels": r["regels"], "stm": r["stm"]}
                                       for r in d["rows"][:5]]},
            "modules": modules, "timing_ms": ms,
        }
        self.last_debug = result["debug"]
        return result
