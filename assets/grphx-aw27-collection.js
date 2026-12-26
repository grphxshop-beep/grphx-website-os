(function () {
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => Array.from(document.querySelectorAll(s));

  const catalog = $('#catalog');
  const filters = $('#filters');
  const countEl = $('#count');
  const emptyEl = $('#catalogEmpty');

  if (!catalog || !filters) return;

  let current = 'ALL';
  let search = '';

  function applyFilter() {
    const cards = $$('#catalog .product');
    const q = search.toLowerCase().trim();
    let visibleCount = 0;

    cards.forEach((card) => {
      const cat = (card.dataset.cat || '').toUpperCase();
      const haystack = (
        (card.dataset.title || '') +
        ' ' +
        cat +
        ' ' +
        (card.dataset.detail || '')
      ).toLowerCase();

      const catMatch = current === 'ALL' || cat === current || cat.split(',').includes(current);
      const searchMatch = !q || haystack.includes(q);
      const show = catMatch && searchMatch;

      card.style.display = show ? '' : 'none';
      if (show) visibleCount++;
    });

    if (countEl) {
      const unitLabel = countEl.dataset.unit || 'LOOKS';
      countEl.textContent = String(visibleCount).padStart(2, '0') + ' ' + unitLabel;
    }

    if (emptyEl) {
      emptyEl.style.display = visibleCount === 0 ? 'block' : 'none';
    }


  }

  function toast(msg) {
    const n = $('#notice');
    if (!n) return;
    n.textContent = msg;
    n.classList.add('on');
    clearTimeout(window.toastT);
    window.toastT = setTimeout(() => n.classList.remove('on'), 3200);
  }

  function shade(on) {
    const ov = $('#overlay');
    if (ov) ov.classList.toggle('on', on);
  }

  function closeAll() {
    const sb = $('#sidebar');
    if (sb) sb.classList.remove('on');
    shade(false);
  }

  const menuBtn = $('#menuBtn');
  const sideClose = $('#sideClose');
  const overlay = $('#overlay');

  if (menuBtn) {
    menuBtn.onclick = () => {
      $('#sidebar')?.classList.add('on');
      shade(true);
    };
  }
  if (sideClose) sideClose.onclick = closeAll;
  if (overlay) overlay.onclick = closeAll;

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeAll();
      $('#searchbox')?.classList.remove('on');
    }
  });

  filters.addEventListener('click', (e) => {
    const b = e.target.closest('[data-cat]');
    if (b) {
      current = b.dataset.cat;
      applyFilter();
    }
  });

  const sideLinks = $('#sideLinks');
  if (sideLinks) {
    sideLinks.addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      closeAll();
      if (b.dataset.filter) {
        current = b.dataset.filter;
        search = '';
        const si = $('#searchInput');
        if (si) si.value = '';
        applyFilter();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      } else if (b.dataset.note) {
        toast(b.dataset.note);
      }
    });
  }

  const fourBtn = $('#four');
  const twoBtn = $('#two');
  if (fourBtn && twoBtn) {
    fourBtn.onclick = () => {
      catalog.classList.remove('two');
      fourBtn.classList.add('active');
      twoBtn.classList.remove('active');
    };
    twoBtn.onclick = () => {
      catalog.classList.add('two');
      twoBtn.classList.add('active');
      fourBtn.classList.remove('active');
    };
  }

  const searchBtn = $('#searchBtn');
  const searchInput = $('#searchInput');
  if (searchBtn) {
    searchBtn.onclick = () => {
      const sb = $('#searchbox');
      if (sb) {
        sb.classList.toggle('on');
        if (sb.classList.contains('on')) searchInput?.focus();
      }
    };
  }
  if (searchInput) {
    searchInput.oninput = (e) => {
      search = e.target.value;
      current = 'ALL';
      applyFilter();
    };
  }

  const bagBtn = $('#bagBtn');
  if (bagBtn) {
    bagBtn.onclick = () => {
      window.location.href = ((window.Shopify && window.Shopify.routes && window.Shopify.routes.root) || '/') + 'cart';
    };
  }

  const sortSelect = $('#aw27SortSelect');
  if (sortSelect) {
    sortSelect.addEventListener('change', (e) => {
      const url = new URL(window.location.href);
      url.searchParams.set('sort_by', e.target.value);
      window.location.href = url.toString();
    });
  }

  applyFilter();

  // Sync live bag count badge on collection pages
  const collBagCount = $('#collBagCount');
  if (collBagCount && window.location.protocol !== 'file:') {
    const root = (window.Shopify && window.Shopify.routes && window.Shopify.routes.root) || '/';
    fetch(root + 'cart.js', { headers: { Accept: 'application/json' } })
      .then((r) => (r.ok ? r.json() : null))
      .then((cart) => {
        if (cart && typeof cart.item_count === 'number') {
          collBagCount.textContent = cart.item_count > 0 ? '(' + cart.item_count + ')' : '';
        }
      })
      .catch(() => {});
  }
})();
