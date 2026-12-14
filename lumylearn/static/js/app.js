// Arranque, sesión, navegación y repintado de la app.
import { api, ApiError } from './api.js';
import { h } from './util.js';
import { icon } from './icons.js';
import { toast, openModal } from './ui.js';
import { reader } from './speech.js';
import { authView } from './views/auth.js';
import { todayView } from './views/today.js';
import { lessonView } from './views/lesson.js';
import { reviewView } from './views/review.js';
import { syllabiView, syllabusView, newSyllabusView } from './views/syllabi.js';
import { progressView } from './views/progress.js';
import { settingsView } from './views/settings.js';

const root = document.getElementById('app');
let mode = 'loading';            // loading | auth | app
let authExpired = false;
let lastRoute = '';
let renderQueued = false;

export const state = { me: null, version: '', telegram: null, ai: false };

const ctx = {
  state,
  go(hash) { if (location.hash === hash) render(); else location.hash = hash; },
  render: () => scheduleRender(),
  logout,
  showChanges,
  expired() { mode = 'auth'; authExpired = true; render(); },
  async refreshMe() { const me = await api.get('/api/me'); applyMe(me); },
};

function route() {
  const raw = (location.hash || '#/hoy').replace(/^#\/?/, '');
  const [section, ...rest] = raw.split('/');
  return { section: section || 'hoy', a: rest.join('/') };
}

function renderRoute() {
  const r = route();
  if (r.section === 'leccion' && r.a) return lessonView(ctx, r.a);
  if (r.section === 'repaso') return reviewView(ctx);
  if (r.section === 'temarios') return syllabiView(ctx);
  if (r.section === 'temario' && r.a === 'nuevo') return newSyllabusView(ctx);
  if (r.section === 'temario' && r.a) return syllabusView(ctx, r.a);
  if (r.section === 'progreso') return progressView(ctx);
  if (r.section === 'ajustes') return settingsView(ctx);
  return todayView(ctx);
}

const TABS = [
  { id: 'hoy', label: 'Hoy', icon: 'sun' },
  { id: 'repaso', label: 'Repaso', icon: 'repeat' },
  { id: 'temarios', label: 'Temarios', icon: 'book' },
  { id: 'progreso', label: 'Progreso', icon: 'chart' },
  { id: 'ajustes', label: 'Ajustes', icon: 'settings' },
];

function navNode(cls) {
  const sec = route().section;
  const cur = sec === 'leccion' ? 'hoy' : sec === 'temario' ? 'temarios' : sec;
  return h(`nav.${cls}`, { 'aria-label': 'Secciones' }, TABS.map(t =>
    h('a', { href: `#/${t.id}`, class: t.id === cur ? 'on' : '', 'aria-current': t.id === cur ? 'page' : null }, icon(t.icon, 22), h('span', null, t.label))));
}

function scheduleRender() {
  if (renderQueued) return;
  renderQueued = true;
  requestAnimationFrame(() => { renderQueued = false; render(); });
}

function render() {
  if (mode === 'auth') {
    root.replaceChildren(authView({ expired: authExpired, onDone: loggedIn }));
    return;
  }
  if (mode !== 'app') return;
  const routeKey = location.hash;
  const sameRoute = routeKey === lastRoute;
  const winY = window.scrollY;
  if (!sameRoute && !routeKey.startsWith('#/leccion/')) reader.stop();
  const view = renderRoute();
  root.replaceChildren(h('div.shell', null,
    h('aside.sidebar', null,
      h('div.brand', null, h('img', { src: '/icons/icon-192.png?v=2', alt: '', width: 34, height: 34, class: 'brand-logo' }),
        h('span', null, 'Lumy', h('b', null, 'Learn'))),
      navNode('side-nav'),
      h('div.side-foot.muted.small', null, `v${state.version}`)),
    h('main.main', null, view, navNode('tabbar'))));
  window.scrollTo(0, sameRoute ? winY : 0);
  lastRoute = routeKey;
}

function applyMe(me) {
  state.me = me.user;
  state.version = me.version;
  state.telegram = me.telegram;
  state.ai = me.ai;
}

function loggedIn(_user, me) {
  applyMe(me);
  mode = 'app';
  authExpired = false;
  render();
}

async function logout() {
  try { await api.post('/api/auth/logout'); } catch { /* da igual */ }
  reader.stop();
  state.me = null;
  mode = 'auth';
  render();
}

export function showChanges(changes) {
  openModal({
    title: 'Novedades',
    render: () => h('div.changes', null, changes.map(c => h('section', null,
      h('h3', null, `${c.version}`, h('span.muted.small', null, ` · ${c.date}`)),
      h('ul', null, c.items.map(i => h('li', null, i)))))),
  });
}

window.addEventListener('hashchange', () => render());
window.addEventListener('unhandledrejection', e => {
  if (e.reason instanceof ApiError && e.reason.status === 401) { ctx.expired(); return; }
  if (e.reason && e.reason.message) toast(e.reason.message, 'error');
});

async function boot() {
  try {
    const me = await api.get('/api/me');
    applyMe(me);
    mode = 'app';
  } catch (e) {
    mode = 'auth';
  }
  render();
}

if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
boot();
