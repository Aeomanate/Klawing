(() => {
  'use strict';

  const normalise = value => String(value ?? '').replace(/\s+/g, ' ').trim();
  const readText = node => normalise(node?.innerText || node?.textContent || '');

  function headingPath(target) {
    const headings = [...document.querySelectorAll('#doc-content h1,#doc-content h2,#doc-content h3,#doc-content h4,#doc-content h5,#doc-content h6')];
    const ancestry = [];
    for (const heading of headings) {
      if (heading !== target && (target.compareDocumentPosition(heading) & Node.DOCUMENT_POSITION_FOLLOWING)) break;
      const level = Number(heading.tagName.slice(1));
      while (ancestry.length && ancestry[ancestry.length - 1].level >= level) ancestry.pop();
      ancestry.push({ level, label: `${heading.tagName}: ${readText(heading)}` });
      if (heading === target) break;
    }
    return ancestry.slice(-5).map(item => item.label);
  }

  function glossaryTable() {
    const heading = [...document.querySelectorAll('#doc-content h1,#doc-content h2,#doc-content h3,#doc-content h4,#doc-content h5,#doc-content h6')]
      .find(item => /^(термины|terms|glossary)$/i.test(readText(item)));
    if (!heading) return null;
    let sibling = heading.closest('.reviewable-wrap')?.nextElementSibling || heading.nextElementSibling;
    while (sibling && !sibling.matches('table') && !sibling.querySelector?.('table')) {
      if (sibling.matches?.('h1,h2,h3,h4,h5,h6') || sibling.querySelector?.('h1,h2,h3,h4,h5,h6')) return null;
      sibling = sibling.nextElementSibling;
    }
    return sibling?.matches('table') ? sibling : sibling?.querySelector('table') || null;
  }

  function relevantTerms(table, sourceText) {
    if (!table || !sourceText) return [];
    const source = normalise(sourceText).toLocaleLowerCase();
    return [...table.querySelectorAll('tr')].slice(1).map(row => {
      const cells = [...row.querySelectorAll(':scope > th, :scope > td')];
      if (cells.length < 2) return null;
      const term = readText(cells[0]);
      const definition = readText(cells[1]);
      return term && definition && source.includes(term.toLocaleLowerCase()) ? `- ${term} → ${definition}` : null;
    }).filter(Boolean).slice(0, 8);
  }

  function build(target, sourceText = '') {
    const headings = headingPath(target);
    const glossary = glossaryTable();
    const isGlossary = Boolean(glossary && (target === glossary || target.contains?.(glossary) || glossary.contains(target)));
    const terms = isGlossary ? [] : relevantTerms(glossary, sourceText);
    const parts = [];
    if (headings.length) parts.push(headings.join('\n'));
    if (terms.length) parts.push(`Relevant terminology (reference only):\n${terms.join('\n')}`);
    return parts.join('\n\n');
  }

  window.DesignDocsTranslationContext = Object.freeze({ build });
})();
