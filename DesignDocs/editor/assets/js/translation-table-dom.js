(() => {
  'use strict';

  async function translate(table, options) {
    const { Dom, Context, body, model, signal, sourceLanguage, targetLanguage } = options;
    const source = Dom.extractProtectedText(table).text;
    const rows = [...table.querySelectorAll('tr')];
    const jobsByRow = new Map();
    for (let rowIndex = 0; rowIndex < rows.length; rowIndex++) {
      const rowCells = [...rows[rowIndex].querySelectorAll(':scope > th, :scope > td')];
      for (let columnIndex = 0; columnIndex < rowCells.length; columnIndex++) {
        const extracted = Dom.extractProtectedText(rowCells[columnIndex]);
        const translatable = extracted.text.replace(/⟦DD_[^⟧]+⟧/g, '').replace(/[\s\d\p{P}\p{S}_]+/gu, '');
        if (!translatable || options.Renderer.isTargetLanguage(extracted.text, sourceLanguage, targetLanguage)) continue;
        const prefix = `ROW${rowIndex + 1}_COL${columnIndex + 1}`;
        const namespaced = options.Renderer.namespaceExtractedTokens(extracted, prefix);
        const lines = namespaced.text.split('\n');
        lines.forEach((line, lineIndex) => {
          const lineTokens = namespaced.tokens.filter(token => line.includes(token));
          const lineText = line.replace(/⟦DD_[^⟧]+⟧/g, '').replace(/[\s\d\p{P}\p{S}_]+/gu, '');
          if (!lineText && !lineTokens.length) return;
          const job = {
            rowIndex: rowIndex + 1, columnIndex: columnIndex + 1, tokenPrefix: prefix,
            lineIndex, lineCount: lines.length, cellSource: namespaced.text,
            source: line, tokens: lineTokens,
            startToken: `⟦DD_${prefix}_START⟧`, endToken: `⟦DD_${prefix}_END⟧`,
          };
          if (!jobsByRow.has(rowIndex + 1)) jobsByRow.set(rowIndex + 1, []);
          jobsByRow.get(rowIndex + 1).push(job);
        });
      }
    }
    if (!jobsByRow.size) return { skipped: true };
    const context = Context.build(table, source);
    const existingCells = options.existingCells || [];
    const existingKeys = new Set(existingCells.map(item => `${item.rowIndex}:${item.columnIndex}`));
    for (const [rowIndex, rowJobs] of jobsByRow) {
      jobsByRow.set(rowIndex, rowJobs.filter(job => !existingKeys.has(`${job.rowIndex}:${job.columnIndex}`)));
    }
    for (const [rowIndex, rowJobs] of [...jobsByRow]) if (!rowJobs.length) jobsByRow.delete(rowIndex);
    const accumulated = [];
    let elapsedMs = 0;
    let promptTokens = 0;
    let outputTokens = 0;
    const baseRecord = {
      documentId: body.dataset.documentId,
      documentVersion: body.dataset.documentVersion || body.dataset.sourceRevision || '0.1',
      anchorId: table.dataset.anchorId, blockType: 'table',
      tableKind: table.dataset.tableKind || 'generic', sectionPath: context,
      sourceLanguageCode: sourceLanguage, targetLanguageCode: targetLanguage,
      source, sourceHash: options.hash(source), cells: [], complete: false,
      model, createdAt: new Date().toISOString(),
    };

    // One request per row makes every validated row independently renderable and cacheable.
    for (const [rowIndex, cells] of jobsByRow) {
      if (signal?.aborted) throw new DOMException('Translation cancelled.', 'AbortError');
      const wrapper = table.closest('.reviewable-wrap');
      wrapper?.classList.add('translation-active-wrap');
      const visibleHost = wrapper?.querySelector(`:scope > .translation-result-host[data-language="${CSS.escape(targetLanguage)}"]`);
      const visibleRow = visibleHost?.querySelectorAll('tr')[rowIndex - 1];
      const sourceRow = rows[rowIndex - 1];
      sourceRow?.classList.add('translation-row-active');
      visibleRow?.classList.add('translation-row-active');
      try {
      let response;
      response = await fetch('/api/translate-table', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, signal,
        body: JSON.stringify({
          model, sourceLanguageCode: sourceLanguage, targetLanguageCode: targetLanguage,
          tableKind: table.dataset.tableKind || 'general', context: `${context}\nRow ${rowIndex}`, cells,
        }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || `Translation service returned HTTP ${response.status}.`);
      accumulated.push(...(result.cells || []));
      const groupedCells = new Map();
      for (const item of accumulated) {
        const key = `${item.rowIndex}:${item.columnIndex}`;
        if (!groupedCells.has(key)) groupedCells.set(key, { ...item, translationLines: [] });
        const target = groupedCells.get(key);
        target.translationLines[item.lineIndex || 0] = item.translation;
        target.source = item.cellSource || target.source;
        target.lineCount = item.lineCount || target.lineCount || 1;
      }
      const renderableCells = [...groupedCells.values()].map(item => ({
        ...item, translation: Array.from({ length: item.lineCount || item.translationLines.length }, (_, index) => item.translationLines[index] || '').join('\n'),
      }));
      elapsedMs += Number(result.elapsedMs || 0);
      promptTokens += Number(result.promptTokens || 0);
      outputTokens += Number(result.outputTokens || 0);
      const progressRecord = {
        ...baseRecord, cells: renderableCells, complete: false,
        model: result.model || model, elapsedMs, promptTokens: promptTokens || null,
        outputTokens: outputTokens || null, updatedAt: new Date().toISOString(),
      };
      await options.onRow?.({ rowIndex, record: progressRecord, completedRows: accumulated.length });
      wrapper?.classList.remove('translation-active-wrap');
      sourceRow?.classList.remove('translation-row-active');
      wrapper?.querySelectorAll(':scope > .translation-result-host tr.translation-row-active').forEach(row => row.classList.remove('translation-row-active'));
      } finally {
        wrapper?.classList.remove('translation-active-wrap');
        sourceRow?.classList.remove('translation-row-active');
        wrapper?.querySelectorAll(':scope > .translation-result-host tr.translation-row-active').forEach(row => row.classList.remove('translation-row-active'));
      }
    }

    return {
      cells: [...new Map(accumulated.map(item => [`${item.rowIndex}:${item.columnIndex}`, item])).values()].map(item => {
        const related = accumulated.filter(value => value.rowIndex === item.rowIndex && value.columnIndex === item.columnIndex);
        const lines = []; related.forEach(value => { lines[value.lineIndex || 0] = value.translation; });
        return { ...item, source: item.cellSource || item.source, translation: Array.from({ length: item.lineCount || lines.length }, (_, index) => lines[index] || '').join('\n') };
      }), model, elapsedMs, promptTokens: promptTokens || null,
      outputTokens: outputTokens || null,
      record: {
        ...baseRecord, cells: [...new Map(accumulated.map(item => [`${item.rowIndex}:${item.columnIndex}`, item])).values()].map(item => {
          const related = accumulated.filter(value => value.rowIndex === item.rowIndex && value.columnIndex === item.columnIndex);
          const lines = []; related.forEach(value => { lines[value.lineIndex || 0] = value.translation; });
          return { ...item, source: item.cellSource || item.source, translation: Array.from({ length: item.lineCount || lines.length }, (_, index) => lines[index] || '').join('\n') };
        }), complete: true, elapsedMs,
        promptTokens: promptTokens || null, outputTokens: outputTokens || null,
      },
    };
  }

  window.DesignDocsTableDom = Object.freeze({ translate });
})();
