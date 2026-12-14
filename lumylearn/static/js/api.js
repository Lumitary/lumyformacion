// Llamadas a la API. Distingue entre errores de red (sin conexión) y errores del servidor.
import { setOnline } from './shell.js';

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export class NetworkError extends Error {}

async function request(method, path, body, timeoutMs = 15000) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  let res;
  try {
    res = await fetch(path, {
      method,
      headers: { 'X-Lumy': '1', ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      credentials: 'same-origin',
      cache: 'no-store',
      signal: ctrl.signal,
    });
  } catch (e) {
    setOnline(false);
    throw new NetworkError('Sin conexión con el servidor.');
  } finally {
    clearTimeout(timer);
  }
  let data = null;
  try { data = await res.json(); } catch { /* sin cuerpo */ }
  if (!res.ok) {
    // 502/503/504 sin respuesta de la app: Caddy no llega al servidor Python, como estar sin conexión. Si la propia
    // app contesta 502 con su mensaje (p. ej. «Yahoo no responde» o un índice que no se puede descargar), se enseña
    // ese mensaje: antes se tapaba con «El servidor no responde».
    if (res.status >= 502 && res.status <= 504 && !data?.message) { setOnline(false); throw new NetworkError('El servidor no responde.'); }
    setOnline(true);
    throw new ApiError(res.status, data?.code || 'error', data?.message || 'Ha ocurrido un error.');
  }
  setOnline(true);
  return data;
}

export const api = {
  get: (p, timeoutMs) => request('GET', p, undefined, timeoutMs),
  post: (p, b = {}, timeoutMs) => request('POST', p, b, timeoutMs),
  patch: (p, b = {}) => request('PATCH', p, b),
  put: (p, b = {}) => request('PUT', p, b),
  postSlow: (p, b = {}, timeoutMs = 90000) => request('POST', p, b, timeoutMs),
  del: (p) => request('DELETE', p),
};
