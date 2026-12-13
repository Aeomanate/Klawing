(() => {
  'use strict';
  const Dom = window.DesignDocsTranslationDom;
  const Context = window.DesignDocsTranslationContext;
  const Renderer = window.DesignDocsTranslationRenderer;
  const TableTranslator = window.DesignDocsTableDom;
  const Cache = window.DesignDocsTranslationCache;
  if (!Dom || !Context || !Renderer || !TableTranslator || !Cache) return;

  const body = document.body;
  const sourceLanguage = body.dataset.sourceLanguage || 'en';
  const defaultLanguage = body.dataset.defaultLanguage || body.dataset.targetLanguage || sourceLanguage;
  const targetLanguages = (body.dataset.targetLanguages || '').split(',').filter(Boolean);
  const ui = {
    status: document.getElementById('translation-status'), modelStatus: document.getElementById('model-status'), all: document.getElementById('translation-all'),
    cancel: document.getElementById('translation-cancel'), export: document.getElementById('translation-export'),
    import: document.getElementById('translation-import'), importFile: document.getElementById('translation-import-file'),
    model: document.getElementById('translation-model'), language: document.getElementById('language-switch'),
    languageSearch: document.getElementById('language-search'), languageOptions: document.getElementById('language-options'),
    version: document.getElementById('translation-version'),
    repairCache: document.getElementById('translation-repair-cache'),
    menuToggle: document.getElementById('translation-menu-toggle'),
    menu: document.getElementById('translation-toolbar'),
  };
  const documentVersion = body.dataset.documentVersion || '0.1';
  ui.menuToggle?.addEventListener('click', () => {
    const open = ui.menu?.hasAttribute('hidden');
    if (!ui.menu) return;
    if (open) ui.menu.removeAttribute('hidden'); else ui.menu.setAttribute('hidden', '');
    ui.menuToggle.setAttribute('aria-expanded', String(open));
  });
  const PROMPT_VERSION = '3';
  const metadata = {
    projectId: body.dataset.projectId, documentId: body.dataset.documentId,
    documentVersion, sourceRevision: body.dataset.sourceContentHash,
    releaseVersion: body.dataset.releaseVersion, sourceLanguageCode: sourceLanguage,
  };
  let cache = [];
  let activeLanguage = defaultLanguage;
  let activeController = null;
  let busy = false;
  let languageLoading = false;
  let languageTransitionId = 0;
  let translationVersion = null;
  let activeJob = null;
  let languageTransition = Promise.resolve();

  const normalise = node => (node?.innerText || node?.textContent || '').replace(/\s+/g, ' ').trim();
  const status = (message, kind = '') => {
    if (!ui.status) return;
    ui.status.textContent = message;
    ui.status.dataset.state = kind;
  };
  const sourceTextFor = node => Dom.extractProtectedText(node).text;
  const sourceHashFor = node => Cache.hash(sourceTextFor(node));
  const contextFor = node => Context.build(node, sourceTextFor(node));
  const contextHashFor = node => Cache.hash(contextFor(node));
  const blockTypeFor = node => node.matches('table') ? 'table' : node.tagName.toLowerCase();

  function findRecord(node, language = activeLanguage, includePartial = false) {
    const sourceHash = sourceHashFor(node);
    const contextHash = contextHashFor(node);
    const candidates = cache.filter(item => item.documentId === body.dataset.documentId
      && item.targetLanguageCode === language && item.sourceHash === sourceHash
      && (item.contextHash || '') === contextHash && (item.blockType || 'block') === blockTypeFor(node)
      && String(item.promptVersion || '1') === PROMPT_VERSION
      && (includePartial || item.blockType !== 'table' || item.complete !== false));
    const record = candidates.find(item => item.anchorId === node.dataset.anchorId) || candidates[0];
    if (!record) return null;
    record.lastAccessed = new Date().toISOString();
    return record;
  }

  function persist() { refreshControls(); }

  function missingTargets(language = activeLanguage) {
    return [...document.querySelectorAll('#doc-content [data-translation-target]')].filter(node =>
      !Renderer.isTargetLanguage(sourceTextFor(node), sourceLanguage, language) && !findRecord(node, language));
  }

  function refreshControls() {
    document.querySelectorAll('.translation-trigger').forEach(button => { button.disabled = busy || languageLoading; });
    if (ui.export) ui.export.disabled = cache.length === 0;
    if (ui.all) {
      const missing = missingTargets(activeLanguage).length;
      ui.all.textContent = missing ? `Translate into ${activeLanguage.toUpperCase()} (${missing} left)` : `${activeLanguage.toUpperCase()} translation ready`;
      ui.all.disabled = busy || languageLoading || activeLanguage === sourceLanguage || missing === 0;
    }
  }

  function renderRecord(node, record) {
    if (node.matches('table')) renderer.showTable(node, record);
    else renderer.showBlock(node, record);
  }

  async function saveRecord(record) {
    record.projectId = metadata.projectId;
    record.documentVersion = documentVersion;
    record.sourceRevision = metadata.sourceRevision;
    record.promptVersion = PROMPT_VERSION;
    record.lastAccessed = new Date().toISOString();
    const response = await fetch('/api/translation-cache', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ projectId: metadata.projectId, record }),
    });
    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      throw new Error(result.error || `SQLite cache returned HTTP ${response.status}.`);
    }
    const identity = Cache.identity(record);
    cache = cache.filter(item => Cache.identity(item) !== identity);
    cache.push(record);
    refreshControls();
    return true;
  }

  async function postTranslation(path, payload, signal) {
    const response = await fetch(path, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, signal,
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || `Translation service returned HTTP ${response.status}.`);
    return result;
  }

  async function requestTranslation(node, model, language, signal) {
    const existing = findRecord(node, language);
    if (existing) { renderRecord(node, existing); renderer.applyLanguage(language); return { cached: true }; }
    const extracted = Dom.extractProtectedText(node);
    const context = Context.build(node, extracted.text);
    const shared = {
      documentId: metadata.documentId, anchorId: node.dataset.anchorId,
      blockType: blockTypeFor(node), sectionPath: context,
      sourceLanguageCode: sourceLanguage, targetLanguageCode: language,
      source: extracted.text, sourceHash: Cache.hash(extracted.text), contextHash: Cache.hash(context),
    };
    if (node.matches('table')) {
      const previous = findRecord(node, language, true);
      const persistPartial = async ({ record }) => {
        record.cells = [...(previous?.cells || []).filter(old => !record.cells.some(item =>
          item.rowIndex === old.rowIndex && item.columnIndex === old.columnIndex)), ...record.cells];
        record.contextHash = shared.contextHash;
        record.projectId = metadata.projectId;
        record.complete = false;
        const persisted = saveRecord(record);
        renderer.showTable(node, record);
        renderer.applyLanguage(language);
        await persisted;
      };
      const result = await TableTranslator.translate(node, {
        Dom, Context, Renderer: renderer, body, model, signal, sourceLanguage,
        targetLanguage: language, hash: Cache.hash, documentVersion, onRow: persistPartial,
        existingCells: previous?.cells || [],
      });
      if (result.record) {
        result.record.cells = [...(previous?.cells || []).filter(old => !result.record.cells.some(item =>
          item.rowIndex === old.rowIndex && item.columnIndex === old.columnIndex)), ...result.record.cells];
        result.record.contextHash = shared.contextHash;
        result.record.projectId = metadata.projectId;
        result.record.complete = true;
        const persisted = saveRecord(result.record);
        renderer.showTable(node, result.record);
        renderer.applyLanguage(language);
        if (!await persisted) status('Table translation could not be saved to SQLite.', 'error');
        await saveSnapshot(language);
      }
      return result;
    }
    const result = await postTranslation('/api/translate', {
      model, sourceLanguageCode: sourceLanguage, targetLanguageCode: language,
      source: extracted.text, tokens: extracted.tokens, context,
    }, signal);
    const record = {
      ...shared, translation: result.text, model: result.model || model,
      elapsedMs: result.elapsedMs, promptTokens: result.promptTokens,
      outputTokens: result.outputTokens, createdAt: new Date().toISOString(),
    };
    const persisted = saveRecord(record);
    renderer.showBlock(node, record);
    renderer.applyLanguage(language);
    if (!await persisted) status('Paragraph translation could not be saved to SQLite.', 'error');
    await saveSnapshot(language);
    return result;
  }

  async function saveSnapshot(language) {
    const blocks = [...document.querySelectorAll('#doc-content [data-translation-target]')].map(node => ({
      anchorId: node.dataset.anchorId, sourceHash: sourceHashFor(node),
      translated: Boolean(Renderer.isTargetLanguage(sourceTextFor(node), sourceLanguage, language)
        || findRecord(node, language)),
      translationHash: Cache.hash(findRecord(node, language)?.translation
        || (node.matches('table') ? JSON.stringify(findRecord(node, language)?.cells || []) : '')),
    }));
    try {
      const result = await postTranslation('/api/translation-snapshot', {
        ...metadata, targetLanguageCode: language, blocks,
      });
      translationVersion = result.translationVersion;
      if (ui.version) ui.version.textContent = `${translationVersion} · ${result.translatedCount}/${result.blockCount}`;
    } catch (error) {
      if (ui.version) ui.version.textContent = 'Local snapshot unavailable';
      console.warn('Could not save translation snapshot:', error);
    }
  }

  function saveJob(patch = {}) {
    if (!activeJob) return;
    activeJob = { ...activeJob, ...patch, updatedAt: new Date().toISOString() };
  }

  function showPreviousJob() { /* Translation progress is page-local; completed records are stored in SQLite. */ }

  function installBlockControls() {
    document.querySelectorAll('#doc-content [data-translation-target]').forEach(node => {
      const wrapper = node.closest('.reviewable-wrap');
      if (!wrapper || wrapper.querySelector(`:scope > .translation-trigger[data-translation-for="${CSS.escape(node.dataset.anchorId)}"]`)) return;
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'translation-trigger';
      button.dataset.translationFor = node.dataset.anchorId;
      button.textContent = 'T';
      button.title = `Translate this ${blockTypeFor(node)} into the selected language`;
      button.setAttribute('aria-label', button.title);
      wrapper.append(button);
    });
  }

  async function translateTargets(nodes, language = activeLanguage) {
    if (busy || !nodes.length) return;
    await languageTransition;
    if (busy) return;
    language = activeLanguage;
    if (language === sourceLanguage) {
      status('Select a target language before translating a block.', 'warning');
      return;
    }
    busy = true;
    activeController = new AbortController();
    activeJob = { projectId: metadata.projectId, documentId: metadata.documentId,
      documentTitle: body.dataset.documentTitle || metadata.documentId, targetLanguageCode: language,
      total: nodes.length, completed: 0, state: 'running', startedAt: new Date().toISOString() };
    saveJob();
    if (ui.cancel) ui.cancel.hidden = false;
    try {
      const model = ui.model?.value;
      if (!model) throw new Error('No llama.cpp model is loaded. Start llama-server and refresh the page.');
      activeLanguage = language;
      if (ui.language) ui.language.value = language;
      renderer.applyLanguage(language);
      let completed = 0;
      const failures = [];
      for (const node of nodes) {
        if (activeController.signal.aborted) break;
        node.classList.add('translation-active');
        const activeWrapper = node.closest('.reviewable-wrap');
        activeWrapper?.classList.add('translation-active-wrap');
        try {
          const current = completed + failures.length + 1;
          status(`Translating ${current}/${nodes.length} into ${language.toUpperCase()} · ${normalise(node).slice(0, 65)}…`, 'busy');
          saveJob({ current, currentAnchorId: node.dataset.anchorId, completed, failures: failures.length });
          await requestTranslation(node, model, language, activeController.signal);
          completed++;
          saveJob({ completed, failures: failures.length, currentAnchorId: null });
        } catch (error) {
          if (error.name === 'AbortError') break;
          failures.push({ anchor: node.dataset.anchorId, message: error.message });
          saveJob({ completed, failures: failures.length, lastError: error.message });
          console.error('[Aeo DesignFlow] Paragraph translation failed', {
            anchorId: node.dataset.anchorId,
            documentId: metadata.documentId,
            sourceLanguage,
            targetLanguage: language,
            model,
            sourcePreview: sourceTextFor(node).slice(0, 300),
            errorName: error.name,
            errorMessage: error.message,
            errorStack: error.stack,
            error,
          });
        } finally {
          node.classList.remove('translation-active');
          activeWrapper?.classList.remove('translation-active-wrap');
        }
      }
      renderer.applyLanguage(language);
      await saveSnapshot(language);
      if (activeController.signal.aborted) {
        status(`Stopped after ${completed} successful block(s); ${failures.length} failed.`, 'warning');
        saveJob({ state: 'interrupted', completed, failures: failures.length, message: `Translation stopped: ${completed}/${nodes.length} block(s) completed.` });
      } else if (failures.length) {
        status(`Translation pass finished: ${completed} succeeded, ${failures.length} failed. First error: ${failures[0].message}`, 'warning');
        saveJob({ state: 'failed', completed, failures: failures.length, message: `Translation finished with errors: ${completed}/${nodes.length} block(s) completed; ${failures.length} failed.` });
      } else {
        status(`Translation complete: ${completed} block(s) · ${translationVersion || 'snapshot pending'}.`, 'success');
        saveJob({ state: 'complete', completed, failures: 0, message: `Translation complete: ${completed}/${nodes.length} block(s) in ${language.toUpperCase()}.` });
      }
    } catch (error) {
      status(error.name === 'AbortError' ? 'Translation cancelled.' : error.message, 'error');
      saveJob({ state: 'failed', message: error.message });
    } finally {
      busy = false; activeController = null;
      if (ui.cancel) ui.cancel.hidden = true;
      refreshControls();
    }
  }

  async function repairTableCache() {
    if (busy) return;
    if (activeLanguage === sourceLanguage) {
      status('Select a target language before repairing table translations.', 'warning');
      return;
    }
    const tables = [...document.querySelectorAll('#doc-content table[data-translation-target]')];
    const needsTranslation = [];
    let migrated = 0;
    for (const table of tables) {
      const anchorId = table.dataset.anchorId;
      const currentSource = sourceTextFor(table);
      const context = contextFor(table);
      const currentHash = Cache.hash(currentSource);
      const contextHash = Cache.hash(context);
      const currentRows = [...table.querySelectorAll('tr')];
      const candidates = cache.filter(item => item.documentId === metadata.documentId
        && item.targetLanguageCode === activeLanguage && item.anchorId === anchorId
        && item.blockType === 'table' && item.cells?.length);
      const old = candidates.find(item => item.sourceHash === currentHash && item.contextHash === contextHash)
        || candidates.sort((a, b) => (b.cells?.length || 0) - (a.cells?.length || 0))[0];
      if (!old) continue;
      const reusable = [];
      for (const cell of old.cells) {
        const sourceCell = currentRows[cell.rowIndex - 1]?.querySelectorAll(':scope > th, :scope > td')[cell.columnIndex - 1];
        if (!sourceCell) continue;
        const extracted = Dom.extractProtectedText(sourceCell);
        const namespaced = renderer.namespaceExtractedTokens(extracted, `ROW${cell.rowIndex}_COL${cell.columnIndex}`);
        if (namespaced.text === cell.source) reusable.push(cell);
      }
      const repaired = {
        ...old, source: currentSource, sourceHash: currentHash, contextHash,
        sectionPath: context, cells: reusable, complete: false,
        promptVersion: PROMPT_VERSION, updatedAt: new Date().toISOString(),
      };
      cache = cache.filter(item => Cache.identity(item) !== Cache.identity(old));
      const pending = saveRecord(repaired);
      await pending;
      migrated++;
      if (reusable.length < currentRows.reduce((sum, row) => sum + [...row.querySelectorAll(':scope > th, :scope > td')].filter(cell => {
        const text = Dom.extractProtectedText(cell).text.replace(/⟦DD_[^⟧]+⟧/g, '').replace(/[\s\d\p{P}\p{S}_]+/gu, '');
        return Boolean(text) && !Renderer.isTargetLanguage(text, sourceLanguage, activeLanguage);
      }).length, 0)) needsTranslation.push(table);
    }
    status(`Reconciled ${migrated} cached table(s); ${needsTranslation.length} table(s) need missing cells translated.`, 'success');
    if (needsTranslation.length) await translateTargets(needsTranslation, activeLanguage);
    else await renderCachedBlocks(activeLanguage);
  }

  function exportCache() { return Cache.createExport(metadata, cache); }
  async function mergeCacheData(data) {
    const imported = Cache.merge([], data, metadata);
    for (const record of imported) await saveRecord(record);
  }

  async function loadLocalCache(language) {
    const query = new URLSearchParams({ documentId: metadata.documentId, language });
    const response = await fetch(`/api/translation-cache?${query}`);
    if (!response.ok) throw new Error(`Local cache returned HTTP ${response.status}.`);
    const payload = await response.json();
    const imported = { format: 'designdocs-translation-cache', schemaVersion: 2,
      projectId: metadata.projectId, documentId: metadata.documentId, translations: payload.translations || [] };
    cache = Cache.merge(cache, imported, metadata);
  }

  async function loadSnapshot(language) {
    const query = new URLSearchParams({ documentId: metadata.documentId, language });
    const response = await fetch(`/api/translation-snapshot?${query}`);
    if (!response.ok) return;
    const result = await response.json();
    const snapshot = result.snapshot;
    if (snapshot && ui.version) {
      translationVersion = snapshot.translationVersion;
      ui.version.textContent = `${snapshot.translationVersion} · ${snapshot.translatedCount}/${snapshot.blockCount}`;
    }
  }

  async function renderCachedBlocks(language) {
    const nodes = [...document.querySelectorAll('#doc-content [data-translation-target]')];
    const touched = new Map();
    const batchSize = 32;
    for (let offset = 0; offset < nodes.length; offset += batchSize) {
      const end = Math.min(nodes.length, offset + batchSize);
      for (let index = offset; index < end; index++) {
        const node = nodes[index];
        const record = findRecord(node, language, true);
        if (record) {
          renderRecord(node, record);
          touched.set(Cache.identity(record), {
            projectId: metadata.projectId, documentId: metadata.documentId,
            targetLanguageCode: record.targetLanguageCode, sourceHash: record.sourceHash,
            contextHash: record.contextHash || '', blockType: record.blockType || 'block',
            promptVersion: record.promptVersion || '1',
          });
        }
      }
      if (end < nodes.length) {
        status(`Applying ${language.toUpperCase()} translations · ${end}/${nodes.length} document blocks…`, 'busy');
        await new Promise(resolve => requestAnimationFrame(resolve));
      }
    }
    if (touched.size) {
      try {
        await postTranslation('/api/translation-cache/touch', {
          projectId: metadata.projectId, documentId: metadata.documentId, records: [...touched.values()],
        });
      } catch (error) {
        console.warn('[Aeo DesignFlow] Could not refresh translation cache LRU timestamps', error);
      }
    }
    persist();
  }

  async function importCache(file) {
    await mergeCacheData(JSON.parse(await file.text()));
    await renderCachedBlocks(activeLanguage);
    renderer.applyLanguage(activeLanguage);
    await saveSnapshot(activeLanguage);
  }

  async function loadModelsWithRetry() {
    const maxAttempts = 20;
    let lastError = new Error('No model is loaded in llama-server.');
    for (let attempt = 1; attempt <= maxAttempts; attempt++) {
      try {
        const response = await fetch('/api/models');
        const payload = await response.json().catch(() => ({}));
        if (response.ok && payload.configured === false) return payload;
        if (response.ok && Array.isArray(payload.models) && payload.models.length) return payload;
        lastError = new Error(payload.error || (response.ok
          ? 'No model is loaded in llama-server.' : `HTTP ${response.status}`));
      } catch (error) {
        lastError = error;
      }
      if (attempt < maxAttempts) {
        if (ui.modelStatus) ui.modelStatus.textContent = `Waiting for llama.cpp… ${attempt}/${maxAttempts}`;
        await new Promise(resolve => setTimeout(resolve, 2000));
      }
    }
    throw lastError;
  }

  async function loadLanguages() {
    const response = await fetch('/api/languages');
    if (!response.ok) throw new Error(`Language list returned HTTP ${response.status}.`);
    const payload = await response.json();
    const languages = payload.languages || [];
    if (ui.languageOptions) {
      ui.languageOptions.replaceChildren(...languages.map(language => {
        const option = document.createElement('option');
        option.value = language.name === language.englishName
          ? language.name : `${language.name} (${language.englishName})`;
        return option;
      }));
    }
    if (ui.languageSearch) {
      ui.languageSearch.addEventListener('change', () => {
        const query = ui.languageSearch.value.trim().toLocaleLowerCase();
        const match = languages.find(item => item.name.toLocaleLowerCase() === query
          || item.englishName.toLocaleLowerCase() === query
          || `${item.name} (${item.englishName})`.toLocaleLowerCase() === query
          || item.code.toLocaleLowerCase() === query);
        if (match && ui.language) {
          ui.language.value = match.code;
          ui.language.dispatchEvent(new Event('change'));
        }
      });
    }
    return languages;
  }

  window.addEventListener('pagehide', () => {
    if (activeJob?.state === 'running') {
      saveJob({ state: 'interrupted', message: `Translation interrupted while leaving ${activeJob.documentTitle}: ${activeJob.completed || 0}/${activeJob.total} block(s) completed.` });
    }
  });

  ui.language?.addEventListener('change', () => {
    const requestedLanguage = ui.language.value;
    if (busy) {
      ui.language.value = activeLanguage;
      status('Finish or cancel the current translation before switching languages.', 'warning');
      return;
    }
    activeLanguage = requestedLanguage;
    if (ui.all) ui.all.textContent = `Loading ${activeLanguage.toUpperCase()}…`;
    const transitionId = ++languageTransitionId;
    languageLoading = true;
    refreshControls();
    status(`Loading ${activeLanguage.toUpperCase()} translation and local cache…`, 'busy');
    languageTransition = (async () => {
      const language = requestedLanguage;
      try {
        await loadLocalCache(language);
        if (transitionId !== languageTransitionId) return;
        status(`Loaded ${cache.filter(item => item.targetLanguageCode === language).length} cached ${language.toUpperCase()} translation records. Applying them…`, 'busy');
        await renderCachedBlocks(language);
        if (transitionId !== languageTransitionId) return;
        await loadSnapshot(language);
        if (language !== sourceLanguage) await saveSnapshot(language);
        else if (ui.version) ui.version.textContent = 'Source document · no translation version';
        if (transitionId !== languageTransitionId) return;
        renderer.applyLanguage(language);
        status(`${language.toUpperCase()} ready · cached translations applied.`, 'success');
      } catch (error) {
        if (transitionId === languageTransitionId) status(`Could not load ${language.toUpperCase()} translation: ${error.message}`, 'error');
      } finally {
        if (transitionId === languageTransitionId) {
          languageLoading = false;
          refreshControls();
        }
      }
    })();
  });
  ui.all?.addEventListener('click', () => translateTargets(missingTargets(activeLanguage), activeLanguage));
  document.getElementById('doc-content')?.addEventListener('click', event => {
    const button = event.target.closest('.translation-trigger');
    if (!button || busy) return;
    const node = [...document.querySelectorAll('#doc-content [data-translation-target]')]
      .find(item => item.dataset.anchorId === button.dataset.translationFor);
    if (node) translateTargets([node], activeLanguage);
  });
  ui.cancel?.addEventListener('click', () => activeController?.abort());
  // Leaving the page (including a direct GDD/TDD tab switch) must stop the
  // active request and prevent the old translation queue from continuing.
  window.addEventListener('pagehide', () => activeController?.abort(), { once: true });
  ui.export?.addEventListener('click', () => Cache.download(exportCache(), `${metadata.documentId}-translations.json`));
  ui.repairCache?.addEventListener('click', () => repairTableCache().catch(error => status(`Table cache repair failed: ${error.message}`, 'error')));
  ui.import?.addEventListener('click', () => ui.importFile?.click());
  ui.importFile?.addEventListener('change', async () => {
    const file = ui.importFile.files?.[0];
    if (!file) return;
    try { await importCache(file); status(`Imported translation cache: ${file.name}.`, 'success'); }
    catch (error) { status(error.message, 'error'); }
    ui.importFile.value = '';
  });

  const renderer = Renderer.create({
    Dom, ui, sourceLanguage, targetLanguage: defaultLanguage,
    getCurrentLanguage: () => activeLanguage,
    setCurrentLanguage: language => { activeLanguage = language; },
    sourceTextFor, status, refreshControls,
  });

  installBlockControls();
  const contentRoot = document.getElementById('doc-content');
  if (contentRoot && typeof MutationObserver !== 'undefined') {
    const targetObserver = new MutationObserver(records => {
      const addedTargets = records.some(record => [...record.addedNodes].some(node =>
        node.nodeType === Node.ELEMENT_NODE
          && (node.matches('[data-translation-target]') || node.querySelector('[data-translation-target]'))));
      if (!addedTargets) return;
      installBlockControls();
      refreshControls();
    });
    targetObserver.observe(contentRoot, { childList: true, subtree: true });
  }
  showPreviousJob();

  (async () => {
    try {
      const languages = await loadLanguages();
      const permitted = new Set(languages.map(item => item.code));
      activeLanguage = permitted.has(defaultLanguage) ? defaultLanguage : sourceLanguage;
      if (ui.language) ui.language.value = activeLanguage;
      for (const language of targetLanguages) await loadLocalCache(language).catch(error => console.warn(error));
      await renderCachedBlocks(activeLanguage);
      await loadSnapshot(activeLanguage);
      if (activeLanguage !== sourceLanguage) await saveSnapshot(activeLanguage);
      else if (ui.version) ui.version.textContent = 'Source document · no translation version';
      renderer.applyLanguage(activeLanguage);
      let installed = [];
      try {
        const payload = await loadModelsWithRetry();
        installed = payload.models || [];
        if (payload.configured === false && ui.modelStatus) ui.modelStatus.textContent = 'Auto-start disabled: set llamaServer.executable and llamaServer.model in designdocs.config.json.';
      } catch (error) {
        if (ui.modelStatus) ui.modelStatus.textContent = `llama.cpp unavailable: ${error.message}. Check the local config and startup log.`;
      }
      ui.model?.replaceChildren();
      if (!installed.length) {
        const option = document.createElement('option');
        option.value = ''; option.textContent = 'No model loaded'; ui.model?.append(option);
        if (ui.modelStatus && !ui.modelStatus.textContent) ui.modelStatus.textContent = 'No model is loaded in llama-server. Check the workspace startup log.';
      } else {
        installed.forEach((id, index) => {
          const option = document.createElement('option');
          option.value = id; option.textContent = id; option.selected = index === 0;
          ui.model?.append(option);
        });
        if (ui.modelStatus) ui.modelStatus.textContent = `llama.cpp ready · ${installed.length} model(s).`;
      }
    } catch (error) {
      status(`Translation interface unavailable: ${error.message}. SQLite translations remain available.`, 'warning');
      renderer.applyLanguage(sourceLanguage);
    }
    refreshControls();
    showPreviousJob();
  })();
})();
