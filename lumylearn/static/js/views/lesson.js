// Lección: explicación, ejemplo, ideas clave, reproductor de voz y preguntas.
import { api } from '../api.js';
import { h, rich } from '../util.js';
import { icon } from '../icons.js';
import { page } from '../shell.js';
import { toast, confirmDialog, openMenu } from '../ui.js';
import { reader, supported, spanishVoices, onVoices, voiceFor } from '../speech.js';

const RATES = [0.8, 0.9, 1, 1.1, 1.25, 1.4, 1.6];
const LETTERS = 'ABCD';

export function lessonView(ctx, arg) {
  const [id, query] = arg.split('?');
  const wantPlay = query === 'play';
  const body = h('div.content.narrow', null, h('div.loading', null, h('span.lamp.busy')));
  const menuBtn = h('button.icon-btn', { type: 'button', 'aria-label': 'Más opciones', onclick: () => menu() }, icon('more', 22));
  const view = page({ title: 'Lección', back: '#/hoy', actions: [menuBtn], body });
  let les = null;
  let paraNodes = [];
  let unsub = null;

  async function load() {
    les = (await api.get(`/api/lessons/${id}`)).lesson;
    paint();
  }

  function menu() {
    if (!les) return;
    openMenu(les.title, [
      { icon: 'book', label: 'Ver el temario', onClick: () => ctx.go(`#/temario/${les.syllabus_id}`) },
      les.completed_at ? null : { icon: 'check', label: 'Marcar como hecha', hint: 'Sin contestar las preguntas', onClick: complete },
      ctx.state.ai ? { icon: 'refresh', label: 'Volver a generar', hint: 'Sustituye la explicación y las preguntas', onClick: regenerate } : null,
    ]);
  }

  async function complete() {
    les = (await api.post(`/api/lessons/${id}/complete`)).lesson;
    toast('Lección hecha. Sus preguntas entran en el repaso.');
    paint();
  }

  async function regenerate() {
    if (!await confirmDialog({ title: '¿Volver a generar?', message: 'Se cambia la explicación, el ejemplo y las preguntas (se pierde su historial de repaso).', confirmLabel: 'Regenerar' })) return;
    toast('Generando… puede tardar un minuto');
    reader.stop();
    les = (await api.postSlow(`/api/lessons/${id}/regenerate`, {}, 240000)).lesson;
    paint();
  }

  function paragraphs() {
    return les.listen.split(/\n\s*\n/).map(p => p.trim()).filter(Boolean);
  }

  function player() {
    if (!supported) return h('p.notice', null, icon('info', 16), 'Este navegador no puede leer en voz alta.');
    const me = ctx.state.me;
    reader.rate = me.tts_rate || 1;
    reader.voiceName = me.tts_voice || '';
    reader.load(id, paragraphs(), les.lang);
    const playBtn = h('button.play-btn', { type: 'button', 'aria-label': 'Reproducir', onclick: () => reader.toggle() });
    const bar = h('span.pbar-fill');
    const rate = h('select.field.compact', {
      'aria-label': 'Velocidad',
      onchange: async () => {
        const r = Number(rate.value);
        reader.setRate(r);
        ctx.state.me.tts_rate = r;
        api.patch('/api/me', { tts_rate: r }).catch(() => {});
      },
    }, RATES.map(r => h('option', { value: r, selected: Math.abs(r - reader.rate) < 0.01 }, `${String(r).replace('.', ',')}×`)));
    const node = h('div.player', { id: 'player' },
      h('div.player-row', null,
        h('button.icon-btn', { type: 'button', 'aria-label': 'Párrafo anterior', onclick: () => reader.jump(-1) }, icon('prev', 22)),
        playBtn,
        h('button.icon-btn', { type: 'button', 'aria-label': 'Párrafo siguiente', onclick: () => reader.jump(1) }, icon('next', 22)),
        h('div.grow'),
        rate),
      h('div.pbar', null, bar));
    const sync = () => {
      const playing = reader.state === 'playing';
      playBtn.replaceChildren(icon(playing ? 'pause' : 'play', 26));
      playBtn.setAttribute('aria-label', playing ? 'Pausa' : 'Reproducir');
      bar.style.width = `${Math.round(reader.progress() * 100)}%`;
      paraNodes.forEach((n, i) => n.classList.toggle('reading', reader.state !== 'idle' && i === reader.p));
      const cur = paraNodes[reader.p];
      if (playing && cur && reader.c === 0) {
        const r = cur.getBoundingClientRect();
        if (r.top < 80 || r.bottom > window.innerHeight - 160) cur.scrollIntoView({ block: 'center', behavior: 'smooth' });
      }
    };
    unsub && unsub();
    unsub = reader.on(() => { if (!document.body.contains(node)) { unsub(); return; } sync(); });
    sync();
    onVoices(() => {
      if (!spanishVoices().length) node.append(h('p.small.muted', null, 'No hay voces en español en este dispositivo.'));
      if (les.lang && !voiceFor(les.lang) && !node.querySelector('.no-voice')) {
        node.append(h('p.small.muted.no-voice', null, `No hay voz de ${les.lang} en este dispositivo: descárgala en el iPhone en Ajustes → Accesibilidad → Contenido leído → Voces.`));
      }
    });
    return node;
  }

  function paint() {
    // Los párrafos del texto para escuchar coinciden con los bloques que se pintan (título, explicación, ejemplo, ideas).
    const expl = les.explanation.split(/\n\s*\n/).map(p => p.trim()).filter(Boolean);
    const ex = les.example ? les.example.split(/\n\s*\n/).map(p => p.trim()).filter(Boolean) : [];
    paraNodes = [];
    const P = (tag, text) => { const n = h(tag, null, rich(text, les.lang)); paraNodes.push(n); return n; };
    const titleNode = P('h2.lesson-title', les.title);
    const explNodes = expl.map(t => P('p', t));
    let exampleBlock = null;
    if (ex.length) {
      const head = P('h3', 'Ejemplo práctico');
      exampleBlock = h('section.example', null, head, ex.map(t => P('p', t)));
    }
    let kpBlock = null;
    if (les.key_points.length) {
      const head = P('h3', 'Ideas clave');
      kpBlock = h('section.keypoints', null, head, h('ul', null, les.key_points.map(k => P('li', k))));
    }
    paraNodes.forEach((n, i) => n.addEventListener('dblclick', () => reader.goTo(i)));
    const pl = player();
    body.replaceChildren(
      h('p.lesson-meta', null, h('span', null, les.emoji), ` ${les.syllabus_title} · ${les.level_name}`),
      titleNode,
      les.completed_at ? h('p.pill.ok.inline', null, icon('check', 14), 'Lección hecha') : null,
      pl,
      h('article.lesson-body', null, explNodes),
      exampleBlock, kpBlock,
      quiz(),
      supported ? h('p.small.muted.tip', null, icon('info', 14),
        ' Si bloqueas el iPhone, iOS puede parar la voz de la web. Para escuchar con la pantalla apagada, abre la lección en Safari y usa «aA → Escuchar página»; o activa «Mantener la pantalla encendida» en Ajustes.') : null);
    if (wantPlay) requestAnimationFrame(() => pl.scrollIntoView({ block: 'center' }));
  }

  function quiz() {
    const box = h('section.quiz', null, h('h3', null, icon('quiz', 20), 'Preguntas'));
    les.questions.forEach((q, i) => box.append(questionNode(q, i)));
    if (!les.completed_at) {
      box.append(h('p.small.muted', null, 'Al contestarlas todas, la lección queda hecha y sus preguntas pasan al repaso.'));
    }
    return box;
  }

  function questionNode(q, i) {
    const node = h('div.question');
    const paintQ = (res) => {
      const answered = res || q.answered;
      const correct = res ? res.answer : q.answer;
      node.replaceChildren(
        h('p.q-text', null, h('b', null, `${i + 1}. `), rich(q.question, les.lang)),
        h('div.options', null, q.options.map((o, k) => h('button', {
          type: 'button',
          class: `opt${answered && k === correct ? ' right' : ''}${res && k === res.choice && !res.ok ? ' wrong' : ''}`,
          disabled: !!answered,
          onclick: () => answer(k),
        }, h('span.letter', null, LETTERS[k]), h('span', null, rich(o, les.lang))))),
        answered ? h('p.explain', null, res ? (res.ok ? '✅ ¡Correcto! ' : '❌ No. ') : '', rich((res ? res.explain : q.explain) || '', les.lang)) : null);
    };
    async function answer(k) {
      node.querySelectorAll('button').forEach(b => { b.disabled = true; });
      try {
        const r = await api.post(`/api/questions/${q.id}/answer`, { choice: k });
        q.answered = true; q.answer = r.answer; q.explain = r.explain;
        paintQ({ ...r, choice: k });
        if (r.lesson_completed) { les.completed_at = new Date().toISOString(); toast('¡Lección completada! 🎉'); }
      } catch (e) {
        toast(e.message, 'error');
        paintQ(null);
      }
    }
    paintQ(null);
    return node;
  }

  load().catch(e => body.replaceChildren(h('p.form-error', null, e.message)));
  return view;
}
