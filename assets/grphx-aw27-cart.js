(function () {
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

  // Escape key handler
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

  // Toast notifications for demo links
  const toast = $('toast');
  function showToast(text) {
    if (!toast) return;
    toast.textContent = text;
    toast.style.display = 'block';
    clearTimeout(window.grphxCartToastTimeout);
    window.grphxCartToastTimeout = setTimeout(() => {
      toast.style.display = 'none';
    }, 3200);
  }

  document.querySelectorAll('.grphx-aw27-cart-page [data-demo-link]').forEach((el) => {
    el.addEventListener('click', (e) => {
      e.preventDefault();
      showToast(el.dataset.demoLink + ' — will connect when integrated with Shopify.');
    });
  });

  // Money formatting helper
  function formatMoney(cents) {
    if (typeof cents !== 'number') return '';
    const amount = (cents / 100).toLocaleString('en-IN', {
      minimumFractionDigits: cents % 100 === 0 ? 0 : 2,
      maximumFractionDigits: 2,
    });
    return '₹' + amount;
  }

  // Cart Form & Elements
  const cartForm = $('cartForm');
  const cartEmptyState = $('cartEmptyState');
  const cartSubtotalEl = document.querySelector('[data-cart-subtotal]');
  const cartCountBadges = document.querySelectorAll('[data-cart-count]');
  const cartCountLabel = document.querySelector('[data-cart-count-label]');
  const discountsWrap = $('cartDiscountsWrap');
  const cartCodNotice = $('cartCodNotice');
  const cartCodAdvanceEl = document.querySelector('[data-cod-advance]');
  const cartCodBalanceEl = document.querySelector('[data-cod-balance]');
  const COD_ADVANCE_THRESHOLD_CENTS = 159900;

  function updateCartCodNotice(totalCents) {
    if (!cartCodNotice) return;
    if (typeof totalCents === 'number' && totalCents > COD_ADVANCE_THRESHOLD_CENTS) {
      const advCents = Math.round((totalCents / 100) * 0.1) * 100;
      const balCents = Math.max(0, totalCents - advCents);
      if (cartCodAdvanceEl) cartCodAdvanceEl.textContent = formatMoney(advCents);
      if (cartCodBalanceEl) cartCodBalanceEl.textContent = formatMoney(balCents);
      cartCodNotice.classList.remove('hidden');
    } else {
      cartCodNotice.classList.add('hidden');
    }
  }

  let isUpdating = false;

  async function updateCartItem(key, quantity, lineItemEl) {
    if (isUpdating || !key) return;
    isUpdating = true;

    const errorEl = lineItemEl?.querySelector('.item-error') || null;
    if (errorEl) errorEl.textContent = '';

    const qtyInput = lineItemEl?.querySelector('.qty-input');
    const oldQty = qtyInput ? Number(qtyInput.value) : 1;

    if (quantity === 0 && lineItemEl) {
      lineItemEl.classList.add('is-removing');
    }

    try {
      const response = await fetch(rootUrl + 'cart/change.js', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
        },
        body: JSON.stringify({
          id: key,
          quantity: quantity,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || errorData.description || 'Could not update bag');
      }

      const cart = await response.json();
      applyCartUpdate(cart, key, quantity, lineItemEl);

      // Re-sync with server section HTML to ensure absolute consistency
      try {
        const syncRes = await fetch(window.location.pathname + '?sections=main');
        if (syncRes.ok) {
          const syncData = await syncRes.json();
          if (syncData && syncData.main) {
            const parser = new DOMParser();
            const doc = parser.parseFromString(syncData.main, 'text/html');
            const freshItems = doc.getElementById('cartItemsList');
            const currentList = document.getElementById('cartItemsList');
            if (freshItems && currentList) {
              currentList.innerHTML = freshItems.innerHTML;
            }
          }
        }
      } catch (syncErr) {
        // Optimistic update in applyCartUpdate already applied
      }
    } catch (err) {
      if (lineItemEl) {
        lineItemEl.classList.remove('is-removing');
        if (qtyInput) qtyInput.value = oldQty;
      }
      if (errorEl) {
        errorEl.textContent = err.message || 'Unable to update item quantity.';
      } else {
        showToast(err.message || 'Unable to update item.');
      }
    } finally {
      isUpdating = false;
    }
  }

  function applyCartUpdate(cart, changedKey, requestedQty, lineItemEl) {
    // 1. Update Subtotal & Partial COD Notice
    if (cartSubtotalEl) {
      cartSubtotalEl.textContent = formatMoney(cart.total_price);
    }
    updateCartCodNotice(cart.total_price);

    // 2. Update Header Bag Badges
    cartCountBadges.forEach((badge) => {
      badge.textContent = String(cart.item_count || 0);
    });

    // 3. Update Cart Header Count Label
    if (cartCountLabel) {
      const count = cart.item_count || 0;
      cartCountLabel.textContent = `${count} ${count === 1 ? 'ITEM' : 'ITEMS'}`;
    }

    // 4. Handle Item Removal vs Quantity Update (Never remove item if requestedQty > 0)
    if (requestedQty === 0) {
      if (lineItemEl) {
        lineItemEl.remove();
      }
    } else if (lineItemEl) {
      lineItemEl.classList.remove('is-removing');

      // Robust matching: find by key, variant ID, key prefix, or fallback to first item in single-item cart
      const variantId = lineItemEl.dataset.variantId;
      const keyPrefix = changedKey ? String(changedKey).split(':')[0] : '';
      const updatedItem = cart.items.find((it) => {
        if (!it) return false;
        if (it.key === changedKey) return true;
        if (String(it.id) === String(changedKey)) return true;
        if (String(it.variant_id) === String(changedKey)) return true;
        if (variantId && (String(it.id) === String(variantId) || String(it.variant_id) === String(variantId))) return true;
        if (keyPrefix && it.key && String(it.key).split(':')[0] === keyPrefix) return true;
        return false;
      }) || (cart.items.length === 1 ? cart.items[0] : null);

      if (updatedItem) {
        const input = lineItemEl.querySelector('.qty-input');
        if (input) input.value = updatedItem.quantity;

        const priceEls = lineItemEl.querySelectorAll('[data-item-line-price]');
        priceEls.forEach((pel) => {
          pel.textContent = formatMoney(updatedItem.final_line_price);
        });

        const unitPriceEl = lineItemEl.querySelector('[data-item-unit-price]');
        if (unitPriceEl) {
          unitPriceEl.textContent = formatMoney(updatedItem.final_price);
        }

        if (updatedItem.key) {
          lineItemEl.dataset.key = updatedItem.key;
          lineItemEl.querySelectorAll('[data-key]').forEach((kEl) => {
            kEl.dataset.key = updatedItem.key;
          });
        }

        const img = lineItemEl.querySelector('.item-visual img');
        const directImgUrl = updatedItem.image || (updatedItem.featured_image && updatedItem.featured_image.url);
        if (img) {
          img.removeAttribute('loading');
          img.setAttribute('loading', 'eager');
          img.setAttribute('fetchpriority', 'high');
          img.setAttribute('decoding', 'async');
          img.style.display = 'block';
          img.style.width = '100%';
          img.style.height = 'auto';
          img.style.maxWidth = '180px';
          img.style.aspectRatio = '4/5';
          img.style.objectFit = 'cover';
          if (directImgUrl && (!img.getAttribute('src') || img.getAttribute('src').indexOf('placeholder') !== -1)) {
            img.src = directImgUrl;
          }
        }
      } else {
        const input = lineItemEl.querySelector('.qty-input');
        if (input) input.value = requestedQty;
      }
    }

    // 5. Update Cart-Level Automatic Discounts (if any)
    if (discountsWrap) {
      if (cart.cart_level_discount_applications && cart.cart_level_discount_applications.length > 0) {
        discountsWrap.classList.remove('hidden');
        discountsWrap.innerHTML = cart.cart_level_discount_applications
          .map(
            (d) => `
          <div class="discount-row">
            <span>${(d.title || '').toUpperCase()}</span>
            <span class="discount-amount">-${formatMoney(d.total_allocated_amount)}</span>
          </div>`
          )
          .join('');
      } else {
        discountsWrap.classList.add('hidden');
        discountsWrap.innerHTML = '';
      }
    }

    // 6. Check for Empty Bag
    if (cart.item_count === 0 || !cart.items.length) {
      if (cartForm) cartForm.classList.add('hidden');
      if (cartEmptyState) cartEmptyState.classList.remove('hidden');
    }
  }

  // Delegated event listener for quantity buttons and remove links
  if (cartForm) {
    cartForm.addEventListener('click', (e) => {
      const btn = e.target.closest('button');
      if (!btn) return;

      const action = btn.dataset.action;
      if (!action) return;

      const itemEl = btn.closest('.cart-item');
      const key = btn.dataset.key || itemEl?.dataset.key;
      if (!key) return;

      const input = itemEl?.querySelector('.qty-input');
      const currentVal = input ? parseInt(input.value, 10) || 0 : 1;

      if (action === 'increase') {
        const max = input ? parseInt(input.getAttribute('max'), 10) || 99 : 99;
        const newQty = Math.min(currentVal + 1, max);
        if (newQty !== currentVal) {
          updateCartItem(key, newQty, itemEl);
        }
      } else if (action === 'decrease') {
        const newQty = Math.max(0, currentVal - 1);
        updateCartItem(key, newQty, itemEl);
      } else if (action === 'remove') {
        e.preventDefault();
        updateCartItem(key, 0, itemEl);
      }
    });

    // Handle manual input change
    cartForm.addEventListener('change', (e) => {
      const input = e.target.closest('.qty-input');
      if (!input) return;

      const itemEl = input.closest('.cart-item');
      const key = input.dataset.key || itemEl?.dataset.key;
      if (!key) return;

      const val = parseInt(input.value, 10);
      if (isNaN(val) || val < 0) {
        input.value = 1;
        updateCartItem(key, 1, itemEl);
      } else {
        updateCartItem(key, val, itemEl);
      }
    });

    // Prevent enter key on qty inputs from submitting form accidentally
    cartForm.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && e.target.classList.contains('qty-input')) {
        e.preventDefault();
        e.target.blur();
      }
    });
  }

  // Fastrr Checkout / Native Checkout handler for Cart Page (with mobile watchdog + close reset)
  const checkoutBtn = $('checkoutBtn');
  if (checkoutBtn && !checkoutBtn.dataset.origLabel) {
    checkoutBtn.dataset.origLabel = (checkoutBtn.textContent || 'PROCEED TO CHECKOUT').trim() || 'PROCEED TO CHECKOUT';
  }

  function resetCartCheckoutBtn() {
    if (!checkoutBtn) return;
    checkoutBtn.disabled = false;
    checkoutBtn.textContent = checkoutBtn.dataset.origLabel || 'PROCEED TO CHECKOUT';
  }

  function isFastrrMounted() {
    const iframe = document.getElementById('headless-iframe');
    const main = document.getElementById('fastrr-main-container') || document.getElementById('headless-container');
    if (iframe) return true;
    if (main && main.offsetParent !== null) return true;
    return false;
  }

  window.addEventListener('message', (ev) => {
    try {
      const d = typeof ev.data === 'string' ? JSON.parse(ev.data) : ev.data;
      if (d && (d.trigger === 'headless-close' || d.type === 'headless-close' || d.action === 'close')) {
        resetCartCheckoutBtn();
      }
    } catch (_) {}
  });

  function launchFastrrOrNativeCheckout(e) {
    if (e && typeof e.preventDefault === 'function') {
      e.preventDefault();
    }
    if (checkoutBtn) {
      checkoutBtn.disabled = true;
      checkoutBtn.textContent = 'PROCEEDING...';
    }

    const triggerFastrr = () => {
      try {
        if (window.shiprocketCheckoutEvents && typeof window.shiprocketCheckoutEvents.buyCart === 'function') {
          window.shiprocketCheckoutEvents.buyCart(e);
          return true;
        }
        if (typeof window.shiprocketCheckoutBuyCartHandler === 'function') {
          window.shiprocketCheckoutBuyCartHandler(e);
          return true;
        }
      } catch (err) {
        return false;
      }
      return false;
    };

    const runWithWatchdog = () => {
      const invoked = triggerFastrr();
      if (!invoked) {
        window.location.href = rootUrl + 'checkout';
        return;
      }
      let elapsed = 0;
      const pollMs = 250;
      const maxWaitMs = 3500;
      const timer = setInterval(() => {
        elapsed += pollMs;
        if (isFastrrMounted()) {
          clearInterval(timer);
          setTimeout(resetCartCheckoutBtn, 400);
          return;
        }
        if (elapsed >= maxWaitMs) {
          clearInterval(timer);
          resetCartCheckoutBtn();
          window.location.href = rootUrl + 'checkout';
        }
      }, pollMs);
    };

    if (
      !(window.shiprocketCheckoutEvents && typeof window.shiprocketCheckoutEvents.buyCart === 'function') &&
      typeof window.shiprocketCheckoutBuyCartHandler !== 'function'
    ) {
      setTimeout(runWithWatchdog, 600);
    } else {
      runWithWatchdog();
    }
  }

  if (checkoutBtn) {
    checkoutBtn.addEventListener('click', launchFastrrOrNativeCheckout);
  }
})();
