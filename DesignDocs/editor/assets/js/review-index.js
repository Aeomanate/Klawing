(() => {
  'use strict';

  function normaliseKey(value) {
    return String(value ?? '').toLocaleLowerCase('ru-RU').replace(/[ё]/g, 'е').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  }

  function blockText(node) {
    if (!node) return '';
    const visibleText = String(node.innerText || node.textContent || '').trim();
    if (visibleText) return visibleText.slice(0, 1200);
    const imageLabels = [...(node.querySelectorAll?.('img') || [])]
      .map((image) => image.alt || image.title || '')
      .filter(Boolean);
    if (imageLabels.length) return imageLabels.join(' ').slice(0, 1200);
    const svgLabels = [...(node.querySelectorAll?.('svg title') || [])]
      .map((title) => title.textContent || '')
      .filter(Boolean);
    return svgLabels.join(' ').slice(0, 1200);
  }

  function hashText(value) {
    const normalized = normaliseKey(value);
    let hash = 2166136261;
    for (let index = 0; index < normalized.length; index += 1) {
      hash ^= normalized.charCodeAt(index);
      hash = Math.imul(hash, 16777619) >>> 0;
    }
    return hash.toString(16).padStart(8, '0');
  }

  function create(root, normaliseText) {
    const chapters = [];
    const paragraphsByHeading = new Map();
    const chapterByKey = new Map();
    const paragraphsByText = new Map();
    const blocksByHash = new Map();
    const anchorById = new Map();
    const chapterByNode = new WeakMap();
    let currentChapter = null;
    let paragraphNumber = 0;

    for (const node of root.querySelectorAll('[data-anchor-id]')) {
      const anchorId = node.dataset.anchorId;
      if (anchorId) anchorById.set(anchorId, node);
      if (node.tagName === 'H1') {
        paragraphNumber = 0;
        const title = normaliseText(node.innerText || node.textContent, 180);
        const key = normaliseKey(title);
        currentChapter = { number: chapters.length + 1, heading: node, title, key, anchorId };
        chapters.push(currentChapter);
        chapterByKey.set(key, currentChapter);
        paragraphsByHeading.set(node, []);
      }
      if (!currentChapter) continue;
      chapterByNode.set(node, currentChapter);
      const blockKey = normaliseKey(blockText(node));
      if (blockKey) {
        const blockHash = hashText(blockKey);
        if (!blocksByHash.has(blockHash)) blocksByHash.set(blockHash, []);
        blocksByHash.get(blockHash).push({ node, chapter: currentChapter, textKey: blockKey });
      }
      if (node.tagName !== 'P' || node.closest('table')) continue;
      paragraphNumber += 1;
      node.dataset.chapterNumber = String(currentChapter.number);
      node.dataset.paragraphNumber = String(paragraphNumber);
      const paragraphs = paragraphsByHeading.get(currentChapter.heading);
      paragraphs.push(node);
      const key = normaliseKey(node.innerText || node.textContent);
      if (key) {
        if (!paragraphsByText.has(key)) paragraphsByText.set(key, []);
        paragraphsByText.get(key).push(node);
      }
    }

    chapters.forEach((chapter) => {
      chapter.heading.dataset.chapterNumber = String(chapter.number);
      delete chapter.heading.dataset.paragraphNumber;
    });
    return { chapters, paragraphsByHeading, chapterByKey, paragraphsByText, blocksByHash, anchorById, chapterByNode };
  }

  function chapterForNode(node, index) {
    if (!node) return null;
    const anchor = node.matches?.('[data-anchor-id]') ? node : node.closest?.('[data-anchor-id]');
    if (anchor && index.chapterByNode.has(anchor)) return index.chapterByNode.get(anchor);
    let low = 0;
    let high = index.chapters.length - 1;
    let found = null;
    while (low <= high) {
      const middle = (low + high) >> 1;
      const heading = index.chapters[middle].heading;
      if (heading === node || (heading.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING)) {
        found = index.chapters[middle];
        low = middle + 1;
      } else high = middle - 1;
    }
    return found;
  }

  function resolve(patch, index) {
    if (patch.status !== 'open') return null;
    const target = patch.target || {};
    const savedPath = Array.isArray(target.sectionPath) ? target.sectionPath : [];
    const savedChapter = savedPath.find((item) => Number(item.level) === 1) || savedPath[0] || {};
    const preferredTitle = target.manualChapterTitle || target.chapterTitle || savedChapter.title || '';
    const preferredKey = normaliseKey(preferredTitle);
    const savedParagraphNumber = Number(target.paragraphNumber || 0);
    const savedChapterNumber = Number(target.chapterNumber || 0);
    const savedText = normaliseKey(target.blockText || '');
    const savedHash = String(target.blockHash || (savedText ? hashText(savedText) : '')).toLowerCase();
    const selectedText = normaliseKey(target.selectedText || '');
    const paragraphsFor = (chapter) => index.paragraphsByHeading.get(chapter?.heading) || [];
    const matchesText = (node) => {
      const current = normaliseKey(node?.innerText || node?.textContent || '');
      return !!current && ((savedText && current === savedText) || (selectedText && current.includes(selectedText)));
    };

    let chapter = preferredKey ? index.chapterByKey.get(preferredKey) || null : null;
    if (chapter && savedHash) {
      const matches = (index.blocksByHash.get(savedHash) || []).filter((item) =>
        item.chapter === chapter && item.textKey === savedText);
      if (matches.length === 1) {
        const anchor = matches[0].node;
        return {
          linked: true, chapter, anchor, anchorId: anchor.dataset.anchorId,
          paragraphNumber: anchor.tagName === 'P' ? Number(anchor.dataset.paragraphNumber || 0) || null : null,
        };
      }
    }
    if (!chapter && savedText) {
      const matches = index.paragraphsByText.get(savedText) || [];
      if (matches.length === 1) chapter = chapterForNode(matches[0], index);
    }
    if (!chapter && savedChapterNumber > 0 && savedParagraphNumber > 0) {
      const candidate = index.chapters[savedChapterNumber - 1];
      const paragraph = candidate ? paragraphsFor(candidate)[savedParagraphNumber - 1] : null;
      if (paragraph && matchesText(paragraph)) chapter = candidate;
    }
    if (!chapter) return { linked: false, chapter: null, anchor: null, anchorId: null, paragraphNumber: null };

    const paragraphs = paragraphsFor(chapter);
    let paragraph = savedParagraphNumber > 0 ? paragraphs[savedParagraphNumber - 1] || null : null;
    if (paragraph && !matchesText(paragraph)) paragraph = null;
    const anchor = paragraph || chapter.heading;
    return {
      linked: true,
      chapter,
      anchor,
      anchorId: anchor.dataset.anchorId,
      paragraphNumber: paragraph ? Number(paragraph.dataset.paragraphNumber || 0) || null : null,
    };
  }

  window.DesignDocsReviewIndex = { create, chapterForNode, resolve, hashText, blockText };
})();
