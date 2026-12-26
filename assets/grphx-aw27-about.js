(function () {
  const searchPanel = document.getElementById('searchPanel');
  const searchOpen = document.getElementById('searchOpen');
  const searchClose = document.getElementById('searchClose');
  const toast = document.getElementById('toast');

  function notice(text) {
    if (!toast) return;
    toast.textContent = text;
    toast.style.display = 'block';
    clearTimeout(window.grphxAboutToastTimeout);
    window.grphxAboutToastTimeout = setTimeout(() => {
      toast.style.display = 'none';
    }, 3500);
  }

  if (searchOpen && searchPanel) {
    searchOpen.addEventListener('click', () => {
      searchPanel.classList.toggle('show');
      if (searchPanel.classList.contains('show')) {
        searchPanel.querySelector('input')?.focus();
      }
    });
  }

  if (searchClose && searchPanel) {
    searchClose.addEventListener('click', () => {
      searchPanel.classList.remove('show');
    });
  }

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && searchPanel) {
      searchPanel.classList.remove('show');
    }
  });

  document.querySelectorAll('.grphx-aw27-about-page [data-demo-link]').forEach((el) => {
    el.addEventListener('click', (e) => {
      e.preventDefault();
      notice(el.dataset.demoLink + ' — will connect when integrated with Shopify.');
    });
  });
})();
