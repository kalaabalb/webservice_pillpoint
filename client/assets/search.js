const API_BASE = 'http://127.0.0.1:8000/api';
const searchForm = document.getElementById('search-form');
const resultsSection = document.getElementById('results-section');
const resultsList = document.getElementById('results-list');
const searchState = document.getElementById('search-state');
let lastSearch = null;
let userLocation = null;
let map = null;
let mapMarkers = null;
let locationNotice = '';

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
    searchState.textContent = locationNotice || 'No in-stock matches yet. Try another medicine name or city.';
    searchState.className = 'state-card';
    updateMap([]);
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
    if (Number.isFinite(row.distance_km)) address.textContent += ` · ${row.distance_km} km away`;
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
  if (locationNotice) {searchState.textContent = locationNotice; searchState.className = 'state-card';}
  updateMap(rows);
}

async function runSearch() {
  if (!lastSearch) return;
  const submitButton = searchForm.querySelector('button[type="submit"]');
  const originalLabel = submitButton.textContent;
  submitButton.disabled = true;
  submitButton.textContent = 'Searching…';
  const params = new URLSearchParams(lastSearch);
  const ordering = document.getElementById('sort-select').value;
  params.set('sort', ordering);
  if (ordering === 'distance' && userLocation) {
    params.set('latitude', userLocation.latitude);
    params.set('longitude', userLocation.longitude);
  }
  resultsSection.classList.remove('hidden');
  resultsList.replaceChildren();
  searchState.textContent = 'Looking for available stock…';
  searchState.className = 'state-card';
  document.getElementById('results-title').textContent = `Results for “${lastSearch.medicine}”`;
  document.getElementById('results-summary').textContent = `${lastSearch.city ? `Showing pharmacies in ${lastSearch.city}` : 'Showing pharmacies across Ethiopia'}${ordering === 'distance' && userLocation ? ' · nearest first' : ''}`;
  try { renderResults(await api(`/search/?${params}`)); }
  catch (error) { searchState.textContent = `We couldn’t load medicine availability. Check your connection and try again. ${error.message}`; searchState.className = 'state-card error'; }
  finally {submitButton.disabled = false; submitButton.textContent = originalLabel;}
  resultsSection.scrollIntoView({behavior: 'smooth', block: 'start'});
}

searchForm.addEventListener('submit', event => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(searchForm));
  lastSearch = {medicine: values.medicine.trim(), city: values.city.trim()};
  runSearch();
});
document.getElementById('sort-select').addEventListener('change', event => {
  if (event.target.value === 'distance' && !userLocation) requestLocation(false);
  else runSearch();
});
document.querySelectorAll('[data-query]').forEach(button => button.addEventListener('click', () => {
  document.getElementById('medicine-query').value = button.dataset.query;
  searchForm.requestSubmit();
}));
document.getElementById('near-me-button').addEventListener('click', () => {
  requestLocation(true);
});

function requestLocation(clearCity) {
  if (!navigator.geolocation) {
    locationUnavailable('Location is not available in this browser. Showing the usual search results.');
    return;
  }
  const button = document.getElementById('near-me-button');
  button.disabled = true;
  button.textContent = 'Finding you…';
  navigator.geolocation.getCurrentPosition(position => {
    userLocation = {latitude: position.coords.latitude, longitude: position.coords.longitude};
    locationNotice = '';
    document.getElementById('sort-select').value = 'distance';
    if (clearCity) {
      searchForm.elements.city.value = '';
      if (lastSearch) lastSearch.city = '';
    }
    button.disabled = false;
    button.textContent = '◎ Near me';
    runSearch();
  }, () => {
    locationUnavailable('Location permission was not granted. Your search still works, sorted by price.');
  }, {enableHighAccuracy: false, timeout: 9000, maximumAge: 300000});
}

function locationUnavailable(message) {
  locationNotice = message;
  userLocation = null;
  document.getElementById('sort-select').value = 'price';
  const button = document.getElementById('near-me-button');
  button.disabled = false;
  button.textContent = '◎ Near me';
  runSearch();
}

function updateMap(rows) {
  const status = document.getElementById('map-status');
  if (!window.L) {
    status.textContent = 'The map tiles could not load. Search results are still available below.';
    status.classList.remove('hidden');
    return;
  }
  if (!map) {
    map = L.map('map', {scrollWheelZoom: false}).setView([9.03, 38.74], 11);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(map);
    mapMarkers = L.featureGroup().addTo(map);
  }
  mapMarkers.clearLayers();
  const mappedRows = rows.filter(row => Number.isFinite(Number(row.pharmacy_latitude)) && Number.isFinite(Number(row.pharmacy_longitude)) && row.pharmacy_latitude !== null && row.pharmacy_longitude !== null);
  if (!mappedRows.length) {
    status.textContent = 'Pharmacy locations are not available for these search results yet.';
    status.classList.remove('hidden');
    map.setView([9.03, 38.74], 11);
    setTimeout(() => map.invalidateSize(), 0);
    return;
  }
  status.classList.add('hidden');
  for (const row of mappedRows) {
    const marker = L.circleMarker([row.pharmacy_latitude, row.pharmacy_longitude], {radius: 8, color: '#fff', weight: 3, fillColor: '#0c7666', fillOpacity: 1});
    const popup = document.createElement('div');
    const title = document.createElement('strong'); title.textContent = row.pharmacy_name;
    const detail = document.createElement('div'); detail.textContent = `${row.pharmacy_address}, ${row.pharmacy_city} · ${row.price} ETB`;
    popup.append(title, detail);
    marker.bindPopup(popup).addTo(mapMarkers);
  }
  map.fitBounds(mapMarkers.getBounds().pad(.2), {maxZoom: 14});
  setTimeout(() => map.invalidateSize(), 0);
}
