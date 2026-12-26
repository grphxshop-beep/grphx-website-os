(function () {
  const $ = (id) => document.getElementById(id);
  const rootUrl =
    (window.Shopify && window.Shopify.routes && window.Shopify.routes.root) || '/';

  // Parse embedded Shopify product variant matrix
  let productData = {
    hasRealProduct: false,
    productTitle: 'GRPHX PRODUCT',
    colorPosition: 0,
    sizePosition: 0,
    selectedColor: 'BLACK',
    variants: [],
  };
  const prodJsonEl = $('grphx-product-variants');
  if (prodJsonEl) {
    try {
      productData = Object.assign(productData, JSON.parse(prodJsonEl.textContent));
    } catch (e) {}
  }

  let selectedColor = productData.selectedColor || 'BLACK';
  let selectedSize = '';
  let selectedVariantId = ($('selectedVariantId') && $('selectedVariantId').value) || '';
  let demoBag = [];

  function closeAll() {
    const ov = $('overlay');
    if (ov) {
      ov.classList.remove('show', 'open');
    }
    const sb = $('sidebar');
    if (sb) {
      sb.classList.remove('open');
      sb.setAttribute('aria-hidden', 'true');
    }
    $('menuDrawer')?.classList.remove('open', 'active');
    $('bagDrawer')?.classList.remove('open', 'active');
    $('sizeModal')?.classList.remove('show');
    $('quickveil')?.classList.remove('active');
  }

  function openDrawer(id) {
    closeAll();
    const target = $(id);
    if (target) {
      target.classList.add('open', 'active');
      if (id === 'sidebar') {
        target.setAttribute('aria-hidden', 'false');
      }
    }
    const ov = $('overlay');
    if (ov) {
      ov.classList.add('show', 'open');
    }
  }

  if ($('menuBtn')) {
    $('menuBtn').onclick = () => {
      if ($('sidebar')) {
        openDrawer('sidebar');
      } else {
        openDrawer('menuDrawer');
      }
    };
  }
  if ($('menuClose')) {
    $('menuClose').onclick = closeAll;
  }
  if ($('bagBtn')) {
    $('bagBtn').onclick = () => {
      refreshCartDrawer();
      openDrawer('bagDrawer');
    };
  }
  if ($('overlay')) {
    $('overlay').onclick = closeAll;
  }

  document.querySelectorAll('.grphx-aw27-product-page [data-close], [data-close]').forEach((b) => {
    b.onclick = closeAll;
  });

  document.querySelectorAll('.sidebar a').forEach((a) => {
    a.addEventListener('click', () => {
      closeAll();
    });
  });

  if ($('searchBtn')) {
    $('searchBtn').onclick = () => {
      const sp = $('searchPanel');
      if (sp) {
        sp.classList.toggle('show');
        if (sp.classList.contains('show')) {
          sp.querySelector('input')?.focus();
        }
      }
    };
  }

  function openGuide() {
    closeAll();
    $('sizeModal')?.classList.add('show');
  }
  if ($('guideBtn')) $('guideBtn').onclick = openGuide;
  if ($('guideBtn2')) $('guideBtn2').onclick = openGuide;
  if ($('closeModal')) $('closeModal').onclick = closeAll;
  if ($('sizeModal')) {
    $('sizeModal').addEventListener('click', (e) => {
      if (e.target === $('sizeModal')) closeAll();
    });
  }

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeAll();
      $('searchPanel')?.classList.remove('show');
    }
  });

  // Helper to get option value from a variant by 1-based position
  function getVariantOption(variant, pos) {
    if (!variant) return '';
    if (pos === 1) return variant.option1 || '';
    if (pos === 2) return variant.option2 || '';
    if (pos === 3) return variant.option3 || '';
    return variant.title === 'Default Title' ? 'ONE SIZE' : variant.title || '';
  }

  function findMatchingVariant(colorVal, sizeVal) {
    if (!productData.variants || !productData.variants.length) return null;
    const cPos = Number(productData.colorPosition) || 0;
    const sPos = Number(productData.sizePosition) || 0;
    const normColor = (colorVal || '').trim().toUpperCase();
    const normSize = (sizeVal || '').trim().toUpperCase();

    return (
      productData.variants.find((v) => {
        const vColor = cPos > 0 ? getVariantOption(v, cPos).trim().toUpperCase() : normColor;
        const vSize = getVariantOption(v, sPos).trim().toUpperCase();
        return (!cPos || vColor === normColor) && vSize === normSize;
      }) || null
    );
  }

  const sizeButtons = document.querySelectorAll('#sizes .size');
  const swatchButtons = document.querySelectorAll('#colorSwatches .swatch');
  const addBtn = $('addBtn');
  const buyNowBtn = $('buyNowBtn');
  const priceEl = $('productPrice');
  const msgEl = $('message');

  function syncSizeButtonsForColor() {
    if (!productData.hasRealProduct || !productData.variants.length) return;
    sizeButtons.forEach((btn) => {
      const sVal = btn.dataset.size || btn.textContent.trim();
      const matched = findMatchingVariant(selectedColor, sVal);
      if (matched) {
        btn.dataset.variantId = String(matched.id);
        btn.dataset.price = matched.price || '';
        btn.dataset.priceCents =
          typeof matched.priceCents === 'number' ? String(matched.priceCents) : '';
        btn.dataset.comparePrice = matched.compareAtPrice || '';
        btn.dataset.available = String(Boolean(matched.available));
        if (matched.available) {
          btn.disabled = false;
          btn.removeAttribute('aria-disabled');
          btn.classList.remove('soldout');
          btn.removeAttribute('title');
        } else {
          btn.disabled = true;
          btn.setAttribute('aria-disabled', 'true');
          btn.classList.add('soldout');
          btn.setAttribute('title', sVal + ' — Sold Out');
        }
      }
    });
  }

  swatchButtons.forEach((swatch) => {
    swatch.addEventListener('click', () => {
      selectedColor = swatch.dataset.colorValue || swatch.title || 'BLACK';
      swatchButtons.forEach((s) => s.classList.toggle('active', s === swatch));
      if ($('selectedColorName')) {
        $('selectedColorName').textContent = selectedColor.toUpperCase();
      }
      if ($('colorCounter') && swatch.dataset.colorIndex && swatch.dataset.colorTotal) {
        $('colorCounter').textContent =
          swatch.dataset.colorIndex + ' / ' + swatch.dataset.colorTotal;
      }
      syncSizeButtonsForColor();
      if (selectedSize) {
        const matched = findMatchingVariant(selectedColor, selectedSize);
        if (matched && matched.available) {
          selectedVariantId = String(matched.id);
          if ($('selectedVariantId')) $('selectedVariantId').value = selectedVariantId;
          updateDisplayedPrice(matched.price, matched.compareAtPrice, matched.priceCents);
        } else {
          selectedSize = '';
          sizeButtons.forEach((x) => x.classList.remove('active'));
          if (addBtn) addBtn.textContent = 'SELECT SIZE — ADD TO BAG';
        }
      }
    });
  });

  const COD_ADVANCE_THRESHOLD_CENTS = 159900;

  function calcCodSplit(cents) {
    const advRupees = Math.round((cents / 100) * 0.1);
    const advCents = advRupees * 100;
    const balCents = Math.max(0, cents - advCents);
    return { advCents, balCents };
  }

  function updateCodAdvanceNotice(priceCents) {
    const box = $('gxCodAdvanceNotice');
    if (!box) return;
    const cents = Number(priceCents) || 0;
    if (cents > COD_ADVANCE_THRESHOLD_CENTS) {
      const { advCents, balCents } = calcCodSplit(cents);
      const nowEl = $('gxCodAdvanceNow');
      const balEl = $('gxCodAdvanceBal');
      if (nowEl) nowEl.textContent = formatInr(advCents);
      if (balEl) balEl.textContent = formatInr(balCents);
      box.hidden = false;
    } else {
      box.hidden = true;
    }
  }

  function updateDisplayedPrice(priceStr, compareStr, priceCents) {
    if (priceEl && priceStr) {
      if (compareStr) {
        priceEl.innerHTML = `<s>${compareStr}</s> <span>${priceStr}</span>`;
      } else {
        priceEl.textContent = priceStr;
      }
    }
    if (typeof priceCents === 'number' && !isNaN(priceCents)) {
      updateCodAdvanceNotice(priceCents);
    }
  }

  sizeButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      if (btn.disabled || btn.dataset.available === 'false') return;
      selectedSize = btn.dataset.size || btn.textContent.trim();

      const matched = findMatchingVariant(selectedColor, selectedSize);
      selectedVariantId = matched
        ? String(matched.id)
        : btn.dataset.variantId || '';

      sizeButtons.forEach((x) => x.classList.toggle('active', x === btn));

      if ($('selectedVariantId') && selectedVariantId) {
        $('selectedVariantId').value = selectedVariantId;
      }

      const priceToUse = matched ? matched.price : btn.dataset.price;
      const cmpToUse = matched ? matched.compareAtPrice : btn.dataset.comparePrice;
      const centsToUse =
        matched && typeof matched.priceCents === 'number'
          ? matched.priceCents
          : btn.dataset.priceCents
            ? Number(btn.dataset.priceCents)
            : undefined;
      updateDisplayedPrice(priceToUse, cmpToUse, centsToUse);

      if (addBtn) {
        const isPre = addBtn.dataset.isPreorder === 'true';
        addBtn.disabled = false;
        addBtn.textContent = (isPre ? 'PRE-ORDER — ' : 'ADD TO BAG — ') + selectedSize;
      }
      if (buyNowBtn) {
        buyNowBtn.disabled = false;
      }

      if (msgEl) {
        msgEl.textContent = '';
      }

      if (selectedVariantId && /^\d+$/.test(selectedVariantId) && window.history.replaceState) {
        const url = new URL(window.location.href);
        url.searchParams.set('variant', selectedVariantId);
        window.history.replaceState({}, '', url.toString());
      }
    });
  });

  // Sync size buttons on page load for initial color
  syncSizeButtonsForColor();

  // If a variant is already selected (e.g. from ?variant= parameter or default selection), highlight its size button
  if (selectedVariantId) {
    const prematchedBtn = Array.from(sizeButtons).find(
      (b) => b.dataset.variantId === String(selectedVariantId)
    );
    if (prematchedBtn && !prematchedBtn.disabled) {
      prematchedBtn.classList.add('active');
      selectedSize = prematchedBtn.dataset.size || prematchedBtn.textContent.trim();
      if (addBtn) {
        const isPre = addBtn.dataset.isPreorder === 'true';
        addBtn.disabled = false;
        addBtn.textContent = (isPre ? 'PRE-ORDER — ' : 'ADD TO BAG — ') + selectedSize;
      }
      if (buyNowBtn) {
        buyNowBtn.disabled = false;
      }
    }
  }

  function formatInr(cents) {
    if (typeof cents !== 'number') return '';
    const amount = (cents / 100).toLocaleString('en-IN', {
      minimumFractionDigits: cents % 100 === 0 ? 0 : 2,
      maximumFractionDigits: 2,
    });
    return '₹' + amount;
  }

  async function refreshCartDrawer() {
    const bagContent = $('bagContent');
    const bagCount = $('bagCount');
    if (!bagContent) return;

    if (window.location.protocol === 'file:' || !productData.hasRealProduct) {
      renderDemoBag();
      return;
    }

    try {
      const res = await fetch(rootUrl + 'cart.js', {
        headers: { Accept: 'application/json' },
      });
      if (!res.ok) {
        renderDemoBag();
        return;
      }
      const cart = await res.json();
      if (bagCount) {
        bagCount.textContent = cart.item_count > 0 ? `(${cart.item_count})` : '';
      }
      if (!cart.items || cart.items.length === 0) {
        bagContent.innerHTML = `
          <p>Your bag is empty.</p>
          <div class="bag-footer" style="margin-top:20px;">
            <a href="${rootUrl}cart" class="bag-view-cart">VIEW BAG</a>
          </div>
        `;
        return;
      }

      const itemsHtml = cart.items
        .map(
          (item) => `
        <div class="bag-item">
          <div>
            <p class="bag-item-title">${item.product_title}</p>
            <p class="bag-item-meta">${
              item.variant_title && item.variant_title !== 'Default Title'
                ? item.variant_title + ' · '
                : ''
            }QTY ${item.quantity} · ${formatInr(item.final_line_price)}</p>
          </div>
          <button type="button" class="bag-remove" data-remove-key="${item.key}" aria-label="Remove ${item.product_title}">REMOVE</button>
        </div>
      `
        )
        .join('');

      let codDrawerHtml = '';
      if (typeof cart.total_price === 'number' && cart.total_price > COD_ADVANCE_THRESHOLD_CENTS) {
        const { advCents, balCents } = calcCodSplit(cart.total_price);
        codDrawerHtml = `
          <div class="bag-cod-note" role="note" aria-label="COD 10 percent advance policy">
            <p class="bag-cod-note__title">COD ORDERS ABOVE ₹1,599 · 10% ADVANCE</p>
            <p class="bag-cod-note__meta">Pay <strong>${formatInr(advCents)}</strong> now (UPI / Card) to confirm dispatch. Pay <strong>${formatInr(balCents)}</strong> on delivery. This keeps fake orders out and your size reserved for you. Orders up to ₹1,599: full COD available.</p>
          </div>
        `;
      }

      bagContent.innerHTML =
        itemsHtml +
        `
        <div class="bag-footer">
          <div class="bag-subtotal">
            <span>SUBTOTAL</span>
            <span>${formatInr(cart.total_price)}</span>
          </div>
          ${codDrawerHtml}
          <button type="button" class="bag-checkout" data-orig-label="PROCEED TO CHECKOUT ↗">PROCEED TO CHECKOUT ↗</button>
          <a href="${rootUrl}cart" class="bag-view-cart">VIEW BAG</a>
        </div>
      `;

      const bagDrawerCheckout = bagContent.querySelector('.bag-checkout');
      if (bagDrawerCheckout) {
        bagDrawerCheckout.addEventListener('click', (e) => {
          e.preventDefault();
          launchFastrrOrNativeCheckout(e, bagDrawerCheckout, 'PROCEED TO CHECKOUT ↗');
        });
      }

      bagContent.querySelectorAll('[data-remove-key]').forEach((remBtn) => {
        remBtn.addEventListener('click', async () => {
          const key = remBtn.dataset.removeKey;
          remBtn.textContent = '...';
          try {
            await fetch(rootUrl + 'cart/change.js', {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
                Accept: 'application/json',
              },
              body: JSON.stringify({ id: key, quantity: 0 }),
            });
            await refreshCartDrawer();
          } catch (err) {
            remBtn.textContent = 'REMOVE';
          }
        });
      });
    } catch (e) {
      renderDemoBag();
    }
  }

  function renderDemoBag() {
    const bagContent = $('bagContent');
    if (!bagContent) return;
    const prodTitle =
      document.querySelector('.grphx-aw27-product-page .purchase h1')?.textContent ||
      'GRPHX PRODUCT';
    if (!demoBag.length) {
      bagContent.innerHTML = `
        <p>Your bag is empty.</p>
        <div class="bag-footer" style="margin-top:20px;">
          <a href="${rootUrl}cart" class="bag-view-cart">VIEW BAG</a>
        </div>
      `;
      return;
    }
    bagContent.innerHTML =
      `<p><strong>${prodTitle.toUpperCase()}</strong></p>` +
      demoBag
        .map(
          (s, i) =>
            `<p>${selectedColor.toUpperCase()} / ${s} <button type="button" class="bag-remove" data-demo-remove="${i}" aria-label="Remove item">REMOVE</button></p>`
        )
        .join('') +
      '<p>PRICE TBC — DEMO BAG ONLY</p>' +
      `
      <div class="bag-footer">
        <a href="${rootUrl}cart" class="bag-view-cart">VIEW BAG</a>
      </div>
      `;
    bagContent.querySelectorAll('[data-demo-remove]').forEach((b) => {
      b.onclick = () => {
        demoBag.splice(Number(b.dataset.demoRemove), 1);
        renderDemoBag();
      };
    });
  }

  async function addRealVariantToCart(variantId, buttonEl, statusEl) {
    if (!variantId || !/^\d+$/.test(String(variantId))) {
      if (statusEl) {
        statusEl.textContent = 'This preview item is not connected to a live Shopify variant.';
      }
      return false;
    }

    const prevText = buttonEl ? buttonEl.textContent : '';
    if (buttonEl) {
      buttonEl.disabled = true;
      buttonEl.textContent = 'ADDING TO BAG...';
    }
    if (buyNowBtn) {
      buyNowBtn.disabled = true;
    }
    try {
      const res = await fetch(rootUrl + 'cart/add.js', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          items: [{ id: Number(variantId), quantity: 1 }],
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        if (statusEl) {
          statusEl.textContent =
            data.description || data.message || 'Unable to add this size to your bag.';
        }
        if (buttonEl) {
          buttonEl.disabled = false;
          buttonEl.textContent = prevText;
        }
        if (buyNowBtn) {
          buyNowBtn.disabled = false;
        }
        return false;
      }
      if (buttonEl) {
        buttonEl.disabled = false;
        buttonEl.textContent = prevText;
      }
      if (buyNowBtn) {
        buyNowBtn.disabled = false;
      }
      if (statusEl) {
        statusEl.textContent = 'Added to bag.';
      }
      await refreshCartDrawer();
      openDrawer('bagDrawer');
      return true;
    } catch (err) {
      if (statusEl) {
        statusEl.textContent = 'Could not connect to cart. Please try again.';
      }
      if (buttonEl) {
        buttonEl.disabled = false;
        buttonEl.textContent = prevText;
      }
      if (buyNowBtn) {
        buyNowBtn.disabled = false;
      }
      return false;
    }
  }

  if (addBtn) {
    addBtn.addEventListener('click', (e) => {
      e.preventDefault();
      if (!selectedSize) {
        if (msgEl) msgEl.textContent = 'Please select a size first.';
        return;
      }
      if (
        productData.hasRealProduct &&
        selectedVariantId &&
        /^\d+$/.test(String(selectedVariantId)) &&
        window.location.protocol !== 'file:'
      ) {
        addRealVariantToCart(selectedVariantId, addBtn, msgEl);
      } else {
        // Non-purchasable demo fallback when previewing without a real product variant
        demoBag.push(selectedSize);
        renderDemoBag();
        if (msgEl) msgEl.textContent = 'Added to demo bag.';
        openDrawer('bagDrawer');
      }
    });
  }

  const activeCheckoutBtns = new Set();

  function resetCheckoutBtn(btn) {
    if (!btn) return;
    const label = btn.dataset.origLabel || (btn.id === 'buyNowBtn' ? 'BUY NOW' : 'PROCEED TO CHECKOUT ↗');
    btn.disabled = false;
    btn.textContent = label;
    activeCheckoutBtns.delete(btn);
  }

  function isFastrrMounted() {
    const iframe = document.getElementById('headless-iframe');
    const main = document.getElementById('fastrr-main-container') || document.getElementById('headless-container');
    if (iframe) return true;
    if (main && main.offsetParent !== null) return true;
    return false;
  }

  // Immediately restore custom buttons whenever Fastrr modal closes
  window.addEventListener('message', (ev) => {
    try {
      const d = typeof ev.data === 'string' ? JSON.parse(ev.data) : ev.data;
      if (d && (d.trigger === 'headless-close' || d.type === 'headless-close' || d.action === 'close')) {
        activeCheckoutBtns.forEach((b) => resetCheckoutBtn(b));
        if (buyNowBtn) resetCheckoutBtn(buyNowBtn);
        if (addBtn) addBtn.disabled = false;
      }
    } catch (_) {}
  });

  function launchFastrrOrNativeCheckout(e, btn, explicitOrigLabel) {
    if (e && typeof e.preventDefault === 'function') {
      e.preventDefault();
    }
    if (btn) {
      if (!btn.dataset.origLabel) {
        const current = (btn.textContent || '').trim();
        btn.dataset.origLabel =
          explicitOrigLabel ||
          (current && current !== 'PROCEEDING...' ? current : (btn.id === 'buyNowBtn' ? 'BUY NOW' : 'PROCEED TO CHECKOUT ↗'));
      }
      btn.disabled = true;
      btn.textContent = 'PROCEEDING...';
      activeCheckoutBtns.add(btn);
    }

    // Close side drawers / overlays so mobile viewport is clean for Fastrr modal
    closeAll();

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
      // Poll briefly to detect Fastrr mount; if blocked or failed on mobile after 3.5s, fall back to native /checkout
      let elapsed = 0;
      const pollMs = 250;
      const maxWaitMs = 3500;
      const timer = setInterval(() => {
        elapsed += pollMs;
        if (isFastrrMounted()) {
          clearInterval(timer);
          // Restore button label in background so it's fresh if user exits Fastrr
          setTimeout(() => resetCheckoutBtn(btn), 400);
          return;
        }
        if (elapsed >= maxWaitMs) {
          clearInterval(timer);
          resetCheckoutBtn(btn);
          window.location.href = rootUrl + 'checkout';
        }
      }, pollMs);
    };

    // On slower mobile connections, defer'd Fastrr shopify.js may still be initializing — wait up to 600ms once
    if (
      !(window.shiprocketCheckoutEvents && typeof window.shiprocketCheckoutEvents.buyCart === 'function') &&
      typeof window.shiprocketCheckoutBuyCartHandler !== 'function'
    ) {
      setTimeout(runWithWatchdog, 600);
    } else {
      runWithWatchdog();
    }
  }

  if (buyNowBtn) {
    if (!buyNowBtn.dataset.origLabel) {
      buyNowBtn.dataset.origLabel = (buyNowBtn.textContent || 'BUY NOW').trim() || 'BUY NOW';
    }
    buyNowBtn.addEventListener('click', async (e) => {
      e.preventDefault();
      if (!selectedSize) {
        if (msgEl) msgEl.textContent = 'Please select a size first.';
        return;
      }

      const matched = findMatchingVariant(selectedColor, selectedSize);
      if (matched && !matched.available) {
        if (msgEl) msgEl.textContent = 'This size is currently sold out.';
        return;
      }

      // Prevent duplicate submissions while preserving the true original label
      const origLabel = buyNowBtn.dataset.origLabel || 'BUY NOW';
      buyNowBtn.disabled = true;
      buyNowBtn.textContent = 'PROCEEDING...';
      if (addBtn) addBtn.disabled = true;
      if (msgEl) msgEl.textContent = '';

      if (
        productData.hasRealProduct &&
        selectedVariantId &&
        /^\d+$/.test(String(selectedVariantId)) &&
        window.location.protocol !== 'file:'
      ) {
        try {
          const res = await fetch(rootUrl + 'cart/add.js', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              Accept: 'application/json',
            },
            body: JSON.stringify({
              items: [{ id: Number(selectedVariantId), quantity: 1 }],
            }),
          });
          const data = await res.json();
          if (!res.ok) {
            // If HTTP 422 occurs because this single-unit/max-stock variant is ALREADY in the cart
            // (e.g. user tapped BUY NOW, exited Fastrr, and tapped BUY NOW again), proceed straight to checkout!
            let alreadyInCart = false;
            if (res.status === 422) {
              try {
                const cartRes = await fetch(rootUrl + 'cart.js', { headers: { Accept: 'application/json' } });
                if (cartRes.ok) {
                  const cartData = await cartRes.json();
                  alreadyInCart = Array.isArray(cartData.items) && cartData.items.some(
                    (it) => String(it.variant_id) === String(selectedVariantId) || String(it.id) === String(selectedVariantId)
                  );
                }
              } catch (_) {}
            }
            if (!alreadyInCart) {
              if (msgEl) {
                msgEl.textContent =
                  data.description || data.message || 'Unable to proceed to checkout.';
              }
              buyNowBtn.disabled = false;
              buyNowBtn.textContent = origLabel;
              if (addBtn) addBtn.disabled = false;
              return;
            }
          }
          // Refresh cart badge silently, then launch Fastrr with automatic native fallback
          refreshCartDrawer();
          launchFastrrOrNativeCheckout(e, buyNowBtn, origLabel);
          if (addBtn) addBtn.disabled = false;
        } catch (err) {
          if (msgEl) {
            msgEl.textContent = 'Could not connect to checkout. Please try again.';
          }
          buyNowBtn.disabled = false;
          buyNowBtn.textContent = origLabel;
          if (addBtn) addBtn.disabled = false;
        }
      } else {
        // Non-purchasable preview or demo fallback
        if (msgEl) {
          msgEl.textContent = 'Live checkout requires a connected Shopify product.';
        }
        buyNowBtn.disabled = false;
        buyNowBtn.textContent = origLabel;
        if (addBtn) addBtn.disabled = false;
      }
    });
  }

  // STYLE WITH & YOU MAY ALSO LIKE
  // Temporary items (isTemporary === true) remain strictly non-purchasable and never touch Shopify cart.
  const styleDataEl = $('grphx-style-items');
  const styleGrid = $('style-grid');
  const alsoGrid = $('also-grid');
  const countSelect = $('look-count');
  const veil = $('quickveil');

  if (styleDataEl && (styleGrid || alsoGrid)) {
    let styleData = { styleWith: [], alsoLike: [] };
    try {
      styleData = JSON.parse(styleDataEl.textContent);
    } catch (e) {}

    let activeQuickItem = null;
    let activeQuickSize = null;
    let activeQuickVariant = null;

    function createStyleCard(item) {
      const art = document.createElement('article');
      art.className = 'stylecard';
      const isReal = item.isTemporary === false && item.url && item.url !== '#';
      const priceText = item.price || 'PRICE TBC';
      const colorText = item.color ? `${item.color} · ${priceText}` : priceText;
      const titleHtml = isReal
        ? `<a href="${item.url}">${item.name}</a>`
        : item.name;
      const imgWrapTag = isReal ? 'a' : 'div';
      const imgWrapHref = isReal ? `href="${item.url}"` : '';

      const isDropItem =
        item.tag &&
        (item.tag.indexOf('PRE-ORDER') !== -1 || item.tag.indexOf('DROPS') !== -1);
      const badgeHtml = isDropItem
        ? `<span class="gx-pair-badge">${item.tag}</span>`
        : '';
      const quickPlusHtml = isDropItem
        ? ''
        : `<button class="quickplus" aria-label="Quick add ${item.name}" type="button">+</button>`;

      art.innerHTML = `
        <div class="stylevisual">
          <${imgWrapTag} ${imgWrapHref} style="display:block;width:100%;height:100%;">
            <img loading="lazy" alt="${item.name}" src="${item.img}">
          </${imgWrapTag}>
          ${badgeHtml}
          ${quickPlusHtml}
        </div>
        <div class="stylemeta">
          <div>
            <strong>${titleHtml}</strong>
            <p>${colorText}</p>
          </div>
          <span>${item.tag || 'THE RESET'}</span>
        </div>
      `;
      const qp = art.querySelector('.quickplus');
      if (qp) {
        qp.addEventListener('click', (e) => {
          e.preventDefault();
          e.stopPropagation();
          openQuickModal(item);
        });
      }
      return art;
    }

    function renderStyleGrids() {
      const limit = countSelect ? Number(countSelect.value) || 3 : 3;
      if (styleGrid) {
        styleGrid.replaceChildren();
        const items = styleData.styleWith || [];
        items.slice(0, limit).forEach((p) => styleGrid.append(createStyleCard(p)));
      }
      if (alsoGrid && !alsoGrid.dataset.rendered) {
        alsoGrid.dataset.rendered = 'true';
        alsoGrid.replaceChildren();
        const alsoItems = styleData.alsoLike || [];
        alsoItems.forEach((p) => alsoGrid.append(createStyleCard(p)));
      }
    }

    if (countSelect) {
      countSelect.addEventListener('change', renderStyleGrids);
    }
    renderStyleGrids();

    function openQuickModal(item) {
      activeQuickItem = item;
      activeQuickSize = null;
      activeQuickVariant = null;

      const isTemp =
        item.isTemporary !== false ||
        !item.variants ||
        item.variants.length === 0;

      if ($('quicktitle')) $('quicktitle').textContent = item.name;
      if ($('quickcolor')) {
        $('quickcolor').textContent =
          'COLOUR / ' +
          (item.color || 'BLACK') +
          (!isTemp && item.price ? ' · ' + item.price : '');
      }
      if ($('quickstatus')) $('quickstatus').textContent = '';

      const sizesWrap = $('quicksizes');
      if (sizesWrap) {
        sizesWrap.replaceChildren();
        if (isTemp) {
          ['XS', 'S', 'M', 'L', 'XL'].forEach((size) => {
            const b = document.createElement('button');
            b.textContent = size;
            b.type = 'button';
            b.addEventListener('click', () => {
              activeQuickSize = size;
              activeQuickVariant = null;
              sizesWrap.querySelectorAll('button').forEach((x) => x.classList.remove('active'));
              b.classList.add('active');
              if ($('quickadd')) {
                $('quickadd').textContent = 'ADD TO BAG — DEMO';
              }
            });
            sizesWrap.append(b);
          });
        } else {
          item.variants.forEach((v) => {
            const b = document.createElement('button');
            b.textContent = v.title;
            b.type = 'button';
            if (v.available === false) {
              b.disabled = true;
            }
            b.addEventListener('click', () => {
              if (b.disabled) return;
              activeQuickSize = v.title;
              activeQuickVariant = v;
              sizesWrap.querySelectorAll('button').forEach((x) => x.classList.remove('active'));
              b.classList.add('active');
              if ($('quickadd')) {
                $('quickadd').textContent = 'ADD TO BAG — ' + v.title;
              }
            });
            sizesWrap.append(b);
          });
        }
      }

      if ($('quickadd')) {
        $('quickadd').textContent = 'SELECT SIZE — ADD TO BAG';
      }
      veil?.classList.add('active');
    }

    if ($('quickclose')) {
      $('quickclose').addEventListener('click', () => veil?.classList.remove('active'));
    }
    if (veil) {
      veil.addEventListener('click', (e) => {
        if (e.target === veil) veil.classList.remove('active');
      });
    }
    if ($('quickadd')) {
      $('quickadd').addEventListener('click', async () => {
        if (!activeQuickItem || !activeQuickSize) {
          if ($('quickstatus')) $('quickstatus').textContent = 'Please select a size first.';
          return;
        }

        const isRealPurchasable =
          activeQuickItem.isTemporary === false &&
          activeQuickVariant &&
          activeQuickVariant.id &&
          /^\d+$/.test(String(activeQuickVariant.id)) &&
          activeQuickVariant.available !== false;

        if (!isRealPurchasable) {
          // Strict guard: NEVER add a temporary or unlinked item to the Shopify cart
          if ($('quickstatus')) {
            $('quickstatus').textContent = `${activeQuickItem.name} / ${activeQuickSize} added to demo look selection. Shopify cart connection pending.`;
          }
          return;
        }

        const ok = await addRealVariantToCart(
          activeQuickVariant.id,
          $('quickadd'),
          $('quickstatus')
        );
        if (ok) {
          veil?.classList.remove('active');
        }
      });
    }
  }
  // Sync bag count on page load (handles cached HTML)
  if (window.location.protocol !== 'file:' && productData.hasRealProduct) {
    fetch(rootUrl + 'cart.js', { headers: { Accept: 'application/json' } })
      .then((r) => (r.ok ? r.json() : null))
      .then((cart) => {
        const bc = $('bagCount');
        if (bc && cart && typeof cart.item_count === 'number') {
          bc.textContent = cart.item_count > 0 ? `(${cart.item_count})` : '';
        }
      })
      .catch(() => {});
  }
})();
