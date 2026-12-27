const API_BASE = window.PILLPOINT_API_BASE;
const t = (key, values) => window.pillpointTranslate ? window.pillpointTranslate(key, values) : key;
const formatDate = value => new Date(value).toLocaleString(undefined, {year: 'numeric', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit'});
const token = sessionStorage.getItem('pillpointToken');
if (!token) window.location.replace('login.html');
const headers = {'Content-Type': 'application/json', Authorization: `Token ${token}`};
let pharmacy = null;
let stockRows = [];
let medicineRows = [];
let reservationRows = [];
let historyRows = [];
let editingStock = null;
let stockModalOpener = null;

function closeStockModal() {
  const modal = document.getElementById('stock-modal');
  if (modal.classList.contains('hidden')) return;
  modal.classList.add('hidden');
  document.body.classList.remove('modal-open');
  document.querySelectorAll('body > header, body > main, body > #offline-banner').forEach(node => {node.inert = false;});
  const currentOpener = stockModalOpener?.isConnected
    ? stockModalOpener
    : document.querySelector(`tr[data-stock-id="${editingStock?.id}"] .table-action`)
      || document.getElementById('add-stock-button');
  currentOpener?.focus();
}

async function api(path, options = {}) {
  const requestHeaders = options.body instanceof FormData ? {Authorization: `Token ${token}`} : headers;
  const response = await fetch(`${API_BASE}${path}`, {...options, headers: {...requestHeaders, ...options.headers}});
  const text = await response.text();
  let data = null;
  if (text) {
    try {data = JSON.parse(text);}
    catch {throw new Error(`The service returned an unreadable response (${response.status}).`);}
  }
  if (!response.ok) {
    if (response.status === 401) {sessionStorage.removeItem('pillpointToken'); window.location.replace('login.html');}
    const candidate = typeof data?.detail === 'string' ? data.detail.trim() : typeof data?.message === 'string' ? data.message.trim() : '';
    let message = candidate || t('api.error');
    try {
      const parsed = JSON.parse(message);
      if (parsed && typeof parsed === 'object') message = t('api.error');
    } catch {}
    throw new Error(message);
  }
  return data;
}

function showMessage(message, error = false) {
  const box = document.getElementById('dashboard-message');
  box.textContent = message;
  box.className = `state-card${error ? ' error' : ''}${!error && message === t('dashboard.loading') ? ' loading' : ''}`;
}

function renderInventory() {
  const body = document.getElementById('inventory-body');
  const filter = document.getElementById('inventory-filter').value.trim().toLowerCase();
  const visibleRows = stockRows.filter(row => `${row.medicine_name} ${row.medicine_strength}`.toLowerCase().includes(filter));
  body.replaceChildren();
  for (const row of visibleRows) {
    const tr = document.createElement('tr');
    const medicine = document.createElement('td');
    const name = document.createElement('strong');
    name.textContent = row.medicine_name;
    medicine.append(name, document.createTextNode(` ${row.medicine_strength}`));
    const quantity = document.createElement('td');
    const badge = document.createElement('span');
    badge.className = `qty-pill${row.quantity <= 5 ? ' low' : ''}`;
    badge.textContent = row.quantity === 0 ? t('dashboard.out') : t('dashboard.available', {n: row.quantity});
    quantity.append(badge);
    const price = document.createElement('td'); price.textContent = `${Number(row.price).toFixed(2)} ETB`;
    const updated = document.createElement('td'); updated.textContent = formatDate(row.last_confirmed_at);
    if (row.stock_is_stale) updated.className = 'stale-text';
    const action = document.createElement('td');
    const button = document.createElement('button'); button.className = 'table-action'; button.textContent = t('dashboard.update');
    button.addEventListener('click', event => openStockModal(row, event.currentTarget));
    const remove = document.createElement('button'); remove.className = 'table-action table-delete'; remove.textContent = t('dashboard.remove');
    remove.addEventListener('click', () => {
      action.replaceChildren();
      const prompt = document.createElement('span'); prompt.className = 'remove-prompt'; prompt.textContent = t('dashboard.removePrompt') + ' ';
      const cancel = document.createElement('button'); cancel.className = 'table-action'; cancel.textContent = t('dashboard.keep'); cancel.addEventListener('click', () => {action.replaceChildren(button, remove);});
      const confirm = document.createElement('button'); confirm.className = 'table-action table-delete'; confirm.textContent = t('dashboard.remove');
      confirm.addEventListener('click', async () => {
        confirm.disabled = true; confirm.textContent = t('dashboard.removing');
        try {await api(`/stock/${row.id}/`, {method: 'DELETE'}); await loadDashboard();}
        catch (error) {showMessage(t('dashboard.removeError', {error: error.message}), true); action.replaceChildren(button, remove);}
      });
      action.append(prompt, cancel, confirm);
    });
    action.append(button, remove);
    tr.dataset.stockId = row.id;
    tr.append(medicine, quantity, price, updated, action); body.append(tr);
  }
  const activeRows = stockRows.filter(row => row.quantity > 0);
  const lowRows = stockRows.filter(row => row.quantity <= 5);
  document.getElementById('total-count').textContent = stockRows.length;
  document.getElementById('available-count').textContent = activeRows.length;
  document.getElementById('low-count').textContent = lowRows.length;
  document.getElementById('low-stock-banner').classList.toggle('hidden', lowRows.length === 0);
  document.getElementById('low-stock-text').textContent = lowRows.length ? t('dashboard.lowList', {items: lowRows.map(row => t('dashboard.lowItem', {name: row.medicine_name, n: row.quantity})).join(', ')}) : '';
  const staleRows = stockRows.filter(row => row.stock_is_stale);
  document.getElementById('stale-stock-banner').classList.toggle('hidden', staleRows.length === 0);
  document.getElementById('stale-stock-text').textContent = staleRows.length ? t('dashboard.staleList', {items: staleRows.map(row => row.medicine_name).join(', ')}) : '';
  document.getElementById('inventory-empty').classList.toggle('hidden', stockRows.length !== 0);
  if (filter && visibleRows.length === 0) showMessage(t('dashboard.filterEmpty'));
  else document.getElementById('dashboard-message').className = 'state-card hidden';
}

function showImportResults(result) {
  const box = document.getElementById('import-feedback');
  box.replaceChildren();
  const summary = document.createElement('strong');
  summary.textContent = t('dashboard.importComplete', {created: result.created, updated: result.updated, count: result.errors.length});
  box.append(summary);
  if (result.errors.length) {
    const list = document.createElement('ul');
    result.errors.forEach(error => {const item = document.createElement('li'); item.textContent = t('dashboard.csvRow', {line: error.line, message: error.message}); list.append(item);});
    box.append(list);
  }
  box.classList.toggle('partial', result.errors.length > 0);
  box.classList.remove('hidden');
}

function renderHistory() {
  const target = document.getElementById('history-list');
  const message = document.getElementById('history-message');
  target.replaceChildren();
  message.className = historyRows.length ? 'state-card hidden' : 'state-card';
  message.textContent = historyRows.length ? '' : t('dashboard.historyEmpty');
  for (const row of historyRows) {
    const entry = document.createElement('article'); entry.className = 'history-entry';
    const action = document.createElement('strong'); action.textContent = `${row.action_label}: ${row.medicine_name} ${row.medicine_strength}`;
    const quantity = document.createElement('span'); quantity.textContent = t('dashboard.inStock', {n: row.quantity_after});
    const time = document.createElement('time'); time.dateTime = row.recorded_at; time.textContent = formatDate(row.recorded_at);
    entry.append(action, quantity, time);
    target.append(entry);
  }
}

function renderReservations() {
  const target = document.getElementById('reservation-list');
  const message = document.getElementById('reservation-message');
  target.replaceChildren();
  document.getElementById('reservation-count').textContent = reservationRows.length === 1 ? t('dashboard.request', {n: reservationRows.length}) : t('dashboard.requests', {n: reservationRows.length});
  message.className = reservationRows.length ? 'state-card hidden' : 'state-card';
  message.textContent = reservationRows.length ? '' : t('dashboard.pickupsEmpty');
  for (const row of reservationRows) {
    const card = document.createElement('article'); card.className = 'reservation-card';
    const heading = document.createElement('div'); heading.className = 'reservation-card-heading';
    const medicine = document.createElement('h3'); medicine.textContent = `${row.medicine_name} ${row.medicine_strength}`;
    const status = document.createElement('span'); status.className = `reservation-status status-${row.status}`; status.textContent = t(`dashboard.status.${row.status}`);
    heading.append(medicine, status);
    const patient = document.createElement('p'); patient.className = 'reservation-patient'; patient.textContent = `${row.patient_name} · ${row.patient_phone} · ${t('dashboard.quantity', {n: row.quantity})}`;
    const code = document.createElement('p'); code.className = 'reservation-code'; code.textContent = t('dashboard.pickupCode', {code: row.pickup_code});
    const expiry = document.createElement('p'); expiry.className = 'reservation-expiry'; expiry.textContent = t('dashboard.expires', {time: formatDate(row.expires_at)});
    card.append(heading, patient, code, expiry);
    const actions = document.createElement('div'); actions.className = 'reservation-actions';
    const next = row.status === 'pending' ? [['confirmed', t('dashboard.confirm')], ['rejected', t('dashboard.reject')]] : row.status === 'confirmed' ? [['completed', t('dashboard.complete')]] : [];
    for (const [value, label] of next) {
      const action = document.createElement('button'); action.type = 'button'; action.className = value === 'rejected' ? 'button button-light action-reject' : 'button button-primary'; action.textContent = label;
      action.addEventListener('click', async () => {
        action.disabled = true; action.textContent = t('dashboard.saving');
        try {await api(`/my-reservations/${row.id}/`, {method: 'PATCH', body: JSON.stringify({status: value})}); await loadDashboard();}
        catch (error) {showMessage(t('dashboard.saveError', {error: error.message}), true); action.disabled = false; action.textContent = label;}
      });
      actions.append(action);
    }
    if (next.length) card.append(actions);
    target.append(card);
  }
}

function openStockModal(row = null, opener = document.activeElement) {
  stockModalOpener = opener;
  editingStock = row;
  const form = document.getElementById('stock-form');
  const select = form.elements.medicine;
  select.replaceChildren();
  medicineRows.forEach(medicine => select.add(new Option(`${medicine.name} ${medicine.strength}`, medicine.id)));
  document.getElementById('modal-title').textContent = row ? t('dashboard.updateMedicine', {medicine: row.medicine_name}) : t('dashboard.addMedicine');
  if (row) {select.value = row.medicine; form.elements.quantity.value = row.quantity; form.elements.price.value = row.price;}
  else form.reset();
  document.getElementById('stock-error').textContent = '';
  document.getElementById('stock-modal').classList.remove('hidden');
  document.body.classList.add('modal-open');
  document.querySelectorAll('body > header, body > main, body > #offline-banner').forEach(node => {node.inert = true;});
  select.focus();
}

async function loadDashboard() {
  showMessage(t('dashboard.loading'));
  try {
    [pharmacy, medicineRows, stockRows, reservationRows, historyRows] = await Promise.all([api('/my-pharmacy/'), api('/medicines/'), api('/stock/'), api('/my-reservations/'), api('/my-stock-history/')]);
    document.getElementById('dashboard-name').textContent = pharmacy.name;
    document.getElementById('pharmacy-subtitle').textContent = `${pharmacy.city} · ${pharmacy.address} · ${pharmacy.phone}`;
    renderInventory();
    renderReservations();
    renderHistory();
  } catch (error) {showMessage(t('dashboard.loadError', {error: error.message}), true);}
}

document.getElementById('logout-button').addEventListener('click', () => {sessionStorage.removeItem('pillpointToken'); window.location.href = 'login.html';});
document.getElementById('add-stock-button').addEventListener('click', event => openStockModal(null, event.currentTarget));
document.getElementById('inventory-filter').addEventListener('input', renderInventory);
document.getElementById('csv-import').addEventListener('change', async event => {
  const file = event.currentTarget.files?.[0];
  if (!file) return;
  const feedback = document.getElementById('import-feedback');
  feedback.textContent = t('dashboard.importing'); feedback.className = 'import-feedback';
  const form = new FormData(); form.append('file', file);
  try {
    const result = await api('/stock/import/', {method: 'POST', body: form});
    showImportResults(result);
    await loadDashboard();
  } catch (error) {
    feedback.textContent = t('dashboard.importError', {error: error.message}); feedback.className = 'import-feedback error';
  } finally {event.currentTarget.value = '';}
});
document.getElementById('close-modal').addEventListener('click', closeStockModal);
document.getElementById('cancel-stock').addEventListener('click', closeStockModal);
document.getElementById('stock-modal').addEventListener('click', event => {if (event.target.id === 'stock-modal') closeStockModal();});
document.addEventListener('keydown', event => {
  const modal = document.getElementById('stock-modal');
  if (modal.classList.contains('hidden')) return;
  if (event.key === 'Escape') {event.preventDefault(); closeStockModal(); return;}
  if (event.key !== 'Tab') return;
  const focusable = [...modal.querySelectorAll('button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled)')].filter(node => !node.closest('.hidden'));
  const first = focusable[0]; const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) {event.preventDefault(); last.focus();}
  else if (!event.shiftKey && document.activeElement === last) {event.preventDefault(); first.focus();}
});
document.getElementById('stock-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const payload = {medicine: Number(form.elements.medicine.value), quantity: Number(form.elements.quantity.value), price: form.elements.price.value};
  const path = editingStock ? `/stock/${editingStock.id}/` : '/stock/';
  const save = event.submitter || form.querySelector('button[type="submit"], button:not([type])');
  if (!save) return;
  save.disabled = true; save.textContent = t('dashboard.saving');
  try {
    await api(path, {method: editingStock ? 'PATCH' : 'POST', body: JSON.stringify(payload)});
    await loadDashboard();
    closeStockModal();
  } catch (error) {document.getElementById('stock-error').textContent = error.message;}
  finally {save.disabled = false; save.textContent = t('dashboard.save');}
});

loadDashboard();
document.addEventListener('pillpoint-language-change', () => { renderInventory(); renderReservations(); renderHistory(); });
