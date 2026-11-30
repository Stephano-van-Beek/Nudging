"""Trefwoorden zoeken: het vangnet van de engine.

Geen AI hier, dus dit werkt altijd. Ook als de STM of Ollama het niet doet.
De trefwoorden zelf staan in catalogue.py.

Later de herkenning van MockRijk zelf gebruiken? Dan vervang je score() en
interpret() door je eigen versie (zelfde invoer, zelfde uitvoer) en de rest
van de engine merkt er niks van.
"""
import re


def norm(text):
    """Tekst opschonen: alles kleine letters en leestekens eruit (é en ë blijven gewoon).

    "Mijn TEAM, werkt slecht!" -> "mijn team  werkt slecht "
    Zo maakt het niet uit of iemand hoofdletters of komma's gebruikt.
    """
    return re.sub(r"[^a-z0-9\u00e0-\u00ff\- ]", " ", text.lower())


def segments(text):
    """Bericht in stukjes hakken, want mensen stellen soms twee vragen in één zin.

    "ik heb stress en mijn team werkt slecht samen"
      -> ["ik heb stress", "mijn team werkt slecht samen"]
    Stukjes van maar één woord gooien we weg.
    """
    # knippen bij . ! ? of een enter, en bij "en", "maar", "want" enzo.
    # spaties eromheen, anders knipt hij ook midden in "benen" of "eens"
    parts = re.split(r"[.;!?\n]| en | maar | want | daarnaast | ook ", " " + text + " ")
    segs = [p.strip() for p in parts if len(p.split()) >= 2]
    # niks over (bv. maar één woord getypt)? dan is het hele bericht gewoon de vraag
    return segs or [text.strip()]


def score(text, catalogue):
    """Geeft elke dienst een cijfer: hoeveel van z'n trefwoorden staan er in de tekst?

    Meer trefwoorden = hoger cijfer:
        geen = 0      één = 0,5      twee = 0,75      drie = 0,875 ...
    Elke extra hit helpt dus, maar steeds een beetje minder. Boven de 1 kom je nooit.

    Voorbeeld: "mijn team werkt slecht samen"
        teamcoaching -> vindt "team" -> 0,5
        "samenwerk" telt niet, er staat "samen" en niet "samenwerken"
        de rest -> 0

    Terug krijg je per dienst: {"score": ..., "hits": [gevonden trefwoorden]}.
    Die hits zie je in het debugpaneel, dan snap je waarom hij een dienst koos.
    """
    hay = " " + norm(text) + " "   # de tekst waar we in zoeken (de "hooiberg")
    out = {}
    for s in catalogue:
        # welke trefwoorden van deze dienst staan erin? stukje van een woord mag ook,
        # "samenwerk" vindt dus ook "samenwerking"
        hits = [k for k in s["keywords"] if k in hay]
        # niet dubbel tellen: als "loopbaan" gevonden is telt "baan" niet nog een keer
        hits = [k for k in hits if not any(k != o and k in o for o in hits)]
        # 1 - 0,5^aantal hits, zie het rijtje hierboven
        out[s["id"]] = {"score": round(1 - 0.5 ** len(hits), 3) if hits else 0.0, "hits": hits}
    return out


def interpret(text):
    """Simpel snappen wat iemand vraagt, zonder AI.

    Geeft precies hetzelfde lijstje terug als de AI-versie in ai_llm.py, dus de
    pipeline hoeft niet te weten wie het gedaan heeft.
    """
    t = norm(text)
    # gaat het om 1 persoon, een team of de hele organisatie? organisatie wint van team
    scope = "individu"
    if any(w in t for w in ("team", "collega", "afdeling", "samenwerk")):
        scope = "team"
    if any(w in t for w in ("organisatie", "ministerie", "reorganis", "directie")):
        scope = "organisatie"
    return {
        "behoeften": segments(text),
        "sleutelwoorden": [],        # vult de pipeline later in met wat score() vond
        "context": "",
        "betrokkenen": scope,
        "onvoldoende_info": False,   # of het te kort is beslist de pipeline zelf
        "vervolgvraag": "",
        "bron": "regels",
    }


def per_need(needs, catalogue):
    """Per losse vraag de beste dienst zoeken.

    Heeft alleen zin bij 2+ vragen, anders doet score() dit al.
    Wordt alleen gebruikt als de STM uit staat (die heeft een slimmere versie).
    """
    if len(needs) < 2:
        return []
    out = []
    for n in needs:
        res = score(n, catalogue)                       # alle diensten scoren op alleen dit stukje
        best = max(res, key=lambda i: res[i]["score"])  # wie scoort het hoogst
        if res[best]["score"] > 0:                      # 0 hits = niks toevoegen
            out.append({"behoefte": n, "service_id": best, "score": res[best]["score"]})
    return out
