(() => {
  'use strict';
  document.querySelectorAll('#doc-content a[href^="http://"], #doc-content a[href^="https://"]').forEach((link) => {
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
  });
})();
