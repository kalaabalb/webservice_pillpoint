const API_BASE = window.PILLPOINT_API_BASE;
const t = (key, values) => window.pillpointTranslate ? window.pillpointTranslate(key, values) : key;
const motionBehavior = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
const searchForm = document.getElementById('search-form');
const medicineBrowser = document.getElementById('medicine-browser');
const medicineBrowserList = document.getElementById('medicine-browser-list');
const medicineBrowserState = document.getElementById('medicine-browser-state');
const resultsSection = document.getElementById('results-section');
const resultsList = document.getElementById('results-list');
const searchState = document.getElementById('search-state');
let searchRequestId = 0;
let lastSearch = null;
let userLocation = null;
let map = null;
let mapMarkers = null;
let locationNotice = '';
let locationNoticeKey = '';
let selectedStock = null;
let suggestionTimer = null;
let activeSuggestion = -1;
let reservationOpener = null;
let pickupLookupOpener = null;
let pickupLookupReservation = null;
let openingScheduleByPharmacy = new Map();
let locationPromise = null;
let locationRequestToken = null;
let finishLocationRequest = null;
let demoMedicines = [];
let medicineBrowserStateKey = 'medicine.browseLoading';

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {headers: {'Content-Type': 'application/json'}, ...options});
  let data;
  try {data = await response.json();}
  catch {throw new Error(`The service returned an unreadable response (${response.status}).`);}
  if (!response.ok) {
    const message = PillPointSearchState.readableApiError(data, t('api.error'));
    const error = new Error(message); error.status = response.status; throw error;
  }
  return data;
}

function renderMedicineBrowser() {
  medicineBrowserList.replaceChildren();
  if (medicineBrowserStateKey) {
    medicineBrowserState.textContent = t(medicineBrowserStateKey);
    medicineBrowserState.classList.remove('hidden');
  } else {
    medicineBrowserState.textContent = '';
    medicineBrowserState.classList.add('hidden');
  }
  for (const medicine of demoMedicines) {
    const item = document.createElement('li');
    const button = document.createElement('button');
    button.className = 'medicine-browser-item';
    button.type = 'button';
    button.setAttribute('aria-label', t('medicine.searchFor', {medicine: medicine.name, strength: medicine.strength}));
    const name = document.createElement('span');
    name.textContent = medicine.name;
    const strength = document.createElement('span');
    strength.textContent = medicine.strength;
    button.append(name, strength);
    button.addEventListener('click', () => {
      medicineInput.value = medicine.name;
      closeSuggestions();
      searchForm.requestSubmit();
    });
    item.append(button);
    medicineBrowserList.append(item);
  }
}

function runSearchAfterLocation() {
  if (document.getElementById('sort-select').value === 'distance' || locationNoticeKey) runSearch();
}

async function loadMedicineBrowser() {
  medicineBrowserStateKey = 'medicine.browseLoading';
  medicineBrowserList.setAttribute('aria-busy', 'true');
  renderMedicineBrowser();
  try {
    const rows = await api('/medicines/');
    demoMedicines = PillPointSearchState.sortMedicines(rows);
    medicineBrowserStateKey = demoMedicines.length ? '' : 'medicine.browseEmpty';
  } catch {
    medicineBrowserStateKey = 'medicine.browseError';
  }
  medicineBrowserList.setAttribute('aria-busy', 'false');
  renderMedicineBrowser();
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
    document.getElementById('map-panel').classList.add('hidden');
    searchState.textContent = locationNotice || t('results.empty');
    searchState.className = 'state-card';
    updateMap([]);
    return;
  }
  document.getElementById('map-panel').classList.remove('hidden');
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
    const title = document.createElement('h2');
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
    stock.className = `stock-pill${row.quantity < 5 ? ' low' : ''}`;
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
    reserve.addEventListener('click', event => openReservation(row, event.currentTarget));
    card.append(reserve);
    resultsList.append(card);
  }
  if (locationNotice) {searchState.textContent = locationNotice; searchState.className = 'state-card';}
  updateMap(rows);
}

