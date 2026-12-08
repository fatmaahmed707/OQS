// Thin wrapper around fetch(). The frontend only ever talks to the Flask REST API.
// API_BASE is relative so the same files work behind Nginx (VM), Flask (Docker) and Kubernetes.
const API_BASE = '/api';

class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

async function api(path, { method = 'GET', body } = {}) {
  const opts = { method, headers: {}, credentials: 'same-origin' };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(API_BASE + path, opts);
  } catch (e) {
    throw new ApiError(0, 'Cannot reach the server. Check your connection and try again.');
  }
  let data = null;
  try { data = await res.json(); } catch (e) { /* non-JSON body */ }
  if (!res.ok) throw new ApiError(res.status, (data && data.error) || res.statusText || 'Request failed');
  return data;
}
