(function () {
  var theme = 'light', lang = 'bn';
  try {
    theme = localStorage.getItem('abhijatri_theme') === 'dark' ? 'dark' : 'light';
    lang = localStorage.getItem('abhijatri_lang') === 'en' ? 'en' : 'bn';
  } catch (e) {}
  var root = document.documentElement;
  root.classList.remove('light', 'dark');
  root.classList.add(theme);
  root.lang = lang;
})();
