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
  state.chapterUpdatedAt ||= {};
  let persistedState = structuredClone(state);
  let lastObservedState = structuredClone(state);
  state.knownChapters ||= [];
  state.baselineBlocks ||= {};
  state.baselineRevisions ||= {};
  state.readParagraphs ||= {};
  state.readBlocks ||= {};
  let saveQueue = Promise.resolve();
  const emergencyKey = 'design-docs-reading:' + state.projectId + ':' + documentId;

  function normalise(value) {
    return String(value ?? '').normalize('NFC').replace(/\s+/gu, ' ').trim();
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

  function paragraphKeysFromHashes(hashes) {
    const occurrences = new Map();
    return hashes.map(digest => {
      const occurrence = (occurrences.get(digest) || 0) + 1;
      occurrences.set(digest, occurrence);
      return digest + ':' + occurrence;
    });
  }

  function paragraphKeys(chapter) {
    return paragraphKeysFromHashes(
      chapter.blocks.filter(item => item.kind === 'paragraph').map(item => item.hash)
    );
  }

  function textOf(node) {
    const visible = String(node.innerText || node.textContent || '').trim();
    const media = [...(node.querySelectorAll?.('img') || [])]
      .map(item => [item.getAttribute('src') || '', item.alt || '', item.title || ''].join(' '))
      .filter(value => value.trim());
    return [visible, ...media].filter(Boolean).join(' ').trim();
  }

  function kindOf(node) {
    if (node.tagName === 'H1' || /^H[2-6]$/.test(node.tagName)) return 'heading';
    if (node.tagName === 'P') return 'paragraph';
    if (node.tagName === 'PRE') return 'code';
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
    for (const chapter of chapters) {
      const keys = paragraphKeys(chapter);
      let paragraphIndex = 0;
      const rowOccurrences = new Map();
      for (const block of chapter.blocks) {
        if (block.kind === 'paragraph') {
          block.paragraphIndex = paragraphIndex;
          block.paragraphKey = keys[paragraphIndex];
          paragraphIndex += 1;
        } else if (block.kind === 'table-row') {
          const occurrence = (rowOccurrences.get(block.hash) || 0) + 1;
          rowOccurrences.set(block.hash, occurrence);
          block.blockKey = block.hash + ':' + occurrence;
        }
      }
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
    badge.className = 'revision-marker revision-marker--' + marker.toLowerCase() +
      (node.tagName === 'H1' ? ' revision-marker--chapter' : '');
    badge.textContent = marker;
    badge.title = marker === 'E' ? 'Edited since your last reading' : 'New since your last reading';
    badge.setAttribute('aria-label', badge.title);
    wrapper.append(badge);
    wrapper.classList.add(marker === 'E' ? 'revision-edited' : 'revision-new');
  }

  function sameChapterContent(baseline, chapter, oldTitle) {
    const oldNonParagraph = (Array.isArray(baseline) ? baseline : [])
      .filter((item, index) => !(index === 0 && item.kind === 'heading') && item.kind !== 'paragraph')
      .map(item => item.kind + ':' + item.hash);
    const nonParagraphCounts = new Map();
    oldNonParagraph.forEach(key => nonParagraphCounts.set(key, (nonParagraphCounts.get(key) || 0) + 1));
    for (const item of chapter.blocks) {
      if (item.node === chapter.heading || item.kind === 'paragraph') continue;
      const key = item.kind + ':' + item.hash;
      const count = nonParagraphCounts.get(key) || 0;
      if (!count) return false;
      nonParagraphCounts.set(key, count - 1);
    }

    const oldParagraphCounts = new Map();
    (Array.isArray(baseline) ? baseline : [])
      .filter(item => item.kind === 'paragraph')
      .forEach(item => oldParagraphCounts.set(item.hash, (oldParagraphCounts.get(item.hash) || 0) + 1));
    const confirmed = new Set(state.readParagraphs[oldTitle] || []);
    const keys = paragraphKeys(chapter);
    const paragraphs = chapter.blocks.filter(item => item.kind === 'paragraph');
    for (let index = 0; index < paragraphs.length; index += 1) {
      if (confirmed.has(keys[index])) continue;
      const count = oldParagraphCounts.get(paragraphs[index].hash) || 0;
      if (!count) return false;
      oldParagraphCounts.set(paragraphs[index].hash, count - 1);
    }
    return true;
  }

  function migrateRenamedReadChapters(chapters) {
    const currentTitles = new Set(chapters.map(chapter => chapter.title));
    let changed = false;
    for (const oldTitle of [...state.knownChapters]) {
      if (currentTitles.has(oldTitle)) continue;
      const baseline = state.baselineBlocks[oldTitle];
      if (!Array.isArray(baseline)) continue;
      const candidates = chapters.filter(chapter =>
        !state.knownChapters.includes(chapter.title) && sameChapterContent(baseline, chapter, oldTitle)
      );
      if (candidates.length !== 1) continue;

      const chapter = candidates[0];
      state.baselineBlocks[chapter.title] = chapter.blocks.map((item, index) =>
        index === 0 && item.kind === 'heading'
          ? { kind: 'heading', hash: hash(chapter.title) }
          : { kind: item.kind, hash: item.hash }
      );
      delete state.baselineBlocks[oldTitle];
      if (Object.prototype.hasOwnProperty.call(state.baselineRevisions, oldTitle)) {
        state.baselineRevisions[chapter.title] = state.baselineRevisions[oldTitle];
        delete state.baselineRevisions[oldTitle];
      }
      if (Object.prototype.hasOwnProperty.call(state.readParagraphs, oldTitle)) {
        state.readParagraphs[chapter.title] = state.readParagraphs[oldTitle];
        delete state.readParagraphs[oldTitle];
      }
      if (Object.prototype.hasOwnProperty.call(state.readBlocks, oldTitle)) {
        state.readBlocks[chapter.title] = state.readBlocks[oldTitle];
        delete state.readBlocks[oldTitle];
      }
      const knownIndex = state.knownChapters.indexOf(oldTitle);
      if (knownIndex >= 0) state.knownChapters[knownIndex] = chapter.title;
      if (readSet.delete(oldTitle)) readSet.add(chapter.title);
      changed = true;
    }
    if (changed) state.readChapters = [...readSet];
    return changed;
  }

  function compareBlocks(chapter, baseline) {
    const old = Array.isArray(baseline) ? baseline.map(item => ({ ...item, matched: false })) : [];
    const current = chapter.blocks.map(item => ({ ...item, matched: false }));
    const queues = new Map();
    for (const item of old) {
      const key = item.kind + ':' + item.hash;
      if (!queues.has(key)) queues.set(key, []);
      queues.get(key).push(item);
    }
    for (const item of current) {
      const queue = queues.get(item.kind + ':' + item.hash);
      const match = queue?.shift();
      if (match) {
        item.matched = true;
        match.matched = true;
      }
    }

    // A paragraph explicitly marked read is confirmed even when its text differs
    // from the original chapter baseline. Consume one old paragraph occurrence too.
    const confirmed = new Set(state.readParagraphs[chapter.title] || []);
    for (const item of current) {
      if (item.kind !== 'paragraph' || item.matched || !confirmed.has(item.paragraphKey)) continue;
      item.matched = true;
      const previous = old.find(candidate => !candidate.matched && candidate.kind === 'paragraph');
      if (previous) previous.matched = true;
    }

    const oldRemaining = old.filter(item => !item.matched);
    const currentRemaining = current.filter(item => !item.matched);
    const usedOld = new Set();
    for (const item of currentRemaining) {
      const candidate = oldRemaining.find(oldItem => !usedOld.has(oldItem) && oldItem.kind === item.kind);
      if (candidate) {
        usedOld.add(candidate);
        addMarker(item.node, 'E');
      } else addMarker(item.node, 'N');
    }
    // Deletions and reordering of unchanged blocks do not invalidate read progress.
    return currentRemaining.length > 0;
  }

  function progressBlocks(chapter) {
    return chapter.blocks.filter(item => item.kind === 'paragraph' || item.kind === 'table-row');
  }

  function isReadThrough(chapter, targetBlock) {
    const blocks = progressBlocks(chapter);
    const targetIndex = blocks.indexOf(targetBlock);
    if (targetIndex < 0) return false;
    const paragraphs = new Set(state.readParagraphs[chapter.title] || []);
    const rows = new Set(state.readBlocks[chapter.title] || []);
    return blocks.slice(0, targetIndex + 1).every(item =>
      item.kind === 'paragraph' ? paragraphs.has(item.paragraphKey) : rows.has(item.blockKey)
    );
  }

  function prefixReadCount(chapter) {
    const blocks = progressBlocks(chapter);
    const paragraphs = new Set(state.readParagraphs[chapter.title] || []);
    const rows = new Set(state.readBlocks[chapter.title] || []);
    let count = 0;
    for (const item of blocks) {
      const confirmed = item.kind === 'paragraph'
        ? paragraphs.has(item.paragraphKey)
        : rows.has(item.blockKey);
      if (!confirmed) break;
      if (item.kind === 'paragraph') count += 1;
    }
    return count;
  }

  function setReadThrough(chapter, targetBlock, checked) {
    const blocks = progressBlocks(chapter);
    const targetIndex = blocks.indexOf(targetBlock);
    if (targetIndex < 0) return;
    if (checked && !Array.isArray(state.baselineBlocks[chapter.title])) {
      state.baselineBlocks[chapter.title] = chapter.blocks.map(({ kind, hash }) => ({ kind, hash }));
      state.baselineRevisions[chapter.title] = documentVersion;
    }
    const paragraphs = new Set(state.readParagraphs[chapter.title] || []);
    const rows = new Set(state.readBlocks[chapter.title] || []);
    const affected = checked ? blocks.slice(0, targetIndex + 1) : blocks.slice(targetIndex);
    for (const item of affected) {
      const values = item.kind === 'paragraph' ? paragraphs : rows;
      const key = item.kind === 'paragraph' ? item.paragraphKey : item.blockKey;
      if (checked) values.add(key);
      else values.delete(key);
    }
    state.readParagraphs[chapter.title] = [...paragraphs];
    state.readBlocks[chapter.title] = [...rows];
    if (!state.knownChapters.includes(chapter.title)) state.knownChapters.push(chapter.title);
  }

  function markReadThroughAnchor(anchorId) {
    if (!anchorId) return;
    const chapters = currentSnapshot();
    const chapter = chapters.find(item => item.blocks.some(block => block.node.dataset.anchorId === anchorId));
    if (!chapter) return;
    const targetIndex = chapter.blocks.findIndex(block => block.node.dataset.anchorId === anchorId);
    const targetBlock = progressBlocks(chapter)
      .filter(block => chapter.blocks.indexOf(block) <= targetIndex)
      .at(-1);
    if (!targetBlock) return;
    setReadThrough(chapter, targetBlock, true);
    const paragraphs = new Set(state.readParagraphs[chapter.title] || []);
    const rows = new Set(state.readBlocks[chapter.title] || []);
    if (progressBlocks(chapter).every(item => item.kind === "paragraph"
      ? paragraphs.has(item.paragraphKey)
      : rows.has(item.blockKey))) readSet.add(chapter.title);
    else readSet.delete(chapter.title);
    state.readChapters = [...readSet];
    if (!applyMarkers()) saveState();
  }

  window.addEventListener("design-docs-review-commented", event => {
    markReadThroughAnchor(event.detail?.anchorId);
  });

  function installChapterToggle(chapter) {
    const wrapper = chapter.heading.closest('.reviewable-wrap');
    if (!wrapper) return;
    let label = wrapper.querySelector(':scope > .chapter-read-control');
    if (!label) {
      label = document.createElement('label');
      label.className = 'chapter-read-control';
      const input = document.createElement('input');
      input.type = 'checkbox';
      const caption = document.createElement('span');
      caption.textContent = '✓';
      label.append(input, caption);
      wrapper.append(label);
      input.addEventListener('change', () => {
        const current = currentSnapshot().find(item => item.title === chapter.title);
        if (!current) return;
        if (input.checked) {
          state.baselineBlocks[chapter.title] = current.blocks.map(({ kind, hash }) => ({ kind, hash }));
          state.baselineRevisions[chapter.title] = documentVersion;
          state.readParagraphs[chapter.title] = paragraphKeys(current);
          state.readBlocks[chapter.title] = current.blocks.filter(item => item.kind === 'table-row').map(item => item.blockKey);
          readSet.add(chapter.title);
        } else {
          readSet.delete(chapter.title);
          state.readParagraphs[chapter.title] = [];
          state.readBlocks[chapter.title] = [];
        }
        if (!state.knownChapters.includes(chapter.title)) state.knownChapters.push(chapter.title);
        state.readChapters = [...readSet];
        if (!applyMarkers()) saveState();
      });
    }
    const input = label.querySelector('input');
    input.checked = readSet.has(chapter.title);
    input.setAttribute('aria-label', 'Read chapter: ' + chapter.title);
    label.title = readSet.has(chapter.title)
      ? 'Mark “' + chapter.title + '” as unread'
      : 'Mark “' + chapter.title + '” and all its paragraphs and table rows as read';
  }

  function installParagraphToggles(chapter) {
    const paragraphs = chapter.blocks.filter(item => item.kind === 'paragraph');
    paragraphs.forEach((block, index) => {
      const wrapper = block.node.closest('.reviewable-wrap');
      if (!wrapper) return;
      let label = wrapper.querySelector(':scope > .paragraph-read-control');
      if (!label) {
        label = document.createElement('label');
        label.className = 'paragraph-read-control';
        const input = document.createElement('input');
        input.type = 'checkbox';
        const caption = document.createElement('span');
        caption.textContent = '✓';
        label.append(input, caption);
        wrapper.append(label);
        input.addEventListener('change', () => {
          const current = currentSnapshot().find(item => item.title === chapter.title);
          if (!current) return;
          const currentBlock = current.blocks.find(item => item.node === block.node);
          if (!currentBlock) return;
          setReadThrough(current, currentBlock, input.checked);
          const keys = paragraphKeys(current);
          const read = new Set(state.readParagraphs[chapter.title] || []);
          const rowKeys = current.blocks.filter(item => item.kind === 'table-row').map(item => item.blockKey);
          const readRows = new Set(state.readBlocks[chapter.title] || []);
          if (keys.every(key => read.has(key)) && rowKeys.every(key => readRows.has(key))) readSet.add(chapter.title);
          else readSet.delete(chapter.title);
          state.readChapters = [...readSet];
          if (!applyMarkers()) saveState();
        });
      }
      const input = label.querySelector('input');
      input.checked = isReadThrough(chapter, block);
      input.setAttribute('aria-label', 'Read paragraph ' + (index + 1) + ' of ' + chapter.title);
      label.title = input.checked
        ? 'Mark this paragraph and all later reading blocks as unread'
        : 'Mark all paragraphs and table rows through this paragraph as read';
      label.dataset.paragraphIndex = String(index + 1);
    });
  }

  function installTableToggles(chapter) {
    const tables = [...new Set(chapter.blocks.filter(item => item.kind === 'table-row')
      .map(item => item.node.closest('table')).filter(Boolean))];
    for (const table of tables) {
      const rows = chapter.blocks.filter(item => item.kind === 'table-row' && item.node.closest('table') === table);
      const wrapper = table.closest('.table-reviewable-wrap');
      if (wrapper) {
        let tableLabel = wrapper.querySelector(':scope > .table-read-control');
        if (!tableLabel) {
          tableLabel = document.createElement('label');
          tableLabel.className = 'table-read-control';
          const input = document.createElement('input');
          input.type = 'checkbox';
          const caption = document.createElement('span');
          caption.textContent = 'Прочитать таблицу';
          tableLabel.append(input, caption);
          const scroll = wrapper.querySelector(':scope > .table-scroll');
          wrapper.insertBefore(tableLabel, scroll || wrapper.firstChild);
          input.addEventListener('change', () => {
            const current = currentSnapshot().find(item => item.title === chapter.title);
            if (!current) return;
            const currentRows = current.blocks.filter(item => item.kind === 'table-row' && item.node.closest('table') === table);
            if (!currentRows.length) return;
            setReadThrough(current, input.checked ? currentRows[currentRows.length - 1] : currentRows[0], input.checked);
            const paragraphs = paragraphKeys(current);
            const paragraphsRead = new Set(state.readParagraphs[chapter.title] || []);
            const allRows = current.blocks.filter(item => item.kind === 'table-row').map(item => item.blockKey);
            const read = new Set(state.readBlocks[chapter.title] || []);
            if (paragraphs.every(key => paragraphsRead.has(key)) && allRows.every(key => read.has(key))) readSet.add(chapter.title);
            else readSet.delete(chapter.title);
            state.readChapters = [...readSet];
            saveState();
            applyMarkers();
          });
        }
        const input = tableLabel.querySelector('input');
        input.checked = rows.length > 0 && isReadThrough(chapter, rows[rows.length - 1]);
        input.setAttribute('aria-label', 'Прочитать таблицу в ' + chapter.title);
      }
      rows.forEach((block, index) => {
        const cell = block.node.querySelector('th,td');
        if (!cell) return;
        let label = cell.querySelector(':scope > .table-row-read-control');
        if (!label) {
          label = document.createElement('label');
          label.className = 'table-row-read-control';
          const input = document.createElement('input');
          input.type = 'checkbox';
          input.setAttribute('aria-label', 'Прочитать строку таблицы ' + (index + 1) + ' в главе ' + chapter.title);
          label.append(input);
          cell.insertBefore(label, cell.firstChild);
          input.addEventListener('change', () => {
            const current = currentSnapshot().find(item => item.title === chapter.title);
            if (!current) return;
            const currentBlock = current.blocks.find(item => item.node === block.node);
            if (!currentBlock) return;
            setReadThrough(current, currentBlock, input.checked);
            const paragraphs = paragraphKeys(current);
            const paragraphsRead = new Set(state.readParagraphs[chapter.title] || []);
            const allRows = current.blocks.filter(item => item.kind === 'table-row').map(item => item.blockKey);
            const read = new Set(state.readBlocks[chapter.title] || []);
            if (paragraphs.every(key => paragraphsRead.has(key)) && allRows.every(key => read.has(key))) readSet.add(chapter.title);
            else readSet.delete(chapter.title);
            state.readChapters = [...readSet];
            saveState();
            applyMarkers();
          });
        }
        const input = label.querySelector('input');
        input.checked = isReadThrough(chapter, block);
        input.title = input.checked ? 'Отметить строку непрочитанной' : 'Отметить строку прочитанной';
      });
    }
  }

  function chapterSnapshot(source, title) {
    return {
      known: (source.knownChapters || []).includes(title),
      read: (source.readChapters || []).includes(title),
      hasBaseline: Object.prototype.hasOwnProperty.call(source.baselineBlocks || {}, title),
      baselineBlocks: source.baselineBlocks?.[title] || [],
      baselineRevision: source.baselineRevisions?.[title] || '',
      paragraphs: [...(source.readParagraphs?.[title] || [])].sort(),
      blocks: [...(source.readBlocks?.[title] || [])].sort(),
    };
  }

  function allChapterTitles(source) {
    return [...new Set([
      ...(source.knownChapters || []), ...(source.readChapters || []),
      ...Object.keys(source.baselineBlocks || {}), ...Object.keys(source.baselineRevisions || {}),
      ...Object.keys(source.readParagraphs || {}), ...Object.keys(source.readBlocks || {}),
      ...Object.keys(source.chapterUpdatedAt || {}),
    ])].sort();
  }

  function mergeReadingStates(base, local, remote) {
    const merged = structuredClone(remote);
    merged.knownChapters ||= [];
    merged.readChapters ||= [];
    merged.readParagraphs ||= {};
    merged.readBlocks ||= {};
    merged.baselineBlocks ||= {};
    merged.baselineRevisions ||= {};
    merged.chapterUpdatedAt ||= {};
    const titles = [...new Set([...allChapterTitles(base), ...allChapterTitles(local), ...allChapterTitles(remote)])];
    const updateMembership = (collection, title, enabled) => {
      const values = new Set(collection);
      if (enabled) values.add(title);
      else values.delete(title);
      return [...values];
    };
    const updateKeys = (map, title, keys, enabled) => {
      const values = new Set(map[title] || []);
      for (const key of keys) {
        if (enabled.has(key)) values.add(key);
        else values.delete(key);
      }
      if (values.size) map[title] = [...values].sort();
      else delete map[title];
    };
    for (const title of titles) {
      const before = chapterSnapshot(base, title);
      const after = chapterSnapshot(local, title);
      if (before.known !== after.known) {
        merged.knownChapters = updateMembership(merged.knownChapters, title, after.known);
      }
      if (before.read !== after.read) {
        merged.readChapters = updateMembership(merged.readChapters, title, after.read);
      }
      if (before.hasBaseline !== after.hasBaseline
        || JSON.stringify(before.baselineBlocks) !== JSON.stringify(after.baselineBlocks)
        || before.baselineRevision !== after.baselineRevision) {
        if (after.hasBaseline) {
          merged.baselineBlocks[title] = after.baselineBlocks;
          merged.baselineRevisions[title] = after.baselineRevision;
        } else {
          delete merged.baselineBlocks[title];
          delete merged.baselineRevisions[title];
        }
      }
      const paragraphKeys = new Set([...before.paragraphs, ...after.paragraphs]);
      const changedParagraphKeys = new Set([...paragraphKeys].filter(key =>
        before.paragraphs.includes(key) !== after.paragraphs.includes(key)));
      if (changedParagraphKeys.size) {
        const enabled = new Set(after.paragraphs);
        updateKeys(merged.readParagraphs, title, changedParagraphKeys, enabled);
      }
      const blockKeys = new Set([...before.blocks, ...after.blocks]);
      const changedBlockKeys = new Set([...blockKeys].filter(key =>
        before.blocks.includes(key) !== after.blocks.includes(key)));
      if (changedBlockKeys.size) {
        const enabled = new Set(after.blocks);
        updateKeys(merged.readBlocks, title, changedBlockKeys, enabled);
      }
      const baseStamp = base.chapterUpdatedAt?.[title] || '';
      const localStamp = local.chapterUpdatedAt?.[title] || '';
      if (localStamp !== baseStamp && localStamp) merged.chapterUpdatedAt[title] = localStamp;
    }
    const knownOrder = new Map((remote.knownChapters || []).map((title, index) => [title, index]));
    for (const [index, title] of (local.knownChapters || []).entries()) {
      if (!knownOrder.has(title)) knownOrder.set(title, (remote.knownChapters || []).length + index);
    }
    merged.knownChapters.sort((a, b) =>
      (knownOrder.get(a) ?? Number.MAX_SAFE_INTEGER) - (knownOrder.get(b) ?? Number.MAX_SAFE_INTEGER)
      || a.localeCompare(b));
    merged.readChapters = merged.readChapters.filter(title => merged.knownChapters.includes(title));
    return merged;
  }

  function prepareReadingPayload() {
    const titles = [...new Set([...allChapterTitles(state), ...allChapterTitles(persistedState), ...allChapterTitles(lastObservedState)])];
    const events = [];
    for (const title of titles) {
      const observed = chapterSnapshot(lastObservedState, title);
      const current = chapterSnapshot(state, title);
      if (JSON.stringify(observed) !== JSON.stringify(current)) {
        const previous = Date.parse(state.chapterUpdatedAt[title] || '') || 0;
        state.chapterUpdatedAt[title] = new Date(Math.max(Date.now(), previous + 1)).toISOString();
      }
    }
    lastObservedState = structuredClone(state);
    for (const title of titles) {
      const before = chapterSnapshot(persistedState, title);
      const after = chapterSnapshot(state, title);
      if (JSON.stringify(before) === JSON.stringify(after)) continue;
      const createdAt = state.chapterUpdatedAt[title] || new Date().toISOString();
      const order = Math.max(0, state.knownChapters.indexOf(title));
      if (before.known !== after.known) {
        appendReadingEvent(events, { type: 'known', chapterTitle: title, known: after.known, order, createdAt });
      }
      if (before.hasBaseline !== after.hasBaseline
        || JSON.stringify(before.baselineBlocks) !== JSON.stringify(after.baselineBlocks)
        || before.baselineRevision !== after.baselineRevision) {
        appendReadingEvent(events, {
          type: 'baseline', chapterTitle: title,
          clear: !after.hasBaseline, blocks: after.baselineBlocks,
          revision: after.baselineRevision, createdAt,
        });
      }
      if (before.read !== after.read) {
        appendReadingEvent(events, { type: 'chapter', chapterTitle: title, read: after.read, createdAt });
      }
      const paragraphKeys = new Set([...before.paragraphs, ...after.paragraphs]);
      for (const key of paragraphKeys) {
        const wasRead = before.paragraphs.includes(key);
        const isRead = after.paragraphs.includes(key);
        if (wasRead !== isRead) {
          appendReadingEvent(events, { type: 'paragraph', chapterTitle: title, key, read: isRead, createdAt });
        }
      }
      const blockKeys = new Set([...before.blocks, ...after.blocks]);
      for (const key of blockKeys) {
        const wasRead = before.blocks.includes(key);
        const isRead = after.blocks.includes(key);
        if (wasRead !== isRead) {
          appendReadingEvent(events, { type: 'block', chapterTitle: title, key, read: isRead, createdAt });
        }
      }
    }
    return {
      format: 'designdocs-reading-events', schemaVersion: 1,
      projectId: state.projectId, documentId, documentVersion,
      events,
    };
  }

  function appendReadingEvent(events, event) {
    const text = JSON.stringify(event);
    let first = 2166136261;
    let second = 2246822519;
    for (let i = 0; i < text.length; i += 1) {
      first = Math.imul(first ^ text.charCodeAt(i), 16777619) >>> 0;
      second = Math.imul(second ^ text.charCodeAt(i), 3266489917) >>> 0;
    }
    const id = 'reading-' + first.toString(16).padStart(8, '0') + second.toString(16).padStart(8, '0');
    events.push({ id, ...event });
  }

  function saveState() {
    state.format = 'designdocs-reading-progress';
    state.schemaVersion = 4;
    state.projectId = document.body.dataset.projectId;
    state.documentId = documentId;
    state.documentVersion = documentVersion;
    state.readChapters = [...readSet];
    const payload = prepareReadingPayload();
    if (!payload.events.length) return saveQueue;
    const sentState = structuredClone(state);
    try {
      localStorage.setItem(emergencyKey, JSON.stringify({
        state, savedAt: Date.now(),
      }));
    } catch (error) { console.error('Could not write emergency reading progress:', error); }
    const payloadText = JSON.stringify(payload);
    saveQueue = saveQueue.then(async () => {
      if (statusNode) statusNode.textContent = 'Saving reading progress…';
      const response = await fetch('/api/reading-progress', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: payloadText,
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.error || 'HTTP ' + response.status);
      let markersChanged = false;
      if (result.state) {
        persistedState = result.state;
        state = mergeReadingStates(sentState, state, result.state);
        lastObservedState = structuredClone(state);
        readSet.clear();
        (state.readChapters || []).forEach(title => readSet.add(title));
        markersChanged = applyMarkers();
      }
      if (result.stateHash) document.body.dataset.readingStateHash = result.stateHash;
      if (statusNode) statusNode.textContent = 'Reading progress saved · ' + result.path;
      if (result.state && !markersChanged && JSON.stringify(state) !== JSON.stringify(persistedState)) saveState();
    }).catch(error => {
      if (statusNode) statusNode.textContent = 'Could not save reading progress: ' + error.message;
      console.error(error);
    });
    return saveQueue;
  }

  function applyMarkers() {
    const chapters = currentSnapshot();
    let stateChanged = migrateRenamedReadChapters(chapters);
    for (const chapter of chapters) {
      removeMarkers(chapter);
      const known = state.knownChapters.includes(chapter.title);
      if (!known) {
        addMarker(chapter.heading, 'N');
        for (const block of chapter.blocks) if (block.node !== chapter.heading) addMarker(block.node, 'N');
      }
      const baseline = state.baselineBlocks[chapter.title];
      const changed = compareBlocks(chapter, baseline);
      if (changed && readSet.has(chapter.title)) {
        readSet.delete(chapter.title);
        stateChanged = true;
      } else if (!changed && known && chapter.blocks.some(item => item.kind === 'paragraph' || item.kind === 'table-row')) {
        const keys = paragraphKeys(chapter);
        const confirmed = new Set(state.readParagraphs[chapter.title] || []);
        const rowKeys = chapter.blocks.filter(item => item.kind === 'table-row').map(item => item.blockKey);
        const confirmedRows = new Set(state.readBlocks[chapter.title] || []);
        if (keys.every(key => confirmed.has(key)) && rowKeys.every(key => confirmedRows.has(key)) && !readSet.has(chapter.title)) {
          readSet.add(chapter.title);
          stateChanged = true;
        }
      }
      installChapterToggle(chapter);
      installParagraphToggles(chapter);
      installTableToggles(chapter);
    }
    if (stateChanged) {
      state.readChapters = [...readSet];
      saveState();
    }
    if (statusNode && !statusNode.textContent.includes('Could not save')) {
      const chaptersRead = chapters.filter(item => readSet.has(item.title)).length;
      const paragraphsTotal = chapters.reduce((sum, item) =>
        sum + item.blocks.filter(block => block.kind === 'paragraph').length, 0);
      const paragraphsRead = chapters.reduce((sum, item) => sum + prefixReadCount(item), 0);
      const rowsTotal = chapters.reduce((sum, item) => sum + item.blocks.filter(block => block.kind === 'table-row').length, 0);
      const rowsRead = chapters.reduce((sum, item) => {
        const current = new Set(item.blocks.filter(block => block.kind === 'table-row').map(block => block.blockKey));
        return sum + (state.readBlocks[item.title] || []).filter(key => current.has(key)).length;
      }, 0);
      statusNode.textContent = 'Reading progress · ' + paragraphsRead + '/' + paragraphsTotal +
        ' paragraphs · ' + rowsRead + '/' + rowsTotal + ' table rows · ' +
        chaptersRead + '/' + chapters.length + ' chapters read';
    }
    return stateChanged;
  }

  try {
    const emergency = JSON.parse(localStorage.getItem(emergencyKey) || 'null');
    if (emergency?.state?.format === 'designdocs-reading-progress' && emergency.state?.schemaVersion === 4
      && emergency.state?.projectId === state.projectId && emergency.state?.documentId === documentId) {
      state = mergeReadingStates(state, emergency.state, state);
      lastObservedState = structuredClone(state);
      readSet.clear();
      (state.readChapters || []).forEach(title => readSet.add(title));
    }
  } catch (error) { console.warn('Could not restore local reading progress:', error); }

  window.addEventListener('pagehide', () => {
    const payload = JSON.stringify(prepareReadingPayload());
    try {
      localStorage.setItem(emergencyKey, JSON.stringify({ state, savedAt: Date.now() }));
    } catch (error) { console.error('Could not store local reading recovery copy:', error); }
    try {
      if (JSON.parse(payload).events.length && navigator.sendBeacon) {
        navigator.sendBeacon('/api/reading-progress', new Blob([payload], { type: 'application/json' }));
      }
    } catch (error) { console.error('Could not send reading progress on exit:', error); }
  });

  applyMarkers();
  if (state.schemaVersion !== 4) state.schemaVersion = 4;
  if (JSON.stringify(state) !== JSON.stringify(persistedState)) saveState();
})();