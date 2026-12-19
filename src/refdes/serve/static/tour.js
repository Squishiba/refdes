// The interactive-tutorial engine: a spotlight tour over the live editor plus
// a hover-help mode. It is an OVERLAY, not a router view: it never clears the
// #detail / #list / #sidebar panes, and a nav step borrows the router only by
// setting location.hash. Content lives in tutcontent.js; this module owns the
// overlay, the spotlight ring, the popover, the keyboard, persistence and
// teardown. The card language follows hovercard.js (a fixed card on
// document.body); the tour layer sits above it (z-index 40, tour.css).
import { el } from './dom.js';
import { icon } from './icons.js';
import * as icons from './icons.js';
import { api } from './api.js';
import { browserStorage } from './storage.js';
import { TOUR_STEPS, HELP_TEXTS } from './tutcontent.js';

export const TOUR_STORAGE_KEY = 'refdes.editor.tour';

function readState(store) {
  if (!store || !store.getItem) return null;
  try {
    const raw = store.getItem(TOUR_STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (_) {
    return null;
  }
}

function writeState(store, state) {
  if (!store || !store.setItem) return;
  try {
    store.setItem(TOUR_STORAGE_KEY, JSON.stringify(state));
  } catch (_) {
    // A full quota costs the tour its progress, not the page.
  }
}

function clearState(store) {
  if (!store || !store.removeItem) return;
  try {
    store.removeItem(TOUR_STORAGE_KEY);
  } catch (_) {
    // Same guard as writeState.
  }
}

// className-string form of classList.toggle: the tour builds plain nodes and
// the node-test harness implements className, not classList.
function toggleClass(node, cls, on) {
  const parts = String(node.className || '').split(/\s+/).filter(Boolean);
  const at = parts.indexOf(cls);
  if (on && at < 0) parts.push(cls);
  if (!on && at >= 0) parts.splice(at, 1);
  node.className = parts.join(' ');
}

const ITEM_ROUTE = /^#\/items\/[^/?]/;

export function shouldOfferTour(store) {
  const state = readState(store === undefined ? browserStorage() : store);
  return !(state && state.seen);
}

function isListRoute(hash) {
  return !hash || hash === '#/items' || hash.startsWith('#/items?');
}

// The one-time invite bar for the top of the page: shown only while the
// project's tour has not been seen and the items list is on screen.
export function createTourInvite({ launch, dismiss, storage, doc } = {}) {
  const store = storage === undefined ? browserStorage() : storage;
  const d = doc || (typeof document !== 'undefined' ? document : null);
  const bar = el('div', 'tour-invite');
  bar.setAttribute('role', 'status');
  const text = el('span', 'tour-invite-text', 'New to the editor? Take the tour.');
  const start = el('button', 'btn tour-invite-start', 'Start the tour');
  const thanks = el('button', 'btn tour-invite-dismiss', 'No thanks');
  start.type = 'button';
  thanks.type = 'button';
  bar.appendChild(text);
  bar.appendChild(start);
  bar.appendChild(thanks);
  const hashOf = () => (typeof location !== 'undefined' && location ? location.hash || '' : '');
  function refresh() {
    bar.hidden = !(shouldOfferTour(store) && isListRoute(hashOf()));
    // The bar sits in flow under the top bar; the Navis pill is fixed at
    // top: 52px and lands on the bar's buttons. The body class lets the CSS
    // push the pill (and panel) below the bar while it is open.
    if (d && d.body) toggleClass(d.body, 'tour-invite-open', !bar.hidden);
  }
  start.addEventListener('click', () => {
    writeState(store, { seen: true, step: 0 });
    refresh();
    if (launch) launch();
  });
  thanks.addEventListener('click', () => {
    writeState(store, { seen: true });
    refresh();
    if (dismiss) dismiss();
  });
  refresh();
  return {
    node: bar,
    refresh,
    destroy() {
      if (bar.parentNode && bar.parentNode.removeChild) bar.parentNode.removeChild(bar);
      if (d && d.body) toggleClass(d.body, 'tour-invite-open', false);
    },
  };
}

// The top-bar Tour button: the markup lives in index.html (no inline
// handlers, so the page keeps its CSP); this builds the pixel glyph and
// wires the click.
export function createTourControl({ launch, doc } = {}) {
  const d = doc || (typeof document !== 'undefined' ? document : null);
  const button = d && d.getElementById ? d.getElementById('tour-btn') : null;
  if (!button) return { node: null, destroy() {} };
  const glyph = icon('tour');
  if (glyph && button.insertBefore) button.insertBefore(glyph, button.firstChild || null);
  const fire = () => {
    if (launch) launch();
  };
  button.addEventListener('click', fire);
  return {
    node: button,
    destroy() {
      button.removeEventListener('click', fire);
    },
  };
}

function matchesSel(node, sel) {
  if (!node || !sel) return false;
  for (const part of String(sel).split(',')) {
    const token = part.trim();
    if (!token) continue;
    if (token.startsWith('.')) {
      if ((node.className || '').split(/\s+/).includes(token.slice(1))) return true;
    } else if (token.startsWith('#')) {
      if (node.id === token.slice(1)) return true;
    } else if (node.tagName === token.toUpperCase()) {
      return true;
    }
  }
  return false;
}

function closestTo(node, sel) {
  let cursor = node;
  while (cursor) {
    if (matchesSel(cursor, sel)) return cursor;
    cursor = cursor.parentNode;
  }
  return null;
}

// Breadth-first search through the child tree: the fallback for DOM stubs
// whose querySelector does not speak real selectors (the browser path never
// needs it — document.querySelector answers first).
function searchTree(root, sel) {
  const queue = root && root.children ? root.children.slice() : [];
  while (queue.length) {
    const node = queue.shift();
    if (matchesSel(node, sel)) return node;
    if (node.children) queue.push(...node.children);
  }
  return null;
}

export function startTour(options = {}) {
  const d = options.doc || (typeof document !== 'undefined' ? document : null);
  const w = options.win || (typeof window !== 'undefined' ? window : null);
  const loc = options.loc || (typeof location !== 'undefined' ? location : null);
  const stepList = options.steps || TOUR_STEPS;
  const helpEntries = options.helpTexts || HELP_TEXTS;
  const store = options.storage === undefined ? browserStorage() : options.storage;
  const raf = (fn) => {
    if (typeof requestAnimationFrame === 'function') return requestAnimationFrame(fn);
    return Promise.resolve().then(fn);
  };
  // The exact object demo callbacks receive (the tutcontent.js contract).
  const ctx = { api, el, icons, storage: store };

  const overlay = el('div', 'tour-overlay');
  overlay.setAttribute('role', 'dialog');
  overlay.setAttribute('aria-modal', 'true');
  const blocker = el('div', 'tour-blocker');
  const spotlight = el('div', 'tour-spotlight');
  spotlight.hidden = true;
  const popover = el('div', 'tour-popover');
  const titleEl = el('h2', 'tour-title');
  const textEl = el('p', 'tour-text');
  const counterEl = el('span', 'tour-counter');
  const host = el('div', 'tour-demo');
  const footer = el('div', 'tour-footer');
  const backBtn = el('button', 'btn tour-back', 'Back');
  const nextBtn = el('button', 'btn tour-next', 'Next');
  const finishBtn = el('button', 'btn tour-finish', 'Finish');
  const skipBtn = el('button', 'btn tour-skip', 'Skip tour');
  const helpToggle = el('button', 'btn tour-help', 'Help');
  for (const btn of [backBtn, nextBtn, finishBtn, skipBtn, helpToggle]) btn.type = 'button';
  helpToggle.setAttribute('aria-pressed', 'false');
  const helpGlyph = icon('help');
  if (helpGlyph && helpToggle.insertBefore) helpToggle.insertBefore(helpGlyph, helpToggle.firstChild || null);
  const helpCard = el('div', 'tour-help-card');
  helpCard.hidden = true;

  popover.appendChild(titleEl);
  popover.appendChild(textEl);
  popover.appendChild(counterEl);
  footer.appendChild(backBtn);
  footer.appendChild(nextBtn);
  footer.appendChild(finishBtn);
  footer.appendChild(skipBtn);
  footer.appendChild(helpToggle);
  popover.appendChild(footer);
  overlay.appendChild(blocker);
  overlay.appendChild(spotlight);
  overlay.appendChild(popover);
  overlay.appendChild(helpCard);
  if (d && d.body) d.body.appendChild(overlay);

  let index = -1;
  let currentTarget = null;
  let demoCleanup = null;
  let helpOn = false;
  let destroyed = false;
  let practiceOff = null;
  const skipped = [];

  function endPractice() {
    if (practiceOff) {
      const fn = practiceOff;
      practiceOff = null;
      fn();
    }
  }

  function queryTarget(sel) {
    if (!sel || !d) return null;
    let found = null;
    if (d.querySelector) {
      try {
        found = d.querySelector(sel);
      } catch (_) {
        found = null;
      }
    }
    if (found) return found;
    return d.body ? searchTree(d.body, sel) : null;
  }

  function clearDemo() {
    if (demoCleanup) {
      const fn = demoCleanup;
      demoCleanup = null;
      fn();
    }
    host.textContent = '';
    if (host.parentNode && host.parentNode.removeChild) host.parentNode.removeChild(host);
  }

  function place() {
    const target = currentTarget;
    if (!target || !target.getBoundingClientRect) return;
    const rect = target.getBoundingClientRect();
    const pad = 6;
    spotlight.style.left = `${rect.left - pad}px`;
    spotlight.style.top = `${rect.top - pad}px`;
    spotlight.style.width = `${rect.width + pad * 2}px`;
    spotlight.style.height = `${rect.height + pad * 2}px`;
    const vw = (w && w.innerWidth) || 1024;
    const vh = (w && w.innerHeight) || 768;
    const pw = popover.offsetWidth || 320;
    const ph = popover.offsetHeight || 220;
    let left = rect.left;
    let top = rect.bottom + pad + 8;
    if (top + ph > vh - 8) top = rect.top - ph - pad - 8;
    if (top < 8) top = 8;
    if (left + pw > vw - 8) left = vw - pw - 8;
    if (left < 8) left = 8;
    popover.style.left = `${left}px`;
    popover.style.top = `${top}px`;
  }

  // 'first-item' nav: stay on the open item, or open the first list row.
  // Steps that spotlight the item pane need an item open; navigating to
  // '#/items' would hide the pane the step is about.
  function firstItemNav() {
    const hash = (loc && loc.hash) || '';
    if (ITEM_ROUTE.test(hash)) return hash;
    const row = queryTarget('.item-link');
    // getAttribute, not .href: the anchor IDL getter resolves the relative
    // '#/items/ID' to an absolute URL, and assigning that to location.hash
    // writes the whole URL into the fragment, which the router cannot match.
    const href = row && row.getAttribute ? row.getAttribute('href') : null;
    return href || hash;
  }

  function applyNav(step) {
    return new Promise((resolve) => {
      const nav = step.nav === 'first-item' ? firstItemNav() : step.nav;
      if (!nav || !loc || !w || loc.hash === nav) {
        raf(resolve);
        return;
      }
      let timer = null;
      const hashDone = () => {
        if (timer !== null && w.clearTimeout) w.clearTimeout(timer);
        w.removeEventListener('hashchange', hashDone);
        raf(resolve);
      };
      w.addEventListener('hashchange', hashDone);
      // A nav that writes an unchanged fragment fires no hashchange (an
      // anchor href identical to the current route): the tour shows the
      // step in place rather than waiting on an event that can never come.
      if (w.setTimeout) timer = w.setTimeout(hashDone, 1200);
      loc.hash = nav;
    });
  }

  async function showStep(i) {
    if (destroyed) return false;
    const step = stepList[i];
    if (!step) return false;
    endPractice();
    await applyNav(step);
    if (destroyed) return false;
    const target = queryTarget(step.sel);
    if (!target) {
      skipped.push(step.id === undefined ? String(i) : String(step.id));
      return false;
    }
    index = i;
    currentTarget = target;
    titleEl.textContent = step.title || '';
    textEl.textContent = step.text || '';
    counterEl.textContent = `${i + 1} / ${stepList.length}`;
    clearDemo();
    if (typeof step.demo === 'function' && popover.insertBefore) {
      popover.insertBefore(host, footer);
      const cleanup = step.demo(host, ctx);
      if (typeof cleanup === 'function') demoCleanup = cleanup;
    }
    spotlight.hidden = false;
    nextBtn.hidden = false;
    finishBtn.hidden = true;
    place();
    writeState(store, { seen: true, step: i });
    // Practice steps: "do it yourself". The overlay stops eating clicks so
    // the real UI answers; a hashchange whose goal passes advances the tour.
    toggleClass(overlay, 'practice', !!step.practice);
    if (step.practice && typeof step.done === 'function' && w) {
      const tick = () => {
        let ok = false;
        try {
          ok = !!step.done();
        } catch (_) {
          ok = false;
        }
        if (ok) {
          endPractice();
          go(1);
        }
      };
      w.addEventListener('hashchange', tick);
      practiceOff = () => w.removeEventListener('hashchange', tick);
      tick();
    }
    return true;
  }

  async function go(delta) {
    clearDemo();
    const from = index;
    let i = from + delta;
    while (i >= 0 && i < stepList.length) {
      if (await showStep(i)) return true;
      i += delta;
    }
    index = from;
    if (delta > 0) {
      nextBtn.hidden = true; // past the last visible step: only Finish remains
      finishBtn.hidden = false;
    }
    return false;
  }

  function hideHelp() {
    helpCard.hidden = true;
    helpCard.textContent = '';
  }

  function toggleHelp() {
    helpOn = !helpOn;
    helpToggle.textContent = helpOn ? 'Help: on' : 'Help';
    helpToggle.setAttribute('aria-pressed', helpOn ? 'true' : 'false');
    if (!helpOn) hideHelp();
  }

  function helpHit(target) {
    for (const entry of helpEntries) {
      if (!entry || typeof entry.sel !== 'string' || !entry.sel) continue;
      const node = closestTo(target, entry.sel);
      if (node) return { entry, node };
    }
    return null;
  }

  function onHelpClick(event) {
    if (!helpOn) return;
    const hit = helpHit(event && event.target);
    if (!hit) return;
    helpCard.textContent = '';
    helpCard.appendChild(el('strong', 'tour-help-title', hit.entry.title));
    helpCard.appendChild(el('p', 'tour-help-text', hit.entry.text));
    helpCard.hidden = false;
    if (hit.node.getBoundingClientRect) {
      const rect = hit.node.getBoundingClientRect();
      const vw = (w && w.innerWidth) || 1024;
      const cw = helpCard.offsetWidth || 260;
      let left = rect.left;
      if (left + cw > vw - 8) left = vw - cw - 8;
      if (left < 8) left = 8;
      helpCard.style.left = `${left}px`;
      helpCard.style.top = `${rect.bottom + 6}px`;
    }
  }

  function onFinished() {
    clearState(store); // Finish is the only path that resets persisted progress
    destroy();
  }

  function onKeydown(event) {
    if (!event) return;
    if (event.key === 'Escape') {
      if (!helpCard.hidden) {
        hideHelp();
        return;
      }
      destroy();
      return;
    }
    if (event.key === 'Enter') {
      const src = event.target;
      if (src && src.tagName === 'BUTTON') return; // Enter activates a focused button
      go(1);
      return;
    }
    if (event.key === 'H' && event.shiftKey) toggleHelp();
  }

  const reposition = () => {
    if (currentTarget) place();
  };

  function destroy() {
    if (destroyed) return;
    destroyed = true;
    clearDemo();
    endPractice();
    if (w && w.removeEventListener) {
      w.removeEventListener('keydown', onKeydown);
      w.removeEventListener('resize', reposition);
      w.removeEventListener('scroll', reposition, true);
    }
    if (d && d.removeEventListener) d.removeEventListener('click', onHelpClick);
    if (overlay.parentNode && overlay.parentNode.removeChild) overlay.parentNode.removeChild(overlay);
  }

  if (w && w.addEventListener) {
    w.addEventListener('keydown', onKeydown);
    w.addEventListener('resize', reposition);
    w.addEventListener('scroll', reposition, true);
  }
  if (d && d.addEventListener) d.addEventListener('click', onHelpClick);
  nextBtn.addEventListener('click', () => go(1));
  backBtn.addEventListener('click', () => go(-1));
  finishBtn.addEventListener('click', onFinished);
  skipBtn.addEventListener('click', () => destroy());
  helpToggle.addEventListener('click', toggleHelp);

  const state = readState(store);
  const saved = state && Number.isInteger(state.step) ? state.step : -1;
  index = saved >= 0 && saved < stepList.length ? saved : -1;
  writeState(store, { seen: true, step: index < 0 ? 0 : index });
  const startAt = index;
  const kickoff = startAt >= 0 ? showStep(startAt) : go(1);
  kickoff.then(() => {
    if (!destroyed && index < 0) onFinished(); // nothing to show: close and clear
  });

  return {
    overlay,
    destroy,
    next: () => go(1),
    prev: () => go(-1),
    toggleHelp,
    get index() {
      return index;
    },
    get skipped() {
      return skipped.slice();
    },
  };
}
