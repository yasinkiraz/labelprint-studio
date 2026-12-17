// Real exported function bodies, isolated from browser UI imports.
// Run: node tests/test_date_formats.cjs
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = fs.readFileSync(require('node:path').join(__dirname, '../web/js/util.js'), 'utf8');
const body = source.slice(source.indexOf('export function isoWeek('), source.indexOf('/** "2026-10-26'));
const ctx = { localDigits: (s) => s };
vm.createContext(ctx);
vm.runInContext(body.replaceAll('export function ', 'function '), ctx);
const examples = [
  [2027, 1, 1, '2026-53', '53/26'],
  [2027, 1, 4, '2027-01', '01/27'],
  [2024, 12, 30, '2025-01', '01/25'],
  [2021, 1, 3, '2020-53', '53/20'],
  [2021, 1, 4, '2021-01', '01/21'],
  [2020, 12, 31, '2020-53', '53/20'],
];
for (const tz of ['UTC', 'Europe/Istanbul', 'America/New_York', 'Pacific/Auckland']) {
  process.env.TZ = tz;
  for (const [y, m, d, full, short] of examples) {
    const date = new Date(y, m - 1, d, 0, 30);
    assert.equal(ctx.formatDate(date, {format: 'YYYY-ww'}), full, tz);
    assert.equal(ctx.formatDate(date, {format: 'ww/YY'}), short, tz);
  }
  const date = new Date(2027, 0, 1);
  assert.equal(ctx.formatDate(date, {format: 'ddmmyyyy'}), '01012027');
  assert.equal(ctx.formatDate(date, {format: 'ddmmyy'}), '010127');
  assert.equal(ctx.formatDate(date, {format: 'yyyymmdd'}), '20270101');
  assert.equal(ctx.formatDate(date, {format: 'dd.mm.yyyy'}), '01.01.2027');
  assert.equal(ctx.formatDate(date, {format: 'yyyy/ww/YYYY'}), '2027/53/2026');
}
console.log('Compact dates and ISO week/year tests passed in four time zones');
