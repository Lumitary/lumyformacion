// Temarios: lista, índice por niveles (editable) y creación con propuesta de la IA.
import { api } from '../api.js';
import { h, rich } from '../util.js';
import { icon } from '../icons.js';
import { page } from '../shell.js';
import { toast, confirmDialog, openMenu, openModal, promptDialog } from '../ui.js';

const DEFAULT_LEVELS = ['Nivel 1 · Fundamentos', 'Nivel 2 · Intermedio', 'Nivel 3 · Avanzado', 'Nivel 4 · Especializado'];
const CEFR_LEVELS = ['A1 · Acceso', 'A2 · Plataforma', 'B1 · Umbral', 'B2 · Avanzado', 'C1 · Dominio operativo'];
const LETTERS = 'ABCD';
const LANGS = { 'en-GB': 'inglés', 'it-IT': 'italiano', 'fr-FR': 'francés', 'de-DE': 'alemán', 'pt-PT': 'portugués' };
const STATUS = { done: ['check', 'Hecho'], skipped: ['skip', 'Saltado'], pending: ['', ''] };

function bar(done, total) {
  return h('div.pbar', null, h('span.pbar-fill', { style: { width: `${total ? Math.round(done / total * 100) : 0}%` } }));
}

// ------------------------------------------------------------------ lista

export function syllabiView(ctx) {
  const body = h('div.content.narrow', null, h('div.loading', null, h('span.lamp.busy')));
  const view = page({ title: 'Temarios', actions: [h('a.icon-btn', { href: '#/temario/nuevo', 'aria-label': 'Nuevo temario' }, icon('plus', 22))], body });

  async function load() {
    const { syllabi } = await api.get('/api/syllabi');
    paint(syllabi);
  }

  async function move(s, dir) {
    paint((await api.post(`/api/syllabi/${s.id}/move`, { dir })).syllabi);
  }

  async function toggle(s, on) {
    await api.patch(`/api/syllabi/${s.id}`, { active: on });
    toast(on ? `«${s.title}» activo: entra en la lección del día` : `«${s.title}» inactivo: se guarda, pero no se estudia ni se notifica`);
    load();
  }

  async function remove(s) {
    const extra = s.done ? ` Llevas ${s.done} de ${s.total} temas hechos: se pierden sus lecciones, preguntas y repaso.` : ' Se borran sus temas, lecciones, preguntas y repaso.';
    if (!await confirmDialog({ title: `¿Eliminar «${s.title}»?`, message: `${extra.trim()} No se puede deshacer.`, confirmLabel: 'Eliminar', danger: true })) return;
    try {
      await api.del(`/api/syllabi/${s.id}`);
      toast(`«${s.title}» eliminado`);
      load();
    } catch (e) { toast(e.message, 'error'); }
  }

  function card(s, i, list) {
    return h('div.syl-card', { class: s.active ? '' : 'paused' },
      h('a.syl-main', { href: `#/temario/${s.id}` },
        h('div.lc-head', null, h('span.emoji', null, s.emoji), h('b.grow', null, s.title)),
        h('p.muted.small', null, `${s.lang_name ? `Idioma: ${s.lang_name} · ` : ''}${s.done} de ${s.total} temas · ${s.levels[s.current_level - 1] || ''}`),
        bar(s.done, s.total),
        s.next ? h('p.small', null, 'Siguiente: ', h('b', null, s.next.title)) : h('p.small', null, '🎉 Terminado')),
      h('div.syl-side', null,
        h('label.switch-row', { title: s.active ? 'Activo' : 'Inactivo' },
          h('input', { type: 'checkbox', class: 'toggle', checked: s.active, 'aria-label': 'Activo', onchange: e => toggle(s, e.target.checked) }),
          h('span.small', null, s.active ? 'Activo' : 'Inactivo')),
        i > 0 ? h('button.icon-btn', { type: 'button', 'aria-label': 'Subir', onclick: () => move(s, 'up') }, icon('up', 18)) : null,
        i < list.length - 1 ? h('button.icon-btn', { type: 'button', 'aria-label': 'Bajar', onclick: () => move(s, 'down') }, icon('down', 18)) : null,
        h('button.icon-btn.danger', { type: 'button', 'aria-label': `Eliminar «${s.title}»`, title: 'Eliminar', onclick: () => remove(s) }, icon('trash', 18))));
  }

  function paint(list) {
    const active = list.filter(s => s.active);
    const inactive = list.filter(s => !s.active);
    body.replaceChildren(
      list.length ? h('div.group-head', null, h('h3', null, `Activos (${active.length})`),
        h('p.small.muted', null, 'Los que estás haciendo: tienen lección del día, repaso y aviso por Telegram.')) : null,
      ...active.map((s, i) => card(s, list.indexOf(s), list)),
      list.length && !active.length ? h('p.notice', null, icon('info', 16), 'No tienes ningún temario activo: activa uno para tener lección diaria.') : null,
      inactive.length ? h('div.group-head', null, h('h3', null, `Inactivos (${inactive.length})`),
        h('p.small.muted', null, 'Preparados pero en espera: se guardan con su progreso, sin lección diaria, repaso ni avisos.')) : null,
      ...inactive.map(s => card(s, list.indexOf(s), list)),
      list.length ? null : h('div.empty', null, icon('book', 40), h('h3', null, 'Aún no hay temarios'),
        h('div.row.center', null,
          h('a.btn.primary', { href: '#/temario/nuevo' }, 'Crear temario'),
          h('button.btn', { type: 'button', onclick: async () => { await api.post('/api/syllabi/seed'); load(); } }, 'Recuperar los iniciales'))),
      h('a.btn.wide.ghost-add', { href: '#/temario/nuevo' }, icon('plus'), 'Nuevo temario'));
  }

  load().catch(e => body.replaceChildren(h('p.form-error', null, e.message)));
  return view;
}

