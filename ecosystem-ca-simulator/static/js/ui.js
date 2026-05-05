/**
 * Shared UI utilities and API base URL.
 */
const API_BASE = '';

function getApiUrl(path) {
  return (API_BASE + path).replace(/\/+/g, '/');
}

async function apiGet(path) {
  const r = await fetch(getApiUrl(path));
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

async function apiPost(path) {
  const r = await fetch(getApiUrl(path), { method: 'POST' });
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

async function apiPut(path, params = {}) {
  const q = new URLSearchParams(params).toString();
  const url = q ? getApiUrl(path) + '?' + q : getApiUrl(path);
  const r = await fetch(url, { method: 'PUT' });
  if (!r.ok) throw new Error(r.statusText);
  return r.json();
}

function flashClass(el, className, duration = 300) {
  if (!el) return;
  el.classList.add(className);
  setTimeout(() => el.classList.remove(className), duration);
}
