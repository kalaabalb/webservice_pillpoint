const API_BASE = window.PILLPOINT_API_BASE;
const t = (key, values) => window.pillpointTranslate ? window.pillpointTranslate(key, values) : key;
const loginForm = document.getElementById('login-form');
const loginError = document.getElementById('login-error');
let loginErrorKind = '';
loginForm.addEventListener('submit', async event => {
  event.preventDefault();
  loginError.textContent = '';
  loginErrorKind = '';
  const submit = loginForm.querySelector('button[type="submit"]') || loginForm.querySelector('button');
  submit.disabled = true;
  submit.textContent = t('login.signingIn');
  try {
    let response;
    try {
      response = await fetch(`${API_BASE}/auth/token/`, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(Object.fromEntries(new FormData(loginForm)))});
    } catch {
      throw new Error(`${t('login.failed')} ${t('login.service')}`);
    }
    let data;
    try {data = await response.json();}
    catch {throw new Error(`${t('login.failed')} ${t('login.service')}`);}
    if (!response.ok) throw new Error(t('login.failed'));
    sessionStorage.setItem('pillpointToken', data.token);
    window.location.href = 'dashboard.html';
  } catch (err) {
    loginErrorKind = err.message.includes(t('login.service')) ? 'service' : 'credentials';
    loginError.textContent = loginErrorKind === 'service' ? `${t('login.failed')} ${t('login.service')}` : t('login.failed');
    submit.disabled = false;
    submit.textContent = t('login.submit') + ' →';
  }
});
document.addEventListener('pillpoint-language-change', () => {
  if (!loginErrorKind) return;
  loginError.textContent = loginErrorKind === 'service' ? `${t('login.failed')} ${t('login.service')}` : t('login.failed');
});
