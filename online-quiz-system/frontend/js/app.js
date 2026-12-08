// Shared helpers: safe DOM building, navigation, route guards, formatting.

// h('div', {class:'card'}, 'text', childNode) - builds nodes with textContent (no innerHTML => no XSS).
function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v === null || v === undefined) continue;
    if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.className = v;
    else if (k === 'value') el.value = v;
    else if (k === 'checked') el.checked = !!v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c.nodeType ? c : document.createTextNode(String(c)));
  }
  return el;
}

const $ = (sel) => document.querySelector(sel);
const qs = (name) => new URLSearchParams(location.search).get(name);
const fmtDate = (iso) => iso ? new Date(iso).toLocaleString() : '-';
const fmtScore = (n) => (n === null || n === undefined) ? '-' : Number(n).toFixed(2) + '%';

function setMessage(el, text, kind = 'error') {
  el.replaceChildren();
  if (!text) return;
  el.append(h('div', { class: 'alert ' + kind, role: kind === 'error' ? 'alert' : 'status' }, text));
}

function renderNav(user) {
  const links = user.role === 'admin'
    ? [['admin.html', 'Admin dashboard'], ['admin-results.html', 'Student results']]
    : [['dashboard.html', 'Dashboard'], ['quizzes.html', 'Quizzes'], ['results.html', 'My results']];
  const here = location.pathname.split('/').pop();
  const nav = h('nav', {},
    links.map(([href, label]) => h('a', { href, class: href === here ? 'active' : false }, label)),
    h('span', { class: 'role-badge' }, user.username + ' (' + user.role + ')'),
    h('a', { href: '#', id: 'logout-link', onclick: async (e) => {
      e.preventDefault();
      try { await api('/logout', { method: 'POST', body: {} }); } catch (err) { /* ignore */ }
      location.href = 'login.html';
    } }, 'Log out'));
  const target = $('#site-header');
  if (target) {
    target.className = 'site';
    target.replaceChildren(h('div', { class: 'bar' },
      h('a', { class: 'brand', href: user.role === 'admin' ? 'admin.html' : 'dashboard.html' },
        user.role === 'admin' ? 'Quiz System - Administration' : 'Quiz System'), nav));
  }
  document.body.classList.toggle('admin', user.role === 'admin');
}

// Ensures a logged-in user with the right role, otherwise redirects. Returns the user.
async function requireUser(role) {
  let user;
  try {
    user = (await api('/me')).user;
  } catch (e) {
    if (e.status === 401) { location.replace('login.html'); return new Promise(() => {}); }
    throw e;
  }
  if (role && user.role !== role) {
    location.replace(user.role === 'admin' ? 'admin.html' : 'dashboard.html');
    return new Promise(() => {});
  }
  renderNav(user);
  return user;
}

async function guarded(fn) {
  const box = $('#message');
  try { await fn(); } catch (e) { if (box) setMessage(box, e.message); else console.error(e); }
}
