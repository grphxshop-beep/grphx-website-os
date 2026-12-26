(function () {
  const searchPanel = document.getElementById('searchPanel');
  const searchOpen = document.getElementById('searchOpen');
  const searchClose = document.getElementById('searchClose');
  const toast = document.getElementById('toast');
  const form = document.getElementById('ContactForm');

  function notice(text) {
    if (!toast) return;
    toast.textContent = text;
    toast.style.display = 'block';
    clearTimeout(window.grphxContactToastTimeout);
    window.grphxContactToastTimeout = setTimeout(() => {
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

  document.querySelectorAll('.grphx-aw27-contact-page [data-demo-link]').forEach((el) => {
    el.addEventListener('click', (e) => {
      e.preventDefault();
      notice(el.dataset.demoLink + ' — will connect when integrated with Shopify.');
    });
  });

  if (form) {
    const honeypot = form.querySelector('#ContactForm-website');
    const nameInput = form.querySelector('#ContactForm-name');
    const emailInput = form.querySelector('#ContactForm-email');
    const bodyInput = form.querySelector('#ContactForm-body');
    const clientError = form.querySelector('#ContactForm-client-error');

    const clearFieldError = (input) => {
      if (!input) return;
      input.removeAttribute('aria-invalid');
      if (clientError && !form.querySelector('[aria-invalid="true"]')) {
        clientError.hidden = true;
        clientError.textContent = '';
      }
    };

    [nameInput, emailInput, bodyInput].forEach((input) => {
      if (!input) return;
      input.addEventListener('input', () => clearFieldError(input));
    });

    form.addEventListener('submit', (e) => {
      if (honeypot && honeypot.value.trim() !== '') {
        e.preventDefault();
        return;
      }

      const missing = [];
      let firstInvalid = null;

      if (nameInput && nameInput.value.trim() === '') {
        nameInput.setAttribute('aria-invalid', 'true');
        missing.push('NAME');
        firstInvalid = firstInvalid || nameInput;
      }

      const emailVal = emailInput ? emailInput.value.trim() : '';
      const emailValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(emailVal);
      if (emailInput && !emailValid) {
        emailInput.setAttribute('aria-invalid', 'true');
        missing.push('VALID EMAIL');
        firstInvalid = firstInvalid || emailInput;
      }

      if (bodyInput && bodyInput.value.trim() === '') {
        bodyInput.setAttribute('aria-invalid', 'true');
        missing.push('MESSAGE');
        firstInvalid = firstInvalid || bodyInput;
      }

      if (firstInvalid) {
        e.preventDefault();
        if (clientError) {
          clientError.textContent = 'PLEASE PROVIDE: ' + missing.join(', ') + '.';
          clientError.hidden = false;
        }
        firstInvalid.focus();
      }
    });
  }
})();
