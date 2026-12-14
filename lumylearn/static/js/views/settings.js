// Ajustes: Telegram (hora y días), voz, cuenta, novedades y versión.
import { api } from '../api.js';
import { h } from '../util.js';
import { icon } from '../icons.js';
import { page } from '../shell.js';
import { toast, promptDialog } from '../ui.js';
import { reader, supported, spanishVoices, onVoices } from '../speech.js';

const DAYS = [['1', 'L'], ['2', 'M'], ['3', 'X'], ['4', 'J'], ['5', 'V'], ['6', 'S'], ['7', 'D']];

export function settingsView(ctx) {
  const body = h('div.content.narrow');
  const view = page({ title: 'Ajustes', body });
  const me = () => ctx.state.me;

  async function patch(data) {
    try {
      const r = await api.patch('/api/me', data);
      ctx.state.me = r.user;
      paint();
      toast('Guardado');
    } catch (e) { toast(e.message, 'error'); }
  }

  function telegramPanel() {
    const tg = ctx.state.telegram || {};
    const u = me();
    const time = h('input.field.compact', { type: 'time', value: u.send_at, onchange: e => patch({ send_at: e.target.value }) });
    const days = h('div.chips', null, DAYS.map(([d, l]) => h('button', {
      type: 'button', class: `chip${u.send_days.includes(d) ? ' on' : ''}`,
      onclick: () => {
        const set = new Set(u.send_days.split(''));
        set.has(d) ? set.delete(d) : set.add(d);
        if (!set.size) { toast('Deja al menos un día', 'error'); return; }
        patch({ send_days: [...set].sort().join('') });
      },
    }, l)));
    const linkBox = h('div');
    return h('div.panel.stack', null,
      h('h3.section-title', null, icon('send', 20), 'Telegram'),
      h('div.stack', null,
        h('label.row.between', null, h('span', null, 'Hora de la lección'), time),
        h('div.stack', null, h('span.label', null, 'Días de estudio (también cuentan para la racha)'), days)),
      !tg.enabled ? h('p.small.muted', null, 'El bot no está configurado en el servidor (TELEGRAM_BOT_TOKEN). La lección sigue en la app.')
        : tg.linked ? h('div.stack', null,
          h('p', null, '✅ Vinculado', tg.name ? ` con ${tg.name}` : '', tg.bot ? h('span.muted', null, ` · @${tg.bot}`) : null),
          h('label.row.between', null, h('span', null, 'Enviarme la lección cada día'),
            h('input', { type: 'checkbox', class: 'toggle', checked: u.tg_enabled, onchange: e => patch({ tg_enabled: e.target.checked }) })),
          h('div.row.wrap', null,
            h('button.btn.small', { type: 'button', onclick: async () => { try { await api.postSlow('/api/telegram/test', {}, 240000); toast('Enviada a Telegram'); } catch (e) { toast(e.message, 'error'); } } }, 'Enviarme la de hoy ahora'),
            h('button.btn.small.danger.ghost', { type: 'button', onclick: async () => { ctx.state.telegram = await api.del('/api/telegram/link'); paint(); } }, 'Desvincular')))
          : h('div.stack', null,
            h('p.small.muted', null, 'Vincula el bot de LumyLearn para recibir la lección a tu hora y contestar el repaso desde el chat.'),
            h('button.btn.primary', { type: 'button', onclick: async () => {
              const r = await api.post('/api/telegram/link');
              linkBox.replaceChildren(h('div.notice.stack', null,
                r.link ? h('a.btn.primary', { href: r.link, target: '_blank', rel: 'noopener' }, `Abrir @${r.bot}`) : null,
                h('p.small', null, `O escribe al bot: /start ${r.code} (caduca en ${r.minutes} min). Luego vuelve aquí.`),
                h('button.btn.small', { type: 'button', onclick: async () => { await ctx.refreshMe(); paint(); } }, 'Ya lo he hecho')));
            } }, 'Vincular'),
            linkBox));
  }

  function voicePanel() {
    if (!supported) return h('div.panel', null, h('h3.section-title', null, icon('headphones', 20), 'Voz'), h('p.small.muted', null, 'Este navegador no puede leer en voz alta.'));
    const sel = h('select.field', { onchange: e => { reader.setVoice(e.target.value); patch({ tts_voice: e.target.value }); } });
    const fill = () => {
      const vs = spanishVoices();
      sel.replaceChildren(h('option', { value: '' }, 'La de por defecto (español)'),
        ...vs.map(v => h('option', { value: v.name, selected: v.name === me().tts_voice }, `${v.name} (${v.lang})`)));
    };
    fill();
    onVoices(fill);
    const rate = h('input', { type: 'range', min: 0.5, max: 2, step: 0.05, value: me().tts_rate, onchange: e => patch({ tts_rate: Number(e.target.value) }) });
    return h('div.panel.stack', null,
      h('h3.section-title', null, icon('headphones', 20), 'Voz para escuchar'),
      h('label.stack', null, h('span.label', null, 'Voz'), sel),
      h('label.stack', null, h('span.label', null, `Velocidad: ${String(me().tts_rate).replace('.', ',')}×`), rate),
      h('label.row.between', null, h('span', null, 'Mantener la pantalla encendida mientras escucho'),
        h('input', { type: 'checkbox', class: 'toggle', checked: reader.keepAwake, onchange: e => { reader.keepAwake = e.target.checked; localStorage.setItem('keepAwake', e.target.checked ? '1' : ''); } })),
      h('button.btn.small', { type: 'button', onclick: () => {
        const u = new SpeechSynthesisUtterance('Hola. Así suena la voz de tus lecciones en LumyLearn.');
        const v = spanishVoices().find(x => x.name === me().tts_voice) || spanishVoices()[0];
        if (v) u.voice = v;
        u.lang = v?.lang || 'es-ES';
        u.rate = me().tts_rate;
        speechSynthesis.cancel();
        speechSynthesis.speak(u);
      } }, icon('play', 16), 'Probar'),
      h('p.small.muted', null, 'En el iPhone puedes descargar voces mejores (p. ej. «Mónica» o «Jorge» mejoradas) en Ajustes → Accesibilidad → Contenido leído → Voces → Español.'));
  }

  function accountPanel() {
    const u = me();
    return h('div.panel.stack', null,
      h('h3.section-title', null, icon('user', 20), 'Cuenta'),
      h('div.row.between', null, h('span', null, h('b', null, u.display_name), h('span.muted', null, ` · ${u.username}`)),
        h('button.link', { type: 'button', onclick: async () => {
          const n = await promptDialog({ title: 'Tu nombre', value: u.display_name });
          if (n) patch({ display_name: n });
        } }, 'Cambiar nombre')),
      h('button.btn.small', { type: 'button', onclick: changePassword }, icon('key', 16), 'Cambiar contraseña'),
      h('button.btn.small.danger.ghost', { type: 'button', onclick: () => ctx.logout() }, icon('logout', 16), 'Cerrar sesión'));
  }

  async function changePassword() {
    const current = await promptDialog({ title: 'Contraseña actual', label: 'Contraseña actual' });
    if (!current) return;
    const nw = await promptDialog({ title: 'Nueva contraseña', label: 'Nueva contraseña (mínimo 8 caracteres)' });
    if (!nw) return;
    try { await api.post('/api/me/password', { current, new: nw }); toast('Contraseña cambiada'); } catch (e) { toast(e.message, 'error'); }
  }

  function aboutPanel() {
    return h('div.panel.stack', null,
      h('h3.section-title', null, icon('info', 20), 'LumyLearn'),
      h('div.row.between', null, h('span', null, 'Versión'), h('b', null, ctx.state.version)),
      h('div.row.between', null, h('span', null, 'IA para generar lecciones'), h('span', null, ctx.state.ai ? '✅ Activa' : '— Sin configurar')),
      h('button.btn.small', { type: 'button', onclick: async () => ctx.showChanges((await api.get('/api/version')).changes) }, icon('sparkle', 16), 'Novedades'));
  }

  function paint() {
    body.replaceChildren(telegramPanel(), voicePanel(), accountPanel(), aboutPanel());
  }
  paint();
  return view;
}
