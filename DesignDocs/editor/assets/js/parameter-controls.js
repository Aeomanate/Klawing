(() => {
  'use strict';

  const projectId = document.body.dataset.projectId || 'project';
  const documentId = document.body.dataset.documentId || 'document';
  const storageKey = 'design-docs-parameter-preview:' + projectId + ':' + documentId;

  function number(value) {
    const match = String(value ?? '').trim().match(/^-?\d+(?:[.,]\d+)?/);
    return match ? Number(match[0].replace(',', '.')) : NaN;
  }

  function bounds(value) {
    const source = String(value ?? '').trim();
    let parts = null;
    if (source.includes(';')) {
      parts = source.replace(/[\[\]()]/g, '').split(';').map(item => item.trim());
    } else {
      const match = source.match(/^(-?\d+(?:[.,]\d+)?)\s*[–—-]\s*(-?\d+(?:[.,]\d+)?)$/);
      if (match) parts = [match[1], match[2]];
    }
    if (!parts || parts.length !== 2) return null;
    let min = number(parts[0]);
    let max = number(parts[1]);
    if (!Number.isFinite(min) || !Number.isFinite(max) || max <= min) return null;
    const step = Math.pow(10, -Math.min(3, Math.max(
      (String(parts[0]).split(/[.,]/)[1] || '').length,
      (String(parts[1]).split(/[.,]/)[1] || '').length,
      2
    )));
    if (source.startsWith('(')) min += step;
    if (source.endsWith(')')) max -= step;
    if (max <= min) return null;
    return { min, max, step };
  }

  function format(value, precision) {
    return Number(value).toFixed(precision).replace(/\.?(0+)$/, '');
  }

  function loadValues() {
    try {
      const parsed = JSON.parse(localStorage.getItem(storageKey) || '{}');
      return parsed && typeof parsed === 'object' ? parsed : {};
    } catch { return {}; }
  }

  const saved = loadValues();
  const tables = document.querySelectorAll('#doc-content table.table-parameters');
  for (const table of tables) {
    const rows = [...table.querySelectorAll('tr')].slice(1);
    const entries = [];
    rows.forEach((row, index) => {
      const cells = [...row.querySelectorAll(':scope > th, :scope > td')];
      if (cells.length !== 9) return;
      const label = cells[0].textContent.trim();
      const key = cells[1].textContent.trim().replace(/\s+/g, '');
      const unit = cells[2].textContent.trim();
      const initial = number(cells[3].textContent);
      const range = bounds(cells[4].textContent);
      if (!key || !Number.isFinite(initial) || !range || initial < range.min || initial > range.max) return;
      const precision = Math.min(3, Math.max(
        (String(cells[3].textContent).match(/\.(\d+)/)?.[1] || '').length,
        (String(range.step).split('.')[1] || '').length
      ));
      const id = key || String(index);
      const remembered = Number(saved[id]);
      const value = Number.isFinite(remembered) && remembered >= range.min && remembered <= range.max
        ? remembered : initial;
      entries.push({ row, label, key, unit, initial, range, precision, id, value });
    });
    if (!entries.length) continue;

    const panel = document.createElement('section');
    panel.className = 'parameter-controls';
    panel.setAttribute('aria-label', 'Interactive parameter preview');
    const heading = document.createElement('div');
    heading.className = 'parameter-controls-heading';
    const title = document.createElement('strong');
    title.textContent = 'Interactive tuning preview';
    const note = document.createElement('span');
    note.textContent = 'Local preview only · does not change the project configuration or server';
    heading.append(title, note);
    const list = document.createElement('div');
    list.className = 'parameter-controls-list';

    for (const entry of entries) {
      const item = document.createElement('label');
      item.className = 'parameter-control';
      const top = document.createElement('span');
      top.className = 'parameter-control-label';
      const name = document.createElement('strong');
      name.textContent = entry.label;
      const output = document.createElement('output');
      output.textContent = format(entry.value, entry.precision) + (entry.unit ? ' ' + entry.unit : '');
      top.append(name, output);
      const input = document.createElement('input');
      input.type = 'range';
      input.min = String(entry.range.min);
      input.max = String(entry.range.max);
      input.step = String(entry.range.step);
      input.value = String(entry.value);
      input.setAttribute('aria-label', entry.label + ' (' + entry.key + ')');
      input.title = 'Preview only. The value is not sent to the game server.';
      input.addEventListener('input', () => {
        const value = Number(input.value);
        output.textContent = format(value, entry.precision) + (entry.unit ? ' ' + entry.unit : '');
        entry.row.dataset.previewValue = String(value);
        saved[entry.id] = value;
        try { localStorage.setItem(storageKey, JSON.stringify(saved)); } catch { /* optional browser preference */ }
      });
      entry.row.dataset.previewValue = String(entry.value);
      item.append(top, input);
      list.append(item);
    }

    const reset = document.createElement('button');
    reset.type = 'button';
    reset.className = 'parameter-controls-reset';
    reset.textContent = 'Reset previews';
    reset.addEventListener('click', () => {
      for (const entry of entries) {
        const input = list.querySelector('input[aria-label="' + CSS.escape(entry.label + ' (' + entry.key + ')') + '"]');
        if (!input) continue;
        input.value = String(entry.initial);
        input.dispatchEvent(new Event('input', { bubbles: true }));
        delete saved[entry.id];
      }
      try { localStorage.setItem(storageKey, JSON.stringify(saved)); } catch { /* optional browser preference */ }
    });
    panel.append(heading, list, reset);
    const wrapper = table.closest('.table-reviewable-wrap');
    (wrapper || table.parentElement).append(panel);
  }
})();