// ------------------------------------------------------------------ índice de un temario

export function syllabusView(ctx, id) {
  const body = h('div.content.narrow', null, h('div.loading', null, h('span.lamp.busy')));
  const menuBtn = h('button.icon-btn', { type: 'button', 'aria-label': 'Opciones del temario', onclick: () => sylMenu() }, icon('more', 22));
  const view = page({ title: 'Temario', back: '#/temarios', actions: [menuBtn], body });
  let s = null;

  async function load() { s = (await api.get(`/api/syllabi/${id}`)).syllabus; paint(); }
  const set = r => { s = r.syllabus; paint(); };

  function sylMenu() {
    if (!s) return;
    openMenu(s.title, [
      { icon: 'edit', label: 'Editar título, objetivo y niveles', onClick: editSyllabus },
      { icon: s.active ? 'pause' : 'play', label: s.active ? 'Desactivar (sin lección diaria ni avisos)' : 'Activar (entra en la lección del día)', onClick: async () => set(await api.patch(`/api/syllabi/${id}`, { active: !s.active })) },
      { icon: 'trash', label: 'Eliminar temario', danger: true, onClick: async () => {
        if (!await confirmDialog({ title: '¿Eliminar el temario?', message: 'Se borran sus temas, lecciones, preguntas y repaso. No se puede deshacer.', confirmLabel: 'Eliminar', danger: true })) return;
        await api.del(`/api/syllabi/${id}`);
        ctx.go('#/temarios');
      } },
    ]);
  }

  function editSyllabus() {
    const title = h('input.field', { value: s.title, maxlength: 80 });
    const emoji = h('input.field', { value: s.emoji, maxlength: 8, style: { width: '80px' } });
    const goal = h('textarea.field', { rows: 4 }, s.goal);
    const context = h('textarea.field', { rows: 3 }, s.context);
    const levels = h('textarea.field', { rows: 5 }, s.levels.join('\n'));
    const m = openModal({
      title: 'Editar temario',
      render: () => h('div.stack', null,
        h('div.row', null, h('label.stack', null, h('span.label', null, 'Icono'), emoji), h('label.stack.grow', null, h('span.label', null, 'Título'), title)),
        h('label.stack', null, h('span.label', null, 'Objetivo y punto de partida (lo usa la IA)'), goal),
        h('label.stack', null, h('span.label', null, 'Contexto de los ejemplos'), context),
        h('label.stack', null, h('span.label', null, 'Niveles, uno por línea (del más básico al más especializado)'), levels)),
      actions: () => [
        h('button.btn', { type: 'button', onclick: () => m.close() }, 'Cancelar'),
        h('button.btn.primary', { type: 'button', onclick: async () => {
          try {
            set(await api.patch(`/api/syllabi/${id}`, { title: title.value, emoji: emoji.value, goal: goal.value, context: context.value,
              levels: levels.value.split('\n').map(x => x.trim()).filter(Boolean) }));
            m.close();
          } catch (e) { toast(e.message, 'error'); }
        } }, 'Guardar'),
      ],
    });
  }

  async function topicMenu(t) {
    const lvlOpts = s.levels.map((name, i) => ({ value: i + 1, name }));
    openMenu(t.title, [
      { icon: 'book', label: t.lesson_id ? 'Abrir la lección' : 'Estudiarlo ahora', hint: t.lesson_id ? '' : 'Genera la lección con la IA', onClick: () => study(t) },
      { icon: 'edit', label: 'Editar', onClick: () => editTopic(t) },
      { icon: 'up', label: 'Subir', onClick: async () => set(await api.post(`/api/topics/${t.id}/move`, { dir: 'up' })) },
      { icon: 'down', label: 'Bajar', onClick: async () => set(await api.post(`/api/topics/${t.id}/move`, { dir: 'down' })) },
      lvlOpts.length > 1 ? { icon: 'bars', label: 'Cambiar de nivel', onClick: () => openMenu('Nivel', lvlOpts.map(o => ({
        label: o.name, active: o.value === t.level, onClick: async () => set(await api.patch(`/api/topics/${t.id}`, { level: o.value })),
      }))) } : null,
      t.status === 'skipped'
        ? { icon: 'refresh', label: 'Recuperar (deja de estar saltado)', onClick: async () => set(await api.post(`/api/topics/${t.id}/skip`, { skip: false })) }
        : t.status === 'pending' ? { icon: 'skip', label: 'Saltar', hint: 'No entra en la lección del día', onClick: async () => set(await api.post(`/api/topics/${t.id}/skip`, { skip: true })) } : null,
      t.status !== 'pending' || !t.next ? { icon: 'repeat', label: t.status === 'pending' ? 'Ponerlo el siguiente' : 'Repetir', hint: 'Vuelve a ser el siguiente tema', onClick: async () => { set(await api.post(`/api/topics/${t.id}/repeat`)); toast('Será tu próxima lección de este temario'); } } : null,
      { icon: 'plus', label: 'Añadir un tema debajo', onClick: () => addTopic(t.level, t.id) },
      { icon: 'trash', label: 'Borrar', danger: true, onClick: async () => {
        if (!await confirmDialog({ title: '¿Borrar el tema?', message: 'Se borra también su lección y sus preguntas.', confirmLabel: 'Borrar', danger: true })) return;
        set(await api.del(`/api/topics/${t.id}`));
      } },
    ]);
  }

  async function study(t) {
    if (t.lesson_id) { ctx.go(`#/leccion/${t.lesson_id}`); return; }
    toast('Generando la lección… puede tardar un minuto');
    const r = await api.postSlow(`/api/topics/${t.id}/lesson`, {}, 240000);
    ctx.go(`#/leccion/${r.lesson_id}`);
  }

  function editTopic(t) {
    const title = h('input.field', { value: t.title, maxlength: 160 });
    const summary = h('textarea.field', { rows: 3 }, t.summary);
    const m = openModal({
      title: 'Editar tema',
      render: () => h('div.stack', null, h('label.stack', null, h('span.label', null, 'Título'), title),
        h('label.stack', null, h('span.label', null, 'Qué debe cubrir (lo usa la IA)'), summary)),
      actions: () => [
        h('button.btn', { type: 'button', onclick: () => m.close() }, 'Cancelar'),
        h('button.btn.primary', { type: 'button', onclick: async () => {
          try { set(await api.patch(`/api/topics/${t.id}`, { title: title.value, summary: summary.value })); m.close(); } catch (e) { toast(e.message, 'error'); }
        } }, 'Guardar'),
      ],
    });
  }

  async function addTopic(level, after) {
    const title = await promptDialog({ title: 'Nuevo tema', label: 'Título del tema', confirmLabel: 'Añadir' });
    if (!title) return;
    set(await api.post(`/api/syllabi/${id}/topics`, { title, level, after }));
  }

  function paint() {
    view.querySelector('.title').textContent = s.title;
    const sections = s.levels.map((name, i) => {
      const lv = i + 1;
      const topics = s.topics.filter(t => t.level === lv);
      const done = topics.filter(t => t.status === 'done').length;
      return h('section.level', { class: lv === s.current_level ? 'current' : '' },
        h('div.level-head', null, h('h3', null, name), h('span.muted.small', null, `${done}/${topics.length}`)),
        h('ol.topics', null, topics.map(t => h('li', { class: `topic ${t.status}${t.next ? ' next' : ''}` },
          h('button', { type: 'button', onclick: () => topicMenu(t) },
            h('span.t-state', null, t.next ? icon('play', 16) : STATUS[t.status][0] ? icon(STATUS[t.status][0], 16) : h('span.dot')),
            h('span.grow', null, h('span.t-title', null, t.title), t.summary ? h('span.t-sum', null, t.summary) : null),
            t.times > 1 ? h('span.pill', null, `×${t.times}`) : null,
            t.next ? h('span.pill.todo', null, 'Siguiente') : null)))),
        h('button.link', { type: 'button', onclick: () => addTopic(lv) }, '+ Añadir tema a este nivel'));
    });
    body.replaceChildren(
      h('div.syl-top', null, h('span.emoji.big', null, s.emoji),
        h('div.grow', null, h('p.muted.small', null, `${s.done} de ${s.total} temas hechos${s.skipped ? ` · ${s.skipped} saltados` : ''}${s.active ? '' : ' · inactivo'}`), bar(s.done, s.total))),
      h('label.panel.row.between.active-row', null,
        h('span', null, h('b', null, s.active ? 'Temario activo' : 'Temario inactivo'),
          h('span.small.muted.block', null, s.active ? 'Tiene lección del día, repaso y aviso por Telegram.' : 'Se guarda con su progreso, pero no se estudia ni se notifica.')),
        h('input', { type: 'checkbox', class: 'toggle', checked: s.active, onchange: async e => set(await api.patch(`/api/syllabi/${id}`, { active: e.target.checked })) })),
      s.goal ? h('p.small.muted.goal', null, s.goal) : null,
      ...sections);
  }

  load().catch(e => body.replaceChildren(h('p.form-error', null, e.message)));
  return view;
}

