// «Hoy»: la lección del día de cada temario activo, el repaso pendiente y la racha.
import { api } from '../api.js';
import { h, fmtLongDay } from '../util.js';
import { icon } from '../icons.js';
import { page } from '../shell.js';
import { toast } from '../ui.js';

export function todayView(ctx) {
  const body = h('div.content.narrow', null, h('div.loading', null, h('span.lamp.busy')));
  const view = page({
    titleNode: h('div.title-block', null, h('h1.title', null, 'Hoy'), h('span.version-tag', { title: 'Versión de LumyLearn' }, `v${ctx.state.version}`)),
    body,
  });
  let busy = false;

  async function load() {
    const d = await api.get('/api/today');
    paint(d);
  }

  async function generate() {
    if (busy) return;
    busy = true;
    paintBusy();
    try {
      await api.postSlow('/api/today/generate', {}, 240000);
      await load();
    } catch (e) {
      toast(e.message, 'error');
      await load();
    } finally {
      busy = false;
    }
  }

  function paintBusy() {
    body.querySelectorAll('[data-gen]').forEach(b => { b.disabled = true; b.textContent = 'Preparando… (puede tardar un minuto)'; });
  }

  function paint(d) {
    const ld = fmtLongDay(d.day);
    const greet = `${ld.weekday[0].toUpperCase()}${ld.weekday.slice(1)}, ${ld.date}`;
    const st = d.streak;
    const needGen = d.items.some(i => i.topic && !i.lesson);
    body.replaceChildren(
      h('div.today-head', null,
        h('div', null, h('p.muted', null, greet), h('h2', null, `Hola, ${ctx.state.me.display_name}`)),
        h('div', { class: `streak${st.today_done ? ' on' : ''}`, title: `Mejor racha: ${st.best}` }, icon('flame', 22),
          h('b', null, st.current), h('span', null, st.current === 1 ? 'día' : 'días'))),
      d.study_day ? null : h('p.notice', null, icon('info', 16), 'Hoy no es día de estudio. Si te apetece, puedes adelantar igualmente.'),
      ...d.items.map(it => lessonCard(it, d.ai)),
      d.items.length ? null : h('div.empty', null, icon('book', 40), h('h3', null, 'Sin temarios activos'),
        h('p', null, 'Activa o crea un temario para tener tu lección diaria.'), h('a.btn.primary', { href: '#/temarios' }, 'Ver temarios')),
      needGen && d.ai ? h('button.btn.primary.wide', { type: 'button', 'data-gen': '', onclick: generate }, icon('sparkle'), 'Preparar ahora') : null,
      needGen && !d.ai ? h('p.notice', null, icon('info', 16), 'La IA no está configurada en el servidor: solo puedes estudiar las lecciones ya generadas.') : null,
      reviewCard(d.review));
  }

  function lessonCard(it, ai) {
    const s = it.syllabus;
    if (it.finished) {
      return h('div.lesson-card', null, h('div.lc-head', null, h('span.emoji', null, s.emoji), h('span', null, s.title)),
        h('h3', null, '🎉 Temario terminado'), h('a.link', { href: `#/temario/${s.id}` }, 'Añadir más temas'));
    }
    const les = it.lesson;
    const status = les ? (les.completed ? h('span.pill.ok', null, icon('check', 14), 'Hecha')
      : les.pending_questions < les.questions ? h('span.pill', null, `${les.questions - les.pending_questions}/${les.questions} preguntas`)
        : h('span.pill.todo', null, 'Pendiente'))
      : h('span.pill.warn', null, 'Sin preparar');
    const card = h(les ? 'a.lesson-card' : 'div.lesson-card', les ? { href: `#/leccion/${les.id}` } : null,
      h('div.lc-head', null, h('span.emoji', null, s.emoji), h('span.grow', null, s.title), status),
      h('p.lc-level', null, it.topic.level_name),
      h('h3', null, les ? les.title : it.topic.title),
      les ? h('div.lc-actions', null, h('span.btn.small', null, icon('book', 16), 'Leer'),
        h('span.btn.small', { onclick: e => { e.preventDefault(); ctx.go(`#/leccion/${les.id}?play`); } }, icon('headphones', 16), 'Escuchar'))
        : it.error ? h('p.form-error', null, `No se ha podido preparar: ${it.error}`)
          : h('p.muted.small', null, ai ? 'Se prepara sola antes de tu hora, o pulsa «Preparar ahora».' : ''));
    return card;
  }

  function reviewCard(r) {
    if (!r.due && !r.done) return h('div.review-card.quiet', null, icon('repeat', 20), h('span', null, 'Hoy no tienes repaso pendiente.'));
    if (!r.due) return h('div.review-card.quiet', null, icon('check', 20), h('span', null, `Repaso de hoy hecho (${r.done} preguntas).`));
    return h('a.review-card', { href: '#/repaso' }, icon('repeat', 22),
      h('div.grow', null, h('b', null, 'Repaso de hoy'), h('p.muted.small', null, `${r.due} pregunta${r.due === 1 ? '' : 's'} de lecciones anteriores`)),
      icon('chevron'));
  }

  load().catch(e => body.replaceChildren(h('p.form-error', null, e.message)));
  return view;
}
