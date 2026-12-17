// Experimental editable recovery using decoded codes and local OCR, not native layout conversion.
import { h, api, dialog, toast } from './util.js';
import { t } from './i18n.js';

export async function prepareBtw(filename, data) {
  const report = await api('/api/btw/inspect', { filename, data });
  if (report.templates !== 1) throw new Error(t('err.btw.templates'));
  const select = h('select', { class: 'inp', 'aria-label': t('btw.preview') },
    ...report.previews.map((p) => h('option', { value: p.index }, `${p.index + 1}: ${p.w} × ${p.h} px`)));
  const canvas = h('canvas', { style: { maxWidth: '100%', height: 'auto', display: 'block', touchAction: 'none', cursor: 'crosshair' } });
  const result = h('canvas', { style: { maxWidth: '100%', maxHeight: '240px', objectFit: 'contain', border: '1px solid #999' } });
  const status = h('p', { role: 'status', class: 'muted' });
  const confirmed = h('input', { type: 'checkbox' });
  const width = h('input', { class: 'inp', type: 'number', min: 1, max: 2000, step: 0.1, value: report.page?.w || 100 });
  const height = h('input', { class: 'inp', type: 'number', min: 1, max: 2000, step: 0.1, value: report.page?.h || 50 });
  const cropInputs = Array.from({ length: 4 }, () => h('input', { class: 'inp', type: 'number', min: 0, step: 1 }));
  const labels = ['X (px)', 'Y (px)', t('btw.cropWidth'), t('btw.cropHeight')];
  let image = null, ready = false, selection = null, anchor = null, request = 0;
  function invalidate() { confirmed.checked = false; }
  function box() { return cropInputs.map((input) => Number(input.value)); }
  function validBox() {
    const [x, y, w, hh] = box();
    return image && box().every(Number.isInteger) && x >= 0 && y >= 0 && w > 0 && hh > 0
      && x + w <= image.naturalWidth && y + hh <= image.naturalHeight;
  }
  function redraw() {
    if (!ready || !image) return;
    const g = canvas.getContext('2d');
    g.clearRect(0, 0, canvas.width, canvas.height);
    g.drawImage(image, 0, 0, canvas.width, canvas.height);
    if (!validBox()) { result.width = result.height = 1; status.textContent = t('err.btw.crop'); return; }
    const [x, y, w, hh] = box();
    const sx = canvas.width / image.naturalWidth, sy = canvas.height / image.naturalHeight;
    g.strokeStyle = '#e00070'; g.lineWidth = 2;
    g.strokeRect(x * sx, y * sy, w * sx, hh * sy);
    // Bound the output canvas regardless of source dimensions.
    const wm = Number(width.value), hm = Number(height.value);
    const ratio = wm > 0 && hm > 0 ? wm / hm : w / hh;
    result.width = Math.max(1, Math.round(Math.min(700, 400 * ratio)));
    result.height = Math.max(1, Math.round(Math.min(400, 700 / ratio)));
    result.getContext('2d').drawImage(image, x, y, w, hh, 0, 0, result.width, result.height);
    const dpi = Math.floor(Math.min(w * 25.4 / wm, hh * 25.4 / hm));
    status.textContent = `${t('btw.resolution', { dpi: Number.isFinite(dpi) ? dpi : 0 })} ${t('btw.resolutionWarning')} ${Math.abs((w / hh) / ratio - 1) > 0.03 ? t('btw.aspectWarning') : ''}`;
  }
  function setBox(values) {
    cropInputs.forEach((input, i) => { input.value = values[i]; });
    invalidate(); redraw();
  }
  async function load() {
    const id = ++request; ready = false; image = null; anchor = null; invalidate();
    canvas.width = canvas.height = result.width = result.height = 1;
    status.textContent = t('common.loading');
    try {
      const next = new Image(); next.src = report.previews[Number(select.value)].src;
      await next.decode();
      if (id !== request) return;
      image = next;
      const scale = Math.min(1, 700 / image.naturalWidth, 500 / image.naturalHeight);
      canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
      ready = true; setBox([0, 0, image.naturalWidth, image.naturalHeight]);
    } catch (error) { if (id === request) status.textContent = t('btw.decodeFailed'); }
  }
  select.onchange = load;
  for (const input of [...cropInputs, width, height]) input.oninput = () => { invalidate(); redraw(); };
  function point(event) {
    const r = canvas.getBoundingClientRect();
    return [Math.max(0, Math.min(image.naturalWidth, Math.round((event.clientX - r.left) / r.width * image.naturalWidth))),
      Math.max(0, Math.min(image.naturalHeight, Math.round((event.clientY - r.top) / r.height * image.naturalHeight)))];
  }
  canvas.onpointerdown = (event) => {
    if (!ready || event.button !== 0) return;
    event.preventDefault(); anchor = point(event); selection = anchor;
    canvas.setPointerCapture(event.pointerId);
  };
  canvas.onpointermove = (event) => {
    if (!anchor || !ready) return;
    selection = point(event);
    setBox([Math.min(anchor[0], selection[0]), Math.min(anchor[1], selection[1]),
      Math.abs(anchor[0] - selection[0]), Math.abs(anchor[1] - selection[1])]);
  };
  canvas.onpointerup = canvas.onpointercancel = () => { anchor = null; selection = null; };
  const reset = h('button', { class: 'btn', onclick: () => { if (image) setBox([0, 0, image.naturalWidth, image.naturalHeight]); } }, t('btw.reset'));
  const value = await dialog({
    title: t('btw.title'), wide: true,
    body: h('div', { class: 'no-enter' },
      h('p', {}, filename), h('p', { class: 'btw-warning', role: 'note' }, t('btw.warning')),
      h('p', { class: 'muted' }, report.application),
      h('label', { class: 'field' }, t('btw.preview'), select),
      h('p', {}, t('btw.cropHelp')), canvas,
      h('div', { class: 'prow' }, ...cropInputs.map((input, i) => h('label', { class: 'field' }, labels[i], input))), reset,
      h('div', { class: 'prow' }, h('label', { class: 'field' }, t('doc.widthMm'), width),
        h('label', { class: 'field' }, t('doc.heightMm'), height)),
      h('p', {}, t('btw.result')), result, status,
      h('label', { class: 'check' }, confirmed, h('span', {}, t('btw.confirm')))),
    buttons: [
      { label: t('btw.convert'), primary: true, value: () => ({ mode: 'editable-recovery', confirmed: true,
        preview: Number(select.value), crop: box(), page: { w: Number(width.value), h: Number(height.value) } }),
        validate: () => {
          if (!ready || !validBox() || !confirmed.checked || ![width, height].every((v) => v.value && v.checkValidity())) {
            toast(t('btw.confirmRequired'), 'warn'); return false;
          }
          return true;
        } },
      { label: t('common.cancel'), value: null },
    ], onOpen: load,
  });
  ++request; // Do not update detached canvases if a decode finishes after cancellation.
  return value;
}