function updateSearchHistory(params, mode) {
  if (mode === 'none') return;
  const publicParams = new URLSearchParams(params);
  publicParams.delete('latitude');
  publicParams.delete('longitude');
  const query = publicParams.toString();
  const url = `${window.location.pathname}${query ? `?${query}` : ''}`;
  if (mode === 'replace') history.replaceState({pillpointSearch: true}, '', url);
  else history.pushState({pillpointSearch: true}, '', url);
}

async function runSearch(historyMode = 'push') {
  if (!lastSearch) return;
  const requestId = ++searchRequestId;
  const sortSelect = document.getElementById('sort-select');
  const requestedOrdering = sortSelect.value;
  const ordering = PillPointSearchState.normalizeSort(requestedOrdering, userLocation);
  if (ordering !== requestedOrdering) {
    sortSelect.value = ordering;
    locationNoticeKey = 'location.unavailable';
    locationNotice = t(locationNoticeKey);
  }
  const params = PillPointSearchState.buildParams(lastSearch, ordering, userLocation);
  updateSearchHistory(params, historyMode);
  const submitButton = searchForm.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  submitButton.textContent = t('search.searching');
  resultsSection.classList.remove('hidden');
  resultsSection.setAttribute('aria-busy', 'true');
  document.getElementById('map-panel').classList.add('hidden');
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
    if (requestId !== searchRequestId) return;
    renderResults(rows);
  }
  catch (error) {
    if (requestId !== searchRequestId) return;
    resultsList.replaceChildren();
    searchState.textContent = t('search.error');
    searchState.className = 'state-card error';
  }
  finally {
    if (requestId === searchRequestId) {
      resultsSection.setAttribute('aria-busy', 'false');
      submitButton.disabled = false;
      submitButton.textContent = t('search.button') + ' →';
    }
  }
  if (requestId !== searchRequestId) return;
  document.body.classList.add('search-complete');
  resultsSection.scrollIntoView({behavior: motionBehavior(), block: 'start'});
}

