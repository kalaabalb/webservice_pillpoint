const API_BASE = window.PILLPOINT_API_BASE;
const t = (key, values) => window.pillpointTranslate ? window.pillpointTranslate(key, values) : key;
const searchForm = document.getElementById('search-form');
const resultsSection = document.getElementById('results-section');
const resultsList = document.getElementById('results-list');
const searchState = document.getElementById('search-state');
let lastSearch = null;
let userLocation = null;
let map = null;
let mapMarkers = null;
let locationNotice = '';
let selectedStock = null;
let suggestionTimer = null;
let openingScheduleByPharmacy = new Map();

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {headers: {'Content-Type': 'application/json'}, ...options});
  const data = await response.json();
  if (!response.ok) {const error = new Error(JSON.stringify(data)); error.status = response.status; throw error;}
  return data;
}

function relativeTime(value) {
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 60000));
  if (minutes < 1) return t('time.now');
  if (minutes < 60) return t('time.minutes', {n: minutes});
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return t('time.hours', {n: hours});
  return t('time.days', {n: Math.floor(hours / 24)});
}

function showSearchSkeletons() {
  const cards = Array.from({length: 3}, () => {
    const card = document.createElement('div');
    card.className = 'result-skeleton';
    card.setAttribute('aria-hidden', 'true');
    for (const className of ['skeleton-title', 'skeleton-line', 'skeleton-line short', 'skeleton-meta', 'skeleton-action']) {
      const line = document.createElement('span');
      line.className = className;
      card.append(line);
    }
    return card;
  });
  resultsList.replaceChildren(...cards);
}

function renderResults(rows) {
  resultsList.replaceChildren();
  const medicineVariants = new Set(rows.map(row => `${row.medicine_name}\u0000${row.medicine_strength}`));
  const mixedMedicines = medicineVariants.size > 1;
  if (rows.length) {
    const first = rows[0];
    document.getElementById('results-title').textContent = mixedMedicines
      ? t('search.title', {medicine: lastSearch?.medicine || first.medicine_name})
      : `${first.medicine_name} · ${first.medicine_strength}`;
  }
  const cheapestPrice = rows.length ? Math.min(...rows.map(row => Number(row.price))) : null;
  if (!rows.length) {
    searchState.textContent = locationNotice || t('results.empty');
    searchState.className = 'state-card';
    updateMap([]);
    return;
  }
  searchState.className = 'state-card hidden';
  for (const row of rows) {
    const card = document.createElement('article');
    card.className = 'result-card';
    card.dataset.stockId = row.id;
    card.addEventListener('pointerenter', () => highlightMapMarker(row.id, true));
    card.addEventListener('pointerleave', () => highlightMapMarker(row.id, false));
    card.addEventListener('focusin', () => highlightMapMarker(row.id, true));
    card.addEventListener('focusout', () => highlightMapMarker(row.id, false));
    const name = document.createElement('div');
    const title = document.createElement('h3');
    title.className = 'result-pharmacy';
    title.textContent = row.pharmacy_name;
    name.append(title);
    if (mixedMedicines) {
      const medicine = document.createElement('div');
      medicine.className = 'result-medicine';
      medicine.textContent = `${row.medicine_name} · ${row.medicine_strength}`;
      name.append(medicine);
    }
    const price = document.createElement('div');
    price.className = 'result-price';
    price.textContent = `${Number(row.price).toFixed(2)} ETB`;
    const priceLabel = document.createElement('small');
    priceLabel.textContent = t('result.priceLabel');
    price.append(priceLabel);
    if (Number(row.price) === cheapestPrice) {
      const cheapest = document.createElement('span');
      cheapest.className = 'cheapest-badge';
      cheapest.textContent = t('result.cheapest');
      price.append(cheapest);
    }
    const location = document.createElement('div');
    location.className = 'result-location';
    const pin = document.createElement('span');
    pin.className = 'pin';
    pin.textContent = '⌖';
    const address = document.createElement('span');
    address.textContent = `${row.pharmacy_address}, ${row.pharmacy_city}`;
    if (Number.isFinite(row.distance_km)) address.textContent += ` · ${row.distance_km} km away`;
    location.append(pin, address);
    const meta = document.createElement('div');
    meta.className = 'result-meta';
    const stock = document.createElement('span');
    stock.className = 'stock-pill';
    stock.textContent = row.quantity < 5 ? t('result.stockLow', {n: row.quantity}) : t('result.stockAvailable', {n: row.quantity});
    const updated = document.createElement('span');
    updated.className = 'result-time';
    updated.textContent = row.stock_is_stale ? t('result.old', {time: relativeTime(row.last_confirmed_at)}) : t('result.confirmed', {time: relativeTime(row.last_confirmed_at)});
    if (row.stock_is_stale) updated.classList.add('stale-text');
    const hours = document.createElement('span');
    hours.className = `hours-pill${row.pharmacy_open_now === true ? ' open' : row.pharmacy_open_now === false ? ' closed' : ''}`;
    hours.textContent = row.pharmacy_open_now === true ? t('result.open') : row.pharmacy_open_now === false ? t('result.closed') : t('result.hoursUnknown');
    meta.append(stock, hours, updated);
    if (row.pharmacy_open_now === false) {
      const nextOpening = nextOpeningText(row.pharmacy);
      if (nextOpening) {
        const next = document.createElement('span');
        next.className = 'next-opening';
        next.textContent = nextOpening;
        meta.append(next);
      }
    }
    card.append(name, price, location, meta);
    const call = document.createElement('a');
    call.className = 'call-button';
    call.href = `tel:${encodeURIComponent(row.pharmacy_phone)}`;
    call.textContent = t('result.call', {phone: row.pharmacy_phone});
    card.append(call);
    const reserve = document.createElement('button');
    reserve.className = 'reserve-button';
    reserve.type = 'button';
    reserve.textContent = t('result.reserve');
    reserve.addEventListener('click', () => openReservation(row));
    card.append(reserve);
    resultsList.append(card);
  }
  if (locationNotice) {searchState.textContent = locationNotice; searchState.className = 'state-card';}
  updateMap(rows);
}

