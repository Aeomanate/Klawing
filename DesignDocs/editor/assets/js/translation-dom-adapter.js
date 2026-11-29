(() => {
  'use strict';
  const normalise = value => String(value ?? '').replace(/\r\n?/g, '\n').split('\n')
    .map(line => line.replace(/[\t\f\v ]+/g, ' ').trim())
    .filter((line, index, lines) => line || (index > 0 && index < lines.length - 1)).join('\n').trim();
  function textWithBreaks(node) {
    if (node.nodeType === Node.TEXT_NODE) return node.nodeValue || '';
    if (node.nodeType !== Node.ELEMENT_NODE && node.nodeType !== Node.DOCUMENT_FRAGMENT_NODE) return '';
    if (node.nodeName === 'BR') return '\n';
    return [...node.childNodes].map(textWithBreaks).join('');
  }
  const inlineTags = new Set(['STRONG', 'B', 'EM', 'I', 'U', 'S', 'DEL', 'MARK', 'SPAN', 'KBD', 'VAR', 'SMALL', 'ABBR', 'UL', 'OL', 'LI', 'P']);

  function extractProtectedText(node) {
    if (!node || typeof node.cloneNode !== 'function' || !node.closest?.('#doc-content')) {
      throw new Error('Translation input must be a rendered document element inside #doc-content. Raw Markdown or detached nodes are not valid translation sources.');
    }
    if (node.closest('.translation-result-host')) {
      throw new Error('A rendered translation cannot be used as a source block.');
    }
    const clone = node.cloneNode(true);
    clone.querySelectorAll('script, style, button, input, select, textarea, .translation-result-host, .translation-trigger, .review-trigger, [data-editor-control]').forEach(item => item.remove());
    const replacements = [];
    const tokens = [];
    let sequence = 0;
    const makeToken = kind => `⟦DD_${kind}_${sequence++}⟧`;

    const protectedNodes = [...clone.querySelectorAll('a, math, code, pre, sup, sub, .source-reference-link')];
    const selectedNodes = protectedNodes.filter(item => !protectedNodes.some(parent => parent !== item && parent.contains(item)));
    selectedNodes.forEach(item => {
      const token = makeToken('KEEP');
      const original = item.cloneNode(true);
      replacements.push({ type: 'protected', token, node: original });
      tokens.push(token);
      item.replaceWith(document.createTextNode(token));
    });

    // Keep inline semantic formatting in the translation output. The model sees stable
    // opening/closing tokens while text inside the element remains translatable.
    const formattedNodes = [...clone.querySelectorAll([...inlineTags].map(tag => tag.toLowerCase()).join(','))];
    const depth = element => {
      let value = 0;
      for (let parent = element.parentElement; parent; parent = parent.parentElement) value++;
      return value;
    };
    formattedNodes.sort((a, b) => depth(b) - depth(a));
    formattedNodes.forEach(item => {
      if (!item.parentNode) return;
      const group = sequence++;
      const openToken = `⟦DD_OPEN_${group}⟧`;
      const closeToken = `⟦DD_CLOSE_${group}⟧`;
      const shallow = item.cloneNode(false);
      const fragment = document.createDocumentFragment();
      fragment.append(document.createTextNode(openToken));
      while (item.firstChild) fragment.append(item.firstChild);
      fragment.append(document.createTextNode(closeToken));
      item.replaceWith(fragment);
      replacements.push({ type: 'format-open', group, token: openToken, node: shallow });
      replacements.push({ type: 'format-close', group, token: closeToken });
      tokens.push(openToken, closeToken);
    });

    const extractedText = normalise(textWithBreaks(clone));
    tokens.sort((left, right) => extractedText.indexOf(left) - extractedText.indexOf(right));
    return { text: extractedText, replacements, tokens };
  }

  function validateProtectedTokens(value, tokens) {
    const source = String(value ?? '');
    let previous = -1;
    for (const token of tokens || []) {
      const index = source.indexOf(token);
      if (index < 0 || source.indexOf(token, index + token.length) >= 0) {
        throw new Error(`Protected token was removed or duplicated: ${token}`);
      }
      if (index <= previous) throw new Error(`Protected token order changed near: ${token}`);
      previous = index;
    }
    return true;
  }

  function appendTextWithBreaks(parent, value) {
    const lines = String(value).split('\n');
    lines.forEach((line, index) => {
      if (index) parent.append(document.createElement('br'));
      if (line) parent.append(document.createTextNode(line));
    });
  }

  function renderTranslatedContent(container, translation, replacements) {
    const source = String(translation ?? '');
    if (!replacements?.length) { container.textContent = source; return; }
    const tokenMap = new Map(replacements.map(item => [item.token, item]));
    if (tokenMap.size !== replacements.length) throw new Error('Duplicate translation placeholder definitions.');
    for (const token of tokenMap.keys()) {
      const first = source.indexOf(token);
      if (first < 0 || source.indexOf(token, first + token.length) >= 0) {
        throw new Error(`Protected token or formatting marker is missing or repeated: ${token}`);
      }
    }

    const tokens = [...tokenMap.keys()].sort((a, b) => b.length - a.length);
    const pattern = new RegExp(tokens.map(token => token.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|'), 'g');
    const stack = [container];
    const formatStack = [];
    let cursor = 0;
    let match;
    while ((match = pattern.exec(source)) !== null) {
      if (match.index > cursor) appendTextWithBreaks(stack[stack.length - 1], source.slice(cursor, match.index));
      const replacement = tokenMap.get(match[0]);
      if (replacement.type === 'protected') {
        const protectedNode = replacement.node.cloneNode(true);
        protectedNode.removeAttribute?.('id');
        protectedNode.removeAttribute?.('data-anchor-id');
        protectedNode.removeAttribute?.('data-translation-target');
        stack[stack.length - 1].append(protectedNode);
      } else if (replacement.type === 'format-open') {
        const formattedNode = replacement.node.cloneNode(false);
        formattedNode.removeAttribute?.('id');
        formattedNode.removeAttribute?.('data-anchor-id');
        formattedNode.removeAttribute?.('data-translation-target');
        stack[stack.length - 1].append(formattedNode);
        stack.push(formattedNode);
        formatStack.push(replacement.group);
      } else if (replacement.type === 'format-close') {
        if (stack.length === 1 || formatStack.at(-1) !== replacement.group) {
          throw new Error(`Formatting token order changed around group ${replacement.group}.`);
        }
        stack.pop();
        formatStack.pop();
      }
      cursor = match.index + match[0].length;
    }
    if (cursor < source.length) appendTextWithBreaks(stack[stack.length - 1], source.slice(cursor));
    if (stack.length !== 1 || formatStack.length !== 0) throw new Error('A translated formatting element was not closed.');
  }

  window.DesignDocsTranslationDom = Object.freeze({ extractProtectedText, validateProtectedTokens, renderTranslatedContent });
})();
