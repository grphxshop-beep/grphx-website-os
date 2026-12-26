(function () {
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('overlay');
  const opener = document.getElementById('menuOpen');
  const closer = document.getElementById('menuClose');

  if (!sidebar || !overlay || !opener || !closer) return;

  let lastFocus = null;

  function setMenu(open) {
    sidebar.classList.toggle('open', open);
    overlay.classList.toggle('open', open);
    sidebar.setAttribute('aria-hidden', String(!open));
    opener.setAttribute('aria-expanded', String(open));
    document.body.style.overflow = open ? 'hidden' : '';
    if (open) {
      lastFocus = document.activeElement;
      closer.focus();
    } else {
      lastFocus?.focus();
    }
  }

  opener.addEventListener('click', () => setMenu(true));
  closer.addEventListener('click', () => setMenu(false));
  overlay.addEventListener('click', () => setMenu(false));

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (sidebar.classList.contains('open')) setMenu(false);
      const sp = document.getElementById('homeSearchPanel');
      if (sp && sp.classList.contains('show')) {
        sp.classList.remove('show');
        sp.setAttribute('aria-hidden', 'true');
        document.getElementById('homeSearchOpen')?.setAttribute('aria-expanded', 'false');
      }
    }
  });

  sidebar.querySelectorAll('a').forEach((a) =>
    a.addEventListener('click', () => {
      setMenu(false);
    })
  );

  // Persistent Fixed Topbar Contrast Switch on Scroll
  const homeTopbar = document.getElementById('homeTopbar');
  const heroSection = document.getElementById('home');
  if (homeTopbar) {
    function syncTopbarScroll() {
      const scrolledPastHero = heroSection
        ? heroSection.getBoundingClientRect().bottom <= (homeTopbar.offsetHeight || 68)
        : window.scrollY > 40;
      homeTopbar.classList.toggle('is-scrolled', scrolledPastHero);
    }
    syncTopbarScroll();
    window.addEventListener('scroll', syncTopbarScroll, { passive: true });
    window.addEventListener('resize', syncTopbarScroll, { passive: true });
  }

  // Homepage Slide-Down Search Panel
  const homeSearchOpen = document.getElementById('homeSearchOpen');
  const homeSearchClose = document.getElementById('homeSearchClose');
  const homeSearchPanel = document.getElementById('homeSearchPanel');
  if (homeSearchOpen && homeSearchPanel) {
    homeSearchOpen.addEventListener('click', () => {
      const open = !homeSearchPanel.classList.contains('show');
      homeSearchPanel.classList.toggle('show', open);
      homeSearchPanel.setAttribute('aria-hidden', String(!open));
      homeSearchOpen.setAttribute('aria-expanded', String(open));
      if (open) homeSearchPanel.querySelector('input')?.focus();
    });
  }
  if (homeSearchClose && homeSearchPanel) {
    homeSearchClose.addEventListener('click', () => {
      homeSearchPanel.classList.remove('show');
      homeSearchPanel.setAttribute('aria-hidden', 'true');
      homeSearchOpen?.setAttribute('aria-expanded', 'false');
    });
  }

  // Live Bag Count Sync on Homepage
  const homeBagCount = document.getElementById('homeBagCount');
  if (homeBagCount && window.location.protocol !== 'file:') {
    const root = (window.Shopify && window.Shopify.routes && window.Shopify.routes.root) || '/';
    fetch(root + 'cart.js', { headers: { Accept: 'application/json' } })
      .then((r) => (r.ok ? r.json() : null))
      .then((cart) => {
        if (cart && typeof cart.item_count === 'number') {
          homeBagCount.textContent = cart.item_count > 0 ? '(' + cart.item_count + ')' : '';
        }
      })
      .catch(() => {});
  }

  // Responsive Hero Campaign Video (16:9 desktop / 9:16 mobile) + Default-On Sound Toggle
  const heroVideo = document.getElementById('grphxHeroVideo');
  const soundBtn = document.getElementById('heroSoundToggle');
  if (heroVideo) {
    const mobileMQ = window.matchMedia('(max-width: 720px)');
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const defaultSoundOn = heroVideo.dataset.soundDefault !== 'false';
    let userMuted = !defaultSoundOn;
    let unlockArmed = false;

    function updateSoundButton() {
      if (!soundBtn) return;
      const soundOn = !heroVideo.muted;
      soundBtn.textContent = soundOn ? 'SOUND ON' : 'SOUND OFF';
      soundBtn.setAttribute('aria-pressed', String(soundOn));
      soundBtn.setAttribute(
        'aria-label',
        soundOn ? 'Turn campaign film sound off' : 'Turn campaign film sound on'
      );
    }

    function disarmUnlock() {
      if (!unlockArmed) return;
      unlockArmed = false;
      window.removeEventListener('touchend', handleFirstInteraction, true);
      window.removeEventListener('click', handleFirstInteraction, true);
      window.removeEventListener('keydown', handleFirstInteraction, true);
    }

    function handleFirstInteraction(e) {
      if (userMuted) {
        disarmUnlock();
        return;
      }
      // Let the dedicated sound button handle its own click without double-toggling
      if (soundBtn && e.target instanceof Node && soundBtn.contains(e.target)) {
        return;
      }
      heroVideo.muted = false;
      const playPromise = heroVideo.play();
      if (playPromise && typeof playPromise.then === 'function') {
        playPromise
          .then(() => {
            if (!heroVideo.muted && !heroVideo.paused) {
              disarmUnlock();
              updateSoundButton();
            }
          })
          .catch((err) => {
            if (err && err.name === 'AbortError') return;
            heroVideo.muted = true;
            updateSoundButton();
            heroVideo.play().catch(() => {});
          });
      } else {
        disarmUnlock();
        updateSoundButton();
      }
    }

    function armFirstInteractionUnlock() {
      if (unlockArmed || userMuted) return;
      unlockArmed = true;
      window.addEventListener('touchend', handleFirstInteraction, { capture: true, passive: true });
      window.addEventListener('click', handleFirstInteraction, { capture: true, passive: true });
      window.addEventListener('keydown', handleFirstInteraction, { capture: true, passive: true });
    }

    function startPlayback() {
      if (reducedMotion) {
        heroVideo.pause();
        heroVideo.muted = true;
        updateSoundButton();
        return;
      }

      if (userMuted) {
        heroVideo.muted = true;
        updateSoundButton();
        const mutedPromise = heroVideo.play();
        if (mutedPromise && typeof mutedPromise.catch === 'function') {
          mutedPromise.catch(() => {});
        }
        return;
      }

      // Pause briefly before requesting unmuted playback so browsers reliably
      // report autoplay policy via the returned Promise rather than silently pausing.
      heroVideo.pause();
      heroVideo.muted = false;
      const playPromise = heroVideo.play();
      if (playPromise && typeof playPromise.then === 'function') {
        playPromise
          .then(() => {
            if (!heroVideo.muted && !heroVideo.paused) {
              disarmUnlock();
              updateSoundButton();
            } else {
              heroVideo.muted = true;
              updateSoundButton();
              heroVideo.play().catch(() => {});
              armFirstInteractionUnlock();
            }
          })
          .catch((err) => {
            if (err && err.name === 'AbortError') return;
            // Browser blocked unmuted autoplay on initial load: play muted so the
            // campaign film never stalls, and unlock sound on the first user gesture.
            heroVideo.muted = true;
            updateSoundButton();
            heroVideo.play().catch(() => {});
            armFirstInteractionUnlock();
          });
      } else {
        updateSoundButton();
      }
    }

    function syncVideoSource() {
      const targetSrc = mobileMQ.matches
        ? heroVideo.dataset.mobileSrc
        : heroVideo.dataset.desktopSrc;
      if (!targetSrc) return;
      const sourceEl = heroVideo.querySelector('source');
      const current = sourceEl ? sourceEl.getAttribute('src') : heroVideo.getAttribute('src');
      if (current !== targetSrc) {
        if (sourceEl) {
          sourceEl.setAttribute('src', targetSrc);
        } else {
          heroVideo.setAttribute('src', targetSrc);
        }
        heroVideo.load();
      }
      startPlayback();
    }

    syncVideoSource();
    if (typeof mobileMQ.addEventListener === 'function') {
      mobileMQ.addEventListener('change', syncVideoSource);
    }

    if (soundBtn) {
      soundBtn.addEventListener('click', () => {
        disarmUnlock();
        const wantSound = heroVideo.muted;
        if (wantSound) {
          userMuted = false;
          heroVideo.muted = false;
          const playPromise = heroVideo.play();
          if (playPromise && typeof playPromise.then === 'function') {
            playPromise
              .then(updateSoundButton)
              .catch(() => {
                heroVideo.muted = true;
                updateSoundButton();
              });
          } else {
            updateSoundButton();
          }
        } else {
          userMuted = true;
          heroVideo.muted = true;
          updateSoundButton();
        }
      });
    }
  }
})();
