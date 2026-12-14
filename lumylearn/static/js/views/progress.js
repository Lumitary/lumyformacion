// Progreso: racha, avance por temario y nivel, aciertos, temas flojos y calendario de actividad.
import { api } from '../api.js';
import { h, dayDate } from '../util.js';
import { icon } from '../icons.js';
import { page } from '../shell.js';

export function progressView(ctx) {
  const body = h('div.content.narrow', null, h('div.loading', null, h('span.lamp.busy')));
  const view = page({ title: 'Progreso', body });

  function pct(a, b) { return b ? Math.round(a / b * 100) : 0; }

  function calendar(cal) {
    const start = dayDate(cal.from);
    start.setDate(start.getDate() - ((start.getDay() + 6) % 7));      // lunes
    const end = dayDate(cal.to);
    const cells = [];
    for (let d = new Date(start); d <= end; d.setDate(d.getDate() + 1)) {
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
      const a = cal.days[key];
      const lvl = !a ? 0 : a.lessons > 1 ? 3 : a.lessons ? 2 : 1;
      cells.push(h('span', { class: `cal-cell l${lvl}`, title: a ? `${key}: ${a.lessons} lecciones, ${a.reviews} respuestas` : key }));
    }
    return h('div.calendar', null, cells);
  }

  async function load() {
    const p = await api.get('/api/progress');
    const st = p.streak;
    body.replaceChildren(
      h('div.stats', null,
        h('div.stat', null, icon('flame', 22), h('b', null, st.current), h('span', null, 'días de racha')),
        h('div.stat', null, icon('star', 22), h('b', null, st.best), h('span', null, 'mejor racha')),
        h('div.stat', null, icon('book', 22), h('b', null, p.totals.lessons), h('span', null, 'lecciones'))),
      h('div.panel', null, h('h3.section-title', null, 'Últimas 12 semanas'), calendar(p.calendar),
        h('p.small.muted', null, 'Cada casilla es un día (columnas de lunes a domingo). Más oscuro: más lecciones.')),
      ...p.syllabi.map(s => h('div.panel', null,
        h('div.lc-head', null, h('span.emoji', null, s.emoji), h('b.grow', null, s.title), h('span.muted.small', null, `${s.done}/${s.total}`)),
        h('div.levels-bars', null, s.by_level.map(l => h('div.lv-row', { class: l.level === s.current_level ? 'current' : '' },
          h('span.lv-name', null, l.name), h('div.pbar', null, h('span.pbar-fill', { style: { width: `${pct(l.done, l.total)}%` } })),
          h('span.small.muted', null, `${l.done}/${l.total}`)))),
        s.ok + s.ko ? h('p.small.muted', null, `Aciertos en preguntas: ${pct(s.ok, s.ok + s.ko)} % (${s.ok} de ${s.ok + s.ko})`) : null)),
      h('div.panel', null, h('h3.section-title', null, 'Temas flojos'),
        p.weak.length ? h('ul.weak', null, p.weak.map(w => h('li', null,
          h('a', { href: w.lesson_id ? `#/leccion/${w.lesson_id}` : '#/progreso' }, `${w.emoji} ${w.title}`),
          h('span.small.muted', null, ` · ${w.ko} fallo${w.ko === 1 ? '' : 's'}, ${w.ok} acierto${w.ok === 1 ? '' : 's'}`))))
          : h('p.small.muted', null, 'Aún no hay fallos. Aquí saldrán los temas con más preguntas falladas.')));
  }

  load().catch(e => body.replaceChildren(h('p.form-error', null, e.message)));
  return view;
}
