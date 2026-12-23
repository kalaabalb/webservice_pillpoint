const API_BASE = 'http://127.0.0.1:8000/api';
const token = sessionStorage.getItem('pillpointToken');
if (!token) window.location.replace('login.html');
const headers = {'Content-Type': 'application/json', Authorization: `Token ${token}`};
let pharmacy = null;
let stockRows = [];
let medicineRows = [];
let editingStock = null;

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {...options, headers: {...headers, ...options.headers}});
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    if (response.status === 401) {sessionStorage.removeItem('pillpointToken'); window.location.replace('login.html');}
    throw new Error(data ? JSON.stringify(data, null, 2) : `Request failed (${response.status})`);
  }
  return data;
}

function showMessage(message, error = false) {
  const box = document.getElementById('dashboard-message');
  box.textContent = message;
  box.className = `state-card${error ? ' error' : ''}`;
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
    badge.textContent = row.quantity === 0 ? 'Out of stock' : `${row.quantity} available`;
    quantity.append(badge);
    const price = document.createElement('td'); price.textContent = `${Number(row.price).toFixed(2)} ETB`;
    const updated = document.createElement('td'); updated.textContent = new Date(row.updated_at).toLocaleString();
    const action = document.createElement('td');
    const button = document.createElement('button'); button.className = 'table-action'; button.textContent = 'Update';
    button.addEventListener('click', () => openStockModal(row));
    const remove = document.createElement('button'); remove.className = 'table-action table-delete'; remove.textContent = 'Remove';
    remove.addEventListener('click', () => {
      action.replaceChildren();
      const prompt = document.createElement('span'); prompt.className = 'remove-prompt'; prompt.textContent = 'Remove this listing? ';
      const cancel = document.createElement('button'); cancel.className = 'table-action'; cancel.textContent = 'Keep'; cancel.addEventListener('click', () => {action.replaceChildren(button, remove);});
      const confirm = document.createElement('button'); confirm.className = 'table-action table-delete'; confirm.textContent = 'Remove';
      confirm.addEventListener('click', async () => {
        confirm.disabled = true; confirm.textContent = 'Removing…';
        try {await api(`/stock/${row.id}/`, {method: 'DELETE'}); await loadDashboard();}
        catch (error) {showMessage(`Could not remove this stock record. ${error.message}`, true); action.replaceChildren(button, remove);}
      });
      action.append(prompt, cancel, confirm);
    });
    action.append(button, remove);
    tr.append(medicine, quantity, price, updated, action); body.append(tr);
  }
  const activeRows = stockRows.filter(row => row.quantity > 0);
  const lowRows = stockRows.filter(row => row.quantity <= 5);
  document.getElementById('total-count').textContent = stockRows.length;
  document.getElementById('available-count').textContent = activeRows.length;
  document.getElementById('low-count').textContent = lowRows.length;
  document.getElementById('low-stock-banner').classList.toggle('hidden', lowRows.length === 0);
  document.getElementById('low-stock-text').textContent = lowRows.length ? `${lowRows.map(row => `${row.medicine_name} (${row.quantity} left)`).join(', ')}.` : '';
  document.getElementById('inventory-empty').classList.toggle('hidden', stockRows.length !== 0);
  if (filter && visibleRows.length === 0) showMessage('No medicines match that filter.');
  else document.getElementById('dashboard-message').className = 'state-card hidden';
}

function openStockModal(row = null) {
  editingStock = row;
  const form = document.getElementById('stock-form');
  const select = form.elements.medicine;
  select.replaceChildren();
  medicineRows.forEach(medicine => select.add(new Option(`${medicine.name} ${medicine.strength}`, medicine.id)));
  document.getElementById('modal-title').textContent = row ? `Update ${row.medicine_name}` : 'Add medicine';
  if (row) {select.value = row.medicine; form.elements.quantity.value = row.quantity; form.elements.price.value = row.price;}
  else form.reset();
  document.getElementById('stock-error').textContent = '';
  document.getElementById('stock-modal').classList.remove('hidden');
  select.focus();
}

async function loadDashboard() {
  showMessage('Loading your pharmacy stock…');
  try {
    [pharmacy, medicineRows, stockRows] = await Promise.all([api('/my-pharmacy/'), api('/medicines/'), api('/stock/')]);
    document.getElementById('pharmacy-title').textContent = pharmacy.name;
    document.getElementById('pharmacy-subtitle').textContent = `${pharmacy.city} · ${pharmacy.address} · ${pharmacy.phone}`;
    renderInventory();
  } catch (error) {showMessage(`We could not load your pharmacy dashboard. ${error.message}`, true);}
}

document.getElementById('logout-button').addEventListener('click', () => {sessionStorage.removeItem('pillpointToken'); window.location.href = 'login.html';});
document.getElementById('add-stock-button').addEventListener('click', () => openStockModal());
document.getElementById('inventory-filter').addEventListener('input', renderInventory);
document.getElementById('close-modal').addEventListener('click', () => document.getElementById('stock-modal').classList.add('hidden'));
document.getElementById('cancel-stock').addEventListener('click', () => document.getElementById('stock-modal').classList.add('hidden'));
document.getElementById('stock-modal').addEventListener('click', event => {if (event.target.id === 'stock-modal') event.currentTarget.classList.add('hidden');});
document.addEventListener('keydown', event => {if (event.key === 'Escape') document.getElementById('stock-modal').classList.add('hidden');});
document.getElementById('stock-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const payload = {medicine: Number(form.elements.medicine.value), quantity: Number(form.elements.quantity.value), price: form.elements.price.value};
  const path = editingStock ? `/stock/${editingStock.id}/` : '/stock/';
  const save = event.submitter; save.disabled = true; save.textContent = 'Saving…';
  try {
    await api(path, {method: editingStock ? 'PATCH' : 'POST', body: JSON.stringify(payload)});
    document.getElementById('stock-modal').classList.add('hidden');
    await loadDashboard();
  } catch (error) {document.getElementById('stock-error').textContent = error.message;}
  finally {save.disabled = false; save.textContent = 'Save stock';}
});

loadDashboard();