async function runSearch() {
  if (!lastSearch) return;
  const submitButton = searchForm.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  submitButton.textContent = t('search.searching');
  const params = new URLSearchParams({medicine: lastSearch.medicine});
  if (lastSearch.city) params.set('city', lastSearch.city);
  if (lastSearch.min_price) params.set('min_price', lastSearch.min_price);
  if (lastSearch.max_price) params.set('max_price', lastSearch.max_price);
  if (lastSearch.open_now) params.set('open_now', 'true');
  const ordering = document.getElementById('sort-select').value;
  params.set('sort', ordering);
  if (ordering === 'distance' && userLocation) {
    params.set('latitude', userLocation.latitude);
    params.set('longitude', userLocation.longitude);
  }
  resultsSection.classList.remove('hidden');
  showSearchSkeletons();
  searchState.textContent = t('search.loading');
  searchState.className = 'state-card loading';
  document.getElementById('results-title').textContent = t('search.title', {medicine: lastSearch.medicine});
  const filters = [lastSearch.city, lastSearch.min_price ? t('search.filterMin', {value: lastSearch.min_price}) : '', lastSearch.max_price ? t('search.filterMax', {value: lastSearch.max_price}) : '', lastSearch.open_now ? t('search.filterOpen') : ''].filter(Boolean);
  document.getElementById('results-summary').textContent = `${filters.length ? t('search.filtered', {filters: filters.join(' · ')}) : t('search.allCities')}${ordering === 'distance' && userLocation ? t('search.nearest') : ''}`;
  try {
    const rows = await api(`/search/?${params}`);
    try {
      const pharmacies = await api('/pharmacies/');
      openingScheduleByPharmacy = new Map(pharmacies.map(pharmacy => [String(pharmacy.id), pharmacy.opening_hours || []]));
    } catch { openingScheduleByPharmacy = new Map(); }
    renderResults(rows);
  }
  catch (error) {
    resultsList.replaceChildren();
    searchState.textContent = `${t('search.error')} ${error.message}`;
    searchState.className = 'state-card error';
  }
  finally {submitButton.disabled = false; submitButton.textContent = t('search.button') + ' →';}
  document.body.classList.add('search-complete');
  resultsSection.scrollIntoView({behavior: 'smooth', block: 'start'});
}

