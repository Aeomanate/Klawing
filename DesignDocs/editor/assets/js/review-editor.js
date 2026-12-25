(() => {
  'use strict';

  const ReviewIndex = window.DesignDocsReviewIndex;
  const body = document.body;
  const projectId = body.dataset.projectId;
  const projectName = body.dataset.projectName || 'Design Project';
  const DOCUMENT_VERSION = body.dataset.documentVersion || body.dataset.sourceRevision || '0.1';
  const documentId = body.dataset.documentId;
  const documentTitle = body.dataset.documentTitle || document.title;
  const storageKey = `design-docs:${projectId}:${documentId}`;
  const draftDatabaseName = 'aeo-designflow-review-drafts';
  let draftDatabasePromise = null;
  let draftSaveQueue = Promise.resolve();
  let projectSavePending = false;
  let projectSaveTimer = null;
  let projectSaveQueued = false;

  const ui = {
    addSelection: document.getElementById('add-selection-review'),
    panelToggle: document.getElementById('review-panel-toggle'),
    sidebar: document.getElementById('review-sidebar'),
    closePanel: document.getElementById('close-review-panel'),
    reviewCount: document.getElementById('review-count'),
    linkedList: document.getElementById('review-linked-list'),
    unlinkedList: document.getElementById('review-unlinked-list'),
    linkedCount: document.getElementById('review-linked-count'),
    unlinkedCount: document.getElementById('review-unlinked-count'),
    openOnly: document.getElementById('review-open-only'),
    status: document.getElementById('project-status'),
    draftStatus: document.getElementById('draft-status'),
    toast: document.getElementById('app-toast'),
    copyJson: document.getElementById('copy-reviews'),
    saveProject: document.getElementById('save-reviews'),
    closedList: document.getElementById('review-closed-list'),
    closedGroup: document.getElementById('review-closed-group'),
    closedCount: document.getElementById('review-closed-count'),
  };

  let patches = [];
  let persistedPatches = [];
  let pendingDeletedReviews = [];
  let inFlightCreateIds = new Set();
  let documentIndexCache = null;
  let currentSeedHash = '';
  let activeTarget = null;
  let activeEditorHost = null;
  let activeEditor = null;
  let activeKind = 'note';
  let cachedSelectionTarget = null;
  let activeSectionMenu = null;
  const pendingHighlightName = 'design-doc-pending-selection';
  let lastFocusedAnchorId = null;
  let toastTimer = null;
  let storageAvailable = true;

  const KIND_LABELS = {
    suggestion: 'Suggestion',
    correction: 'Correction',
    question: 'Question',
    note: 'Note',
    decision: 'Decision',
  };
  const KIND_ORDER = ['suggestion', 'correction', 'question', 'note', 'decision'];
  const STATUS_LABELS = { open: 'Open', accepted: 'Accepted', rejected: 'Rejected' };
  const ROLE_LABELS = { user: 'User', assistant: 'AI' };

  function nowIso() { return new Date().toISOString(); }

  function makeId(prefix = 'id') {
    const random = (globalThis.crypto && typeof crypto.randomUUID === 'function')
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
    return `${prefix}-${random}`;
  }

  function safeText(value) { return typeof value === 'string' ? value : String(value ?? ''); }

  function cleanTarget(target) {
    const source = target && typeof target === 'object' ? target : {};
    const sectionPath = (Array.isArray(source.sectionPath) ? source.sectionPath : [])
      .filter(item => item && typeof item.title === 'string' && item.title.trim())
      .map(item => ({ level: Math.max(1, Math.min(6, Number.parseInt(item.level, 10) || 1)), title: item.title.trim() }));
    let chapterTitle = safeText(source.manualChapterTitle || source.chapterTitle).trim();
    if (!chapterTitle) chapterTitle = sectionPath.find(item => item.level === 1)?.title || sectionPath[0]?.title || '';
    if (!chapterTitle && source.section) chapterTitle = safeText(source.section).split(' › ')[0].trim();
    const cleanText = (value, limit) => {
      const text = safeText(value).trim();
      return text.length <= limit ? text : text.slice(0, limit).trimEnd() + '…';
    };
    const positiveInt = value => {
      const number = Number(value);
      return Number.isInteger(number) && number > 0 ? number : null;
    };
    const result = {
      chapterTitle,
      chapterNumber: positiveInt(source.chapterNumber),
      paragraphNumber: positiveInt(source.paragraphNumber),
      sectionPath,
      blockText: cleanText(source.blockText, 1600),
      selectedText: cleanText(source.selectedText, 600),
    };
    const blockHash = safeText(source.blockHash).toLowerCase();
    if (/^[0-9a-f]{8}$/.test(blockHash)) result.blockHash = blockHash;
    const blockType = cleanText(source.blockType, 32);
    if (blockType) result.blockType = blockType;
    if (source.manualChapterTitle) result.manualChapterTitle = safeText(source.manualChapterTitle).trim();
    return result;
  }

  function normaliseText(value, limit = 900) {
    const text = safeText(value).replace(/\s+/g, ' ').trim();
    return text.length > limit ? `${text.slice(0, limit).trimEnd()}…` : text;
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = safeText(text);
    return node;
  }

  function getAnchorElement(anchorId) {
    if (!anchorId) return null;
    return buildDocumentIndex().anchorById.get(anchorId) || null;
  }

  function buildDocumentIndex() {
    if (!documentIndexCache) {
      documentIndexCache = ReviewIndex.create(document.getElementById('doc-content'), normaliseText);
    }
    return documentIndexCache;
  }

  function documentChapters() { return buildDocumentIndex().chapters; }

  function chapterForNode(node, index = buildDocumentIndex()) {
    return ReviewIndex.chapterForNode(node, index);
  }

  function resolvePatchLocation(patch, index = buildDocumentIndex()) {
    return ReviewIndex.resolve(patch, index);
  }

  function closestAnchor(node) {
    const candidate = node instanceof Element ? node : node?.parentElement;
    return candidate?.closest('[data-anchor-id]') || null;
  }

  function getSectionPath(target) {
    const headings = [...document.querySelectorAll('#doc-content h1, #doc-content h2, #doc-content h3, #doc-content h4, #doc-content h5, #doc-content h6')];
    const path = [];
    for (const heading of headings) {
      if (heading === target || !!(heading.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_FOLLOWING)) {
        const level = Number(heading.tagName.slice(1));
        while (path.length && path[path.length - 1].level >= level) path.pop();
        path.push({ level, title: normaliseText(heading.innerText || heading.textContent, 180) });
      }
    }
    return path;
  }

  function getLocation(target) {
    return { sectionPath: getSectionPath(target) };
  }

  function getSelectionTarget() {
    const selection = window.getSelection();
    if (!selection || selection.isCollapsed || !selection.toString().trim() || !selection.rangeCount) return null;
    const range = selection.getRangeAt(0);
    const start = closestAnchor(range.startContainer);
    const end = closestAnchor(range.endContainer);
    if (!start || !end || start.dataset.anchorId !== end.dataset.anchorId) {
      return { error: 'The selection must stay within one paragraph, table row, or other block.' };
    }
    return { element: start, selectedText: selection.toString().trim(), range: range.cloneRange() };
  }

  function showPendingSelection(target) {
    clearPendingSelection();
    if (!target?.range) return;
    target.element.classList.add('review-selection-target');
    try {
      if (window.CSS?.highlights && typeof Highlight === 'function') {
        window.CSS.highlights.set(pendingHighlightName, new Highlight(target.range.cloneRange()));
      }
    } catch (error) {
      // The target block outline remains as a fallback when CSS Custom Highlight is unavailable.
    }
  }

  function clearPendingSelection() {
    try { window.CSS?.highlights?.delete(pendingHighlightName); } catch (error) { /* no-op */ }
    document.querySelectorAll('.review-selection-target').forEach((node) => node.classList.remove('review-selection-target'));
  }

  function createTargetSnapshot(target, selectedText = '') {
    const blockText = normaliseText(ReviewIndex.blockText(target), 1200);
    const location = getLocation(target);
    const index = buildDocumentIndex();
    const chapter = chapterForNode(target, index);
    const paragraph = target.matches('p') ? target : target.closest('p[data-anchor-id]');
    return {
      anchorId: target.dataset.anchorId || '',
      chapterTitle: chapter?.title || '',
      chapterNumber: chapter?.number || null,
      paragraphNumber: paragraph ? Number(paragraph.dataset.paragraphNumber || 0) || null : null,
      sectionPath: location.sectionPath,
      blockText,
      blockHash: ReviewIndex.hashText(blockText),
      blockType: target.dataset.anchorType || '',
      selectedText: normaliseText(selectedText, 600),
    };
  }

  function showToast(message) {
    ui.toast.textContent = message;
    ui.toast.classList.add('visible');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => ui.toast.classList.remove('visible'), 3600);
  }

  function setStatus(message) { ui.status.textContent = message; }

  function setSidebarOpen(open) {
    ui.sidebar.classList.toggle('is-open', open);
    ui.sidebar.setAttribute('aria-hidden', String(!open));
    body.classList.toggle('review-sidebar-open', open);
  }

  function openDraftDatabase() {
    if (draftDatabasePromise) return draftDatabasePromise;
    draftDatabasePromise = new Promise((resolve, reject) => {
      if (!('indexedDB' in window) || location.origin === 'null') {
        reject(new Error('IndexedDB requires the local HTTP workspace.'));
        return;
      }
      const request = indexedDB.open(draftDatabaseName, 1);
      const timeout = setTimeout(() => reject(new Error('Timed out while opening the browser recovery database.')), 3000);
      request.onupgradeneeded = () => {
        const database = request.result;
        if (!database.objectStoreNames.contains('drafts')) database.createObjectStore('drafts', { keyPath: 'key' });
      };
      request.onsuccess = () => { clearTimeout(timeout); resolve(request.result); };
      request.onerror = () => { clearTimeout(timeout); reject(request.error || new Error('Could not open the review draft database.')); };
      request.onblocked = () => { clearTimeout(timeout); reject(new Error('The review draft database is blocked by another tab.')); };
    });
    return draftDatabasePromise;
  }

  async function readDraftRecord() {
    const database = await openDraftDatabase();
    return new Promise((resolve, reject) => {
      const transaction = database.transaction('drafts', 'readonly');
      const request = transaction.objectStore('drafts').get(storageKey);
      request.onsuccess = () => resolve(request.result?.value || null);
      request.onerror = () => reject(request.error || new Error('Could not read the browser review draft.'));
    });
  }

  async function writeDraftRecord(value) {
    const database = await openDraftDatabase();
    return new Promise((resolve, reject) => {
      const transaction = database.transaction('drafts', 'readwrite');
      transaction.objectStore('drafts').put({ key: storageKey, value });
      transaction.oncomplete = () => resolve();
      transaction.onerror = () => reject(transaction.error || new Error('Could not save the browser review draft.'));
      transaction.onabort = () => reject(transaction.error || new Error('Browser review draft save was aborted.'));
    });
  }

  function setupRelatedSectionLinks() {
    const headings = document.querySelectorAll('#doc-content h1[data-related-sections], #doc-content h2[data-related-sections], #doc-content h3[data-related-sections], #doc-content h4[data-related-sections], #doc-content h5[data-related-sections], #doc-content h6[data-related-sections]');
    for (const heading of headings) {
      let relations = [];
      try { relations = JSON.parse(heading.dataset.relatedSections || '[]'); } catch (error) { continue; }
      if (!Array.isArray(relations) || !relations.length) continue;
      const wrapper = heading.closest('.reviewable-wrap') || heading.parentElement;
      if (!wrapper || wrapper.querySelector(':scope > .section-cross-link')) continue;
      const button = element('button', 'section-cross-link', '↗');
      button.type = 'button';
      button.title = 'Related section in another document';
      button.setAttribute('aria-label', 'Open related section');
      const menu = element('div', 'section-cross-menu');
      menu.hidden = true;
      button.addEventListener('click', event => {
        event.stopPropagation();
        const shouldOpen = menu.hidden;
        document.querySelectorAll('.section-cross-menu').forEach(item => { item.hidden = true; item.classList.remove('is-open'); });
        if (shouldOpen) {
          let currentRelations = [];
          try { currentRelations = JSON.parse(heading.dataset.relatedSections || '[]'); } catch (error) { currentRelations = []; }
          menu.replaceChildren();
          for (const relation of currentRelations) {
            if (!relation || typeof relation.href !== 'string' || !relation.href.trim()) continue;
            const option = element('button', 'section-cross-menu-option', relation.title || relation.documentTitle || 'Open related section');
            option.type = 'button';
            option.addEventListener('click', () => {
              const url = new URL(relation.href, document.baseURI);
              window.location.assign(url.href);
            });
            menu.append(option);
          }
          menu.style.top = `${Math.min(event.clientY + 8, Math.max(12, window.innerHeight - 220))}px`;
          menu.style.left = `${Math.min(event.clientX, Math.max(12, window.innerWidth - 460))}px`;
        }
        menu.hidden = !shouldOpen;
        menu.classList.toggle('is-open', shouldOpen);
      });
      menu.addEventListener('click', event => event.stopPropagation());
      wrapper.append(button, menu);
    }
    document.addEventListener('click', event => {
      if (event.target.closest('.section-cross-link, .section-cross-menu')) return;
      document.querySelectorAll('.section-cross-menu').forEach(menu => { menu.hidden = true; menu.classList.remove('is-open'); });
    });
  }

  function scheduleProjectSave() {
    clearTimeout(projectSaveTimer);
    projectSaveTimer = setTimeout(() => { void saveToProject({ quiet: true }); }, 650);
  }

  function saveDraft(options = {}) {
    const quiet = Boolean(options.quiet);
    const snapshot = {
      format: 'designdocs-review-draft', schemaVersion: 1,
      projectId, documentId, documentVersion: DOCUMENT_VERSION,
      baseSeedHash: currentSeedHash, patches: structuredClone(patches),
      deletedReviews: structuredClone(pendingDeletedReviews),
    };
    try { localStorage.setItem(storageKey + ':emergency', JSON.stringify(snapshot)); }
    catch (error) { if (!quiet) console.error('Could not write emergency review recovery copy:', error); }
    if (!options.skipProjectSave) scheduleProjectSave();
    if (!storageAvailable) return Promise.resolve();
    draftSaveQueue = draftSaveQueue.then(async () => {
      try {
        await writeDraftRecord(snapshot);
        if (!quiet && ui.draftStatus) ui.draftStatus.textContent = 'Browser recovery copy saved · ' + snapshot.patches.length + ' discussions.';
      } catch (error) {
        storageAvailable = false;
        if (!quiet && ui.draftStatus) ui.draftStatus.textContent = 'Recovery copy unavailable: ' + error.message + '. Project save remains available.';
      }
    });
    return draftSaveQueue;
  }

  async function loadDraft() {
    try {
      let parsed = await readDraftRecord();
      if (!parsed) {
        const raw = localStorage.getItem(storageKey + ':emergency');
        if (raw) {
          parsed = JSON.parse(raw);
          await writeDraftRecord(parsed);
        }
      }
      if (!parsed || parsed.format !== 'designdocs-review-draft' || parsed.schemaVersion !== 1
        || parsed.projectId !== projectId || parsed.documentId !== documentId
        || !Array.isArray(parsed.patches)) return null;
      return parsed;
    } catch (error) {
      try {
        const raw = localStorage.getItem(storageKey + ':emergency');
        const recovered = raw ? JSON.parse(raw) : null;
        if (recovered?.format === 'designdocs-review-draft' && recovered.schemaVersion === 1
          && recovered.projectId === projectId && recovered.documentId === documentId
          && Array.isArray(recovered.patches)) {
          if (ui.draftStatus) ui.draftStatus.textContent = 'Recovered unsaved review changes from the browser emergency copy.';
          return recovered;
        }
      } catch (recoveryError) {
        console.error('Could not restore emergency review recovery copy:', recoveryError);
      }
      storageAvailable = false;
      if (ui.draftStatus) ui.draftStatus.textContent = 'Could not load browser recovery copy: ' + error.message;
      return null;
    }
  }

  function placeInlineNode(anchor, node, hostClass) {
    if (anchor.tagName === 'TR') {
      const row = element('tr', `${hostClass}-row`);
      const cell = document.createElement('td');
      cell.colSpan = Math.max(1, anchor.cells.length);
      const host = element('div', hostClass);
      cell.append(host);
      row.append(cell);
      anchor.insertAdjacentElement('afterend', row);
      if (node) host.append(node);
      return host;
    }
    const reference = anchor.closest('.reviewable-wrap') || anchor;
    const host = element('div', hostClass);
    reference.insertAdjacentElement('afterend', host);
    if (node) host.append(node);
    return host;
  }

  function closeInlineEditor() {
    clearPendingSelection();
    if (activeEditorHost) {
      const row = activeEditorHost.closest('tr');
      if (row && row.classList.contains('review-inline-editor-row')) row.remove();
      else activeEditorHost.remove();
    }
    activeEditorHost = null;
    activeEditor = null;
    activeTarget = null;
  }

  function bindSubmitShortcut(form) {
    form.addEventListener('keydown', (event) => {
      if (event.isComposing || !(event.ctrlKey || event.metaKey)) return;
      if (event.key !== 'Enter' && event.code !== 'NumpadEnter') return;
      event.preventDefault();
      event.stopPropagation();
      if (typeof form.requestSubmit === 'function') form.requestSubmit();
      else form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    }, true);
  }

  function openInlineEditor(target, selectedText = '', selectionRange = null) {
    if (!target) {
      showToast('Choose a location in the document or select some text first.');
      return;
    }
    closeInlineEditor();
    activeTarget = createTargetSnapshot(target, selectedText);
    activeKind = 'note';

    const form = element('form', 'review-inline-form');
    const head = element('div', 'review-inline-head');
    const title = element('strong', '', 'New review');
    const chapterLabel = activeTarget.sectionPath.map((item) => item.title).join(' › ') || documentTitle;
    const blockType = target.dataset.anchorType || target.tagName.toLowerCase();
    const context = element('span', 'review-inline-context', `${chapterLabel} · ${blockType}`);
    head.append(title, context);

    const textarea = document.createElement('textarea');
    textarea.className = 'review-inline-textarea';
    textarea.rows = 3;
    textarea.required = true;
    textarea.placeholder = 'Describe what should be changed or discussed…';
    textarea.setAttribute('aria-label', 'Review comment');

    const foot = element('div', 'review-inline-foot');
    const hint = element('span', 'review-shortcut-hint', 'Ctrl + Enter · save');
    const actions = element('div', 'review-inline-actions');
    const cancel = element('button', 'tool-button', 'Cancel');
    cancel.type = 'button';
    cancel.addEventListener('click', closeInlineEditor);
    const submit = element('button', 'tool-button primary', 'Save review');
    submit.type = 'submit';
    actions.append(cancel, submit);
    foot.append(hint, actions);

    form.append(head, textarea, foot);
    form.addEventListener('submit', addPatch);
    form.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        closeInlineEditor();
      }
    });
    bindSubmitShortcut(form);

    activeEditorHost = placeInlineNode(target, form, 'review-inline-editor-host');
    if (selectedText && selectionRange) showPendingSelection({ element: target, range: selectionRange });
    else target.classList.add('review-selection-target');
    const row = activeEditorHost.closest('tr');
    if (row) row.classList.add('review-inline-editor-row');
    activeEditor = form;
    textarea.focus();
  }

  function openSelectedOrFocused() {
    const selectionTarget = cachedSelectionTarget || getSelectionTarget();
    cachedSelectionTarget = null;
    if (selectionTarget?.error) {
      showToast(selectionTarget.error);
      return;
    }
    if (selectionTarget) {
      openInlineEditor(selectionTarget.element, selectionTarget.selectedText, selectionTarget.range);
      return;
    }
    const focused = getAnchorElement(lastFocusedAnchorId);
    if (focused) {
      openInlineEditor(focused, '');
      return;
    }
    showToast('Select text or click the location where you want to add a review.');
  }

  function addPatch(event) {
    event.preventDefault();
    if (!activeTarget || !activeEditor) return;
    const textarea = activeEditor.querySelector('textarea');
    const comment = textarea?.value.trim();
    if (!comment) {
      textarea?.focus();
      return;
    }
    const timestamp = nowIso();
    patches.push({
      id: makeId(`${documentId}-patch`),
      kind: activeKind,
      status: 'open',
      target: cleanTarget(activeTarget),
      discussion: [{
        id: makeId('message'),
        authorRole: 'user',
        author: 'User',
        text: comment,
        createdAt: timestamp,
      }],
      createdAt: timestamp,
      updatedAt: timestamp,
    });
    const anchorId = activeTarget.anchorId;
    closeInlineEditor();
    saveDraft();
    if (anchorId) window.dispatchEvent(new CustomEvent('design-docs-review-commented', { detail: { anchorId } }));
    renderPatches();
    setSidebarOpen(true);
    showToast('Review added to the document and discussion panel.');
  }

  function appendDiscussion(container, message) {
    const block = element('div', 'review-message');
    const meta = element('div', 'review-message-meta');
    const author = element('strong', '', message.author || ROLE_LABELS[message.authorRole] || 'Author');
    const date = new Date(message.createdAt || Date.now());
    const stamp = element('span', '', Number.isNaN(date.getTime()) ? '' : date.toLocaleString('ru-RU', { dateStyle: 'short', timeStyle: 'short' }));
    meta.append(author, stamp);
    block.append(meta, element('p', '', message.text || ''));
    container.append(block);
  }

  function renderPatchCard(patch, location) {
    const card = element('article', `review-card review-card--${patch.kind}`);
    card.dataset.patchId = patch.id;
    const head = element('div', 'review-card-head');
    const kind = element('div', `review-kind review-kind-${patch.kind}`, KIND_LABELS[patch.kind] || patch.kind);
    const status = document.createElement('select');
    status.setAttribute('aria-label', 'Review status');
    for (const value of ['open', 'accepted', 'rejected']) {
      const option = document.createElement('option');
      option.value = value;
      option.textContent = STATUS_LABELS[value];
      option.selected = patch.status === value;
      status.append(option);
    }
    status.addEventListener('change', () => {
      patch.status = status.value;
      patch.updatedAt = nowIso();
      saveDraft();
      renderPatches();
    });
    head.append(kind, status);

    const isOpen = patch.status === 'open';
    const locationLabel = !isOpen
      ? 'Closed · dynamic matching is disabled'
      : location?.linked
        ? `${location.chapter.title} · chapter ${location.chapter.number}${location.paragraphNumber ? ` · paragraph ${location.paragraphNumber}` : ' · chapter link'}`
        : `Unlinked · original chapter: ${patch.target.chapterTitle || documentTitle}`;
    const targetButton = element(isOpen && location?.linked ? 'button' : 'div', 'review-location', locationLabel);
    if (isOpen && location?.linked) {
      targetButton.type = 'button';
      targetButton.dataset.anchorId = location.anchorId;
      targetButton.addEventListener('click', () => jumpToTarget(location.anchorId));
    }
    const quote = element('div', 'review-quote', normaliseText(patch.target.selectedText || patch.target.blockText || '', 360));
    card.append(head, targetButton, quote);

    if (isOpen && !location?.linked) {
      const binding = element('div', 'review-manual-binding');
      const select = document.createElement('select');
      select.setAttribute('aria-label', 'Choose a chapter to link the discussion');
      const placeholder = document.createElement('option');
      placeholder.value = '';
      placeholder.textContent = 'Choose a chapter…';
      select.append(placeholder);
      for (const chapter of documentChapters()) {
        const option = document.createElement('option');
        option.value = chapter.title;
        option.textContent = `${chapter.number}. ${chapter.title}`;
        select.append(option);
      }
      const bindButton = element('button', 'tool-button', 'Link to chapter');
      bindButton.type = 'button';
      bindButton.disabled = true;
      select.addEventListener('change', () => { bindButton.disabled = !select.value; });
      bindButton.addEventListener('click', () => {
        const chapter = documentChapters().find((item) => item.title === select.value);
        if (!chapter) return;
        patch.target.manualChapterTitle = chapter.title;
        patch.target.chapterNumber = chapter.number;
        patch.target.paragraphNumber = null;
        patch.updatedAt = nowIso();
        saveDraft();
        renderPatches();
      });
      binding.append(select, bindButton);
      card.append(binding);
    }
    for (const message of patch.discussion || []) appendDiscussion(card, message);


    const reply = element('form', 'review-reply');
    const textarea = document.createElement('textarea');
    textarea.placeholder = 'Add an argument or reply to the discussion…';
    textarea.setAttribute('aria-label', 'New discussion message');
    const actions = element('div', 'review-card-actions');
    const hint = element('span', 'review-shortcut-hint', 'Ctrl + Enter');
    const addReply = element('button', 'tool-button', 'Add message');
    addReply.type = 'submit';
    const remove = element('button', 'review-delete', 'Delete');
    remove.type = 'button';
    remove.addEventListener('click', () => {
      if (!window.confirm('Delete this review and its entire discussion?')) return;
      const alreadyPersisted = persistedPatches.some(item => item.id === patch.id);
      const createIsInFlight = inFlightCreateIds.has(patch.id);
      if (alreadyPersisted || createIsInFlight) {
        pendingDeletedReviews.push({
          id: makeId('delete'), patchId: patch.id, createdAt: nowIso(),
          ...(!alreadyPersisted && createIsInFlight ? { patchSnapshot: structuredClone(patch) } : {}),
        });
      }
      patches = patches.filter((item) => item.id !== patch.id);
      saveDraft();
      renderPatches();
    });
    reply.addEventListener('submit', (event) => {
      event.preventDefault();
      const text = textarea.value.trim();
      if (!text) return;
      patch.discussion.push({ id: makeId('message'), authorRole: 'user', author: 'User', text, createdAt: nowIso() });
      patch.updatedAt = nowIso();
      saveDraft();
      if (location?.linked && location.anchorId) {
        window.dispatchEvent(new CustomEvent('design-docs-review-commented', { detail: { anchorId: location.anchorId } }));
      }
      renderPatches();
    });
    bindSubmitShortcut(reply);
    actions.append(hint, addReply, remove);
    reply.append(textarea, actions);
    card.append(reply);
    return card;
  }

  function appendInlineAnnotation(container, patch) {
    const note = element('article', `review-annotation review-annotation--${patch.kind} review-annotation-status--${patch.status}`);
    const head = element('div', 'review-annotation-head');
    head.append(
      element('span', `review-annotation-kind review-kind-${patch.kind}`, KIND_LABELS[patch.kind] || patch.kind),
      element('span', 'review-annotation-status', STATUS_LABELS[patch.status] || patch.status),
    );
    note.append(head);
    const quoteText = patch.target.selectedText || patch.target.blockText;
    if (quoteText) note.append(element('div', 'review-annotation-quote', normaliseText(quoteText, 320)));
    const discussion = element('div', 'review-annotation-discussion');
    for (const message of patch.discussion || []) appendDiscussion(discussion, message);
    note.append(discussion);
    const openThread = element('button', 'review-inline-thread-link', 'Open discussion');
    openThread.type = 'button';
    openThread.addEventListener('click', () => {
      setSidebarOpen(true);
      const card = document.querySelector(`.review-card[data-patch-id="${CSS.escape(patch.id)}"]`);
      const targetCard = card || null;
      targetCard?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
    note.append(openThread);
    container.append(note);
  }

  function renderDocumentAnnotations(locations) {
    document.querySelectorAll('.review-annotation-host, .review-annotation-row').forEach((node) => node.remove());
    document.querySelectorAll('#doc-content [data-anchor-id]').forEach((node) => {
      node.classList.remove('review-targeted', ...KIND_ORDER.map((kind) => `review-targeted-${kind}`));
    });
    document.querySelectorAll('#doc-content .reviewable-wrap.review-targeted-wrap').forEach((node) => node.classList.remove('review-targeted-wrap'));

    const groups = new Map();
    for (const patch of patches) {
      if (patch.status !== 'open') continue;
      const location = locations.get(patch.id);
      if (!location?.linked || !location.anchor) continue;
      const anchorId = location.anchorId;
      if (!groups.has(anchorId)) groups.set(anchorId, { anchor: location.anchor, patches: [] });
      groups.get(anchorId).patches.push(patch);
    }
    for (const { anchor, patches: items } of groups.values()) {
      anchor.classList.add('review-targeted');
      for (const patch of items) anchor.classList.add(`review-targeted-${patch.kind}`);
      const wrapper = anchor.closest('.reviewable-wrap');
      wrapper?.classList.add('review-targeted-wrap');
      const host = placeInlineNode(anchor, null, 'review-annotation-host');
      for (const patch of items) appendInlineAnnotation(host, patch);
      const row = host.closest('tr');
      if (row) row.classList.add('review-annotation-row');
    }
  }

  function renderPatches() {
    const openPatches = patches.filter((patch) => patch.status === 'open');
    const closedPatches = patches.filter((patch) => patch.status !== 'open');
    openPatches.sort((a, b) => (b.updatedAt || b.createdAt || '').localeCompare(a.updatedAt || a.createdAt || ''));
    const index = openPatches.length ? buildDocumentIndex() : null;
    const locations = new Map(openPatches.map((patch) => [patch.id, resolvePatchLocation(patch, index)]));
    const linked = openPatches.filter((patch) => locations.get(patch.id)?.linked);
    const unlinked = openPatches.filter((patch) => !locations.get(patch.id)?.linked);

    ui.linkedList.replaceChildren();
    ui.unlinkedList.replaceChildren();
    ui.closedList.replaceChildren();
    ui.linkedCount.textContent = String(linked.length);
    ui.unlinkedCount.textContent = String(unlinked.length);
    ui.closedCount.textContent = String(closedPatches.length);
    ui.closedGroup.hidden = ui.openOnly.checked || !closedPatches.length;
    if (!linked.length) ui.linkedList.append(element('div', 'empty-reviews', 'No open discussions linked to chapters.'));
    else for (const patch of linked) ui.linkedList.append(renderPatchCard(patch, locations.get(patch.id)));
    if (!unlinked.length) ui.unlinkedList.append(element('div', 'empty-reviews', 'No open unlinked discussions.'));
    else for (const patch of unlinked) ui.unlinkedList.append(renderPatchCard(patch, locations.get(patch.id)));
    if (!ui.openOnly.checked) {
      closedPatches.sort((a, b) => (b.updatedAt || b.createdAt || '').localeCompare(a.updatedAt || a.createdAt || ''));
      for (const patch of closedPatches) ui.closedList.append(renderPatchCard(patch, null));
    }

    updateCount();
    document.getElementById('sidebar-summary').textContent = `${openPatches.length} open · ${linked.length} linked to chapters · ${unlinked.length} unlinked · ${closedPatches.length} closed. Only open discussions are matched.`;
    renderDocumentAnnotations(locations);
  }

  function updateCount() {
    ui.reviewCount.textContent = String(patches.length);
    ui.panelToggle.setAttribute('aria-label', `Document reviews: ${patches.length}`);
  }

  function jumpToTarget(anchorId) {
    const target = getAnchorElement(anchorId);
    if (!target) {
      showToast('Anchor not found. The HTML may have changed since this review was created.');
      return;
    }
    target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    target.classList.add('review-target-highlight');
    setTimeout(() => target.classList.remove('review-target-highlight'), 2200);
  }

  function exportPayload() {
    return {
      format: 'designdocs-review-exchange',
      schemaVersion: 1,
      projectId,
      documentId,
      documentVersion: DOCUMENT_VERSION,
      patches: patches.filter((patch) => patch.status === 'open'),
    };
  }

  function eventStamp(value) {
    return safeText(value || nowIso()).replace(/[^0-9]/g, '').slice(0, 17) || String(Date.now());
  }

  function shortHash(value) {
    let result = 2166136261;
    const text = safeText(value);
    for (let i = 0; i < text.length; i += 1) {
      result ^= text.charCodeAt(i);
      result = Math.imul(result, 16777619) >>> 0;
    }
    return result.toString(16).padStart(8, '0');
  }

  function buildEventPayload(sourcePatches = patches, deletedReviews = pendingDeletedReviews) {
    const events = [];
    const saved = new Map(persistedPatches.map(patch => [patch.id, patch]));
    const sourceIds = new Set(sourcePatches.map(patch => patch.id));
    const pendingCreates = deletedReviews
      .filter(item => item.patchSnapshot && !saved.has(item.patchId) && !sourceIds.has(item.patchId))
      .map(item => item.patchSnapshot);
    for (const patch of [...sourcePatches, ...pendingCreates]) {
      const existing = saved.get(patch.id);
      if (!existing) {
        events.push({
          type: 'create', patchId: patch.id, kind: patch.kind,
          target: cleanTarget(patch.target), createdAt: patch.createdAt,
        });
        for (const message of patch.discussion || []) {
          events.push({ type: 'message', patchId: patch.id, message });
        }
        if (patch.status !== 'open') {
          events.push({
            type: 'status',
            id: 'status-' + patch.id + '-' + eventStamp(patch.updatedAt) + '-' + patch.status,
            patchId: patch.id, status: patch.status, createdAt: patch.updatedAt || patch.createdAt,
          });
        }
        continue;
      }
      const savedMessages = new Set((existing.discussion || []).map(message => message.id));
      for (const message of patch.discussion || []) {
        if (!savedMessages.has(message.id)) {
          events.push({ type: 'message', patchId: patch.id, message });
        }
      }
      const target = cleanTarget(patch.target);
      if (JSON.stringify(existing.target) !== JSON.stringify(target)) {
        events.push({
          type: 'target',
          id: 'target-' + patch.id + '-' + eventStamp(patch.updatedAt) + '-' + shortHash(JSON.stringify(target)),
          patchId: patch.id, target, createdAt: patch.updatedAt || nowIso(),
        });
      }
      if (existing.status !== patch.status) {
        events.push({
          type: 'status',
          id: 'status-' + patch.id + '-' + eventStamp(patch.updatedAt) + '-' + patch.status,
          patchId: patch.id, status: patch.status, createdAt: patch.updatedAt || nowIso(),
        });
      }
    }
    for (const item of deletedReviews) {
      if (saved.has(item.patchId) || sourceIds.has(item.patchId) || item.patchSnapshot) {
        const { patchSnapshot, ...deleteEvent } = item;
        events.push({ type: 'delete', ...deleteEvent });
      }
    }
    return {
      format: 'designdocs-review-events', schemaVersion: 1,
      projectId, documentId, documentVersion: DOCUMENT_VERSION, events,
    };
  }

  function mergePatchSets(current, incoming) {
    const merged = new Map((current || []).map(patch => [patch.id, patch]));
    for (const fresh of incoming || []) {
      const existing = merged.get(fresh.id);
      if (!existing) {
        merged.set(fresh.id, fresh);
        continue;
      }
      if (existing.kind !== fresh.kind) throw new Error('Review ID collision: ' + fresh.id);
      const messages = new Map((existing.discussion || []).map(message => [message.id, message]));
      for (const message of fresh.discussion || []) {
        const old = messages.get(message.id);
        if (old && JSON.stringify(old) !== JSON.stringify(message)) {
          throw new Error('Immutable message ID collision: ' + message.id);
        }
        messages.set(message.id, message);
      }
      const oldStamp = existing.updatedAt || existing.createdAt || '';
      const newStamp = fresh.updatedAt || fresh.createdAt || '';
      const freshWins = newStamp > oldStamp
        || (newStamp === oldStamp && safeText(fresh.status).localeCompare(safeText(existing.status)) > 0);
      const latest = freshWins ? fresh : existing;
      merged.set(fresh.id, {
        ...latest,
        discussion: [...messages.values()].sort((a, b) =>
          (a.createdAt || '').localeCompare(b.createdAt || '') || a.id.localeCompare(b.id)),
      });
    }
    return [...merged.values()].sort((a, b) =>
      (a.createdAt || '').localeCompare(b.createdAt || '') || a.id.localeCompare(b.id));
  }


  function serialiseExport() { return `${JSON.stringify(exportPayload(), null, 2)}\n`; }

  function fallbackCopy(text) {
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.setAttribute('readonly', '');
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    textarea.style.pointerEvents = 'none';
    document.body.append(textarea);
    textarea.focus();
    textarea.select();
    textarea.setSelectionRange(0, textarea.value.length);
    let copied = false;
    try { copied = document.execCommand('copy'); } catch (error) { copied = false; }
    textarea.remove();
    return copied;
  }

  async function copyJson() {
    const content = serialiseExport();
    if (!exportPayload().patches.length) {
      showToast('There are no open discussions to send to the chat.');
      return;
    }
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(content);
        showToast('Open discussions copied. Paste the JSON into your AI chat.');
        return;
      }
    } catch (error) {
      // Use the local-document fallback below.
    }
    if (fallbackCopy(content)) showToast('Open discussions copied. Paste the JSON into your AI chat.');
    else showToast('The browser denied clipboard access. Open the editor through the local server.');
  }

  async function saveToProject(options = {}) {
    const quiet = Boolean(options.quiet);
    if (projectSavePending) { projectSaveQueued = true; return; }
    const snapshotPatches = structuredClone(patches);
    const snapshotDeleted = structuredClone(pendingDeletedReviews);
    const payload = buildEventPayload(snapshotPatches, snapshotDeleted);
    if (!payload.events.length) return;
    const payloadText = JSON.stringify(payload);
    projectSavePending = true;
    inFlightCreateIds = new Set(payload.events.filter(event => event.type === 'create').map(event => event.patchId));
    const originalLabel = ui.saveProject.textContent;
    if (!quiet) {
      ui.saveProject.disabled = true;
      ui.saveProject.textContent = 'Saving…';
      setStatus('Saving ' + payload.events.length + ' independent review records…');
      await new Promise(resolve => requestAnimationFrame(resolve));
    }
    const startedAt = performance.now();
    try {
      const response = await fetch('/api/reviews', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: payloadText,
        keepalive: Boolean(options.keepalive),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'HTTP ' + response.status);
      persistedPatches = structuredClone(result.patches || snapshotPatches);
      patches = mergePatchSets(patches, persistedPatches);
      const savedDeleteIds = new Set(snapshotDeleted.map(item => item.id));
      pendingDeletedReviews = pendingDeletedReviews.filter(item => !savedDeleteIds.has(item.id));
      const deletedIds = new Set(pendingDeletedReviews.map(item => item.patchId));
      patches = patches.filter(patch => !deletedIds.has(patch.id));
      currentSeedHash = result.stateHash;
      void saveDraft({ quiet: true, skipProjectSave: true });
      if (!quiet) {
        const elapsed = Number(result.elapsedMs ?? (performance.now() - startedAt));
        showToast('Saved ' + (result.recordsAdded ?? payload.events.length) + ' independent records.');
        setStatus('Saved ' + result.patchCount + ' discussions · ' + Number(elapsed).toFixed(1) + ' ms · ready for Git.');
      } else if (ui.draftStatus) {
        ui.draftStatus.textContent = 'Auto-saved ' + (result.recordsAdded ?? payload.events.length) + ' independent review records.';
      }
      renderPatches();
    } catch (error) {
      if (!quiet) showToast('Could not save discussions to the project: ' + error.message);
      if (ui.draftStatus) ui.draftStatus.textContent = 'Project autosave pending: ' + error.message + '. Recovery copy retained; queued deletions will be retried.';
    } finally {
      inFlightCreateIds.clear();
      projectSavePending = false;
      if (!quiet) {
        ui.saveProject.disabled = false;
        ui.saveProject.textContent = originalLabel;
      }
      if (projectSaveQueued) {
        projectSaveQueued = false;
        scheduleProjectSave();
      } else if (buildEventPayload().events.length) {
        scheduleProjectSave();
      }
    }
  }


  document.getElementById('doc-content')?.addEventListener('focusin', event => {
    const anchor = closestAnchor(event.target);
    if (anchor) lastFocusedAnchorId = anchor.dataset.anchorId;
  });
  document.getElementById('doc-content')?.addEventListener('pointerdown', event => {
    const anchor = closestAnchor(event.target);
    if (anchor) lastFocusedAnchorId = anchor.dataset.anchorId;
  });
  document.getElementById('doc-content')?.addEventListener('click', event => {
    const button = event.target.closest('[data-add-review]');
    if (!button) return;
    event.preventDefault();
    openInlineEditor(getAnchorElement(button.dataset.addReview), '');
  });
  ui.addSelection.addEventListener('pointerdown', () => { cachedSelectionTarget = getSelectionTarget(); });
  ui.addSelection.addEventListener('click', openSelectedOrFocused);
  ui.panelToggle.addEventListener('click', () => setSidebarOpen(!ui.sidebar.classList.contains('is-open')));
  ui.closePanel.addEventListener('click', () => setSidebarOpen(false));
  ui.openOnly.addEventListener('change', renderPatches);
  ui.copyJson.addEventListener('click', copyJson);
  ui.saveProject.addEventListener('click', () => saveToProject());

  window.addEventListener('pagehide', () => {
    const payload = JSON.stringify(buildEventPayload());
    try {
      localStorage.setItem(storageKey + ':emergency', JSON.stringify({
        format: 'designdocs-review-draft', schemaVersion: 1, projectId, documentId,
        documentVersion: DOCUMENT_VERSION, baseSeedHash: currentSeedHash,
        patches: structuredClone(patches), deletedReviews: structuredClone(pendingDeletedReviews),
      }));
    } catch (error) { console.error('Could not store local review recovery copy:', error); }
    try {
      if (JSON.parse(payload).events.length && navigator.sendBeacon) {
        navigator.sendBeacon('/api/reviews', new Blob([payload], { type: 'application/json' }));
      }
    } catch (error) { console.error('Could not send review changes on exit:', error); }
  });

  const activeDocLink = document.querySelector(`[data-doc-link="${documentId}"]`);
  if (activeDocLink) activeDocLink.setAttribute('aria-current', 'page');

  const seedNode = document.getElementById('review-seed');
  let seed = [];
  if (seedNode) {
    try {
      seed = JSON.parse(seedNode.textContent || '[]');
      if (!Array.isArray(seed)) throw new Error('Review seed must be an array.');
    } catch (error) {
      seed = [];
      showToast(`Could not load saved discussions: ${error.message}`);
    }
  }
  currentSeedHash = body.dataset.reviewStateHash || '';
  patches = seed;
  persistedPatches = structuredClone(seed);
  async function initializeReviewState() {
    const draft = await loadDraft();
    if (draft && (draft.patches?.length || draft.deletedReviews?.length)) {
      patches = mergePatchSets(patches, draft.patches || []);
      pendingDeletedReviews = Array.isArray(draft.deletedReviews) ? draft.deletedReviews : [];
      const deletedIds = new Set(pendingDeletedReviews.map(item => item.patchId));
      patches = patches.filter(patch => !deletedIds.has(patch.id));
      saveDraft({ quiet: true });
    }
    renderPatches();
    setupRelatedSectionLinks();
    if (storageAvailable) setStatus('Discussions loaded. Each change is saved as an independent Git record.');
  }
  initializeReviewState();
})();