searchForm.addEventListener('submit', event => {
  event.preventDefault();
  closeSuggestions();
  const values = Object.fromEntries(new FormData(searchForm));
  lastSearch = {medicine: values.medicine.trim(), city: values.city.trim(), min_price: values.min_price, max_price: values.max_price, open_now: searchForm.elements.open_now.checked};
  if (locationPromise) return;
  if (document.getElementById('sort-select').value === 'distance' && !PillPointSearchState.hasCoordinates(userLocation)) {
    requestLocation(false).then(runSearchAfterLocation);
    return;
  }
  runSearch();
});
const medicineInput = document.getElementById('medicine-query');
const suggestionList = document.getElementById('medicine-suggestions');
function closeSuggestions() {
  clearTimeout(suggestionTimer);
  suggestionTimer = null;
  suggestionList.classList.add('hidden');
  medicineInput.setAttribute('aria-expanded', 'false');
  medicineInput.removeAttribute('aria-activedescendant');
  activeSuggestion = -1;
}
function selectSuggestion(option) {
  if (!option) return;
  medicineInput.value = option.dataset.name;
  closeSuggestions();
  medicineInput.focus();
}
function setActiveSuggestion(index) {
  const options = [...suggestionList.querySelectorAll('[role="option"]')];
  if (!options.length) return;
  activeSuggestion = (index + options.length) % options.length;
  options.forEach((option, itemIndex) => option.setAttribute('aria-selected', String(itemIndex === activeSuggestion)));
  medicineInput.setAttribute('aria-activedescendant', options[activeSuggestion].id);
  options[activeSuggestion].scrollIntoView({block: 'nearest'});
}
medicineInput.addEventListener('keydown', event => {
  const options = suggestionList.querySelectorAll('[role="option"]');
  if (event.key === 'ArrowDown' && options.length) {event.preventDefault(); setActiveSuggestion(activeSuggestion + 1);}
  else if (event.key === 'ArrowUp' && options.length) {event.preventDefault(); setActiveSuggestion(activeSuggestion < 0 ? options.length - 1 : activeSuggestion - 1);}
  else if (event.key === 'Enter' && activeSuggestion >= 0) {event.preventDefault(); selectSuggestion(options[activeSuggestion]);}
  else if (event.key === 'Escape' && !suggestionList.classList.contains('hidden')) {event.preventDefault(); closeSuggestions();}
});
function handleMedicineInput(event) {
  clearTimeout(suggestionTimer);
  const query = event.currentTarget.value.trim();
  if (!query) {
    suggestionList.replaceChildren();
    if (lastSearch || !resultsSection.classList.contains('hidden')) {
      showSearchHome();
      history.replaceState({pillpointSearch: false}, '', window.location.pathname);
    } else {
      closeSuggestions();
    }
    return;
  }
  if (query.length < 2) {closeSuggestions(); suggestionList.replaceChildren(); return;}
  suggestionTimer = setTimeout(async () => {
    try {
      const rows = await api(`/search/suggestions/?q=${encodeURIComponent(query)}`);
      suggestionList.replaceChildren();
      if (!rows.length) {closeSuggestions(); return;}
      rows.forEach((row, index) => {
        const option = document.createElement('div'); option.id = `medicine-suggestion-${index}`; option.className = 'suggestion-option'; option.setAttribute('role', 'option'); option.setAttribute('aria-selected', 'false'); option.dataset.name = row.name;
        const name = document.createElement('span'); name.textContent = row.name;
        const strength = document.createElement('small'); strength.textContent = row.strength;
        option.append(name, strength);
        option.addEventListener('pointerdown', event => event.preventDefault());
        option.addEventListener('click', () => selectSuggestion(option));
        suggestionList.append(option);
      });
      suggestionList.classList.remove('hidden');
      medicineInput.setAttribute('aria-expanded', 'true');
    } catch {closeSuggestions();}
  }, 220);
}
medicineInput.addEventListener('input', handleMedicineInput);
medicineInput.addEventListener('search', handleMedicineInput);
medicineInput.addEventListener('blur', () => setTimeout(closeSuggestions, 120));
document.getElementById('sort-select').addEventListener('change', event => {
  if (event.target.value === 'distance' && !PillPointSearchState.hasCoordinates(userLocation)) {
    requestLocation(false).then(runSearchAfterLocation);
    return;
  }
  if (event.target.value !== 'distance') {
    finishLocationRequest?.(false, false);
    locationNotice = '';
    locationNoticeKey = '';
  }
  runSearch();
});
document.querySelectorAll('[data-query]').forEach(button => button.addEventListener('click', () => {
  document.getElementById('medicine-query').value = button.dataset.query;
  searchForm.requestSubmit();
}));
document.getElementById('near-me-button').addEventListener('click', () => {
  if (PillPointSearchState.hasCoordinates(userLocation)) {
    searchForm.elements.city.value = '';
    if (lastSearch) lastSearch.city = '';
    document.getElementById('sort-select').value = 'distance';
    runSearch();
    return;
  }
  document.getElementById('sort-select').value = 'distance';
  requestLocation(true).then(runSearchAfterLocation);
});