searchForm.addEventListener('submit', event => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(searchForm));
  lastSearch = {medicine: values.medicine.trim(), city: values.city.trim(), min_price: values.min_price, max_price: values.max_price, open_now: searchForm.elements.open_now.checked};
  runSearch();
});
document.getElementById('medicine-query').addEventListener('input', event => {
  clearTimeout(suggestionTimer);
  const query = event.currentTarget.value.trim();
  const target = document.getElementById('medicine-suggestions');
  if (query.length < 2) {target.classList.add('hidden'); target.replaceChildren(); return;}
  suggestionTimer = setTimeout(async () => {
    try {
      const rows = await api(`/search/suggestions/?q=${encodeURIComponent(query)}`);
      target.replaceChildren();
      if (!rows.length) {target.classList.add('hidden'); return;}
      rows.forEach(row => {
        const option = document.createElement('button'); option.type = 'button'; option.className = 'suggestion-option'; option.setAttribute('role', 'option');
        const name = document.createElement('span'); name.textContent = row.name;
        const strength = document.createElement('small'); strength.textContent = row.strength;
        option.append(name, strength);
        option.addEventListener('click', () => {document.getElementById('medicine-query').value = row.name; target.classList.add('hidden'); target.replaceChildren();});
        target.append(option);
      });
      target.classList.remove('hidden');
    } catch {target.classList.add('hidden');}
  }, 220);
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
    locationUnavailable(t('location.unsupported'));
    return;
  }
  const button = document.getElementById('near-me-button');
  button.disabled = true;
  button.textContent = t('location.finding');
  navigator.geolocation.getCurrentPosition(position => {
    userLocation = {latitude: position.coords.latitude, longitude: position.coords.longitude};
    locationNotice = '';
    document.getElementById('sort-select').value = 'distance';
    if (clearCity) {
      searchForm.elements.city.value = '';
      if (lastSearch) lastSearch.city = '';
    }
    button.disabled = false;
    button.textContent = t('location.near');
    runSearch();
  }, () => {
    locationUnavailable(t('location.denied'));
  }, {enableHighAccuracy: false, timeout: 9000, maximumAge: 300000});
}

function locationUnavailable(message) {
  locationNotice = message;
  userLocation = null;
  document.getElementById('sort-select').value = 'price';
  const button = document.getElementById('near-me-button');
  button.disabled = false;
  button.textContent = t('location.near');
  runSearch();
}

function nextOpeningText(pharmacyId) {
  const schedule = openingScheduleByPharmacy.get(String(pharmacyId)) || [];
  if (!schedule.length) return '';
  const now = new Date();
  const currentDay = (now.getDay() + 6) % 7;
  const currentMinute = now.getHours() * 60 + now.getMinutes();
  for (let offset = 0; offset < 7; offset += 1) {
    const weekday = (currentDay + offset) % 7;
    const hours = schedule.find(day => Number(day.weekday) === weekday);
    if (!hours || hours.is_closed || !hours.opens_at) continue;
    const [hour, minute] = hours.opens_at.split(':').map(Number);
    if (offset === 0 && hour * 60 + minute <= currentMinute) continue;
    const time = `${String(hour).padStart(2, '0')}:${String(minute).padStart(2, '0')}`;
    if (offset === 0) return t('result.opensToday', {time});
    const dayDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset, 12);
    const locale = document.documentElement.lang === 'am' ? 'am-ET' : 'en-ET';
    const dayName = new Intl.DateTimeFormat(locale, {weekday: 'long'}).format(dayDate);
    return t('result.opensDay', {day: dayName, time});
  }
  return '';
}

function highlightMapMarker(stockId, active) {
  if (!mapMarkers) return;
  mapMarkers.eachLayer(marker => {
    if (String(marker.options.stockId) === String(stockId)) marker.setStyle({radius: active ? 11 : 8, fillColor: active ? '#d49b2c' : '#176b5b'});
  });
}

