// Lectura en voz alta con la voz del propio dispositivo (Web Speech API): sin instalar nada ni descargar audio.
// Se lee por trozos cortos (frases) porque Safari corta las locuciones largas, y así la pausa, el salto de párrafo
// y el cambio de velocidad funcionan al momento.

const synth = window.speechSynthesis;

export const supported = !!synth && typeof window.SpeechSynthesisUtterance === 'function';

export function spanishVoices() {
  if (!supported) return [];
  const all = synth.getVoices();
  const es = all.filter(v => (v.lang || '').toLowerCase().startsWith('es'));
  // Primero las de España, luego el resto de español
  return es.sort((a, b) => (b.lang === 'es-ES') - (a.lang === 'es-ES') || a.name.localeCompare(b.name));
}

export function onVoices(fn) {
  if (!supported) return;
  if (synth.getVoices().length) fn();
  synth.addEventListener?.('voiceschanged', fn);
}

function splitChunks(text, max = 220) {
  const out = [];
  for (const sentence of text.match(/[^.!?;:]+[.!?;:]*\s*/g) || [text]) {
    let s = sentence.trim();
    while (s.length > max) {
      const cut = s.lastIndexOf(',', max) > 40 ? s.lastIndexOf(',', max) + 1 : s.lastIndexOf(' ', max);
      out.push(s.slice(0, cut > 0 ? cut : max).trim());
      s = s.slice(cut > 0 ? cut : max).trim();
    }
    if (s) out.push(s);
  }
  return out;
}

class Reader {
  constructor() {
    this.paras = [];          // [[trozo, trozo…], …]
    this.p = 0;               // párrafo actual
    this.c = 0;               // trozo actual dentro del párrafo
    this.state = 'idle';      // idle | playing | paused
    this.rate = 1;
    this.voiceName = '';
    this.key = '';
    this.listeners = new Set();
    this.wakeLock = null;
    this.keepAwake = localStorage.getItem('keepAwake') === '1';
    this.token = 0;
  }

  load(key, paragraphs) {
    if (this.key === key) return;
    this.stop();
    this.key = key;
    this.paras = paragraphs.map(p => splitChunks(p)).filter(p => p.length);
    this.p = 0; this.c = 0;
    this.emit();
  }

  on(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  emit() { this.listeners.forEach(fn => fn(this)); }

  voice() {
    const vs = spanishVoices();
    return vs.find(v => v.name === this.voiceName) || vs[0] || null;
  }

  speakCurrent() {
    if (!this.paras.length) return;
    if (this.p >= this.paras.length) { this.finish(); return; }
    const token = ++this.token;
    const u = new SpeechSynthesisUtterance(this.paras[this.p][this.c]);
    const v = this.voice();
    if (v) u.voice = v;
    u.lang = v?.lang || 'es-ES';
    u.rate = this.rate;
    u.onend = () => {
      if (token !== this.token || this.state !== 'playing') return;
      this.c += 1;
      if (this.c >= this.paras[this.p].length) { this.p += 1; this.c = 0; }
      this.emit();
      this.speakCurrent();
    };
    u.onerror = e => {
      if (token !== this.token) return;
      if (e.error === 'interrupted' || e.error === 'canceled') return;
      this.state = 'paused';
      this.emit();
    };
    synth.speak(u);
  }

  play() {
    if (!supported || !this.paras.length) return;
    if (this.p >= this.paras.length) { this.p = 0; this.c = 0; }
    synth.cancel();
    this.state = 'playing';
    this.awake(true);
    this.emit();
    this.speakCurrent();
  }

  pause() {
    // pause()/resume() fallan en algunos iPhone: se cancela y al seguir se repite la frase en curso.
    this.token++;
    synth.cancel();
    this.state = 'paused';
    this.awake(false);
    this.emit();
  }

  toggle() { this.state === 'playing' ? this.pause() : this.play(); }

  jump(delta) {
    this.p = Math.max(0, Math.min(this.paras.length - 1, this.p + (delta < 0 && this.c > 0 ? 0 : delta)));
    this.c = 0;
    if (this.state === 'playing') { this.token++; synth.cancel(); this.speakCurrent(); }
    this.emit();
  }

  goTo(p) {
    this.p = Math.max(0, Math.min(this.paras.length - 1, p));
    this.c = 0;
    this.play();
  }

  setRate(r) {
    this.rate = r;
    if (this.state === 'playing') { this.token++; synth.cancel(); this.speakCurrent(); }
    this.emit();
  }

  setVoice(name) {
    this.voiceName = name;
    if (this.state === 'playing') { this.token++; synth.cancel(); this.speakCurrent(); }
  }

  finish() {
    this.state = 'idle';
    this.p = 0; this.c = 0;
    this.awake(false);
    this.emit();
  }

  stop() {
    this.token++;
    if (supported) synth.cancel();
    this.state = 'idle';
    this.awake(false);
    this.key = '';
    this.emit();
  }

  async awake(on) {
    try {
      if (on && this.keepAwake && 'wakeLock' in navigator && !this.wakeLock) {
        this.wakeLock = await navigator.wakeLock.request('screen');
        this.wakeLock.addEventListener('release', () => { this.wakeLock = null; });
      } else if (!on && this.wakeLock) {
        await this.wakeLock.release();
        this.wakeLock = null;
      }
    } catch { /* el navegador no lo permite: da igual */ }
  }

  progress() {
    const total = this.paras.reduce((n, p) => n + p.length, 0) || 1;
    const done = this.paras.slice(0, this.p).reduce((n, p) => n + p.length, 0) + this.c;
    return Math.min(1, done / total);
  }
}

export const reader = new Reader();

// Al volver a la app (iOS para la voz al bloquear), se deja en pausa para poder seguir donde iba.
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && reader.state === 'playing' && supported && !synth.speaking) {
    reader.state = 'paused';
    reader.emit();
  }
});