// ------------------------------------------------------------------ nuevo temario

export function newSyllabusView(ctx) {
  const body = h('div.content.narrow');
  const view = page({ title: 'Nuevo temario', back: '#/temarios', body });
  const title = h('input.field', { maxlength: 80, placeholder: 'p. ej. Python para análisis de datos' });
  const emoji = h('input.field', { value: '📘', maxlength: 8, style: { width: '80px' } });
  const goal = h('textarea.field', { rows: 3, placeholder: 'Para qué lo quieres y desde dónde partes (lo usa la IA para el nivel y los ejemplos)' });
  const context = h('textarea.field', { rows: 2, placeholder: 'p. ej. ejemplos en contexto bancario' });
  let draft = null;           // { levels: [...], topics: [{level,title,summary}], placement? }
  let languages = LANGS;
  const draftBox = h('div');
  const testBox = h('div');
  const activeBox = h('input', { type: 'checkbox', class: 'toggle', checked: true });

  // Tipo de temario: general o idioma (con el idioma que se aprende).
  const kindSel = h('select.field', { onchange: () => kindChanged() },
    h('option', { value: 'general' }, 'General (un tema o materia)'),
    h('option', { value: 'language' }, 'Idioma (inglés, italiano…)'));
  const langSel = h('select.field');
  const langRow = h('label.stack', { hidden: true }, h('span.label', null, 'Idioma que quieres aprender'), langSel);
  const fillLangs = () => langSel.replaceChildren(...Object.entries(languages).map(([code, name]) =>
    h('option', { value: code, selected: code === (langSel.value || 'en-GB') }, `${name[0].toUpperCase()}${name.slice(1)}`)));
  fillLangs();
  api.get('/api/syllabi').then(r => { if (r.languages) { languages = r.languages; fillLangs(); } }).catch(() => {});
  const isLang = () => kindSel.value === 'language';
  function kindChanged() {
    langRow.hidden = !isLang();
    if (isLang()) {
      if (emoji.value === '📘') emoji.value = '🗣️';
      title.placeholder = 'p. ej. Inglés para reuniones de trabajo';
      goal.placeholder = 'Para qué lo quieres (viajar, trabajo…) y qué nivel crees tener';
      context.placeholder = 'p. ej. situaciones de oficina y banca';
    } else {
      if (emoji.value === '🗣️') emoji.value = '📘';
      title.placeholder = 'p. ej. Python para análisis de datos';
      goal.placeholder = 'Para qué lo quieres y desde dónde partes (lo usa la IA para el nivel y los ejemplos)';
      context.placeholder = 'p. ej. ejemplos en contexto bancario';
    }
  }
  const header = () => ({ title: title.value, goal: goal.value, context: context.value, kind: kindSel.value, lang: isLang() ? langSel.value : '' });
  const busy = (btn, text) => { const old = btn.textContent; btn.disabled = true; btn.textContent = text; return () => { btn.disabled = false; btn.textContent = old; }; };

  async function propose(btn, placement = null) {
    if (!title.value.trim() && !isLang()) { toast('Escribe primero el título', 'error'); return; }
    if (!title.value.trim()) title.value = `${langSel.selectedOptions[0].textContent}`;
    const done = busy(btn, 'La IA está preparando el índice…');
    try {
      draft = await api.postSlow('/api/syllabi/propose', { ...header(), placement }, 180000);
      if (placement) testBox.replaceChildren();
      paintDraft();
    } catch (e) { toast(e.message, 'error'); } finally { done(); }
  }

  // Prueba de nivel: la IA prepara preguntas de varios niveles; con las respuestas ajusta el índice.
  async function startTest(btn) {
    if (!title.value.trim() && !isLang()) { toast('Escribe primero el título', 'error'); return; }
    if (!title.value.trim()) title.value = `${langSel.selectedOptions[0].textContent}`;
    const done = busy(btn, 'La IA está preparando la prueba…');
    try {
      const test = await api.postSlow('/api/syllabi/placement', header(), 180000);
      draft = null; draftBox.replaceChildren();
      paintTest(test.questions);
    } catch (e) { toast(e.message, 'error'); } finally { done(); }
  }

  function paintTest(questions) {
    const lang = isLang() ? langSel.value : '';
    const choices = questions.map(() => null);
    const counter = h('span.small.muted');
    const sendBtn = h('button.btn.primary.wide', { type: 'button', onclick: () => {
      if (choices.some(c => c === null)) { toast('Contesta todas (o marca «No lo sé»)', 'error'); return; }
      propose(sendBtn, questions.map((q, i) => ({ question: q.question, options: q.options, answer: q.answer, level: q.level, choice: choices[i] })));
    } }, icon('sparkle'), 'Ver mi nivel y proponer el índice');
    const sync = () => { counter.textContent = `${choices.filter(c => c !== null).length} de ${questions.length} contestadas`; };
    const qNode = (q, i) => {
      const opts = h('div.options');
      const paint = () => opts.replaceChildren(
        ...q.options.map((o, k) => h('button', { type: 'button', class: `opt${choices[i] === k ? ' chosen' : ''}`, onclick: () => { choices[i] = k; paint(); sync(); } },
          h('span.letter', null, LETTERS[k]), h('span', null, rich(o, lang)))),
        h('button', { type: 'button', class: `opt dunno${choices[i] === -1 ? ' chosen' : ''}`, onclick: () => { choices[i] = -1; paint(); sync(); } },
          h('span.letter', null, '?'), h('span', null, 'No lo sé')));
      paint();
      return h('div.question', null, h('p.q-text', null, h('b', null, `${i + 1}. `), rich(q.question, lang)), opts);
    };
    testBox.replaceChildren(h('section.quiz', null,
      h('h3', null, icon('quiz', 20), 'Prueba de nivel'),
      h('p.small.muted', null, 'Van de lo más fácil a lo más difícil. Si no sabes una, marca «No lo sé»: es mejor que adivinar, así el temario empieza donde toca. No cuenta para tu progreso.'),
      ...questions.map(qNode), counter, sendBtn));
    sync();
    testBox.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }

  function manual() {
    testBox.replaceChildren();
    draft = { levels: [...(isLang() ? CEFR_LEVELS : DEFAULT_LEVELS)], topics: [] };
    paintDraft();
  }

  function placementSummary(p) {
    const names = isLang() ? CEFR_LEVELS : DEFAULT_LEVELS;
    const lvl = p.level ? names[p.level - 1] || `Nivel ${p.level}` : 'desde cero';
    return h('div.notice.placement', null, icon('sparkle', 18),
      h('div', null, h('b', null, `Prueba de nivel: ${p.right} de ${p.total} bien · nivel estimado: ${lvl}`),
        h('p.small.muted', null, p.level ? 'El índice salta o resume lo que ya dominas y profundiza a partir de ahí.' : 'El índice empieza por lo más básico.')));
  }

  function paintDraft() {
    draftBox.replaceChildren(
      h('h3.section-title', null, 'Revisa el índice'),
      draft.placement ? placementSummary(draft.placement) : null,
      h('p.small.muted', null, 'Cambia los títulos, quita lo que sobre o añade temas. Podrás seguir editándolo después.'),
      ...draft.levels.map((name, i) => {
        const lv = i + 1;
        const lvName = h('input.field.level-name', { value: name, onchange: e => { draft.levels[i] = e.target.value; } });
        return h('section.level', null, h('div.level-head', null, lvName),
          h('ol.topics.edit', null, draft.topics.map((t, k) => t.level !== lv ? null : h('li.topic', null,
            h('input.field', { value: t.title, onchange: e => { t.title = e.target.value; } }),
            h('button.icon-btn', { type: 'button', 'aria-label': 'Quitar', onclick: () => { draft.topics.splice(k, 1); paintDraft(); } }, icon('close', 18))))),
          h('button.link', { type: 'button', onclick: () => { draft.topics.push({ level: lv, title: 'Nuevo tema', summary: '' }); paintDraft(); } }, '+ Añadir tema'));
      }),
      h('button.btn.primary.wide', { type: 'button', onclick: create }, icon('check'), 'Crear temario'));
    draftBox.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }

  async function create() {
    if (!title.value.trim()) { toast('Escribe el título', 'error'); return; }
    try {
      const r = await api.post('/api/syllabi', { ...header(), emoji: emoji.value, active: activeBox.checked,
        levels: draft.levels.filter(Boolean), topics: draft.topics.filter(t => t.title.trim()) });
      toast('Temario creado');
      ctx.go(`#/temario/${r.syllabus.id}`);
    } catch (e) { toast(e.message, 'error'); }
  }

  const testBtn = h('button.btn.primary', { type: 'button', onclick: () => startTest(testBtn) }, 'Hacer prueba de nivel');
  const proposeBtn = h('button.btn', { type: 'button', onclick: () => propose(proposeBtn) }, 'Proponer sin prueba');
  body.append(
    h('div.panel.stack', null,
      h('label.stack', null, h('span.label', null, 'Tipo'), kindSel),
      langRow,
      h('div.row', null, h('label.stack', null, h('span.label', null, 'Icono'), emoji), h('label.stack.grow', null, h('span.label', null, 'Título'), title)),
      h('label.stack', null, h('span.label', null, 'Objetivo y punto de partida'), goal),
      h('label.stack', null, h('span.label', null, 'Contexto de los ejemplos'), context),
      h('label.row.between', null, h('span', null, 'Activo desde ya', h('span.small.muted.block', null, 'Si lo desmarcas, queda preparado sin lección diaria ni avisos.')), activeBox),
      ctx.state.ai ? h('p.small.muted', null, 'La prueba de nivel son unas preguntas rápidas para que el temario empiece en tu nivel y no repita lo que ya sabes.') : null,
      h('div.row.wrap', null, ctx.state.ai ? testBtn : null, ctx.state.ai ? proposeBtn : null, h('button.btn', { type: 'button', onclick: manual }, 'Hacerlo a mano'))),
    testBox,
    draftBox);
  return view;
}
