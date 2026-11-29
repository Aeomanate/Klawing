(() => {
  'use strict';

  function ensureViewer() {
    let dialog = document.getElementById('image-lightbox');
    if (dialog) return dialog;
    dialog = document.createElement('dialog');
    dialog.id = 'image-lightbox';
    dialog.className = 'image-lightbox';
    dialog.setAttribute('aria-label', 'Enlarged image');
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'image-lightbox-close';
    close.textContent = '×';
    close.setAttribute('aria-label', 'Close image');
    const image = document.createElement('img');
    image.alt = '';
    const caption = document.createElement('div');
    caption.className = 'image-lightbox-caption';
    close.addEventListener('click', () => dialog.close());
    dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
    dialog.addEventListener('close', () => { image.removeAttribute('src'); caption.textContent = ''; });
    dialog.append(close, image, caption);
    document.body.append(dialog);
    return dialog;
  }

  function openImage(image) {
    const dialog = ensureViewer();
    const view = dialog.querySelector('img');
    const caption = dialog.querySelector('.image-lightbox-caption');
    view.src = image.currentSrc || image.src;
    view.alt = image.alt || '';
    caption.textContent = image.alt || image.title || '';
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open', '');
  }

  document.addEventListener('click', (event) => {
    const image = event.target.closest('img[data-image-zoom="true"]');
    if (image) openImage(image);
  });
  document.addEventListener('keydown', (event) => {
    const image = event.target.closest?.('img[data-image-zoom="true"]');
    if (image && (event.key === 'Enter' || event.key === ' ')) {
      event.preventDefault();
      openImage(image);
    }
  });
})();
