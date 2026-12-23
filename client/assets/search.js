const API_BASE = 'http://127.0.0.1:8000/api';
const searchForm = document.getElementById('search-form');
const resultsSection = document.getElementById('results-section');
const resultsList = document.getElementById('results-list');
const searchState = document.getElementById('search-state');
let lastSearch = null;

async function api(path) {
  const response = await fetch(`${API_BASE}${path}`);
  const data = await response.json();
  if (!response.ok) throw new Error(JSON.stringify(data));
  return data;
}

function relativeTime(value) {
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 60000));
  if (minutes < 1) return 'Updated just now';
  if (minutes < 60) return `Updated ${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `Updated ${hours} hr ago`;
  return `Updated ${Math.floor(hours / 24)} days ago`;
}

function renderResults(rows) {
  resultsList.replaceChildren();
  if (!rows.length) {
    searchState.textContent = 'No in-stock matches yet. Try another medicine name or city.';
    searchState.className = 'state-card';
    return;
  }
  searchState.className = 'state-card hidden';
  for (const row of rows) {
    const card = document.createElement('article');
    card.className = 'result-card';
    const name = document.createElement('div');
    const title = document.createElement('h3');
    title.className = 'result-medicine';
    title.textContent = row.medicine_name;
    const strength = document.createElement('div');
    strength.className = 'result-strength';
    strength.textContent = row.medicine_strength;
    name.append(title, strength);
    const price = document.createElement('div');
    price.className = 'result-price';
    price.textContent = `${Number(row.price).toFixed(2)} ETB`;
    const priceLabel = document.createElement('small');
    priceLabel.textContent = 'per pack · listed price';
    price.append(priceLabel);
    const location = document.createElement('div');
    location.className = 'result-location';
    const pin = document.createElement('span');
    pin.className = 'pin';
    pin.textContent = '⌖';
    const address = document.createElement('span');
    address.textContent = `${row.pharmacy_name} · ${row.pharmacy_address}, ${row.pharmacy_city}`;
    location.append(pin, address);
    const meta = document.createElement('div');
    meta.className = 'result-meta';
    const stock = document.createElement('span');
    stock.className = 'stock-pill';
    stock.textContent = row.quantity < 5 ? `LOW STOCK · ${row.quantity} left` : `IN STOCK · ${row.quantity} available`;
    const updated = document.createElement('span');
    updated.className = 'result-time';
    updated.textContent = relativeTime(row.updated_at);
    meta.append(stock, updated);
    card.append(name, price, location, meta);
    const call = document.createElement('a');
    call.className = 'call-button';
    call.href = `tel:${encodeURIComponent(row.pharmacy_phone)}`;
    call.textContent = `☎  Call pharmacy · ${row.pharmacy_phone}`;
    card.append(call);
    resultsList.append(card);
  }
}

async function runSearch() {
  if (!lastSearch) return;
  const params = new URLSearchParams(lastSearch);
  params.set('sort', document.getElementById('sort-select').value);
  resultsSection.classList.remove('hidden');
  resultsList.replaceChildren();
  searchState.textContent = 'Looking for available stock…';
  searchState.className = 'state-card';
  document.getElementById('results-title').textContent = `Results for “${lastSearch.medicine}”`;
  document.getElementById('results-summary').textContent = lastSearch.city ? `Showing pharmacies in ${lastSearch.city}` : 'Showing pharmacies across Ethiopia';
  try { renderResults(await api(`/search/?${params}`)); }
  catch (error) { searchState.textContent = `We couldn’t load medicine availability. Check your connection and try again. ${error.message}`; searchState.className = 'state-card error'; }
  resultsSection.scrollIntoView({behavior: 'smooth', block: 'start'});
}

searchForm.addEventListener('submit', event => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(searchForm));
  lastSearch = {medicine: values.medicine.trim(), city: values.city.trim()};
  runSearch();
});
document.getElementById('sort-select').addEventListener('change', runSearch);
document.querySelectorAll('[data-query]').forEach(button => button.addEventListener('click', () => {
  document.getElementById('medicine-query').value = button.dataset.query;
  searchForm.requestSubmit();
}));
document.getElementById('near-me-button').addEventListener('click', () => {
  searchState.textContent = 'Distance sorting will be available once pharmacy map locations are added.';
  searchState.className = 'state-card';
});
