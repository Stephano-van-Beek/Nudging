"""De STM (Sentence Transformer): snapt wat iemand bedoelt, ook zonder de goede trefwoorden.

Hoe: het model maakt van een zin een rij getallen (een "embedding"). Zinnen die
hetzelfde betekenen krijgen getallen die op elkaar lijken. Zo vergelijken we de
vraag met de omschrijving van elke dienst.

Hoeft niet per se. Het model is groot (bge-m3, ~2 GB) dus hij laadt op de
achtergrond. Tot hij klaar is (of als het mislukt) draait alles op trefwoorden.
"""
import threading

# voorbeeldzinnen voor "wie heeft het probleem?". de vraag wordt met alle 3 vergeleken,
# de zin die er het meest op lijkt wint
SCOPE_PROTOTYPES = {
    "individu": "Ik heb als medewerker persoonlijk hulp nodig voor mezelf, mijn eigen werk of mijn eigen situatie.",
    "team": "Mijn team of afdeling heeft een probleem, bijvoorbeeld met samenwerking, sfeer of communicatie tussen collega's.",
    "organisatie": "De hele organisatie of het ministerie moet veranderen, bijvoorbeeld beleid, structuur, processen of een reorganisatie.",
}


class STMModule:
    def __init__(self, cfg, catalogue):
        self.model_name = cfg["stm_model"]
        self.catalogue = catalogue
        self.ids = [s["id"] for s in catalogue]
        self.model = None    # het model, None = nog niet geladen
        self.svc = None      # getallen van alle diensten, 1 keer uitgerekend bij het laden
        self.scope = None    # getallen van de 3 voorbeeldzinnen hierboven
        self.error = None    # waarom laden mislukte (zie /api/health)

    @property
    def available(self):
        """Klaar met laden? Tot die tijd slaat de pipeline de STM over."""
        return self.model is not None

    def load(self):
        """Model laden en alvast alle diensten omrekenen naar getallen.

        De 1e keer duurt lang (~2 GB downloaden), daarna een paar seconden.
        Lukt het niet, dan onthouden we waarom en gaat de engine door op trefwoorden.
        """
        try:
            # pas hier importeren, dan start de engine ook als sentence-transformers er niet is
            from sentence_transformers import SentenceTransformer
            print(f"STM laden: {self.model_name} ...")
            m = SentenceTransformer(self.model_name)
            svc = m.encode([f"{s['name']} {s['description']}" for s in self.catalogue], normalize_embeddings=True)
            scope = m.encode(list(SCOPE_PROTOTYPES.values()), normalize_embeddings=True)
            # model als allerlaatste zetten: zodra die er is gaat de pipeline hem gebruiken,
            # dus dan moeten de diensten al klaarstaan
            self.svc, self.scope, self.model = svc, scope, m
            print("STM geladen.")
        except Exception as e:
            self.error = str(e)
            print(f"STM niet beschikbaar, engine draait op regels: {e}")

    def load_in_background(self):
        """Laden in de achtergrond, dan kan de engine alvast vragen aannemen."""
        threading.Thread(target=self.load, daemon=True).start()

    def analyse(self, text, needs):
        """De vraag naast alle diensten leggen.

        Terug:
          similarities  per dienst hoe goed hij past (0 tot 1)
          per_need      per losse vraag de beste dienst
          scope         individu, team of organisatie (+ de scores)
        """
        # de hele vraag + elk los stuk dat echt iets anders zegt
        extra = [n for n in needs if n.strip() and n.strip() != text.strip()]
        texts = [text] + extra
        emb = self.model.encode(texts, normalize_embeddings=True)
        # de getallen zijn genormaliseerd, dus 1 keer vermenigvuldigen = meteen hoe erg ze lijken
        sims = emb @ self.svc.T                      # rijen = teksten, kolommen = diensten
        # eindscore = half de hele vraag, half het beste losse stuk. anders valt een dienst die
        # perfect bij 1 stuk past weg omdat de rest over iets anders gaat
        combined = 0.5 * sims[0] + 0.5 * (sims[1:].max(axis=0) if extra else sims[0])
        per_need = []
        for i, n in enumerate(extra):
            row = sims[i + 1]
            j = int(row.argmax())
            per_need.append({"behoefte": n, "service_id": self.ids[j], "score": round(float(row[j]), 3)})
        # scope: op welke voorbeeldzin lijkt de vraag het meest?
        sc = emb[0] @ self.scope.T
        labels = list(SCOPE_PROTOTYPES)
        return {
            "similarities": {self.ids[i]: round(float(combined[i]), 3) for i in range(len(self.ids))},
            "per_need": per_need,
            "scope": {"label": labels[int(sc.argmax())], "scores": {l: round(float(v), 3) for l, v in zip(labels, sc)}},
        }
