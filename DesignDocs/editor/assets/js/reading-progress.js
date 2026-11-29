(() => {
  'use strict';
  const root = document.getElementById('doc-content');
  const seed = document.getElementById('reading-seed');
  if (!root || !seed) return;

  let state;
  try { state = JSON.parse(seed.textContent || '{}'); }
  catch (error) { console.error('Could not load reading progress:', error); return; }
  const documentId = document.body.dataset.documentId || '';
  if (documentId !== 'gdd') return;
  const documentVersion = document.body.dataset.documentVersion || '';
  const statusNode = document.getElementById('reading-status');
  const readSet = new Set(state.readChapters || []);
  state.knownChapters ||= [];
  state.baselineBlocks ||= {};
  state.baselineRevisions ||= {};
  let saveQueue = Promise.resolve();

  function normalise(value) {
    return String(value ?? '').toLocaleLowerCase('ru-RU').replace(/[ё]/g, 'е')
      .replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  }

  function hash(value) {
    const input = normalise(value);
    let result = 2166136261;
    for (let i = 0; i < input.length; i += 1) {
      result ^= input.charCodeAt(i);
      result = Math.imul(result, 16777619) >>> 0;
    }
    return result.toString(16).padStart(8, '0');
  }

  function textOf(node) {
    const visible = String(node.innerText || node.textContent || '').trim();
    if (visible) return visible.slice(0, 1200);
    const images = [...(node.querySelectorAll?.('img') || [])].map(item => item.alt || item.title || '').filter(Boolean);
    return images.join(' ').slice(0, 1200);
  }

  function kindOf(node) {
    if (node.tagName === 'H1' || /^H[2-6]$/.test(node.tagName)) return 'heading';
    if (node.tagName === 'P') return 'paragraph';
    if (node.tagName === 'TR') return 'table-row';
    if (node.tagName === 'LI') return 'list-item';
    if (node.tagName === 'BLOCKQUOTE') return 'quote';
    if (node.tagName === 'FIGURE') return 'figure';
    return null;
  }

  function currentSnapshot() {
    const chapters = [];
    let current = null;
    for (const node of root.querySelectorAll('[data-anchor-id]')) {
      if (node.tagName === 'H1') {
        current = { title: String(node.innerText || node.textContent || '').trim(), heading: node, blocks: [] };
        chapters.push(current);
      }
      if (!current) continue;
      const kind = kindOf(node);
      if (!kind) continue;
      if (node.tagName !== 'H1' && node.closest('table') && node.tagName !== 'TR') continue;
      const content = textOf(node);
      if (!content) continue;
      current.blocks.push({ kind, hash: hash(content), node });
    }
    return chapters;
  }

  function removeMarkers(chapter) {
    for (const block of chapter.blocks) {
      const wrapper = block.node.closest('.reviewable-wrap');
      wrapper?.querySelector(':scope > .revision-marker')?.remove();
      wrapper?.classList.remove('revision-edited', 'revision-new');
    }
    const headingWrap = chapter.heading.closest('.reviewable-wrap');
    headingWrap?.querySelector(':scope > .revision-marker')?.remove();
    headingWrap?.classList.remove('revision-edited', 'revision-new');
  }

  function addMarker(node, marker) {
    const wrapper = node.closest('.reviewable-wrap');
    if (!wrapper) return;
    wrapper.querySelector(':scope > .revision-marker')?.remove();
    wrapper.classList.remove('revision-edited', 'revision-new');
    const badge = document.createElement('span');
    badge.className = `revision-marker revision-marker--${marker.toLowerCase()}${node.tagName === 'H1' ? ' revision-marker--chapter' : ''}`;
    badge.textContent = marker;
    badge.title = marker === 'E' ? 'Edited since your last reading' : 'New since your last reading';
    badge.setAttribute('aria-label', badge.title);
    wrapper.append(badge);
    wrapper.classList.add(marker === 'E' ? 'revision-edited' : 'revision-new');
  }

  function compareBlocks(chapter, baseline) {
    const old = Array.isArray(baseline) ? baseline.map((item, index) => ({ ...item, index, matched: false })) : [];
    const current = chapter.blocks.map((item, index) => ({ ...item, index, matched: false }));
    const queues = new Map();
    for (const item of old) {
      const key = `${item.kind}:${item.hash}`;
      if (!queues.has(key)) queues.set(key, []);
      queues.get(key).push(item);
    }
    for (const item of current) {
      const queue = queues.get(`${item.kind}:${item.hash}`);
      const match = queue?.shift();
      if (match) {
        item.matched = true;
        item.baselineIndex = match.index;
        match.matched = true;
      }
    }
    const oldRemaining = old.filter(item => !item.matched);
    const currentRemaining = current.filter(item => !item.matched);
    let previousBaselineIndex = -1;
    let orderChanged = false;
    for (const item of current) {
      if (!item.matched) continue;
      if (item.baselineIndex < previousBaselineIndex) orderChanged = true;
      previousBaselineIndex = item.baselineIndex;
    }
    const usedOld = new Set();
    for (const item of currentRemaining) {
      const candidate = oldRemaining.find(oldItem => !usedOld.has(oldItem) && oldItem.kind === item.kind);
      if (candidate) {
        usedOld.add(candidate);
        addMarker(item.node, 'E');
      } else addMarker(item.node, 'N');
    }
    if (oldRemaining.length > 0 || orderChanged) addMarker(chapter.heading, 'E');
    return oldRemaining.length > 0 || currentRemaining.length > 0 || orderChanged;
  }

  function installChapterToggle(chapter) {
    const wrapper = chapter.heading.closest('.reviewable-wrap');
    if (!wrapper || wrapper.querySelector(':scope > .chapter-read-control')) return;
    const label = document.createElement('label');
    label.className = 'chapter-read-control';
    label.title = `Mark “${chapter.title}” as read`;
    const input = document.createElement('input');
    input.type = 'checkbox';
    input.checked = readSet.has(chapter.title);
    input.setAttribute('aria-label', `Read: ${chapter.title}`);
    const caption = document.createElement('span');
    caption.textContent = '✓';
    label.append(input, caption);
    wrapper.append(label);
    input.addEventListener('change', () => {
      if (input.checked) {
        const current = currentSnapshot().find(item => item.title === chapter.title);
        if (current) {
          state.baselineBlocks[chapter.title] = current.blocks.map(({ kind, hash }) => ({ kind, hash }));
          state.baselineRevisions[chapter.title] = documentVersion;
          if (!state.knownChapters.includes(chapter.title)) state.knownChapters.push(chapter.title);
          readSet.add(chapter.title);
        }
      } else readSet.delete(chapter.title);
      state.readChapters = [...readSet];
      saveState();
      applyMarkers();
    });
  }

  function saveState() {
    state.format = 'designdocs-reading-progress';
    state.schemaVersion = 1;
    state.projectId = document.body.dataset.projectId;
    state.documentId = documentId;
    state.documentVersion = documentVersion;
    state.readChapters = [...readSet];
    saveQueue = saveQueue.then(async () => {
      if (statusNode) statusNode.textContent = 'Saving reading progress…';
      const response = await fetch('/api/reading-progress', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(state),
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);
      if (statusNode) statusNode.textContent = `Reading progress saved · ${result.path}`;
    }).catch(error => {
      if (statusNode) statusNode.textContent = `Could not save reading progress: ${error.message}`;
      console.error(error);
    });
    return saveQueue;
  }

  function applyMarkers() {
    const chapters = currentSnapshot();
    let stateChanged = false;
    const currentTitles = new Set(chapters.map(chapter => chapter.title));
    for (const title of [...readSet]) {
      if (!currentTitles.has(title)) {
        readSet.delete(title);
        stateChanged = true;
      }
    }
    for (const chapter of chapters) {
      removeMarkers(chapter);
      const known = state.knownChapters.includes(chapter.title);
      if (!known) {
        addMarker(chapter.heading, 'N');
        for (const block of chapter.blocks) if (block.node !== chapter.heading) addMarker(block.node, 'N');
      }
      const baseline = state.baselineBlocks[chapter.title];
      let changed = false;
      if (Array.isArray(baseline)) changed = compareBlocks(chapter, baseline);
      if (changed && readSet.has(chapter.title)) {
        readSet.delete(chapter.title);
        state.readChapters = [...readSet];
        stateChanged = true;
        const checkbox = chapter.heading.closest('.reviewable-wrap')?.querySelector('.chapter-read-control input');
        if (checkbox) checkbox.checked = false;
      }
      installChapterToggle(chapter);
    }
    if (stateChanged) saveState();
    if (statusNode && !statusNode.textContent.includes('Could not save')) {
      const unread = chapters.filter(item => !readSet.has(item.title)).length;
      statusNode.textContent = `Reading progress · ${readSet.size}/${chapters.length} chapters read · ${unread} unread`;
    }
  }

  applyMarkers();
  if (state.documentVersion !== documentVersion || !state.knownChapters.length) {
    state.documentVersion = documentVersion;
    saveState();
  }
})();