function updateMap(rows) {
  const status = document.getElementById('map-status');
  if (!window.L) {
    status.textContent = t('map.error');
    status.classList.remove('hidden');
    return;
  }
  if (!map) {
    map = L.map('map', {scrollWheelZoom: false}).setView([9.03, 38.74], 11);
    const tiles = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'});
    tiles.on('tileerror', () => {
      status.textContent = t('map.error');
      status.classList.remove('hidden');
    });
    tiles.addTo(map);
    mapMarkers = L.featureGroup().addTo(map);
  }
  mapMarkers.clearLayers();
  const mappedRows = rows.filter(row => Number.isFinite(Number(row.pharmacy_latitude)) && Number.isFinite(Number(row.pharmacy_longitude)) && row.pharmacy_latitude !== null && row.pharmacy_longitude !== null);
  if (!mappedRows.length) {
    status.textContent = t('map.noCoordinates');
    status.classList.remove('hidden');
    map.setView([9.03, 38.74], 11);
    setTimeout(() => map.invalidateSize(), 0);
    return;
  }
  status.classList.add('hidden');
  for (const row of mappedRows) {
    const marker = L.circleMarker([row.pharmacy_latitude, row.pharmacy_longitude], {radius: 8, color: '#fff', weight: 3, fillColor: '#176b5b', fillOpacity: 1, keyboard: true, alt: `${row.pharmacy_name}, ${row.price} ETB`});
    marker.options.stockId = row.id;
    marker.on('mouseover', () => {document.querySelector(`[data-stock-id="${row.id}"]`)?.classList.add('is-linked'); marker.setStyle({radius: 11, fillColor: '#d49b2c'}); marker.openPopup();});
    marker.on('mouseout', () => {document.querySelector(`[data-stock-id="${row.id}"]`)?.classList.remove('is-linked'); marker.setStyle({radius: 8, fillColor: '#176b5b'});});
    marker.on('focus', () => document.querySelector(`[data-stock-id="${row.id}"]`)?.classList.add('is-linked'));
    marker.on('blur', () => document.querySelector(`[data-stock-id="${row.id}"]`)?.classList.remove('is-linked'));
    const popup = document.createElement('div');
    const title = document.createElement('strong'); title.textContent = row.pharmacy_name;
    const detail = document.createElement('div'); detail.textContent = `${row.pharmacy_address}, ${row.pharmacy_city} · ${row.price} ETB`;
    popup.append(title, detail);
    marker.bindPopup(popup).addTo(mapMarkers);
  }
  map.fitBounds(mapMarkers.getBounds().pad(.2), {maxZoom: 14});
  setTimeout(() => map.invalidateSize(), 0);
}

function openReservation(row) {
  selectedStock = row;
  document.getElementById('reservation-title').textContent = t('reserve.title', {medicine: row.medicine_name});
  document.getElementById('reservation-pharmacy').textContent = t('reserve.pharmacy', {pharmacy: row.pharmacy_name, city: row.pharmacy_city, price: Number(row.price).toFixed(2)});
  document.getElementById('reservation-error').textContent = '';
  const hoursNote = document.getElementById('reservation-hours-note');
  hoursNote.classList.toggle('hidden', row.pharmacy_open_now !== false);
  hoursNote.textContent = row.pharmacy_open_now === false
    ? t('reserve.closedWarning', {opening: nextOpeningText(row.pharmacy) || t('result.hoursUnknown')})
    : '';
  document.getElementById('reservation-success').classList.add('hidden');
  document.getElementById('reservation-form').classList.remove('hidden');
  document.getElementById('reservation-modal').classList.remove('hidden');
  document.querySelector('#reservation-form [name="patient_name"]').focus();
}

async function createReservation(event) {
  event.preventDefault();
  if (!selectedStock) return;
  const form = event.currentTarget;
  const submit = document.getElementById('reservation-submit');
  const error = document.getElementById('reservation-error');
  error.textContent = '';
  submit.disabled = true;
  submit.textContent = t('reserve.requesting');
  try {
    const values = Object.fromEntries(new FormData(form));
    const reservation = await api('/reservations/', {method: 'POST', body: JSON.stringify({
      stock: selectedStock.id,
      quantity: Number(values.quantity),
      patient_name: values.patient_name,
      patient_phone: values.patient_phone,
    })});
    form.classList.add('hidden');
    document.getElementById('pickup-code').textContent = reservation.pickup_code;
    document.getElementById('pickup-expiry').textContent = t('reserve.expiry', {time: new Date(reservation.expires_at).toLocaleString()});
    document.getElementById('reservation-success').classList.remove('hidden');
    lastSearch && runSearch();
  } catch (err) {
    error.textContent = err.status === 409 ? t('reserve.notEnough') : t('reserve.error', {error: err.message});
  } finally {
    submit.disabled = false;
    submit.textContent = t('reserve.submit');
  }
}

document.getElementById('reservation-form').addEventListener('submit', createReservation);
const closeReservation = () => document.getElementById('reservation-modal').classList.add('hidden');
document.getElementById('reservation-close').addEventListener('click', closeReservation);
document.getElementById('reservation-cancel').addEventListener('click', closeReservation);
document.getElementById('reservation-done').addEventListener('click', closeReservation);
document.getElementById('reservation-modal').addEventListener('click', event => {if (event.target.id === 'reservation-modal') closeReservation();});
document.addEventListener('keydown', event => {if (event.key === 'Escape') closeReservation();});
document.addEventListener('pillpoint-language-change', () => { if (lastSearch) runSearch(); });
