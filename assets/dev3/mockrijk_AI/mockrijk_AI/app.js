// Tsundere in de browser, alles wat de pagina doet:
//
// - chatten: vraag gaat naar de engine (poort 8888), antwoord komt in de tekstballon
// - spraak: opnemen, WAV van maken en Vosk laten uittypen (poort 5555)
// - voorlezen: de browser leest het antwoord voor met een Nederlandse stem
// - debugpaneel: per vraag zien wat de engine vond en besloot
//
// alles zit in 1 functie die zichzelf meteen start, dan botsen de variabelen
// niet met andere scripts op de pagina
(() => {
  'use strict';

  // stukken van de pagina (uit MockRijk_Pet_Only_Light.html) die we nodig hebben
  const pet = document.getElementById('pet');
  const face = document.getElementById('face');
  const speech = document.getElementById('speech');
  const composer = document.getElementById('composer');
  const input = document.getElementById('message');
  const micButton = document.getElementById('mic-button');
  const sendButton = composer.querySelector('button[type="submit"]');
  const aiToggle = document.getElementById('ai-toggle');
  const aiWindow = document.getElementById('ai-window');
  const debugPanel = document.getElementById('debug-panel');
  // localhost = werkt alleen als browser en servers op dezelfde pc draaien
  const VOSK_URL = 'http://localhost:5555/api/transcribe';
  const shortcutsToggle = document.getElementById('shortcuts-toggle');
  const shortcutsPanel = document.getElementById('shortcuts-panel');
  
  // Tsundere's gezichtjes
  const expressions = {
    idle: '0_0',
    happy: '^_^',
    thinking: 'o_o',
    sleepy: '-_-',
    surprised: 'O_O',
    talking: '0ᴗ0',
    listening: '•_•',   // ze luistert (zolang de mic aan staat)
    confused: '?_?',    // snapt het niet, vraagt door
    proud: '¬ᴗ¬',       // sterke match gevonden, stiekem trots
    sad: 'T_T'          // iets kapot: engine of spraakserver doet het niet
  };
  // welke animatie (style.css) bij welk gezicht. zonder animatie = staat er niet in
  const moodClass = { happy: 'happy', proud: 'happy', thinking: 'thinking', talking: 'talking',
                      surprised: 'surprised', blink: 'blink', confused: 'thinking', sad: 'sad', listening: 'listening' };
  
  let open = false;   // invoerveld open?
  let busy = false;   // nog aan het wachten op een antwoord? dan geen nieuwe vraag
  let speechTimer;
  let moodTimer;
  let idleTimer;
  let debugLog = [];

  // tekst in de ballon zetten. met timeout (ms) gaat hij daarna vanzelf weg
  function say(text, timeout = 0) {
    clearTimeout(speechTimer);
    speech.textContent = text;
    speech.classList.toggle('visible', Boolean(text));
    
    if (timeout) {
      speechTimer = setTimeout(() => {
        speech.classList.remove('visible');
      }, timeout);
    }
  }

  // Tsundere een gezicht laten trekken, na `duration` ms kijkt ze weer normaal.
  // duration 0 = blijft staan tot er een ander gezicht komt (bv. 'thinking' tot het antwoord er is)
  let currentMood = 'idle';
  function clearMoodClasses() {
    pet.classList.remove(...new Set(Object.values(moodClass)));
  }
  function mood(name = 'idle', duration = 1100) {
    clearTimeout(moodTimer);
    clearMoodClasses();
    currentMood = name;
    face.textContent = expressions[name] || expressions.idle;
    if (moodClass[name]) pet.classList.add(moodClass[name]);
    if (duration) {
      moodTimer = setTimeout(() => {
        currentMood = 'idle';
        face.textContent = expressions.idle;
        clearMoodClasses();
      }, duration);
    }
  }

  // welk gezicht hoort bij dit antwoord?
  function moodForAnswer(data) {
    if (!data) return 'sad';                                   // engine doet het niet
    if (data.onvoldoende_info) return 'confused';              // ze vraagt door
    const recs = data.recommendations || [];
    if (!recs.length) return 'confused';
    if (recs[0].sterkte === 'sterk') return 'proud';           // ze weet het zeker
    return 'happy';
  }

  // invoerveld open/dicht. knoppen zijn alleen met Tab te bereiken als hij open is
  function toggle(next) {
    open = next;
    composer.classList.toggle('visible', open);
    pet.setAttribute('aria-expanded', String(open));
    input.tabIndex = open ? 0 : -1;
    sendButton.tabIndex = open ? 0 : -1;
    micButton.tabIndex = open ? 0 : -1;
    const vb = document.getElementById('voice-button');
    if (vb) vb.tabIndex = open ? 0 : -1;
    if (open) {
      debug('Form geopend');
      mood('happy');
      say('Hoi! Wat kan ik voor je zoeken?');
      input.focus({ preventScroll: true });
    } else {
      debug('Form gesloten');
      mood('sleepy');
      say('', 0);
      pet.focus({ preventScroll: true });
    }
  }

  // oud: vaste zinnen van voor de engine er was, wordt niet meer gebruikt
  function localReply(t) {
    const s = t.toLocaleLowerCase('nl').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    if (/team|samenwerk|begeleiding/.test(s)) return 'Vraag over teamwerk! Ik raadpleeg O&P-database...';
    if (/salaris|loon|p.direkt/.test(s)) return 'Salariskwestie! Een moment...';
    if (/carriere|loopbaan|ontwikkel/.test(s)) return 'Loopbaankwestie! Ik check wat beschikbaar is...';
    if (/stress|burn|gezond|verzuim/.test(s)) return 'Welzijnsvraag! Even zoeken...';
    return 'Interessante vraag. Ik check de O&P-diensten...';
  }

  // regel met tijd erbij in het debugpaneel
  function debug(message) {
    const timestamp = new Date().toLocaleTimeString('nl-NL');
    const row = document.createElement('div');
    row.className = 'dbg-line';
    row.textContent = `[${timestamp}] ${message}`;
    addDebugNode(row);
  }

  // regel of kaartje onderaan in het debugpaneel zetten
  function addDebugNode(node) {
    debugLog.push(node);
    if (debugLog.length > 80) debugLog.shift();   // max 80 regels bewaren
    updateDebugPanel();
  }

  // debugpaneel opnieuw tekenen en naar beneden scrollen
  function updateDebugPanel() {
    if (debugPanel) {
      debugPanel.replaceChildren(...debugLog);
      debugPanel.scrollTop = debugPanel.scrollHeight;
    }
  }

  // van het antwoord van de engine een leesbaar kaartje maken, in dezelfde 3 stappen:
  // wat vond hij, wat besloot hij, hoe zei hij het. de hele JSON staat onderaan (inklapbaar)
  function debugCard(data) {
    const card = document.createElement('div');
    card.className = 'dbg-card';
    // 2 hulpjes: el() maakt een element, row() zet "label: waarde" in het kaartje.
    // textContent ipv innerHTML, anders kan tekst van de gebruiker als HTML uitgevoerd worden
    const el = (tag, cls, text) => {
      const e = document.createElement(tag);
      if (cls) e.className = cls;
      if (text !== undefined) e.textContent = text;
      return e;
    };
    const row = (label, value) => {
      const r = el('div', 'dbg-row');
      r.append(el('span', 'dbg-label', label), typeof value === 'string' ? el('span', '', value) : value);
      card.append(r);
    };

    const ex = data.extractie || {};
    card.append(el('div', 'dbg-title', `1. Uit je bericht gehaald (${ex.bron === 'llm' ? 'AI' : 'regels'})`));
    row('Behoeften', (ex.behoeften || []).join(' | ') || '-');
    const chips = el('span', 'dbg-chips');
    (ex.sleutelwoorden || []).forEach(k => chips.append(el('span', 'dbg-chip', k)));
    row('Sleutelwoorden', (ex.sleutelwoorden || []).length ? chips : '-');
    if (ex.context) row('Context', ex.context);
    row('Betrokkenen', ex.betrokkenen || data.scope || '-');

    card.append(el('div', 'dbg-title', '2. Besluit van de engine (Python)'));
    const recs = data.recommendations || [];
    if (recs.length) {
      const ol = el('ol', 'dbg-recs');
      recs.forEach(r => ol.append(el('li', `sterkte-${r.sterkte}`, `${r.name} - ${r.sterkte} (${Math.round(r.score * 100)}%)`)));
      card.append(ol);
    } else {
      row('Diensten', 'geen passende dienst gevonden');
    }
    row('Modus', data.modus || '-');
    if (data.onvoldoende_info) row('Te weinig info', (data.reden || []).join(', '));

    const m = data.modules || {};
    card.append(el('div', 'dbg-title', `3. Antwoord in gewone taal (${m.llm_antwoord ? 'AI' : 'sjabloon'})`));
    const t = data.timing_ms || {};
    const s = v => ((v || 0) / 1000).toFixed(1) + ' s';
    row('Tijd', `interpretatie ${s(t.interpretatie)} · STM ${s(t.stm)} · antwoord ${s(t.antwoord)} · totaal ${s(t.totaal)}`);
    (m.notities || []).forEach(n => row('Let op', n));

    if (data.debug) {
      const det = el('details', 'dbg-json');
      det.append(el('summary', '', 'Volledige JSON'), el('pre', '', JSON.stringify(data.debug, null, 2)));
      card.append(det);
    }
    return card;
  }

  // ---------- voorlezen (tekst naar spraak, doet de browser zelf) ----------
  // aan/uit wordt onthouden (localStorage)
  let voiceOn = localStorage.getItem('tsundere-voice') !== 'off';
  const voiceButton = document.getElementById('voice-button');

  // Nederlandse stem zoeken, liefst nl-NL anders nl-BE ofzo
  function dutchVoice() {
    const voices = window.speechSynthesis ? speechSynthesis.getVoices() : [];
    return voices.find(v => v.lang === 'nl-NL') || voices.find(v => v.lang && v.lang.startsWith('nl')) || null;
  }

  // tekst hardop voorlezen (als het aan staat en de browser het kan)
  function speakAloud(text) {
    if (!voiceOn || !window.speechSynthesis || !text) return;
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text.replace(/[*_#`]/g, ''));   // geen sterretjes enzo voorlezen
    u.lang = 'nl-NL';
    const v = dutchVoice();
    if (v) u.voice = v;
    u.rate = 1.05;
    // tijdens voorlezen beweegt haar mond, daarna weer normaal
    u.onstart = () => mood('talking', 0);
    u.onend = () => { if (currentMood === 'talking') mood('idle', 1); };
    speechSynthesis.speak(u);
  }

  // op de knop laten zien of voorlezen aan of uit is
  function updateVoiceButton() {
    if (!voiceButton) return;
    voiceButton.textContent = voiceOn ? '🔊' : '🔈';
    voiceButton.title = voiceOn ? 'Voorlezen staat aan' : 'Voorlezen staat uit';
    voiceButton.classList.toggle('off', !voiceOn);
  }

  if (voiceButton) {
    voiceButton.addEventListener('click', (event) => {
      event.preventDefault();
      voiceOn = !voiceOn;
      localStorage.setItem('tsundere-voice', voiceOn ? 'on' : 'off');
      if (!voiceOn && window.speechSynthesis) speechSynthesis.cancel();
      updateVoiceButton();
      debug(`Voorlezen: ${voiceOn ? 'AAN' : 'UIT'}`);
    });
    updateVoiceButton();
  }
  // stemmen laden pas na even, dan 1 keer melden welke stem het wordt
  if (window.speechSynthesis) speechSynthesis.onvoiceschanged = () => {
    debug(`Stem voor voorlezen: ${(dutchVoice() || {}).name || 'geen Nederlandse stem gevonden (standaardstem)'}`);
    speechSynthesis.onvoiceschanged = null;
  };

  // oud, wordt niet meer gebruikt (het debugkaartje doet dit nu)
  function updateAIThoughts(service, response) {
    if (service) debug(`AI dienst: ${service}`);
    debug(`AI antwoord: ${response}`);
  }

  // vroeg Tsundere om meer uitleg? dan sturen we de vorige tekst mee, dan leest de
  // engine ze samen
  let awaitingFollowUp = false;
  let lastUserText = '';

  // vraag naar de engine sturen. geeft altijd iets terug, ook als de engine plat ligt:
  // `text` voor de ballon en `spoken` om voor te lezen
  function callV7Engine(userInput) {
    say('Even denken...', 0);
    mood('thinking', 0);   // blijft denken tot het antwoord er is (Ollama kan even duren)
    debug(`Verzoek: "${userInput}"`);

    // de MockRijk-pagina eromheen kan zeggen wie de gebruiker is:
    // window.MOCKRIJK_CONTEXT = { functie, ministerie, afdeling, rol }. rol "manager" = uitgebreider antwoord
    const body = { text: userInput, context: window.MOCKRIJK_CONTEXT || {} };
    if (awaitingFollowUp && lastUserText) body.previous_text = lastUserText;

    return fetch('http://localhost:8888/api/process', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    })
      .then(r => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then(data => {
        addDebugNode(debugCard(data));

        awaitingFollowUp = Boolean(data.onvoldoende_info);
        // vraagt ze weer door? tekst bewaren, anders opnieuw beginnen
        lastUserText = awaitingFollowUp ? (body.previous_text ? body.previous_text + '. ' + userInput : userInput) : '';

        const recs = data.recommendations || [];
        const spoken = data.ai_response || 'Ik heb hier geen antwoord op.';
        // in de ballon ook de namen van de diensten, voorlezen alleen het antwoord
        const parts = [spoken];
        if (recs.length) parts.push('Aanbevolen: ' + recs.map(r => r.name).join(' \u00b7 '));
        return { text: parts.join('\n\n'), spoken, mood: moodForAnswer(data) };
      })
      .catch(err => {
        debug(`FOUT: ${err.message} (engine op poort 8888 bereikbaar?)`);
        console.error('Engine error:', err);
        const msg = 'Ik kan mijn engine niet bereiken (poort 8888). Staat het Engine-venster aan?';
        return { text: msg, spoken: msg, mood: moodForAnswer(null) };
      });
  }

  // bericht versturen (getypt of ingesproken), antwoord laten zien en voorlezen
  function submitMessage(value) {
    const trimmedValue = value.trim();
    if (!trimmedValue || busy) return;
    
    busy = true;
    sendButton.disabled = true;
    
    debug(`Bericht verzonden: "${trimmedValue}"`);
    debug('Engine processing...');
    
    callV7Engine(trimmedValue).then(response => {
      debug(`Antwoord ontvangen`);
      say(response.text);
      speech.scrollTop = 0;
      // eerst het gezicht bij het antwoord (blij, trots, verward, verdrietig). leest ze voor,
      // dan wordt het het praatgezicht zodra ze begint
      mood(response.mood, 2500);
      debug(`Gezicht: ${response.mood} ${expressions[response.mood]}`);
      speakAloud(response.spoken);
      busy = false;
      sendButton.disabled = false;
      input.focus({ preventScroll: true });
    });
  }

  pet.addEventListener('click', () => {
    if (busy) return;
    toggle(!open);
  });

  composer.addEventListener('submit', (event) => {
    event.preventDefault();
    submitMessage(input.value);
    input.value = '';
  });

  // Enter = versturen, Ctrl+Enter = spraak (zie verderop)
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.ctrlKey) {
      event.preventDefault();
      submitMessage(input.value);
      input.value = '';
    }
  });

  // ---------- spraak: opnemen -> WAV 16 kHz -> Vosk -> tekst ----------
  // 1 keer drukken = opnemen, nog een keer = stoppen en versturen
  let listening = false;
  let recorder = null;
  let stream = null;
  let chunks = [];

  function setListening(on) {
    listening = on;
    micButton.classList.toggle('active', on);
    debug(`Luister mode: ${on ? 'AAN - Spraak inspreken gestart...' : 'UIT - Terug naar typen'}`);
    debug(`Microfoon: ${on ? 'AAN' : 'UIT'}`);
  }

  async function startListening() {
    if (!open) toggle(true);
    if (window.speechSynthesis) speechSynthesis.cancel();   // jij praat, dus zij houdt haar mond
    setListening(true);
    try {
      // Werkt alleen op localhost of https; de browser vraagt de eerste keer om toestemming.
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      debug('Microphone access granted');
      chunks = [];
      recorder = new MediaRecorder(stream);
      recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      recorder.onstop = handleRecordingStop;
      recorder.start();
      debug('Audio recording started');
      say('Ik luister...');
      mood('surprised', 400);
      setTimeout(() => { if (listening) mood('listening', 0); }, 400);   // en daarna blijft ze luisteren
    } catch (err) {
      debug(`Microfoon fout: ${err.message}`);
      setListening(false);
      mood('sad', 2500);
      say('Geen toegang tot de microfoon.', 3000);
    }
  }

  function stopListening() {
    setListening(false);
    if (currentMood === 'listening') mood('idle', 1);   // niks opgenomen? dan niet blijven luister-kijken
    if (recorder && recorder.state !== 'inactive') recorder.stop();
    if (stream) stream.getTracks().forEach(t => t.stop());
  }

  // opname klaar: omzetten, naar Vosk, en wat hij hoorde als vraag versturen
  async function handleRecordingStop() {
    const blob = new Blob(chunks, { type: recorder.mimeType || 'audio/webm' });
    debug(`Audio opgenomen: ${blob.size} bytes`);
    if (!blob.size) return;
    try {
      const wav = await toWav16k(blob);
      debug(`Sending audio to Vosk server on port 5555...`);
      say('Even luisteren...');
      mood('thinking', 0);
      const form = new FormData();
      form.append('file', wav, 'audio.wav');
      form.append('mimeType', 'audio/wav');
      let r;
      try {
        r = await fetch(VOSK_URL, { method: 'POST', body: form });
      } catch (netErr) {
        throw new Error('Vosk server niet bereikbaar op poort 5555 - draait het Vosk-venster?');
      }
      const data = await r.json().catch(() => ({}));
      if (!r.ok || data.status === 'error') throw new Error(data.error || `HTTP ${r.status}`);
      debug(`Vosk tekst: "${data.text}"`);
      if (data.text) {
        input.value = data.text;
        submitMessage(data.text);
        input.value = '';
      } else {
        mood('confused', 2500);
        say('Ik verstond je niet, probeer het nog eens.', 3000);
      }
    } catch (err) {
      debug(`Vosk error: ${err.message}`);
      mood('sad', 2500);
      say(/niet bereikbaar/.test(err.message) ? 'Spraakserver niet bereikbaar.' : `Spraakfout: ${err.message}`, 4000);
    }
  }

  // de browser neemt op in webm, Vosk wil WAV 16 kHz mono. dus hier omzetten.
  // (dit was de oorzaak van die oude "NetworkError", Vosk snapte de webm niet)
  // stappen: uitpakken -> naar 16 kHz -> 16-bit getallen -> WAV-kop ervoor (44 bytes)
  async function toWav16k(blob) {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
    ctx.close();
    const length = Math.ceil(decoded.duration * 16000);
    const off = new OfflineAudioContext(1, length, 16000);
    const src = off.createBufferSource();
    src.buffer = decoded;
    src.connect(off.destination);
    src.start();
    const pcm = (await off.startRendering()).getChannelData(0);
    // standaard WAV-kop: RIFF, formaat (PCM, 1 kanaal, 16000 Hz, 16 bit), dan het geluid
    const buf = new ArrayBuffer(44 + pcm.length * 2);
    const v = new DataView(buf);
    const w = (o, t) => [...t].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
    w(0, 'RIFF'); v.setUint32(4, 36 + pcm.length * 2, true); w(8, 'WAVE'); w(12, 'fmt ');
    v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true);
    v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, pcm.length * 2, true);
    for (let i = 0; i < pcm.length; i++) {
      const x = Math.max(-1, Math.min(1, pcm[i]));
      v.setInt16(44 + i * 2, x < 0 ? x * 0x8000 : x * 0x7fff, true);
    }
    return new Blob([buf], { type: 'audio/wav' });
  }

  function toggleListening() {
    if (busy) return;
    listening ? stopListening() : startListening();
  }

  micButton.addEventListener('click', (event) => {
    event.preventDefault();
    toggleListening();
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && event.ctrlKey) {
      event.preventDefault();
      toggleListening();
    }
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && open) {
      toggle(false);
    }
  });

  if (aiToggle) {
    aiToggle.addEventListener('click', () => {
      aiWindow.classList.toggle('visible');
    });
  }


  if (shortcutsToggle) {
    shortcutsToggle.addEventListener('click', () => {
      shortcutsPanel.classList.toggle('visible');
    });
  }

  // bij het laden: checken welke servers draaien en dat in het debugpaneel zetten
  debug('App geladen en klaar!');
  fetch('http://localhost:5555/api/health')
    .then(r => r.json())
    .then(h => debug(`Vosk: ${h.vosk_loaded ? 'model geladen' : 'server draait maar GEEN model'}`))
    .catch(() => debug('Vosk: niet bereikbaar op poort 5555'));
  fetch('http://localhost:8888/api/health')
    .then(r => r.json())
    .then(h => debug(`Engine: ${h.engine_file || 'onbekend (oudere engine?)'} | STM: ${h.stm_loaded ? 'geladen' : (h.use_stm ? 'laadt nog / niet beschikbaar' : 'uit')} | Ollama: ${h.ollama}${h.llm_model ? ' (' + h.llm_model + ')' : ''}`))
    .catch(() => debug('Engine: niet bereikbaar op poort 8888 (laadt nog?)'));

  // niemand doet iets? dan knippert ze af en toe (of valt ze even in slaap)
  idleTimer = setInterval(() => {
    if (!open && !busy) {
      if (Math.random() < 0.78) mood('blink', 350);
      else mood('sleepy', 850);
    }
  }, 4500);
})();