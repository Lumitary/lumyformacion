// Estructura común de pantalla: barra superior y piloto de conexión con el servidor.
import { h } from './util.js';
import { icon } from './icons.js';

export const net = { online: true, listeners: new Set() };

export function setOnline(ok) {
  if (net.online === ok) return;
  net.online = ok;
  updateLamps();
  net.listeners.forEach(fn => fn(ok));
}

const LAMP_TEXT = { on: 'Conectado al servidor', off: 'Sin conexión con el servidor' };

export function lampButton() {
  const st = net.online ? 'on' : 'off';
  return h('span.lamp-btn', { title: LAMP_TEXT[st], 'aria-label': LAMP_TEXT[st], role: 'img', 'data-lamp': '' },
    h('span', { class: `lamp ${st}` }));
}

export function updateLamps() {
  const st = net.online ? 'on' : 'off';
  document.querySelectorAll('[data-lamp]').forEach(b => {
    b.title = LAMP_TEXT[st];
    b.setAttribute('aria-label', LAMP_TEXT[st]);
    b.firstElementChild.className = `lamp ${st}`;
  });
}

export function page({ title, titleNode, back, actions = [], body, className = '' }) {
  return h('div', { class: `page ${className}` },
    h('header.topbar', null,
      back ? h('a.icon-btn.back', { href: back, 'aria-label': 'Volver' }, icon('back', 22)) : null,
      titleNode || h('h1.title', null, title),
      h('div.top-actions', null, ...actions.filter(Boolean), lampButton())),
    body);
}
