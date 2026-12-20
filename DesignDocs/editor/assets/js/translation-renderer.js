(() => {
  'use strict';

  function isTargetLanguage(source, sourceCode, targetCode) {
    if (targetCode !== 'en') return false;
    const sample = String(source || '').replace(/⟦DD_[^⟧]+⟧/g, ' ');
    const letters = sample.match(/[\p{L}]/gu) || [];
    if (letters.length < 4) return false;
    const cyrillic = (sample.match(/[\u0400-\u04ff]/g) || []).length;
    const latin = (sample.match(/[A-Za-z]/g) || []).length;
    return latin / letters.length > 0.75 && cyrillic / letters.length < 0.05;
  }

  function create({ Dom, ui, sourceLanguage, targetLanguage,
                    getCurrentLanguage, setCurrentLanguage, sourceTextFor, status, refreshControls }) {
    function directHost(wrapper, anchorId, language) {
      return [...wrapper.querySelectorAll(':scope > .translation-result-host')]
        .find(node => node.dataset.translationFor === anchorId && node.dataset.language === language);
    }

    function makeHost(wrapper, anchorId, language) {
      directHost(wrapper, anchorId, language)?.remove();
      const host = document.createElement('div');
      host.className = 'translation-result-host';
      host.dataset.translationFor = anchorId;
      host.dataset.language = language;
      wrapper.append(host);
      return { host, content: host };
    }

    function namespaceExtractedTokens(extracted, prefix) {
      const tokenMap = new Map();
      extracted.tokens.forEach((token, index) => tokenMap.set(token, `⟦DD_${prefix}_${index}⟧`));
      let source = extracted.text;
      for (const [oldToken, newToken] of tokenMap) source = source.replaceAll(oldToken, newToken);
      const replacements = extracted.replacements.map(item => ({ ...item, token: tokenMap.get(item.token) }));
      return { text: source, tokens: [...tokenMap.values()], replacements };
    }

    function showBlock(node, record) {
      const wrapper = node.closest('.reviewable-wrap');
      if (!wrapper) return;
      const result = makeHost(wrapper, node.dataset.anchorId, record.targetLanguageCode);
      const translated = node.cloneNode(false);
      translated.removeAttribute('id');
      translated.removeAttribute('data-anchor-id');
      translated.removeAttribute('data-translation-target');
      translated.removeAttribute('data-related-sections');
      translated.classList.remove('translation-active', 'translation-source-hidden');
      const extracted = Dom.extractProtectedText(node);
      Dom.renderTranslatedContent(translated, record.translation, extracted.replacements);
      result.content.append(translated);
      result.host.hidden = getCurrentLanguage() === sourceLanguage || getCurrentLanguage() !== record.targetLanguageCode;
    }

    function showTable(table, record) {
      const wrapper = table.closest('.reviewable-wrap');
      if (!wrapper) return;
      const clone = table.cloneNode(true);
      clone.removeAttribute('data-anchor-id'); clone.removeAttribute('id'); clone.removeAttribute('data-translation-target');
      clone.classList.remove('translation-active', 'translation-source-hidden');
      clone.querySelectorAll('[data-anchor-id],[data-translation-target],[id]').forEach(node => {
        node.removeAttribute('data-anchor-id'); node.removeAttribute('data-translation-target'); node.removeAttribute('id');
      });
      const rows = [...clone.querySelectorAll('tr')];
      const sourceRows = [...table.querySelectorAll('tr')];
      for (const item of record.cells || []) {
        const row = rows[item.rowIndex - 1];
        const cell = row?.querySelectorAll(':scope > th, :scope > td')[item.columnIndex - 1];
        const sourceCell = sourceRows[item.rowIndex - 1]?.querySelectorAll(':scope > th, :scope > td')[item.columnIndex - 1];
        if (!cell || !sourceCell) continue;
        const extracted = Dom.extractProtectedText(sourceCell);
        const namespaced = namespaceExtractedTokens(extracted, item.tokenPrefix);
        cell.replaceChildren();
        Dom.renderTranslatedContent(cell, item.translation, namespaced.replacements);
      }
      const result = makeHost(wrapper, table.dataset.anchorId, record.targetLanguageCode);
      result.host.classList.add('translation-table-result');
      const scroll = document.createElement('div');
      scroll.className = 'table-scroll';
      scroll.append(clone);
      result.content.append(scroll);
      result.host.hidden = getCurrentLanguage() === sourceLanguage || getCurrentLanguage() !== record.targetLanguageCode;
    }

    function applyLanguage(language) {
      setCurrentLanguage(language);
      document.documentElement.lang = language;
      if (ui.language && ui.language.value !== language) ui.language.value = language;
      const isSource = language === sourceLanguage;
      let missing = 0;
      document.querySelectorAll('#doc-content [data-translation-target]').forEach(node => {
        const wrapper = node.closest('.reviewable-wrap');
        const anchorId = node.dataset.anchorId;
        let host = null;
        if (!isSource && wrapper) host = directHost(wrapper, anchorId, language);
        const alreadyTargetLanguage = !isSource && isTargetLanguage(sourceTextFor(node), sourceLanguage, language);
        if (isSource) {
          const translated = wrapper?.querySelector(`:scope > .translation-result-host[data-translation-for="${CSS.escape(anchorId)}"] > [id]`);
          if (translated?.id && !node.id) { node.id = translated.id; translated.removeAttribute('id'); }
          node.classList.remove('translation-source-hidden');
        } else if (host || alreadyTargetLanguage) {
          if (host && node.id) {
            const translated = host.querySelector(':scope > [id]');
            if (translated && !translated.id) { translated.id = node.id; node.removeAttribute('id'); }
          }
          node.classList.toggle('translation-source-hidden', Boolean(host));
        } else {
          node.classList.remove('translation-source-hidden');
          missing++;
        }
        wrapper?.querySelectorAll(':scope > .translation-result-host').forEach(item => {
          item.hidden = isSource || item.dataset.language !== language;
        });
      });
      if (!isSource) status(`${language.toUpperCase()} view: ${missing} block(s) still need translation.`, missing ? 'warning' : 'success');
      else status(`Source view · ${sourceLanguage.toUpperCase()}. SQLite translation cache is retained across document revisions.`);
      refreshControls();
    }

    return Object.freeze({ showBlock, showTable, applyLanguage, namespaceExtractedTokens, isTargetLanguage });
  }

  window.DesignDocsTranslationRenderer = Object.freeze({ create, isTargetLanguage });
})();
