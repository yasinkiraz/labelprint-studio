import { rasterize, toMono, monoToBase64 } from './render.js';
const $ = (id) => document.getElementById(id);
let doc = null, dpi = 203;
async function api(path, body) {
  const response = await fetch(path, {method: body ? 'POST' : 'GET', headers: {'Content-Type': 'application/json', Authorization: `Bearer ${$('token').value}`}, ...(body ? {body: JSON.stringify(body)} : {})});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'İstek başarısız');
  return data;
}
function action(id, fn) {
  $(id).onclick = async () => {
    $(id).disabled = true;
    try { await fn(); } catch (e) { $('status').textContent = e.message; }
    finally { $(id).disabled = false; }
  };
}
action('connect', async () => {
  const tree = await api('/api/library/tree');
  $('template').length = 1;
  function walk(node) {
    for (const file of node.files) $('template').add(new Option(file.path, file.path));
    node.folders.forEach(walk);
  }
  walk(tree); $('status').textContent = 'Şablon seçin.';
});
$('template').onchange = async () => {
  doc = null; $('fields').replaceChildren(); $('preview').replaceChildren();
  try {
    const data = await api('/api/enterprise/template?path=' + encodeURIComponent($('template').value));
    doc = data.label; dpi = data.dpi;
    // Existing templates use {name}; also accept the enterprise guide's {{name}}.
    const names = new Set([...JSON.stringify(doc.elements).matchAll(/\{\{?([^{}\n]{1,40})\}?\}/g)].map((m) => m[1].trim()));
    for (const name of names) {
      const label = document.createElement('label'); label.textContent = name;
      const input = document.createElement('input'); input.dataset.field = name; label.append(input); $('fields').append(label);
    }
    $('status').textContent = `Hedef yazıcı: ${data.printer}`;
  } catch (e) { $('status').textContent = e.message; }
};
action('fetch', async () => {
  const {values} = await api('/api/erp/fetch?work_order=' + encodeURIComponent($('order').value));
  document.querySelectorAll('[data-field]').forEach((input) => { input.value = values[input.dataset.field] ?? ''; });
  $('status').textContent = 'ERP verileri yüklendi. Alanları kontrol edin.';
});
action('print', async () => {
  if (!doc) throw new Error('Şablon seçin.');
  const copies = Number($('copies').value);
  if (!Number.isInteger(copies) || copies < 1 || copies > 10000) throw new Error('Adet 1–10000 olmalı.');
  const values = Object.fromEntries([...document.querySelectorAll('[data-field]')].map((i) => [i.dataset.field, i.value]));
  const normalized = JSON.parse(JSON.stringify(doc).replace(/\{\{([^{}\n]{1,40})\}\}/g, '{$1}'));
  const canvas = await rasterize(normalized, {dpi, values});
  if (canvas.errors?.length) throw new Error('Etiket oluşturulamadı: ' + canvas.errors.join(', '));
  $('preview').replaceChildren(canvas);
  const mono = toMono(canvas);
  $('status').textContent = 'Gönderiliyor…';
  await api('/api/enterprise/print', {path: $('template').value, pages: [{w: mono.w, h: mono.h, bits: monoToBase64(mono), copies}]});
  $('status').textContent = 'Yazıcıya gönderildi. Fiziksel çıktıyı kontrol edin.';
});
