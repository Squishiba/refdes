// Live calc column for ```calc fenced blocks, live calc style: the textarea's
// text goes to `POST /api/item/<ref>/calc` on a 400 ms debounce and every
// row the fence computes renders in the column beside the text, level with
// the line it names. Inline `:=` calcs are not the panel's subject: the
// pre-gate fires a request only for a ```calc / ~~~calc fence, and a body
// without one costs no request and shows the empty-state hint.
//
// The client interprets no grammar: the route owns the parse of the fence,
// the statuses and every message, and the response is a flat list of rows
// with the 0-based line (into the textarea text) each rides. Three guards
// decide every response: the in-flight supersede (the previous request is
// aborted, never awaited), the sent-text snapshot (typing beat the network
// -> discard silently), and the form's revision (computed against an old
// model -> discard, and ask the shell to re-sync exactly once per dropped
// revision). A field edit on the form re-fires the identical request: the
// draft's field bag rides it, so the rows follow what the author typed.

import { api } from './api.js';
import { el } from './dom.js';
import { icon } from './icons.js';

const DEBOUNCE_MS = 400;
const COLUMN_KEY = 'refdes.live-calc.column';
const HEIGHT_KEY = 'refdes.live-calc.box-height';
// The box's own height is the author's workspace preference, persisted per
// browser like the column toggle. The floor keeps head + cols + grip usable.
const MIN_BOX_HEIGHT = 320;
const MAX_BOX_HEIGHT = 4000;
// Mirrors build.PREVIEW_SPAN_LIMIT (src/refdes/build.py); the static test
// pins the two numbers against each other.
const PREVIEW_SPAN_LIMIT = 200;

// The client pre-gate: only a ```calc / ~~~calc fence opens the panel. The
// backticks are written as \x60 so a scanner reading this file never
// mistakes the regex literal for a template literal.
export function hasCalcSyntax(text) {
  return /(?:^|\n) {0,3}(?:\x60\x60\x60|~~~)[ \t]*calc\b/.test(text);
}

export function statusKind(row) {
  return row.status === 'error' ? 'error' : 'ok';
}

export function summaryText(rows) {
  const count = rows.length;
  if (!count) return 'none yet';
  const errors = rows.filter((row) => row.status === 'error').length;
  let text = `${count} result${count === 1 ? '' : 's'}`;
  if (errors) text += ` · ${errors} error${errors === 1 ? '' : 's'}`;
  return text;
}
export const defaultColumnWidth = (boxWidth) => (boxWidth > 0
  ? Math.round(Math.max(230, Math.min(340, boxWidth * 0.42))) : 230);
export const clampColumnWidth = (boxWidth, desired) => (boxWidth > 0
  ? Math.round(Math.max(200, Math.min(boxWidth * 0.6, desired))) : 200);
// Rows ride their line's top; two rows on one line (or a wrapped row that
// reaches into the next line's band) stack DOWN by the rendered height, so
// they never overlap.
export function stackRowTops(desiredTops, heights, gap = 0) {
  const tops = [];
  let floor = -Infinity;
  desiredTops.forEach((desired, i) => {
    const top = Math.max(desired, floor);
    tops.push(top);
    floor = top + (heights[i] || 0) + gap;
  });
  return tops;
}
// A wrapped span is placed on its LAST visual line: the last rect's top.
export function spanEndTop(rects) {
  return rects && rects.length ? rects[rects.length - 1].top : 0;
}

function readColumnPref() {
  try { return localStorage.getItem(COLUMN_KEY) !== 'off'; } catch (_) { return true; }
}
function writeColumnPref(on) {
  try { localStorage.setItem(COLUMN_KEY, on ? 'on' : 'off'); } catch (_) { /* no store */ }
}

function readHeightPref() {
  try { return parseFloat(localStorage.getItem(HEIGHT_KEY)) || 0; } catch (_) { return 0; }
}
function writeHeightPref(px) {
  try { localStorage.setItem(HEIGHT_KEY, String(px)); } catch (_) { /* no store */ }
}

