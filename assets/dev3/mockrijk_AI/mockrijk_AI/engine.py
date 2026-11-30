"""
MockRijk-engine: de server waar de Tsundere-pagina mee praat (poort 8888).

Dit bestand doet expres weinig. Het zet alles klaar en geeft elke vraag door aan
de pipeline, het echte werk zit in pipeline.py.

3 lagen:
  - regels  (rules.py)   werkt altijd
  - STM     (ai_stm.py)  hoeft niet, snapt wat iemand bedoelt
  - LLM     (ai_llm.py)  hoeft niet, schrijft het antwoord in gewone taal
Valt de STM of LLM weg, dan gaat hij gewoon door op de regels.

Meer uitleg: README.md
"""
import os

from flask import Flask, jsonify, request
from flask_cors import CORS

from ai_llm import LLMModule
from ai_stm import STMModule
from catalogue import SERVICE_CATALOGUE
from pipeline import Pipeline, load_config

# paden vanaf de map van dit bestand, dan maakt het niet uit waarvandaan je start
BASE = os.path.dirname(os.path.abspath(__file__))
CFG = load_config(os.environ.get("MOCKRIJK_CONFIG", os.path.join(BASE, "config.json")))

app = Flask(__name__)
CORS(app)   # pagina zit op 9000, zonder dit mag de browser niet bij 8888

# hier alleen aanmaken, nog niet laden. het zware laden (STM, Ollama) gebeurt
# onderaan in de achtergrond
STM = STMModule(CFG, SERVICE_CATALOGUE)
LLM = LLMModule(CFG, BASE)
PIPE = Pipeline(CFG, STM, LLM)


@app.route("/api/process", methods=["POST"])
def process():
    """1 vraag verwerken.

    Verwacht: {"text": "...", "context": {"functie", "ministerie", "afdeling", "rol"}, "previous_text": "..."}
    Alleen "text" moet.
    """
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    if not text:
        return jsonify({"error": "No input"}), 400
    result = PIPE.run(text, data.get("context"), str(data.get("previous_text", "")))
    # 1 regel per vraag in het Engine-venster, dan kun je meekijken
    print(f"[{result['status']}] modus={result['modus']} scope={result['scope']} modules={result['modules']} "
          f"-> {[r['name'] for r in result['recommendations']]} ({result['timing_ms']['totaal']} ms)")
    return jsonify(result)


@app.route("/api/debug/last", methods=["GET"])
def debug_last():
    """Alle tussenstappen van de laatste vraag. handig als er een raar antwoord kwam."""
    return jsonify(PIPE.last_debug)


@app.route("/api/health", methods=["GET"])
def health():
    """Snelle check: draait de engine, is de STM geladen, doet Ollama het?

    engine_file staat erbij omdat er eerder per ongeluk een oude engine.py draaide,
    zo zie je meteen welk bestand echt luistert.
    """
    return jsonify({
        "status": "ok",
        "engine_file": os.path.abspath(__file__),
        "services": len(SERVICE_CATALOGUE),
        "stm_loaded": STM.available,
        "stm_error": STM.error,
        "ollama": "ONLINE" if (CFG["use_llm"] and LLM.available()) else "OFFLINE",
        "llm_model": LLM.model,
        "use_stm": CFG["use_stm"],
        "use_llm": CFG["use_llm"],
    })


if __name__ == "__main__":
    print(f"Engine bestand: {os.path.abspath(__file__)}")
    # laden in de achtergrond, dan neemt de engine meteen vragen aan.
    # tot de STM klaar is gaat alles op trefwoorden
    if CFG["use_stm"]:
        STM.load_in_background()
    if CFG["use_llm"]:
        LLM.warm_up_in_background()   # Ollama-model alvast in het geheugen
    print("Engine listening on http://localhost:8888")
    # 127.0.0.1 = alleen vanaf deze computer. moeten andere computers erbij? zet op
    # "0.0.0.0" (en pas dan ook de adressen in app.js aan)
    app.run(host="127.0.0.1", port=8888, debug=False, threaded=True)
