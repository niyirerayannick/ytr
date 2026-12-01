(() => {
  'use strict';
  function coverFallback(image) {
    if (!image.matches('.journal-image > img')) return;
    image.hidden = true;
    image.closest('.journal-image').classList.add('is-fallback');
  }
  document.addEventListener('error', event => {
    if (event.target instanceof HTMLImageElement) coverFallback(event.target);
  }, true);
  document.querySelectorAll('.journal-image > img').forEach(image => {
    if (image.complete && !image.naturalWidth) coverFallback(image);
  });
  function localizeEditorialAssets() {
    const language = document.body.classList.contains('lang-rw') ? 'rw' : 'en';
    document.querySelectorAll('.journal-image > img[data-alt-en]').forEach(image => {
      image.alt = image.getAttribute('data-alt-' + language);
    });
    document.querySelectorAll('[data-placeholder-en]').forEach(input => {
      input.placeholder = input.getAttribute('data-placeholder-' + language);
    });
    document.querySelectorAll('[data-journal-label-en]').forEach(link => {
      link.setAttribute('aria-label', link.getAttribute('data-journal-label-' + language));
    });
    document.querySelectorAll('.journal-share[data-share-url]').forEach(group => {
      const title = group.getAttribute('data-share-title-' + language);
      const link = group.querySelector('[data-article-whatsapp]');
      link.href = 'https://wa.me/?' + new URLSearchParams({ text: title + '\n' + group.dataset.shareUrl });
    });
  }
  localizeEditorialAssets();
  new MutationObserver(localizeEditorialAssets).observe(document.body, { attributes: true, attributeFilter: ['class'] });
  document.querySelectorAll('[data-copy-article]').forEach(button => {
    button.addEventListener('click', async () => {
      const group = button.closest('.journal-share');
      const status = group.querySelector('[data-copy-status]');
      try {
        await navigator.clipboard.writeText(button.dataset.copyArticle);
        button.querySelector('[data-copy-label="en"]').textContent = 'Link copied';
        button.querySelector('[data-copy-label="rw"]').textContent = 'Ihuza ryakoporowe';
        status.textContent = document.body.classList.contains('lang-rw') ? 'Ihuza ryakoporowe.' : 'Article link copied to clipboard.';
      } catch (_) {
        const input = group.querySelector('[data-copy-fallback]');
        input.hidden = false;
        input.focus();
        input.select();
        status.textContent = document.body.classList.contains('lang-rw') ? 'Koporora ihuza riri hejuru.' : 'Select and copy the article URL above.';
      }
    });
  });
  const bar = document.querySelector('[data-reading-progress]');
  const content = document.querySelector('[data-reading-content]');
  if (!bar || !content) return;
  let pending = false;
  function measure() {
    const rect = content.getBoundingClientRect();
    const navigation = document.querySelector('.site-nav');
    const top = navigation ? Math.max(0, navigation.getBoundingClientRect().bottom) : 0;
    const distance = Math.max(1, rect.height - innerHeight + top);
    const progress = Math.min(1, Math.max(0, (top - rect.top) / distance));
    document.documentElement.style.setProperty('--journal-nav-bottom', top + 'px');
    bar.style.transform = `scaleX(${progress})`;
    pending = false;
  }
  function schedule() {
    if (!pending) { pending = true; requestAnimationFrame(measure); }
  }
  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', schedule);
  window.addEventListener('load', schedule);
  if ('ResizeObserver' in window) new ResizeObserver(schedule).observe(content);
  schedule();
})();
