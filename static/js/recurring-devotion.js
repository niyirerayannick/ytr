/* Server owns schedule and durations, independent of the device clock. */
(() => {
  'use strict';
  const selector = '[data-recurring-devotion]';
  if (!document.querySelector(selector)) return;
  const timers = new WeakMap();
  const countdowns = new WeakMap();
  let busy = false;
  function disableJoins(root = document) {
    root.querySelectorAll('[data-devotion-join]').forEach(link => {
      link.removeAttribute('href');
      link.setAttribute('aria-disabled', 'true');
      link.textContent = document.body.classList.contains('lang-rw')
        ? 'Turagenzura igihe cy’isengesho…' : 'Checking the scheduled session…';
    });
  }
  function renderCountdown(card) {
    const end = countdowns.get(card);
    if (end === undefined) return;
    const remaining = Math.max(0, Math.ceil((end - performance.now()) / 1000));
    const days = Math.floor(remaining / 86400);
    const hours = String(Math.floor(remaining % 86400 / 3600)).padStart(2, '0');
    const minutes = String(Math.floor(remaining % 3600 / 60)).padStart(2, '0');
    const seconds = String(remaining % 60).padStart(2, '0');
    card.querySelectorAll('[data-countdown-value]').forEach(value => {
      value.textContent = value.dataset.countdownValue === 'rw'
        ? `Iminsi ${days} · ${hours}:${minutes}:${seconds}`
        : `${days}d ${hours}h ${minutes}m ${seconds}s`;
    });
  }
  function arm(card, requestStarted = performance.now()) {
    clearTimeout(timers.get(card));
    if (card.hasAttribute('data-countdown-seconds')) {
      countdowns.set(card, requestStarted + Number(card.dataset.countdownSeconds) * 1000);
      renderCountdown(card);
    }
    const remaining = Number(card.dataset.refreshAfter) * 1000 - (performance.now() - requestStarted);
    timers.set(card, setTimeout(() => {
      disableJoins(card);
      card.querySelectorAll('[data-mass-live-indicator]').forEach(indicator => { indicator.hidden = true; });
      refresh();
    }, Math.max(0, remaining)));
  }
  async function refresh() {
    if (busy || document.hidden) return;
    busy = true;
    try {
      await Promise.all(Array.from(document.querySelectorAll(selector)).map(async card => {
        const requestStarted = performance.now();
        try {
          const response = await fetch(card.dataset.statusUrl, { cache: 'no-store', credentials: 'same-origin' });
          if (!response.ok) throw new Error('Unavailable');
          const fragment = document.createElement('template');
          fragment.innerHTML = await response.text();
          const updated = fragment.content.querySelector(selector);
          if (!updated) throw new Error('Invalid status');
          const focusedJoin = card.querySelector('[data-devotion-join]') === document.activeElement;
          clearTimeout(timers.get(card));
          card.replaceWith(updated);
          arm(updated, requestStarted);
          if (focusedJoin) updated.querySelector('[data-devotion-join]')?.focus({ preventScroll: true });
        } catch (_) { disableJoins(card); }
      }));
    } finally { busy = false; }
  }
  document.querySelectorAll(selector).forEach(card => arm(card));
  setInterval(() => document.querySelectorAll(selector).forEach(renderCountdown), 1000);
  setInterval(refresh, 30000);
  window.addEventListener('pageshow', () => { disableJoins(); refresh(); });
  window.addEventListener('online', refresh);
  window.addEventListener('offline', () => disableJoins());
  document.addEventListener('visibilitychange', () => {
    disableJoins();
    if (!document.hidden) refresh();
  });
})();
