(() => {
  'use strict';
  const sourceLanguage = document.body.dataset.sourceLanguage || 'ru';
  const languageSwitch = document.getElementById('language-switch');
  const sourceOption = languageSwitch?.querySelector(`[value="${sourceLanguage}"]`);
  if (sourceOption) sourceOption.selected = true;

  languageSwitch?.addEventListener('change', () => {
    const language = languageSwitch.value;
    document.documentElement.lang = language;
    window.dispatchEvent(new CustomEvent('designdocs:language-change', { detail: { language } }));
  });
})();