// The re-sync storm guard: the revision last re-synced per handle. A drop
// whose re-sync did not fix the baseline must not fire again for the SAME
// dropped revision -- drop -> re-render -> attach flush -> drop. Keyed by
// handle, so a genuinely NEW model revision fires again.
const lastStaleSync = new Map();

export function createLiveCalc(handle, { getRevision, isSaving, getFields,
  revisionFromDraft = () => false }) {
  const panel = el('section', 'live-calc');
  panel.hidden = true;

  const head = el('div', 'live-calc-headline');
  const stripTitle = el('span', 'live-calc-strip-title');
  const glyph = typeof document.createElementNS === 'function' ? icon('calc') : null;
  if (glyph) stripTitle.appendChild(glyph);
  stripTitle.appendChild(el('span', null, 'Live calc'));
  head.appendChild(stripTitle);
  const summary = el('span', 'live-calc-summary', 'none yet');
  head.appendChild(summary);
  const columnToggle = el('button', 'live-calc-show', 'Hide');
  columnToggle.type = 'button';
  columnToggle.setAttribute('aria-pressed', 'true');
  columnToggle.title = 'Show or hide the live calc column';
  head.appendChild(columnToggle);

  const empty = el('div', 'live-calc-empty');
  empty.appendChild(el('p', null, 'Results from a calc fence appear here, level with the line they compute.'));
  const hint = el('p', 'live-calc-hint', 'Try a fence:');
  hint.appendChild(el('code', null, '```calc\nV_out = 3.3 V\nP_out = V_out * 1.2 A | W\n```'));
  empty.appendChild(hint);

  const divider = el('div', 'body-box-split live-calc-split');
  divider.setAttribute('role', 'separator');
  divider.setAttribute('aria-orientation', 'vertical');
  divider.title = 'Drag to resize the calc column';

  const grip = el('div', 'body-box-resize');
  grip.setAttribute('role', 'separator');
  grip.setAttribute('aria-orientation', 'horizontal');
  grip.title = 'Drag to resize the editor height';

  const rowsBox = el('div', 'live-calc-rows');
  panel.appendChild(rowsBox);

  const notes = el('div', 'live-calc-notes');
  const footer = el('p', 'live-calc-note muted');
  footer.hidden = true;
  notes.appendChild(footer);

  let area = null;
  let destroyed = false;
  let timer = null;
  let inflight = null;
  let rows = [];
  let snapshotText = null; // the textarea value the visible rows were computed from
  let rowEls = []; // rendered row nodes, in `rows` order
  let layout = null; // { box, source, column, area, userWidth } once item.js mounts it
  let mirror = null; // hidden text mirror for the wrapped-line measurement
  let dragState = null;
  let heightDrag = null;

  function hasClass(node, cls) {
    return !!node && (node.className || '').split(/\s+/).includes(cls);
  }
  // classList is the browser's; the node-test DOMs only expose className.
  function setClass(node, cls, on) {
    if (!node) return;
    if (node.classList && node.classList.toggle) { node.classList.toggle(cls, on); return; }
    const tokens = (node.className || '').split(/\s+/).filter((t) => t && t !== cls);
    if (on) tokens.push(cls);
    node.className = tokens.join(' ');
  }
  function applyColumnVisibility(visible, persist) {
    if (layout && layout.box) setClass(layout.box, 'calc-hidden', !visible);
    columnToggle.textContent = visible ? 'Hide' : 'Show';
    columnToggle.setAttribute('aria-pressed', visible ? 'true' : 'false');
    if (persist) writeColumnPref(visible);
  }
  function boxWidth() {
    const box = layout && layout.box;
    if (!box) return 0;
    return typeof box.getBoundingClientRect === 'function'
      ? box.getBoundingClientRect().width || 0 : box.clientWidth || 0;
  }
  function applyWidth(width) {
    if (layout && layout.box && width > 0) {
      layout.box.style.setProperty('--livecalc-width', `${width}px`);
    }
  }
  function clampBoxHeight(height) {
    return Math.min(MAX_BOX_HEIGHT, Math.max(MIN_BOX_HEIGHT, height));
  }
  function applyHeight(height) {
    if (layout && layout.box && height > 0) layout.box.style.height = `${height}px`;
  }
  function fitDefaultWidth() {
    const width = boxWidth();
    if (width > 0) applyWidth(defaultColumnWidth(width));
  }

  // Same font, padding, clientWidth and wrapping as the textarea: the
  // mirror re-flowed the fenced lines measures where each row's line ends
  // on screen, wrapped lines included.
  function mirrorFor(areaNode) {
    if (!mirror) {
      mirror = el('div', 'live-calc-mirror');
      mirror.setAttribute('aria-hidden', 'true');
    }
    const s = mirror.style;
    Object.assign(s, {
      position: 'absolute', left: '-9999px', top: '0', visibility: 'hidden',
      pointerEvents: 'none', whiteSpace: 'pre-wrap', overflowWrap: 'break-word',
      wordWrap: 'break-word', boxSizing: 'border-box', width: `${areaNode.clientWidth || 0}px`,
    });
    if (typeof getComputedStyle === 'function') {
      const cs = getComputedStyle(areaNode);
      Object.assign(s, {
        font: cs.font, fontFamily: cs.fontFamily, fontSize: cs.fontSize,
        lineHeight: cs.lineHeight, letterSpacing: cs.letterSpacing,
        padding: cs.padding, tabSize: cs.tabSize,
      });
    } else {
      s.padding = '8px';
      s.fontFamily = 'monospace';
    }
    return mirror;
  }

  function recompute() {
    if (!layout || !layout.area) return;
    const areaNode = layout.area;
    if (typeof areaNode.getBoundingClientRect !== 'function') return; // node harness: no layout
    if (panel.hidden || !rows.length) { rowsBox.style.transform = ''; return; }
    // Freeze while the text outruns the snapshot; the response re-places.
    if (layout.area.value !== snapshotText) { scrollSync(); return; }
    const doc = document;
    if (!doc || !doc.body || typeof doc.createTextNode !== 'function') return;
    const mir = mirrorFor(areaNode);
    mir.textContent = '';
    const lines = areaNode.value.split('\n');
    const byLine = new Map();
    rows.forEach((row, index) => {
      if (!byLine.has(row.line)) byLine.set(row.line, []);
      byLine.get(row.line).push(index);
    });
    const markers = new Map();
    // Mirror EVERY line up to the last row's, not just the lines with rows:
    // a marker's offset in the mirror is its offset in the textarea only if
    // the mirror carries the same wrapping above it. Measuring only the
    // fenced lines collapsed every row's top to the top of the document, and
    // the -scrollTop shift then parked the whole stack off-screen in any
    // body taller than the visible box.
    const lastRowLine = Math.max(...byLine.keys());
    for (let lineIndex = 0; lineIndex <= lastRowLine; lineIndex++) {
      const lineEl = el('div', 'live-calc-mline');
      const marker = el('span', 'live-calc-mspan');
      const raw = lines[lineIndex] === undefined ? '' : lines[lineIndex];
      marker.textContent = raw.trim() || ' ';
      const indices = byLine.get(lineIndex);
      if (indices) {
        marker.dataset.calcRow = String(indices[0]);
        for (const index of indices) markers.set(index, marker);
      }
      lineEl.appendChild(marker);
      mir.appendChild(lineEl);
    }
    if (!mir._attached) { doc.body.appendChild(mir); mir._attached = true; }
    const origin = mir.getBoundingClientRect().top;
    const lineHeight = parseFloat(mir.style.lineHeight) || 20;
    const desired = rows.map((row, index) => {
      const marker = markers.get(index);
      if (!marker) return Math.max(0, row.line * lineHeight);
      const rects = typeof marker.getClientRects === 'function' ? marker.getClientRects() : [];
      if (rects && rects.length) return Math.max(0, spanEndTop(rects) - origin);
      const r = typeof marker.getBoundingClientRect === 'function' ? marker.getBoundingClientRect() : null;
      return r ? Math.max(0, r.top - origin) : Math.max(0, row.line * lineHeight);
    });
    if (typeof getComputedStyle === 'function') {
      const cs = getComputedStyle(areaNode);
      rowEls.forEach((node) => { node.style.font = cs.font; });
    }
    const heights = rowEls.map((node) => node.offsetHeight || Math.round(lineHeight));
    const tops = stackRowTops(desired, heights);
    tops.forEach((top, i) => { rowEls[i].style.top = `${top}px`; });
    // The track must scroll to cover the LOWEST stacked row: a wrapped
    // error row can sit far below the last line's band.
    const bottom = tops.length ? tops[tops.length - 1] + heights[heights.length - 1] : 0;
    rowsBox.style.minHeight = bottom ? `${bottom}px` : '';
    scrollSync();
  }
  // Shift the track by -scrollTop so rows stay level with the scrolling text.
  function scrollSync() {
    if (layout && layout.area) rowsBox.style.transform = `translateY(${-(layout.area.scrollTop || 0)}px)`;
  }
  // A width change re-wraps rows: measure their heights AFTER the browser
  // reflows, so a row that grew onto a second line pushes the rows below it
  // instead of being measured at its old (clipped) height.
  function scheduleRecompute() {
    if (typeof requestAnimationFrame === 'function') requestAnimationFrame(() => recompute());
    else recompute();
  }
  function onDrag(event) {
    if (!dragState) return;
    if (event && event.buttons === 0) { endDrag(); return; }
    const rect = dragState.box.getBoundingClientRect();
    applyWidth(clampColumnWidth(rect.width, rect.right - event.clientX - 3));
    layout.userWidth = true;
    scheduleRecompute();
  }
  function endDrag() {
    dragState = null;
    setClass(divider, 'drag', false);
    if (typeof document.removeEventListener === 'function') {
      document.removeEventListener('pointermove', onDrag);
      document.removeEventListener('pointerup', endDrag);
      document.removeEventListener('pointercancel', endDrag);
    }
  }
  function startDrag(event) {
    if (!layout || typeof layout.box.getBoundingClientRect !== 'function') return;
    if (!event || typeof event.preventDefault !== 'function') return;
    if (typeof document.addEventListener !== 'function') return;
    event.preventDefault();
    dragState = { box: layout.box };
    setClass(divider, 'drag', true);
    document.addEventListener('pointermove', onDrag);
    document.addEventListener('pointerup', endDrag);
    document.addEventListener('pointercancel', endDrag);
  }
  function onHeightDrag(event) {
    if (!heightDrag) return;
    if (event && event.buttons === 0) { endHeightDrag(); return; }
    const rect = heightDrag.box.getBoundingClientRect();
    applyHeight(clampBoxHeight(event.clientY - rect.top));
  }
  function endHeightDrag() {
    if (!heightDrag) return;
    const px = parseFloat(heightDrag.box.style.height) || 0;
    heightDrag = null;
    setClass(grip, 'drag', false);
    if (px > 0) writeHeightPref(px);
    if (typeof document.removeEventListener === 'function') {
      document.removeEventListener('pointermove', onHeightDrag);
      document.removeEventListener('pointerup', endHeightDrag);
      document.removeEventListener('pointercancel', endHeightDrag);
    }
  }
  function startHeightDrag(event) {
    if (!layout || typeof layout.box.getBoundingClientRect !== 'function') return;
    if (!event || typeof event.preventDefault !== 'function') return;
    if (typeof document.addEventListener !== 'function') return;
    event.preventDefault();
    heightDrag = { box: layout.box };
    setClass(grip, 'drag', true);
    document.addEventListener('pointermove', onHeightDrag);
    document.addEventListener('pointerup', endHeightDrag);
    document.addEventListener('pointercancel', endHeightDrag);
  }
  function onResize() {
    if (!layout) return;
    const width = boxWidth();
    const current = parseFloat(layout.box.style.getPropertyValue('--livecalc-width')) || 0;
    if (width > 0) applyWidth(layout.userWidth && current ? clampColumnWidth(width, current) : defaultColumnWidth(width));
    recompute();
  }
  function bindLayout({ box, source, column, area: areaNode }) {
    layout = { box, source, column, area: areaNode, userWidth: false, observer: null, styleObserver: null };
    const savedHeight = readHeightPref();
    if (savedHeight > 0) applyHeight(clampBoxHeight(savedHeight));
    applyColumnVisibility(readColumnPref(), false);
    columnToggle.addEventListener('click', () => {
      applyColumnVisibility(hasClass(layout.box, 'calc-hidden'), true);
      recompute();
    });
    divider.addEventListener('pointerdown', startDrag);
    grip.addEventListener('pointerdown', startHeightDrag);
    if (areaNode && typeof areaNode.addEventListener === 'function') areaNode.addEventListener('scroll', scrollSync);
    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') window.addEventListener('resize', onResize);
    // The box drives the default width, the column drives its own re-wrap:
    // a resize of EITHER must re-measure the rows.
    if (typeof ResizeObserver !== 'undefined' && box) {
      try {
        layout.observer = new ResizeObserver(() => onResize());
        layout.observer.observe(box);
        if (column) layout.observer.observe(column);
      } catch (_) { layout.observer = null; }
    }
    if (typeof MutationObserver === 'function') {
      layout.styleObserver = new MutationObserver(() => recompute());
      layout.styleObserver.observe(areaNode, { attributes: true, attributeFilter: ['style'] });
    }
    fitDefaultWidth();
    recompute();
  }

  function renderRows(truncated) {
    rowsBox.textContent = '';
    rowEls = [];
    panel.hidden = rows.length === 0;
    summary.textContent = summaryText(rows);
    empty.hidden = rows.length !== 0;
    rowsBox.style.minHeight = '';
    for (const row of rows) {
      const kind = statusKind(row);
      const line = el('div', `live-calc-row live-calc-${kind}`);
      if (kind === 'ok') {
        line.appendChild(el('span', 'live-calc-name', row.name));
        line.appendChild(el('span', 'live-calc-eq', '='));
        line.appendChild(el('span', 'live-calc-computed', row.computed));
      } else {
        line.appendChild(el('span', 'calc-chip calc-chip-error', 'error'));
        if (row.name) line.appendChild(el('span', 'live-calc-name', row.name));
        line.appendChild(el('span', 'diag diag-error', row.message));
        line.title = row.message;
      }
      rowsBox.appendChild(line);
      rowEls.push(line);
    }
    footer.hidden = !truncated;
    if (truncated) footer.textContent = `showing the first ${PREVIEW_SPAN_LIMIT} spans`;
    recompute();
  }

  function clearPanel() {
    rows = [];
    snapshotText = null;
    renderRows(false);
  }

  // The one request closure every trigger runs through — debounce, blur
  // flush, focus flush, open flush, field edit: identical, guards included.
  function run() {
    if (destroyed || !area || isSaving()) return;
    const text = area.value;
    if (!hasCalcSyntax(text)) {
      clearPanel(); // client pre-gate: no fence, no request, no panel
      return;
    }
    if (inflight) inflight.abort(); // guard 1: supersede the in-flight request
    const controller = new AbortController();
    inflight = controller;
    const sent = text;
    api(`/api/item/${encodeURIComponent(handle)}/calc`, {
      method: 'POST',
      body: { text, fields: getFields() },
      signal: controller.signal,
    }).then((payload) => {
      if (destroyed || controller !== inflight) return;
      inflight = null;
      // Guard 2 (the correctness one): typing beat the network.
      if (area.value !== sent) return;
      // Guard 3: computed against an old model -- the revision of the form,
      // never app.js's unassigned open revision. Dropping stays silent, but
      // the drop proves the form's baseline trails the served model, so
      // tell the shell to re-sync. While a save is running the signal is
      // suppressed: the editor advances the form's own revision mid-save, so
      // a pre-save response is LEGITIMATELY stale, and a re-render now would
      // leave saveAll writing against detached DOM. The same reasoning
      // covers a DRAFT-backed baseline (the author is resolving a conflict
      // and the form INTENTIONALLY trails the model). Belt: fire at most
      // once per distinct dropped revision per handle.
      if (payload.revision !== getRevision()) {
        if (!isSaving() && !revisionFromDraft() && window.dispatchEvent
            && lastStaleSync.get(handle) !== payload.revision) {
          lastStaleSync.set(handle, payload.revision);
          window.dispatchEvent(new CustomEvent('refdes:stale-calc', { detail: payload.revision }));
        }
        return;
      }
      rows = Array.isArray(payload.rows) ? payload.rows : [];
      snapshotText = sent;
      renderRows(payload.truncated === true);
    }).catch(() => {
      // AbortError from a supersede, and transport noise alike: silent.
      // The next debounce/flush re-requests.
    });
  }

  function schedule() {
    if (timer !== null) clearTimeout(timer);
    timer = setTimeout(() => {
      timer = null;
      run();
    }, DEBOUNCE_MS);
  }

  function flushNow() {
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
    run();
  }

  // Typing re-requests the verdict (debounced) and re-places the rows.
  const scheduleFromInput = () => {
    schedule();
    recompute();
  };
  // Blur flushes the pending schedule: the verdict refreshes the panel.
  const flushOnBlur = () => {
    if (timer !== null) flushNow();
  };
  // Focus is a trigger of its own.
  const focusFlush = () => flushNow();

  const ctrl = {
    node: panel,
    // The pieces item.js mounts in the body box: the strip's right side,
    // the empty-state hint, and the draggable divider.
    head,
    empty,
    divider,
    grip,
    notes,
    bindLayout,
    // Bind once per textarea and re-arm on bodyControl: a re-render carries
    // the node over, so a new editor instance takes it from the old
    // controller, whose listeners leave with it.
    attach(areaNode) {
      const prev = areaNode._refdesLiveCalc;
      if (prev === ctrl) return;
      if (prev) prev.detachFrom(areaNode);
      area = areaNode;
      areaNode._refdesLiveCalc = ctrl;
      areaNode.addEventListener('input', scheduleFromInput);
      areaNode.addEventListener('blur', flushOnBlur);
      areaNode.addEventListener('focus', focusFlush);
      flushNow(); // one flush on editor open: an existing fence shows at once
    },
    detachFrom(areaNode) {
      areaNode.removeEventListener('input', scheduleFromInput);
      areaNode.removeEventListener('blur', flushOnBlur);
      areaNode.removeEventListener('focus', focusFlush);
      areaNode.removeEventListener('scroll', scrollSync);
      if (area === areaNode) {
        area = null;
        areaNode._refdesLiveCalc = null;
      }
    },
    destroy() {
      destroyed = true;
      if (timer !== null) {
        clearTimeout(timer);
        timer = null;
      }
      if (inflight) {
        inflight.abort();
        inflight = null;
      }
      if (layout && layout.observer) {
        layout.observer.disconnect();
        layout.observer = null;
      }
      if (layout && layout.styleObserver) {
        layout.styleObserver.disconnect();
        layout.styleObserver = null;
      }
      if (typeof window !== 'undefined' && typeof window.removeEventListener === 'function') {
        window.removeEventListener('resize', onResize);
      }
      if (mirror && typeof mirror.remove === 'function') mirror.remove();
      if (area) ctrl.detachFrom(area);
    },
    // A field edit is a calc input: the same debounced request re-fires
    // through the identical closure, and the fresh bag rides it.
    fieldsChanged() {
      if (area) schedule();
    },
  };
  // The teardown sweep of the item view looks up the controller from the
  // mounted panel node (abort the in-flight request across a rebuild).
  panel._refdesLiveCalc = ctrl;
  return ctrl;
}
