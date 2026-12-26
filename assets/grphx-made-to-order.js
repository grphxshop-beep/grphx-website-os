/* ==========================================================================
   GRPHX — MADE TO ORDER (MTO) EXPERIMENTAL CONTROLLER
   Manages Size Selection, Sizing Verification, Mandatory Prepayment
   Acknowledgment, Thermal State Simulation, and Size Guide Modals.
   ========================================================================== */

(function() {
  'use strict';

  function initMtoProduct() {
    const sizeBtns = document.querySelectorAll('.mto-size-btn');
    const selectedSizeInput = document.getElementById('mtoSelectedSize');
    const ackCheckbox = document.getElementById('mtoAcknowledgeCheckbox');
    const ctaBtn = document.getElementById('mtoCtaBtn');
    const sizeAlert = document.getElementById('mtoSizeAlert');
    const form = document.getElementById('mtoProductForm');

    // Thermal Simulation
    const stageImg = document.getElementById('mtoStageImg');
    const stateBtns = document.querySelectorAll('.mto-state-btn');
    const macroThumbs = document.querySelectorAll('.mto-macro-thumb');

    // Accordions
    const accHeaders = document.querySelectorAll('.mto-acc-header');

    // Size Guide Modal
    const guideTrigger = document.getElementById('mtoSizeGuideTrigger');
    const modalBackdrop = document.getElementById('mtoSizeModal');
    const modalClose = document.getElementById('mtoModalClose');
    const unitBtns = document.querySelectorAll('.mto-unit-btn');
    const sizeTable = document.getElementById('mtoSizeTable');

    let currentSelectedSize = '';

    // 1. Size Selection
    if (sizeBtns.length > 0) {
      sizeBtns.forEach(btn => {
        btn.addEventListener('click', function() {
          if (this.classList.contains('disabled')) return;
          sizeBtns.forEach(b => b.classList.remove('active'));
          this.classList.add('active');
          currentSelectedSize = this.getAttribute('data-size');
          if (selectedSizeInput) {
            selectedSizeInput.value = currentSelectedSize;
          }
          if (sizeAlert) {
            sizeAlert.style.display = 'none';
          }
          validateOrderReadiness();
        });
      });
    }

    // 2. Mandatory Acknowledgment Checkbox
    if (ackCheckbox) {
      ackCheckbox.addEventListener('change', function() {
        validateOrderReadiness();
      });
    }

    function validateOrderReadiness() {
      const isAcknowledged = ackCheckbox ? ackCheckbox.checked : false;
      const hasSize = currentSelectedSize !== '';

      if (ctaBtn) {
        if (isAcknowledged && hasSize) {
          ctaBtn.disabled = false;
        } else {
          ctaBtn.disabled = true;
        }
      }
    }

    // Form Submission & Validation Enforcement
    if (form) {
      form.addEventListener('submit', function(e) {
        if (!currentSelectedSize) {
          e.preventDefault();
          e.stopPropagation();
          if (sizeAlert) {
            sizeAlert.style.display = 'block';
            sizeAlert.textContent = 'MANDATORY: Please select a verified garment size above.';
            sizeAlert.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
          }
          return false;
        }
        if (!ackCheckbox || !ackCheckbox.checked) {
          e.preventDefault();
          e.stopPropagation();
          if (sizeAlert) {
            sizeAlert.style.display = 'block';
            sizeAlert.textContent = 'MANDATORY: Please check the Made to Order acknowledgement box to proceed.';
            sizeAlert.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
          }
          return false;
        }
      });
    }

    // Attempt Click on CTA when disabled
    if (ctaBtn) {
      ctaBtn.addEventListener('click', function(e) {
        if (!currentSelectedSize) {
          e.preventDefault();
          if (sizeAlert) {
            sizeAlert.style.display = 'block';
            sizeAlert.textContent = 'MANDATORY: Please select a verified garment size above.';
          }
          return;
        }
        if (ackCheckbox && !ackCheckbox.checked) {
          e.preventDefault();
          if (sizeAlert) {
            sizeAlert.style.display = 'block';
            sizeAlert.textContent = 'MANDATORY: Please check the Made to Order acknowledgement box to proceed.';
          }
          return;
        }
      });
    }

    // 3. Thermal State Simulation
    if (stateBtns.length > 0 && stageImg) {
      stateBtns.forEach(btn => {
        btn.addEventListener('click', function() {
          stateBtns.forEach(b => b.classList.remove('active'));
          this.classList.add('active');
          const targetImg = this.getAttribute('data-img');
          if (targetImg) {
            stageImg.style.opacity = '0.3';
            setTimeout(() => {
              stageImg.src = targetImg;
              stageImg.style.opacity = '1';
            }, 180);
          }
        });
      });
    }

    // 4. Macro Thumbnail Gallery
    if (macroThumbs.length > 0 && stageImg) {
      macroThumbs.forEach(thumb => {
        thumb.addEventListener('click', function() {
          macroThumbs.forEach(t => t.classList.remove('active'));
          this.classList.add('active');
          const targetImg = this.getAttribute('data-img');
          if (targetImg) {
            stageImg.style.opacity = '0.3';
            setTimeout(() => {
              stageImg.src = targetImg;
              stageImg.style.opacity = '1';
            }, 180);
          }
        });
      });
    }

    // 5. Accordion Behavior
    if (accHeaders.length > 0) {
      accHeaders.forEach(header => {
        header.addEventListener('click', function() {
          const item = this.closest('.mto-acc-item');
          if (item) {
            item.classList.toggle('open');
          }
        });
      });
    }

    // 6. Size Guide Modal
    if (guideTrigger && modalBackdrop) {
      guideTrigger.addEventListener('click', function(e) {
        e.preventDefault();
        modalBackdrop.classList.add('open');
      });
    }

    if (modalClose && modalBackdrop) {
      modalClose.addEventListener('click', function() {
        modalBackdrop.classList.remove('open');
      });
    }

    if (modalBackdrop) {
      modalBackdrop.addEventListener('click', function(e) {
        if (e.target === modalBackdrop) {
          modalBackdrop.classList.remove('open');
        }
      });
    }

    // 7. Unit Toggle (CM vs INCHES)
    if (unitBtns.length > 0 && sizeTable) {
      unitBtns.forEach(btn => {
        btn.addEventListener('click', function() {
          unitBtns.forEach(b => b.classList.remove('active'));
          this.classList.add('active');
          const unit = this.getAttribute('data-unit');
          const cells = sizeTable.querySelectorAll('[data-cm]');
          cells.forEach(cell => {
            if (unit === 'in') {
              cell.textContent = cell.getAttribute('data-in');
            } else {
              cell.textContent = cell.getAttribute('data-cm');
            }
          });
        });
      });
    }
  }

  // Collection Page Filtering
  function initMtoCollection() {
    const filterBtns = document.querySelectorAll('.mto-filter-btn');
    const cards = document.querySelectorAll('.mto-product-card');

    if (filterBtns.length > 0 && cards.length > 0) {
      filterBtns.forEach(btn => {
        btn.addEventListener('click', function() {
          filterBtns.forEach(b => b.classList.remove('active'));
          this.classList.add('active');
          const cat = this.getAttribute('data-cat');

          cards.forEach(card => {
            if (cat === 'ALL' || card.getAttribute('data-cat') === cat) {
              card.style.display = 'flex';
            } else {
              card.style.display = 'none';
            }
          });
        });
      });
    }
  }

  // Initialize on DOM load
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      initMtoProduct();
      initMtoCollection();
    });
  } else {
    initMtoProduct();
    initMtoCollection();
  }
})();
