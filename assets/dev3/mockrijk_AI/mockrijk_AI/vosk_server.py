"""
Spraak naar tekst (poort 5555), helemaal offline met Vosk.

De browser neemt je stem op, maakt er zelf een WAV van (16 kHz, mono) en stuurt
die hierheen. Wij sturen de tekst terug en die gaat als gewone vraag naar de engine.

Het Nederlandse model (~40 MB) wordt de 1e keer vanzelf gedownload als hij het
nergens op de computer kan vinden.
"""
import os
import json
import sys
from pathlib import Path
from flask import Flask, request, jsonify
from flask_cors import CORS
from io import BytesIO
import wave

try:
    from vosk import Model, KaldiRecognizer
except ImportError:
    # zonder vosk heeft deze server geen zin. de engine zelf werkt wel zonder
    print("ERROR: Vosk not installed. Run: pip install vosk pyaudio flask-cors")
    sys.exit(1)

app = Flask(__name__)
CORS(app)   # pagina zit op 9000, zonder dit mag de browser niet bij 5555

vosk_model = None   # wordt 1 keer geladen bij het opstarten

MODEL_NAME = "vosk-model-small-nl-0.22"
MODEL_URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

def is_model_dir(path):
    """Is dit een Vosk-model? Die hebben een map "am" of "conf"."""
    return os.path.isdir(path) and (
        os.path.isdir(os.path.join(path, "am")) or os.path.isdir(os.path.join(path, "conf")))

def find_model():
    """Zoekt een Nederlands Vosk-model op de plekken waar het meestal staat.

    Eerst VOSK_MODEL (omgevingsvariabele), dan o.a. mockrijk_AI/models, de map
    erboven, ~/.vosk/models en Downloads.
    """
    env = os.environ.get("VOSK_MODEL")
    if env and is_model_dir(env):
        return env
    home = os.path.expanduser("~")
    bases = [
        os.path.join(SCRIPT_DIR, "models"), SCRIPT_DIR, os.path.dirname(SCRIPT_DIR),
        os.path.join(os.path.dirname(SCRIPT_DIR), "models"), os.getcwd(),
        os.path.join(home, ".vosk", "models"), os.path.join(home, ".local", "share", "vosk", "models"),
        os.path.join(home, "Downloads"), "models",
    ]
    for base in bases:
        if not os.path.isdir(base):
            continue
        if is_model_dir(base) and "nl" in os.path.basename(base).lower():
            return base
        try:
            names = sorted(os.listdir(base))
        except OSError:
            continue
        for name in names:
            p = os.path.join(base, name)
            low = name.lower()
            if low.startswith("vosk-model") and "nl" in low and is_model_dir(p):
                return p
    return None

def download_model():
    """Kleine Nederlandse model downloaden (~40 MB) naar models/ naast dit script."""
    import urllib.request, zipfile
    target = os.path.join(SCRIPT_DIR, "models")
    os.makedirs(target, exist_ok=True)
    zip_path = os.path.join(target, MODEL_NAME + ".zip")
    print(f"Model downloaden: {MODEL_URL}")
    urllib.request.urlretrieve(MODEL_URL, zip_path)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(target)
    os.remove(zip_path)
    return os.path.join(target, MODEL_NAME)

def initialize_vosk():
    """Vosk-model laden (en eerst downloaden als het er niet is)."""
    global vosk_model
    if vosk_model is not None:
        return True
    path = find_model()
    if not path:
        print("Geen Nederlands Vosk-model gevonden, automatisch downloaden...")
        try:
            path = download_model()
        except Exception as e:
            print(f"Download mislukt: {e}")
            print(f"Download handmatig: {MODEL_URL}")
            print(f"en pak uit in: {os.path.join(SCRIPT_DIR, 'models')}")
            return False
    try:
        print(f"Vosk model laden: {path}")
        vosk_model = Model(path)
        return True
    except Exception as e:
        print(f"Model laden mislukt ({path}): {e}")
        return False

@app.route('/api/transcribe', methods=['POST'])
def transcribe():
    """Maakt van een opgenomen WAV (veld "file") tekst.

    app.js roept dit aan als je stopt met inspreken. Terug komt {"text": "wat je zei"}.
    """
    # eerst checken: is er een model, en zit er wel een bestand bij?
    if not vosk_model:
        return jsonify({
            'error': 'Vosk model not loaded',
            'text': '',
            'status': 'error'
        }), 503
    
    if 'file' not in request.files:
        return jsonify({'error': 'No audio file provided', 'text': ''}), 400
    
    audio_file = request.files['file']
    if not audio_file:
        return jsonify({'error': 'Empty audio file', 'text': ''}), 400
    
    try:
        audio_data = audio_file.read()
        print(f"[Vosk] Received {len(audio_data)} bytes")

        # de browser stuurt al een nette WAV (16 kHz, mono, 16 bit), zie toWav16k() in app.js
        with wave.open(BytesIO(audio_data)) as wav:
            rate = wav.getframerate()
            frames = wav.readframes(wav.getnframes())

        # elke opname een nieuwe herkenner, anders lopen ze door elkaar
        rec = KaldiRecognizer(vosk_model, rate)
        chunk = 8000   # in stukjes geven, zo wil Vosk het
        for i in range(0, len(frames), chunk):
            rec.AcceptWaveform(frames[i:i + chunk])
        final_text = json.loads(rec.FinalResult()).get('text', '').strip()

        print(f"[Vosk] Result: '{final_text}'")
        return jsonify({'text': final_text, 'transcription': final_text, 'status': 'success'})

    except Exception as e:
        print(f"[Vosk] Transcription error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e), 'text': '', 'status': 'error'}), 500

@app.route('/api/health', methods=['GET'])
def health():
    """Draait de server en is het model geladen?"""
    return jsonify({
        'status': 'ok',
        'vosk_loaded': vosk_model is not None
    })

if __name__ == '__main__':
    print("Starting Vosk Speech-to-Text Server...")
    
    if not initialize_vosk():
        print("WARNING: Vosk model not found. Server will return errors.")
        print("See messages above for setup instructions.")
    else:
        print("Vosk model loaded successfully!")
    
    print("Server running on http://localhost:5555")
    app.run(host='127.0.0.1', port=5555, debug=False)

