// ECC 200 / GS1 DataMatrix via the locally bundled bwip-js encoder.
// GS1 expects parenthesized application identifiers, not a literal ASCII GS string.
const cache = new Map();
export function dataMatrix(value, gs1 = false) {
  if (!value || /\{[^{}]+\}/.test(value)) throw new Error('Unresolved or empty value');
  const key = JSON.stringify([value, gs1]);
  if (cache.has(key)) return cache.get(key);
  const [matrix] = globalThis.bwipjs.raw({
    bcid: gs1 ? 'gs1datamatrix' : 'datamatrix', text: value,
    // Parse GS1 AIs, check lengths/check digits, and insert FNC1 separators.
    // Never enable dontlint or parsefnc for arbitrary operator input.
  });
  if (!matrix?.pixs || !matrix.pixx || !matrix.pixy) throw new Error('Invalid matrix');
  const result = { width: matrix.pixx, height: matrix.pixy, pixels: matrix.pixs };
  if (cache.size >= 100) cache.clear();
  cache.set(key, result);
  return result;
}
