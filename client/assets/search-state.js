(function (root) {
  const SORTS = new Set(['price', '-price', 'distance']);

  function hasCoordinates(location) {
    return Boolean(location)
      && location.latitude !== null && location.latitude !== ''
      && location.longitude !== null && location.longitude !== ''
      && Number.isFinite(Number(location.latitude))
      && Number.isFinite(Number(location.longitude))
      && Number(location.latitude) >= -90 && Number(location.latitude) <= 90
      && Number(location.longitude) >= -180 && Number(location.longitude) <= 180;
  }

  function normalizeSort(sort, location) {
    if (!SORTS.has(sort)) return 'price';
    return sort === 'distance' && !hasCoordinates(location) ? 'price' : sort;
  }

  function readableApiError(data, fallback) {
    const candidate = typeof data?.detail === 'string'
      ? data.detail.trim()
      : typeof data?.message === 'string' ? data.message.trim() : '';
    if (!candidate) return fallback;
    try {
      const parsed = JSON.parse(candidate);
      if (parsed && typeof parsed === 'object') return fallback;
    } catch {}
    return candidate.slice(0, 200);
  }

  function sortMedicines(rows) {
    return rows.slice().sort((left, right) =>
      left.name.localeCompare(right.name) || left.strength.localeCompare(right.strength, undefined, {numeric: true}),
    );
  }

  function buildParams(search, sort, location) {
    const safeSort = normalizeSort(sort, location);
    const params = new URLSearchParams();
    params.set('medicine', search.medicine.trim());
    if (search.city) params.set('city', search.city);
    if (search.min_price) params.set('min_price', search.min_price);
    if (search.max_price) params.set('max_price', search.max_price);
    if (search.open_now) params.set('open_now', 'true');
    params.set('sort', safeSort);
    if (safeSort === 'distance') {
      params.set('latitude', String(location.latitude));
      params.set('longitude', String(location.longitude));
    }
    return params;
  }

  function parseParams(query, location = null) {
    const params = new URLSearchParams(query);
    const requestedSort = SORTS.has(params.get('sort')) ? params.get('sort') : 'price';
    const sort = normalizeSort(requestedSort, location);
    return {
      search: {
        medicine: params.get('medicine') || '',
        city: params.get('city') || '',
        min_price: params.get('min_price') || '',
        max_price: params.get('max_price') || '',
        open_now: params.get('open_now') === 'true',
      },
      sort,
      needsLocationFallback: requestedSort === 'distance' && sort !== 'distance',
    };
  }

  const api = {hasCoordinates, normalizeSort, buildParams, parseParams, readableApiError, sortMedicines};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.PillPointSearchState = api;
})(typeof window !== 'undefined' ? window : globalThis);
