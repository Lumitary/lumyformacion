// Repaso espaciado: las preguntas que tocan hoy, de una en una.
import { api } from '../api.js';
import { h, rich } from '../util.js';
import { icon } from '../icons.js';
import { page } from '../shell.js';
import { toast } from '../ui.js';

const LETTERS = 'ABCD';

export function reviewView(ctx) {
  const body = h('div.content.narrow', null, h('div.loading', null, h('span.lamp.busy')));
  const view = page({ title: 'Repaso', body });
  let queue = [];
  let i = 0;
  let ok = 0;
  let total = 0;

  async function load() {
    const r = await api.get('/api/review');
    queue = r.questions;
    total = queue.length;
    i = 0; ok = 0;
    if (!queue.length) {
      body.replaceChildren(h('div.empty', null, icon('check', 40),
        h('h3', null, r.done ? 'Repaso de hoy terminado' : 'Nada que repasar hoy'),
        h('p', null, r.done ? `Has contestado ${r.done} pregunta${r.done === 1 ? '' : 's'} hoy. Mañana habrá más.`
          : 'Las preguntas de cada lección entran en el repaso al día siguiente de terminarla.'),
        h('a.btn', { href: '#/hoy' }, 'Volver a Hoy')));
      return;
    }
    show();
  }

  function show() {
    if (i >= queue.length) {
      body.replaceChildren(h('div.empty', null, icon('sparkle', 40), h('h3', null, '¡Repaso terminado!'),
        h('p', null, `${ok} de ${total} correctas. Las falladas vuelven mañana; las acertadas, más adelante.`),
        h('a.btn.primary', { href: '#/hoy' }, 'Volver a Hoy')));
      return;
    }
    const q = queue[i];
    const next = h('button.btn.primary.wide', { type: 'button', onclick: () => { i += 1; show(); } }, i + 1 < queue.length ? 'Siguiente' : 'Terminar');
    const feedback = h('div.feedback');
    const opts = h('div.options', null, q.options.map((o, k) => h('button', { type: 'button', class: 'opt', onclick: () => answer(k) },
      h('span.letter', null, LETTERS[k]), h('span', null, rich(o, q.lang)))));
    async function answer(k) {
      opts.querySelectorAll('button').forEach(b => { b.disabled = true; });
      try {
        const r = await api.post(`/api/questions/${q.id}/answer`, { choice: k });
        if (r.ok) ok += 1;
        opts.children[r.answer].classList.add('right');
        if (!r.ok) opts.children[k].classList.add('wrong');
        const when = r.interval === 1 ? 'mañana' : `en ${r.interval} días`;
        feedback.replaceChildren(h('p.explain', null, r.ok ? '✅ ¡Correcto! ' : '❌ No. ', rich(r.explain || '', q.lang)),
          h('p.small.muted', null, `Vuelve ${when}.`), next);
      } catch (e) {
        toast(e.message, 'error');
        opts.querySelectorAll('button').forEach(b => { b.disabled = false; });
      }
    }
    body.replaceChildren(
      h('div.review-progress', null, h('span', null, `${i + 1} de ${queue.length}`), h('div.pbar', null, h('span.pbar-fill', { style: { width: `${Math.round(i / queue.length * 100)}%` } }))),
      h('div.question.big', null,
        h('p.lesson-meta', null, `${q.emoji} ${q.syllabus_title} · `, h('a', { href: `#/leccion/${q.lesson_id}` }, q.topic_title)),
        h('p.q-text', null, rich(q.question, q.lang)), opts, feedback));
  }

  load().catch(e => body.replaceChildren(h('p.form-error', null, e.message)));
  return view;
}
