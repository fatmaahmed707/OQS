// Login and registration pages.
function homeFor(user) { return user.role === 'admin' ? 'admin.html' : 'dashboard.html'; }

async function initIndex() {
  try { location.replace(homeFor((await api('/me')).user)); }
  catch (e) { location.replace('login.html'); }
}

async function initLogin() {
  try { location.replace(homeFor((await api('/me')).user)); return; } catch (e) { /* not logged in */ }
  const msg = $('#message');
  $('#login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = $('#username').value.trim(), password = $('#password').value;
    if (!username || !password) return setMessage(msg, 'Enter your username and password.');
    try {
      const { user } = await api('/login', { method: 'POST', body: { username, password } });
      location.href = homeFor(user);
    } catch (err) { setMessage(msg, err.message); }
  });
}

function validateRegistration(v) {
  if (!v.username || !v.email || !v.password || !v.confirm) return 'All fields are required.';
  if (!/^[A-Za-z0-9_.-]{3,50}$/.test(v.username)) return 'Username must be 3-50 characters: letters, digits, ".", "_" or "-".';
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.email)) return 'Enter a valid email address.';
  if (v.password.length < 8 || !/[A-Za-z]/.test(v.password) || !/\d/.test(v.password)) return 'Password needs at least 8 characters, including a letter and a digit.';
  if (v.password !== v.confirm) return 'Passwords do not match.';
  return null;
}

function initRegister() {
  const msg = $('#message');
  $('#register-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const v = { username: $('#username').value.trim(), email: $('#email').value.trim(),
                password: $('#password').value, confirm: $('#confirm').value };
    const problem = validateRegistration(v);
    if (problem) return setMessage(msg, problem);
    try {
      await api('/register', { method: 'POST', body: { username: v.username, email: v.email, password: v.password } });
      location.href = 'dashboard.html';
    } catch (err) { setMessage(msg, err.message); }
  });
}
