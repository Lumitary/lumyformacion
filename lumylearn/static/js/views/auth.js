// Entrar y registrarse (con código de invitación).
import { api, NetworkError } from '../api.js';
import { h } from '../util.js';
import { icon } from '../icons.js';

export function authView({ expired = false, onDone }) {
  let register = false;
  let canRegister = false;
  const box = h('div.auth-card');

  api.get('/api/auth/info').then(r => { canRegister = r.register; paint(); }).catch(() => {});

  function paint() {
    const err = h('p.form-error', { role: 'alert' });
    const user = h('input.field', { name: 'username', autocomplete: 'username', autocapitalize: 'none', autocorrect: 'off', spellcheck: 'false', required: true });
    const pass = h('input.field', { name: 'password', type: 'password', autocomplete: register ? 'new-password' : 'current-password', required: true, minlength: register ? 8 : null });
    const name = h('input.field', { name: 'name', autocomplete: 'name', required: true });
    const code = h('input.field.code', { name: 'invite', autocapitalize: 'characters', autocorrect: 'off', required: true });
    const btn = h('button.btn.primary.wide', { type: 'submit' }, register ? 'Crear cuenta' : 'Entrar');
    const form = h('form.auth-form', {
      onsubmit: async e => {
        e.preventDefault();
        err.textContent = '';
        btn.disabled = true;
        const label = btn.textContent;
        btn.textContent = 'Un momento…';
        try {
          const r = register
            ? await api.post('/api/auth/register', { invite_code: code.value.trim(), username: user.value.trim(), display_name: name.value.trim(), password: pass.value })
            : await api.post('/api/auth/login', { username: user.value.trim(), password: pass.value });
          const me = await api.get('/api/me');
          onDone(r.user, me);
        } catch (e2) {
          err.textContent = e2 instanceof NetworkError ? 'No hay conexión con el servidor. Comprueba tu conexión e inténtalo de nuevo.' : (e2.message || 'Ha ocurrido un error.');
          btn.disabled = false;
          btn.textContent = label;
        }
      },
    },
    register ? h('label.stack', null, h('span.label', null, 'Código de invitación'), code) : null,
    register ? h('label.stack', null, h('span.label', null, 'Tu nombre'), name) : null,
    h('label.stack', null, h('span.label', null, 'Usuario'), user),
    h('label.stack', null, h('span.label', null, register ? 'Contraseña (mínimo 8 caracteres)' : 'Contraseña'), pass),
    err, btn);

    box.replaceChildren(
      h('img.auth-logo', { src: '/icons/icon-512.png?v=2', alt: 'LumyLearn', width: 112, height: 112 }),
      h('div.brand.big', null, h('span', null, 'Lumy', h('b', null, 'Learn'))),
      h('p.muted', null, 'Una lección al día, repaso espaciado y tu progreso. Para leer o escuchar.'),
      expired ? h('p.notice', null, icon('key', 16), 'Tu sesión ha caducado. Vuelve a entrar.') : null,
      form,
      canRegister ? h('p.switch', null, register ? '¿Ya tienes cuenta? ' : '¿Tienes un código de invitación? ',
        h('a', { href: '#', onclick: e => { e.preventDefault(); register = !register; paint(); } }, register ? 'Entrar' : 'Crear cuenta')) : null);
  }
  paint();
  return h('div.auth', null, box);
}