export async function reviewRecovered(label) {
  const info = label.meta?.btw || {};
  const summary = h('p', {}, t('btw.recoveredCounts', { texts: info.textObjects || 0,
    codes: info.barcodeObjects || 0, issues: info.unresolved?.length || 0 }));
  // Actual editable render, not the original image masquerading as a conversion.
  const { thumbnail } = await import('./render.js');
  const rendered = await thumbnail(label, 600);
  return dialog({ title: t('btw.reviewTitle'), wide: true,
    body: h('div', {}, h('p', { class: 'btw-warning' }, t('btw.warning')), summary,
      h('p', {}, t('btw.recoveredPreview')),
      rendered ? h('img', { src: rendered, style: { maxWidth: '100%', maxHeight: '300px' } }) : h('p', {}, t('btw.decodeFailed')),
      h('details', {}, h('summary', {}, t('btw.sourceReference')),
        h('img', { src: info.referencePreview, style: { maxWidth: '100%', maxHeight: '300px' } })),
      h('ul', {}, ...(info.unresolved || []).map((issue) => h('li', {}, `${issue.format || issue.kind}: ${issue.reason}`)))),
    buttons: [{ label: t('btw.saveDraft'), value: true, primary: true }, { label: t('common.cancel'), value: false }],
  });
}
