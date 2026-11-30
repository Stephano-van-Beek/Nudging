"""Alle diensten die Tsundere kan aanraden.

Dienst erbij of iets aanpassen? Alleen dit bestand veranderen en de engine
herstarten. Per dienst:

  id           vaste unieke naam (geen spaties), voor intern en de API
  name         wat de gebruiker te zien krijgt
  category     onder welke groep hij valt
  description  korte omschrijving. hier vergelijkt de STM de vraag mee, dus schrijf
               het zoals een medewerker het zelf zou zeggen
  keywords     trefwoorden voor rules.py. stukjes woorden mogen ("samenwerk" vindt
               ook "samenwerking"), maar niet te kort anders matchen ze overal op
  action       wat de volgende stap is, komt in het antwoord
"""

SERVICE_CATALOGUE = [
    {
        "id": "loopbaanbegeleiding",
        "name": "Loopbaanbegeleiding",
        "category": "Loopbaan- en Talentontwikkeling",
        "description": "Hulp bij loopbaan, carriere, ontwikkeling, opleiding, training, groei en doorstroming.",
        "keywords": ["loopbaan", "carriere", "ontwikkel", "talent", "opleiding", "training", "groei", "doorgroeien", "baan"],
        "action": "Plan een vrijblijvend gesprek over loopbaanbegeleiding."
    },
    {
        "id": "teamcoaching",
        "name": "Dag(deel) teamcoaching",
        "category": "Teamontwikkeling",
        "description": "Ondersteuning bij samenwerking, teamgeest, sfeer en communicatie in teams.",
        "keywords": ["team", "samenwerk", "collega", "sfeer", "teamgeest", "communicatie"],
        "action": "Vraag een intake aan voor teamcoaching."
    },
    {
        "id": "bedrijfszorg",
        "name": "Advies en begeleiding bij verzuim",
        "category": "Bedrijfszorg",
        "description": "Hulp bij ziekte, verzuim, stress, burn-out, werkdruk, gezondheid en belasting.",
        "keywords": ["ziek", "verzuim", "stress", "burn", "gezond", "werkdruk", "werkplezier", "belast"],
        "action": "Neem contact op met bedrijfszorg voor advies en begeleiding."
    },
    {
        "id": "arbeidsjuridisch",
        "name": "Arbeidsjuridische dienstverlening",
        "category": "Advocaten en Adviseurs Arbeidsrecht",
        "description": "Juridisch advies bij ontslag, contracten, geschillen en rechtspositie.",
        "keywords": ["ontslag", "contract", "juridisch", "recht", "geschil", "arbeidsrecht", "rechtspositie"],
        "action": "Vraag een arbeidsjuridisch adviesgesprek aan."
    },
    {
        "id": "organisatieonderzoek",
        "name": "Organisatieonderzoek",
        "category": "Organisatieadvies",
        "description": "Ondersteuning bij organisatie, reorganisatie, structuur, proces, beleid en werkwijze.",
        "keywords": ["organisatie", "reorganis", "structuur", "proces", "beleid", "inrichting", "werkwijze"],
        "action": "Bespreek een organisatieonderzoek met een organisatieadviseur."
    },
    {
        "id": "p-direkt",
        "name": "Dienstverlening P-Direkt",
        "category": "Dienstverlening P-Direkt",
        "description": "HR-administratie: salaris, loon, beloning, verlof, declaraties, mobiliteit, uit dienst, autorisatie.",
        "keywords": ["salaris", "verlof", "declar", "belon", "mobiliteit", "uit dienst", "autorisatie", "hr-administratie", "loon", "loonsverhoging", "salarisverhoging"],
        "action": "Neem contact op met P-Direkt voor je HR-vraag."
    },
    {
        "id": "wervingsadvies",
        "name": "Wervingsadvies",
        "category": "Arbeidsmarkt",
        "description": "Advies bij werving, vacatures, personeel zoeken, krapte, stagiairs en trainees.",
        "keywords": ["werving", "vacature", "personeel zoeken", "krapte", "stagiair", "trainee", "tijdelijk", "werven"],
        "action": "Vraag wervingsadvies aan voor je vacature."
    },
    {
        "id": "dgi",
        "name": "Advies en expertise DGI",
        "category": "Diversiteit, Gelijkwaardigheid en Inclusie",
        "description": "Advies over diversiteit, inclusie, gelijkwaardigheid en banenafspraak.",
        "keywords": ["divers", "inclus", "gelijkwaardig", "discrimin", "banenafspraak", "beperking"],
        "action": "Vraag advies en expertise aan over diversiteit en inclusie."
    },
    {
        "id": "datagedreven-hr",
        "name": "Gesprek, workshop en advies",
        "category": "Datagedreven hr",
        "description": "Ondersteuning bij data, dashboards, cijfers, analyse, inzicht en rapportage.",
        "keywords": ["data", "dashboard", "cijfers", "analyse", "inzicht", "rapportage"],
        "action": "Plan een gesprek over datagedreven hr."
    },
    {
        "id": "werksoorten",
        "name": "Werksoorten",
        "category": "Binnenwerk",
        "description": "Informatie over werksoorten, functiebouw, functie-indeling en functiewaardering.",
        "keywords": ["werksoort", "functiebouw", "functie-indeling", "functiewaardering", "functie", "waardering"],
        "action": "Vraag informatie aan over werksoorten."
    },
]