function requestLocation(clearCity) {
  if (locationPromise) return locationPromise;
  if (!navigator.geolocation) {
    locationUnavailable();
    return Promise.resolve(false);
  }
  const button = document.getElementById('near-me-button');
  button.disabled = true;
  button.textContent = t('location.finding');
  const pendingRequest = {};
  locationRequestToken = pendingRequest;
  let resolveLocation;
  const requestPromise = new Promise(resolve => {resolveLocation = resolve;});
  locationPromise = requestPromise;
  const locationTimer = setTimeout(() => finish(false), 5500);
  const finish = (succeeded, showNotice = true) => {
    if (locationRequestToken !== pendingRequest) return;
    clearTimeout(locationTimer);
    locationRequestToken = null;
    finishLocationRequest = null;
    locationPromise = null;
    button.disabled = false;
    button.textContent = t('location.near');
    if (succeeded) {
      locationNotice = '';
      locationNoticeKey = '';
      if (clearCity) {
        searchForm.elements.city.value = '';
        if (lastSearch) lastSearch.city = '';
      }
    } else if (showNotice) {
      locationUnavailable();
    } else {
      document.getElementById('sort-select').value = 'price';
    }
    resolveLocation(succeeded);
  };
  finishLocationRequest = finish;
  try {
    navigator.geolocation.getCurrentPosition(position => {
      if (locationRequestToken !== pendingRequest) return;
      const coordinates = {latitude: position.coords.latitude, longitude: position.coords.longitude};
      if (!PillPointSearchState.hasCoordinates(coordinates)) {finish(false); return;}
      userLocation = coordinates;
      document.getElementById('sort-select').value = 'distance';
      finish(true);
    }, () => finish(false), {enableHighAccuracy: false, timeout: 6000, maximumAge: 300000});
  } catch {finish(false);}
  return requestPromise;
}

function locationUnavailable() {
  locationNoticeKey = 'location.unavailable';
  locationNotice = t(locationNoticeKey);
  userLocation = null;
  document.getElementById('sort-select').value = 'price';
  const button = document.getElementById('near-me-button');
  button.disabled = false;
  button.textContent = t('location.near');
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
    marker.on('focus', () => {
      const card = document.querySelector(`[data-stock-id="${row.id}"]`);
      card?.classList.add('is-linked');
      highlightMapMarker(row.id, true);
    });
    marker.on('blur', () => {
      document.querySelector(`[data-stock-id="${row.id}"]`)?.classList.remove('is-linked');
      highlightMapMarker(row.id, false);
    });
    marker.on('click', () => document.querySelector(`[data-stock-id="${row.id}"]`)?.scrollIntoView({behavior: motionBehavior(), block: 'nearest'}));
    const popup = document.createElement('div');
    const title = document.createElement('strong'); title.textContent = row.pharmacy_name;
    const detail = document.createElement('div'); detail.textContent = `${row.pharmacy_address}, ${row.pharmacy_city} · ${row.price} ETB`;
    popup.append(title, detail);
    marker.bindPopup(popup).addTo(mapMarkers);
    const markerElement = marker.getElement();
    if (markerElement) {
      markerElement.setAttribute('tabindex', '0');
      markerElement.setAttribute('role', 'button');
      markerElement.setAttribute('aria-label', `${row.pharmacy_name}, ${row.price} ETB`);
      markerElement.addEventListener('focus', () => {
        document.querySelector(`[data-stock-id="${row.id}"]`)?.classList.add('is-linked');
        highlightMapMarker(row.id, true);
      });
      markerElement.addEventListener('blur', () => {
        document.querySelector(`[data-stock-id="${row.id}"]`)?.classList.remove('is-linked');
        highlightMapMarker(row.id, false);
      });
      markerElement.addEventListener('keydown', event => {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        marker.fire('click');
        marker.openPopup();
      });
    }
  }
  map.fitBounds(mapMarkers.getBounds().pad(.2), {maxZoom: 14});
  setTimeout(() => map.invalidateSize(), 0);
}

function openReservation(row, opener = document.activeElement) {
  reservationOpener = opener;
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
  document.body.classList.add('modal-open');
  document.querySelectorAll('body > header, body > main, body > footer, body > #offline-banner').forEach(node => {node.inert = true;});
  document.querySelector('#reservation-form [name="patient_name"]').focus();
}

