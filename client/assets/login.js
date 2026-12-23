const API_BASE = 'http://127.0.0.1:8000/api/v1';
const t = (key, values) => window.pillpointTranslate ? window.pillpointTranslate(key, values) : key;
const loginForm = document.getElementById('login-form');
loginForm.addEventListener('submit', async event => {
  event.preventDefault();
  const error = document.getElementById('login-error');
  error.textContent = '';
  const submit = loginForm.querySelector('button[type="submit"]') || loginForm.querySelector('button');
  submit.disabled = true;
  submit.textContent = t('login.signingIn');
  try {
    const response = await fetch(`${API_BASE}/auth/token/`, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(Object.fromEntries(new FormData(loginForm)))});
    const data = await response.json();
    if (!response.ok) throw new Error(t('login.failed'));
    sessionStorage.setItem('pillpointToken', data.token);
    window.location.href = 'dashboard.html';
  } catch (err) {
    error.textContent = `${err.message} ${t('login.service')}`;
    submit.disabled = false;
    submit.textContent = t('login.submit') + ' →';
  }
});
