(() => {
  'use strict';

  const SCHEMA_VERSION = 2;
  const DEFAULT_CAPACITY = 3000;

  function hash(value) {
    let first = 2166136261;
    let second = 5381;
    const source = String(value ?? '');
    for (let index = 0; index < source.length; index++) {
      const code = source.charCodeAt(index);
      first = Math.imul(first ^ code, 16777619);
      second = Math.imul(second, 33) ^ code;
    }
    return (first >>> 0).toString(16).padStart(8, '0')
      + (second >>> 0).toString(16).padStart(8, '0');
  }

  function identity(item) {
    return [item.documentId, item.targetLanguageCode, item.sourceHash,
      item.contextHash || '', item.blockType || 'block', item.promptVersion || '1'].join('|');
  }

  function trimLru(items, capacity = DEFAULT_CAPACITY) {
    return [...items]
      .sort((left, right) => Date.parse(right.lastAccessed || right.createdAt || 0)
        - Date.parse(left.lastAccessed || left.createdAt || 0))
      .slice(0, Math.max(100, capacity));
  }

  function merge(current, data, metadata) {
    if (data.format !== 'designdocs-translation-cache'
      || data.schemaVersion !== SCHEMA_VERSION
      || data.projectId !== metadata.projectId
      || data.documentId !== metadata.documentId
      || !Array.isArray(data.translations)) {
      throw new Error('This is not a compatible translation cache for this project.');
    }
    const merged = new Map(current.map(item => [identity(item), item]));
    for (const item of data.translations) {
      if (item.documentId !== metadata.documentId || !item.targetLanguageCode
        || !/^[0-9a-f]{16}$/.test(String(item.sourceHash || ''))
        || !/^[0-9a-f]{16}$/.test(String(item.contextHash || ''))) continue;
      merged.set(identity(item), { ...item, lastAccessed: new Date().toISOString() });
    }
    return trimLru([...merged.values()]);
  }

  function createExport(metadata, translations) {
    return {
      format: 'designdocs-translation-cache', schemaVersion: SCHEMA_VERSION,
      ...metadata, exportedAt: new Date().toISOString(), translations: trimLru(translations),
    };
  }

  function download(data, filename) {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url; link.download = filename; link.click(); URL.revokeObjectURL(url);
  }



  window.DesignDocsTranslationCache = Object.freeze({
    hash, identity, trimLru, merge, createExport, download,
  });
})();