function renderPickupLookupResult(reservation) {
  document.getElementById('pickup-lookup-result-title').textContent = t('pickup.resultTitle');
  document.getElementById('pickup-lookup-status').textContent = t('pickup.statusLabel', {status: t(`dashboard.status.${reservation.status}`)});
  document.getElementById('pickup-lookup-medicine').textContent = t('pickup.medicineLabel', {medicine: reservation.medicine_name, strength: reservation.medicine_strength});
  document.getElementById('pickup-lookup-pharmacy').textContent = t('pickup.pharmacyLabel', {pharmacy: reservation.pharmacy_name, city: reservation.pharmacy_city});
  document.getElementById('pickup-lookup-expiry').textContent = t('pickup.expiryLabel', {time: new Date(reservation.expires_at).toLocaleString()});
  document.getElementById('pickup-lookup-result').classList.remove('hidden');
}

const pickupLookupModal = document.getElementById('pickup-lookup-modal');
const pickupLookupForm = document.getElementById('pickup-lookup-form');
document.getElementById('pickup-lookup-open').addEventListener('click', event => {
  event.preventDefault();
  pickupLookupOpener = event.currentTarget;
  pickupLookupForm.reset();
  pickupLookupReservation = null;
  document.getElementById('pickup-lookup-error').textContent = '';
  document.getElementById('pickup-lookup-result').classList.add('hidden');
  pickupLookupModal.classList.remove('hidden');
  document.body.classList.add('modal-open');
  document.querySelectorAll('body > header, body > main, body > footer, body > #offline-banner').forEach(node => {node.inert = true;});
  pickupLookupForm.elements.pickup_code.focus();
});

function closePickupLookup() {
  if (pickupLookupModal.classList.contains('hidden')) return;
  pickupLookupModal.classList.add('hidden');
  document.body.classList.remove('modal-open');
  document.querySelectorAll('body > header, body > main, body > footer, body > #offline-banner').forEach(node => {node.inert = false;});
  pickupLookupOpener?.focus();
}

document.getElementById('pickup-lookup-close').addEventListener('click', closePickupLookup);
pickupLookupModal.addEventListener('click', event => {if (event.target === pickupLookupModal) closePickupLookup();});
pickupLookupForm.addEventListener('submit', async event => {
  event.preventDefault();
  const code = pickupLookupForm.elements.pickup_code.value.trim().toUpperCase();
  const error = document.getElementById('pickup-lookup-error');
  const submit = document.getElementById('pickup-lookup-submit');
  error.textContent = '';
  document.getElementById('pickup-lookup-result').classList.add('hidden');
  submit.disabled = true;
  submit.textContent = t('pickup.checking');
  try {
    pickupLookupReservation = await api(`/reservations/${encodeURIComponent(code)}/`);
    renderPickupLookupResult(pickupLookupReservation);
    document.getElementById('pickup-lookup-result-title').focus();
  } catch (lookupError) {
    error.textContent = lookupError.status === 404
      ? t('pickup.notFound')
      : t('pickup.connectionError');
  } finally {
    submit.disabled = false;
    submit.textContent = t('pickup.checkStatus');
  }
});

document.addEventListener('keydown', event => {
  if (pickupLookupModal.classList.contains('hidden')) return;
  if (event.key === 'Escape') {event.preventDefault(); closePickupLookup(); return;}
  if (event.key !== 'Tab') return;
  const focusable = [...pickupLookupModal.querySelectorAll('button:not(:disabled), input:not(:disabled)')].filter(node => !node.closest('.hidden'));
  const first = focusable[0]; const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) {event.preventDefault(); last.focus();}
  else if (!event.shiftKey && document.activeElement === last) {event.preventDefault(); first.focus();}
});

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
    document.querySelector('#reservation-success h3').focus();
    lastSearch && runSearch('replace');
  } catch (err) {
    error.textContent = err.status === 409 ? t('reserve.notEnough') : t('reserve.error', {error: err instanceof TypeError ? t('reserve.connectionError') : err.message});
  } finally {
    submit.disabled = false;
    submit.textContent = t('reserve.submit');
  }
}

