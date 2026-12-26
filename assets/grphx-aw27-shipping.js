(function () {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const rootUrl = (window.Shopify && window.Shopify.routes && window.Shopify.routes.root) || '/';

  // Navigation Drawer
  const sidebar = $('sidebar');
  const overlay = $('overlay');
  const menuOpen = $('menuOpen');
  const menuClose = $('menuClose');
  let lastFocus = null;

  function setMenu(open) {
    if (!sidebar || !overlay) return;
    sidebar.classList.toggle('open', open);
    overlay.classList.toggle('open', open);
    sidebar.setAttribute('aria-hidden', String(!open));
    if (menuOpen) menuOpen.setAttribute('aria-expanded', String(open));
    document.body.style.overflow = open ? 'hidden' : '';

    if (open) {
      lastFocus = document.activeElement;
      if (menuClose) menuClose.focus();
    } else if (lastFocus) {
      lastFocus.focus();
    }
  }

  if (menuOpen) menuOpen.addEventListener('click', () => setMenu(true));
  if (menuClose) menuClose.addEventListener('click', () => setMenu(false));
  if (overlay) overlay.addEventListener('click', () => setMenu(false));

  // Search Panel
  const searchOpen = $('searchOpen');
  const searchClose = $('searchClose');
  const searchPanel = $('searchPanel');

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

  // Keyboard navigation & Escape dismiss
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (sidebar && sidebar.classList.contains('open')) {
        setMenu(false);
      }
      if (searchPanel && searchPanel.classList.contains('show')) {
        searchPanel.classList.remove('show');
      }
    }
  });

  // Table of Contents Active Spy
  const tocLinks = document.querySelectorAll('.shipping-toc .toc-link');
  const sections = document.querySelectorAll('.policy-section');

  if (tocLinks.length > 0 && sections.length > 0 && 'IntersectionObserver' in window) {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const id = entry.target.id;
            tocLinks.forEach((link) => {
              const href = link.getAttribute('href');
              if (href === '#' + id) {
                link.classList.add('active');
              } else {
                link.classList.remove('active');
              }
            });
          }
        });
      },
      {
        rootMargin: '-80px 0px -60% 0px',
        threshold: 0,
      }
    );

    sections.forEach((section) => observer.observe(section));
  }

  // Live Bag Count Fetch
  const bagCountEl = $('shippingBagCount');
  if (bagCountEl && window.location.protocol !== 'file:') {
    fetch(rootUrl + 'cart.js', {
      headers: { Accept: 'application/json' },
    })
      .then((res) => {
        if (!res.ok) throw new Error('Network response not ok');
        return res.json();
      })
      .then((cart) => {
        if (typeof cart.item_count === 'number') {
          bagCountEl.textContent = `BAG (${cart.item_count})`;
        }
      })
      .catch(() => {
        // Fallback gracefully to default Liquid-rendered count
      });
  }
})();
