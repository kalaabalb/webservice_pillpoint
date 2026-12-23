const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const root = path.join(__dirname, '..');
const i18nLines = fs.readFileSync(path.join(root, 'assets/i18n.js'), 'utf8').split('\n');
const dictionaries = {};
for (const lang of ['en', 'am']) {
  const line = i18nLines.find(value => value.startsWith(`    ${lang}: `));
  assert.ok(line, `missing ${lang} dictionary`);
  dictionaries[lang] = JSON.parse(line.slice(8).replace(/,$/, ''));
}

test('all HTML labels, placeholders and accessibility labels have both translations', () => {
  const pages = ['index.html', 'login.html', 'dashboard.html'];
  for (const page of pages) {
    const html = fs.readFileSync(path.join(root, page), 'utf8');
    const keys = [...html.matchAll(/data-i18n(?:-placeholder|-aria)?="([^"]+)"/g)].map(match => match[1]);
    for (const key of keys) {
      assert.ok(dictionaries.en[key], `${page} is missing English ${key}`);
      assert.ok(dictionaries.am[key], `${page} is missing Amharic ${key}`);
    }
  }
});

test('dynamic messages referenced by client scripts have both translations', () => {
  const scripts = ['assets/search.js', 'assets/dashboard.js', 'assets/login.js'];
  const keys = new Set(['dashboard.status.pending', 'dashboard.status.confirmed', 'dashboard.status.rejected', 'dashboard.status.completed', 'dashboard.status.expired']);
  for (const script of scripts) {
    const source = fs.readFileSync(path.join(root, script), 'utf8');
    for (const match of source.matchAll(/\bt\('([^']+)'/g)) keys.add(match[1]);
  }
  for (const key of keys) {
    assert.ok(dictionaries.en[key], `${key} is missing English copy`);
    assert.ok(dictionaries.am[key], `${key} is missing Amharic copy`);
    assert.notEqual(dictionaries.en[key], dictionaries.am[key], `${key} has no Amharic translation`);
  }
});
