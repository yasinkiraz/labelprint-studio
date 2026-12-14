// Run with: node tests/test_datamatrix.cjs (no npm install required).
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
// Load the exact browser distribution, not the Node package.
const context = { console, atob, btoa };
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(root, 'web/vendor/bwip-js-min.js'), 'utf8'), context);
assert.equal(typeof context.bwipjs.raw, 'function');
globalThis.bwipjs = { raw(options) {
  context.optionsJSON = JSON.stringify(options);
  return vm.runInContext('bwipjs.raw(JSON.parse(optionsJSON))', context);
} };
(async () => {
  const source = fs.readFileSync(path.join(root, 'web/js/datamatrix.js'), 'utf8');
  const { dataMatrix } = await import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'));
  const normal = dataMatrix('ABC123');
  assert.equal(normal.pixels.length, normal.width * normal.height);
  // ECC 200 solid left/bottom finder borders.
  for (let y = 0; y < normal.height; y++) assert.equal(normal.pixels[y * normal.width], 1);
  for (let x = 0; x < normal.width; x++) assert.equal(normal.pixels[(normal.height - 1) * normal.width + x], 1);
  const text = '(01)09506000134352(17)270101(10)LOT123(21)SER001';
  const gs1 = dataMatrix(text, true);
  assert(gs1.width > 0);
  assert.notDeepEqual(Array.from(gs1.pixels), Array.from(dataMatrix(text).pixels));
  assert.strictEqual(dataMatrix(text, true), gs1);
  for (const value of ['', '{urun_kodu}', '{{lot_no}}']) assert.throws(() => dataMatrix(value));
  for (const value of ['ABC123', '(01)123', '(01)09506000134353', '(17)271332', '(99)']) {
    assert.throws(() => dataMatrix(value, true), value);
  }
  // Print fixtures for optional independent decoding.
  if (process.argv.includes('--fixtures')) {
    console.log(JSON.stringify([{...normal, pixels: Array.from(normal.pixels)}, {...gs1, pixels: Array.from(gs1.pixels)}]));
  } else console.log('Data Matrix and GS1 encoder tests passed');
})().catch((error) => { console.error(error); process.exitCode = 1; });