document.getElementById('reservation-form').addEventListener('submit', createReservation);
const closeReservation = () => {
  const modal = document.getElementById('reservation-modal');
  if (modal.classList.contains('hidden')) return;
  modal.classList.add('hidden');
  document.body.classList.remove('modal-open');
  document.querySelectorAll('body > header, body > main, body > footer, body > #offline-banner').forEach(node => {node.inert = false;});
  const currentOpener = reservationOpener?.isConnected
    ? reservationOpener
    : document.querySelector(`[data-stock-id="${selectedStock?.id}"] .reserve-button`);
  currentOpener?.focus();
};
document.getElementById('reservation-close').addEventListener('click', closeReservation);
document.getElementById('reservation-cancel').addEventListener('click', closeReservation);
document.getElementById('reservation-done').addEventListener('click', closeReservation);
document.getElementById('reservation-modal').addEventListener('click', event => {if (event.target.id === 'reservation-modal') closeReservation();});
document.addEventListener('keydown', event => {
  const modal = document.getElementById('reservation-modal');
  if (modal.classList.contains('hidden')) return;
  if (event.key === 'Escape') {event.preventDefault(); closeReservation(); return;}
  if (event.key !== 'Tab') return;
  const focusable = [...modal.querySelectorAll('button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])')].filter(node => !node.closest('.hidden'));
  if (!focusable.length) {event.preventDefault(); modal.querySelector('[role="dialog"]').focus(); return;}
  const first = focusable[0]; const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) {event.preventDefault(); last.focus();}
  else if (!event.shiftKey && document.activeElement === last) {event.preventDefault(); first.focus();}
});
document.addEventListener('pillpoint-language-change', () => {
  if (locationNoticeKey) locationNotice = t(locationNoticeKey);
  if (pickupLookupReservation && !pickupLookupModal.classList.contains('hidden')) renderPickupLookupResult(pickupLookupReservation);
  renderMedicineBrowser();
  if (lastSearch && !locationPromise) runSearch('replace');
});

function showSearchHome() {
  searchRequestId += 1;
  finishLocationRequest?.(false, false);
  closeSuggestions();
  lastSearch = null;
  userLocation = null;
  locationNotice = '';
  locationNoticeKey = '';
  searchForm.reset();
  const submitButton = searchForm.querySelector('button[type="submit"]');
  submitButton.disabled = false;
  submitButton.textContent = `${t('search.button')} →`;
  document.getElementById('sort-select').value = 'price';
  resultsSection.classList.add('hidden');
  resultsSection.setAttribute('aria-busy', 'false');
  document.getElementById('map-panel').classList.add('hidden');
  searchState.textContent = '';
  searchState.className = 'state-card hidden';
  resultsList.replaceChildren();
  document.getElementById('results-summary').textContent = '';
  medicineBrowser.classList.remove('hidden');
  document.body.classList.remove('search-complete');
}

function restoreSearchFromUrl(historyMode = 'replace') {
  const restored = PillPointSearchState.parseParams(window.location.search, userLocation);
  if (!restored.search.medicine) {
    showSearchHome();
    return;
  }
  lastSearch = restored.search;
  searchForm.elements.medicine.value = restored.search.medicine;
  searchForm.elements.city.value = restored.search.city;
  searchForm.elements.min_price.value = restored.search.min_price;
  searchForm.elements.max_price.value = restored.search.max_price;
  searchForm.elements.open_now.checked = restored.search.open_now;
  document.getElementById('sort-select').value = restored.sort;
  locationNoticeKey = restored.needsLocationFallback ? 'location.unavailable' : '';
  locationNotice = locationNoticeKey ? t(locationNoticeKey) : '';
  runSearch(historyMode);
}

window.addEventListener('popstate', () => {
  finishLocationRequest?.(false, false);
  restoreSearchFromUrl('none');
});

loadMedicineBrowser();
if (window.location.search) restoreSearchFromUrl('replace');
