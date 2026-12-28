const assert = require('node:assert/strict');
const test = require('node:test');
const SearchState = require('../assets/search-state.js');

test('distance requests fall back to price unless both valid coordinates exist', () => {
  const search = {medicine: 'Amoxicillin', city: 'Bahir Dar'};
  for (const location of [null, {latitude: 11.5}, {latitude: 95, longitude: 37}]) {
    const params = SearchState.buildParams(search, 'distance', location);
    assert.equal(params.get('sort'), 'price');
    assert.equal(params.has('latitude'), false);
    assert.equal(params.has('longitude'), false);
  }

  const params = SearchState.buildParams(search, 'distance', {latitude: 11.5, longitude: 37.3});
  assert.equal(params.get('sort'), 'distance');
  assert.equal(params.get('latitude'), '11.5');
  assert.equal(params.get('longitude'), '37.3');
});

test('reloaded distance search without location resets to price and reports fallback', () => {
  const restored = SearchState.parseParams('?medicine=Amoxicillin&city=Bahir+Dar&sort=distance');
  assert.equal(restored.search.medicine, 'Amoxicillin');
  assert.equal(restored.search.city, 'Bahir Dar');
  assert.equal(restored.sort, 'price');
  assert.equal(restored.needsLocationFallback, true);
});

test('medicine browser rows sort by name then numeric strength', () => {
  const rows = [
    {name: 'Paracetamol', strength: '1 g'},
    {name: 'Amoxicillin', strength: '500 mg'},
    {name: 'Amoxicillin', strength: '250 mg'},
  ];
  assert.deepEqual(SearchState.sortMedicines(rows).map(row => `${row.name} ${row.strength}`), [
    'Amoxicillin 250 mg', 'Amoxicillin 500 mg', 'Paracetamol 1 g',
  ]);
});

test('medicine browser renders labeled native buttons that submit the search', () => {
  const fs = require('node:fs');
  const path = require('node:path');
  const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
  const source = fs.readFileSync(path.join(__dirname, '..', 'assets', 'search.js'), 'utf8');
  assert.match(html, /<ul id="medicine-browser-list"[^>]*aria-labelledby=/);
  assert.match(source, /document\.createElement\('button'\)/);
  assert.match(source, /button\.type = 'button'/);
  assert.match(source, /button\.setAttribute\('aria-label'/);
  assert.match(source, /searchForm\.requestSubmit\(\)/);
});

test('clearing the medicine query returns home and replaces the saved search URL', () => {
  const fs = require('node:fs');
  const path = require('node:path');
  const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
  const source = fs.readFileSync(path.join(__dirname, '..', 'assets', 'search.js'), 'utf8');
  assert.match(html, /id="medicine-query" name="medicine" type="search"/);
  assert.match(html, /assets\/search\.js\?v=/);
  assert.match(source, /if \(!query\) \{[\s\S]*?showSearchHome\(\);[\s\S]*?history\.replaceState\(\{pillpointSearch: false\}, '', window\.location\.pathname\)/);
  assert.match(source, /medicineInput\.addEventListener\('search', handleMedicineInput\)/);
  assert.match(source, /function showSearchHome\(\) \{[\s\S]*?lastSearch = null;[\s\S]*?resultsSection\.classList\.add\('hidden'\);[\s\S]*?medicineBrowser\.classList\.remove\('hidden'\)/);
});

test('API errors never pass JSON objects or field arrays through as user text', () => {
  const fallback = 'Please try again.';
  assert.equal(SearchState.readableApiError({location: ['Valid latitude and longitude are required.']}, fallback), fallback);
  assert.equal(SearchState.readableApiError({detail: '{"location":["Invalid coordinates"]}'}, fallback), fallback);
  assert.equal(SearchState.readableApiError({detail: 'This pickup code was not found.'}, fallback), 'This pickup code was not found.');
});
