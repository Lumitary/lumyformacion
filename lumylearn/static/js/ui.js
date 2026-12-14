// Piezas de interfaz reutilizables: ventanas, menús, avisos y avatares.
import { h } from './util.js';
import { icon } from './icons.js';

const stack = [];

function root() {
  let el = document.getElementById('overlay');
  if (!el) { el = h('div', { id: 'overlay' }); document.body.append(el); }
  return el;
}

// render() devuelve el contenido; se vuelve a llamar con refreshModals() cuando cambian los datos.
export function openModal({ title, render, className = '', onClose, dismissable = true, actions }) {
  const body = h('div.modal-body');
  const panel = h('div', { class: `modal ${className}`, role: 'dialog', 'aria-modal': 'true', 'aria-label': title || '' });
  const backdrop = h('div.backdrop', {
    onclick: e => { if (e.target === backdrop && dismissable) close(); },
  }, panel);
  if (title) {
    panel.append(h('div.modal-head', null,
      h('h2', null, title),
      dismissable ? h('button.icon-btn', { type: 'button', 'aria-label': 'Cerrar', onclick: () => close() }, icon('close')) : null));
  }
  panel.append(body);
  let foot = null;
  if (actions) { foot = h('div.modal-foot'); panel.append(foot); }
  const entry = { refresh, close, panel };

  function refresh() {
    const keep = body.scrollTop;
    body.replaceChildren(render(entry));
    if (foot) foot.replaceChildren(...actions(entry));
    body.scrollTop = keep;
  }
  function close(result) {
    const i = stack.indexOf(entry);
    if (i < 0) return;
    stack.splice(i, 1);
    document.body.classList.toggle('modal-open', stack.length > 0);
    backdrop.classList.add('leaving');
    setTimeout(() => backdrop.remove(), 160);
    onClose && onClose(result);
  }
  refresh();
  root().append(backdrop);
  stack.push(entry);
  document.body.classList.add('modal-open');
  requestAnimationFrame(() => {
    const first = panel.querySelector('[autofocus]');
    if (first) first.focus();
  });
  return entry;
}

export function refreshModals() {
  for (const m of stack) {
    if (m.panel.contains(document.activeElement) && document.activeElement.matches('input, textarea')) continue;
    m.refresh();
  }
}

export const modalOpen = () => stack.length > 0;

document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && stack.length) stack[stack.length - 1].close();
});

export function confirmDialog({ title, message, confirmLabel = 'Aceptar', cancelLabel = 'Cancelar', danger = false }) {
  return new Promise(resolve => {
    let done = false;
    const m = openModal({
      title, className: 'small',
      render: () => h('p.muted', null, message),
      actions: () => [
        h('button.btn', { type: 'button', onclick: () => { done = true; m.close(); resolve(false); } }, cancelLabel),
        h('button', { type: 'button', class: danger ? 'btn danger' : 'btn primary', onclick: () => { done = true; m.close(); resolve(true); } }, confirmLabel),
      ],
      onClose: () => { if (!done) resolve(false); },
    });
  });
}

export function promptDialog({ title, label, value = '', placeholder = '', confirmLabel = 'Guardar', multiline = false }) {
  return new Promise(resolve => {
    let done = false;
    const input = multiline
      ? h('textarea.field', { rows: 4, placeholder, autofocus: true }, value)
      : h('input.field', { type: 'text', value, placeholder, autofocus: true, enterkeyhint: 'done' });
    const submit = () => { done = true; m.close(); resolve(input.value.trim()); };
    if (!multiline) input.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); submit(); } });
    const m = openModal({
      title, className: 'small',
      render: () => h('label.stack', null, label ? h('span.label', null, label) : null, input),
      actions: () => [
        h('button.btn', { type: 'button', onclick: () => { done = true; m.close(); resolve(null); } }, 'Cancelar'),
        h('button.btn.primary', { type: 'button', onclick: submit }, confirmLabel),
      ],
      onClose: () => { if (!done) resolve(null); },
    });
    requestAnimationFrame(() => { input.focus(); if (!multiline) input.select(); });
  });
}

// Menú de acciones (hoja inferior en el móvil).
export function openMenu(title, items) {
  const m = openModal({
    title, className: 'menu',
    render: () => h('div.menu-list', null, items.filter(Boolean).map(it =>
      h('button', {
        type: 'button', class: `menu-item${it.danger ? ' danger' : ''}${it.active ? ' active' : ''}`,
        onclick: () => { m.close(); it.onClick(); },
      }, it.icon ? icon(it.icon) : h('span.ic'), h('span', null, it.label), it.hint ? h('span.hint', null, it.hint) : null))),
  });
  return m;
}

let toastTimer;
export function toast(message, kind = '') {
  let el = document.getElementById('toast');
  if (!el) { el = h('div', { id: 'toast', role: 'status', 'aria-live': 'polite' }); document.body.append(el); }
  el.className = `show ${kind}`;
  el.textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = kind; }, 3600);
}

export function emptyState(iconName, title, text, action) {
  return h('div.empty', null, icon(iconName, 40), h('h3', null, title), text ? h('p', null, text) : null, action || null);
}

export function segmented(options, value, onChange) {
  return h('div.segmented', { role: 'radiogroup' }, options.map(o =>
    h('button', {
      type: 'button', role: 'radio', 'aria-checked': String(o.value === value), class: o.value === value ? 'on' : '',
      onclick: () => onChange(o.value),
    }, o.label)));
}
