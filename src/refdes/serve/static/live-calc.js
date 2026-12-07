// Live inline-calc recalculation in the body editor
// (in-prog-logs/inline-calc-live-editor-design-20261020.md §3.1-§3.8): the
// textarea's current text goes to `POST /api/item/<ref>/calc` on a 400 ms
// debounce, the computed rows come back, and stale result slots can be
// filled. A field edit on the form schedules the same request (fields are
// calc inputs, §3.2/§6.4): the request carries the draft's field bag
// (§3.3), so the panel rows follow what the author typed. The client
// interprets no grammar: the route owns the parse, the
// statuses and every message, and the response carries line-relative
// columns only (§3.3) — converting them to document offsets of the text it
// sent is this module's alone (§3.5). Text mutates only through the focused
// textarea's own input pipeline, so the draft, the one Save and the revision
// check are untouched (§3.8). Two guards decide every response (§3.6): the
// sent-text snapshot and the form's revision; a response failing either is
// discarded silently and the next trigger re-requests.

import { api } from './api.js';
import { el } from './dom.js';
import { icon } from './icons.js';

const DEBOUNCE_MS = 400;
const AUTOFILL_KEY = 'refdes.live-calc.autofill';
// §3.5: once insertText has proven it fails here, auto-fill stands down for
// the whole SESSION -- and a browser session outlives every controller (a
// save, a poll rebuild and an item switch each build a new one), so the flag
// lives in sessionStorage, not in a closure. sessionStorage is per-tab and
// dies with the tab: exactly the session §3.5 names. The formatting bar shares
// this session truth (formatbar.js); one detection serves both consumers.
const FALLBACK_KEY = 'refdes.live-calc.fallback';
const COLUMN_KEY = 'refdes.live-calc.column';
// Mirrors build.PREVIEW_SPAN_LIMIT (src/refdes/build.py); the static test
// pins the two numbers against each other.
const PREVIEW_SPAN_LIMIT = 200;

export function statusKind(span) {
  if (span.status === 'ok' || span.status === 'stale') return span.status;
  if (span.status === 'error' && /stored result missing/i.test(span.message || '')) return 'new';
  return 'error';
}
// The one Fill gate (§3.5): a stale row with a full result pair. renderRows and
// the hover card read it here, so the button and the action cannot disagree.
export function fillable(span) {
  return !!span && span.status === 'stale'
    && span.result_start !== undefined && span.result_end !== undefined;
}
// The identity a row and its span share (W8b); line+name survives a re-render
// and does not move when an earlier result slot grows or shrinks under a Fill.
function calcRowId(span) {
  return `${span.line}:${span.name}`;
}
export function summaryText(rows) {
  const count = rows.length;
  if (!count) return 'none yet';
  const stale = rows.filter((row) => statusKind(row) === 'stale').length;
  const errors = rows.filter((row) => statusKind(row) === 'error').length;
  let text = `${count} result${count === 1 ? '' : 's'}`;
  if (stale) text += ` · ${stale} stale`;
  if (errors) text += ` · ${errors} error${errors === 1 ? '' : 's'}`;
  return text;
}
export const defaultColumnWidth = (boxWidth) => (boxWidth > 0
  ? Math.round(Math.max(230, Math.min(340, boxWidth * 0.42))) : 230);
export const clampColumnWidth = (boxWidth, desired) => (boxWidth > 0
  ? Math.round(Math.max(200, Math.min(boxWidth * 0.6, desired))) : 200);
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
export function spanEndTop(rects) {
  return rects && rects.length ? rects[rects.length - 1].top : 0;
}
function readAutofillPref() {
  try {
    return localStorage.getItem(AUTOFILL_KEY) !== 'off';
  } catch (_) {
    return true; // a storage failure costs the preference, not the default
  }
}

function writeAutofillPref(on) {
  try {
    localStorage.setItem(AUTOFILL_KEY, on ? 'on' : 'off');
  } catch (_) {
    /* per-user preference; nothing to persist where we cannot write */
  }
}

// Document offsets of a line-relative column (§3.3): the sum of the lengths
// of the preceding lines, each +1 for its newline. Every select, insertion
// and caret test below runs on converted offsets, never on raw columns —
// a span below line 0 selects the wrong range if this step is skipped.
function lineStarts(text) {
  const starts = [0];
  for (let i = 0; i < text.length; i++) {
    if (text[i] === '\n') starts.push(i + 1);
  }
  return starts;
}

function readFallbackFlag() {
  try {
    return sessionStorage.getItem(FALLBACK_KEY) === 'on';
  } catch (_) {
    return false; // a storage failure costs the stand-down, not a crash
  }
}

function writeFallbackFlag() {
  try {
    sessionStorage.setItem(FALLBACK_KEY, 'on');
  } catch (_) {
    /* the splice warning still shows; only persistence is lost */
  }
}

// The starts are computed once per response batch (the text is the same for
// every span in it); spanOffsets converts one span against them.
// The server's columns are PYTHON string indices = Unicode code points
// within the line; JS string offsets and textarea selection indices are
// UTF-16 code units. A BMP character (combining marks included) is one unit
// in both; only astral code points (above U+FFFF — every emoji) cost two,
// so a raw column addition lands one unit early per astral character
// earlier on the same line. cpToUnits advances cp code points and counts
// their UTF-16 length; a column past the line's last code point clamps to
// the line's end (the same tolerance a textarea gives setSelectionRange).
function cpToUnits(line, cp) {
  let units = 0;
  for (let seen = 0; seen < cp && units < line.length; seen++) {
    units += line.codePointAt(units) > 0xffff ? 2 : 1;
  }
  return units;
}

function spanOffsets(starts, text, span) {
  const base = starts[span.line];
  if (base === undefined) return null;
  if (span.result_start === undefined || span.result_end === undefined) return null;
  const next = starts[span.line + 1];
  const line = text.slice(base, next === undefined ? text.length : next - 1);
  return {
    resultStart: base + cpToUnits(line, span.result_start),
    resultEnd: base + cpToUnits(line, span.result_end),
  };
}

// The whole span's document offsets (the server's line-relative start/end,
// converted exactly as spanOffsets converts the result slot). W7a's highlight
// layer draws its blue calc band at these, so the client still interprets no
// grammar -- it only converts the positions the route already sends.
function spanDocOffsets(starts, text, span) {
  const base = starts[span.line];
  if (base === undefined || span.start === undefined || span.end === undefined) return null;
  const next = starts[span.line + 1];
  const line = text.slice(base, next === undefined ? text.length : next - 1);
  return { start: base + cpToUnits(line, span.start), end: base + cpToUnits(line, span.end) };
}

// Guard 3's progress memory (round 7): the server revision last re-synced
// for each handle. A re-sync that did not fix the baseline (a state the
// shell's re-render cannot reach) must not fire again for the SAME dropped
// revision -- that is the storm: drop -> re-render -> attach flush -> drop.
// Keyed by handle, so a genuinely NEW model revision fires again.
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
  const toggle = el('input', 'live-calc-autofill');
  toggle.type = 'checkbox';
  // Session fallback (§3.5): read at construction, so every controller the
  // shell rebuilds (save, poll, item switch) starts out stood down. The
  // checkbox shows the EFFECTIVE state, not the stored preference.
  let sessionFallback = readFallbackFlag();
  toggle.checked = readAutofillPref() && !sessionFallback;
  toggle.addEventListener('change', () => {
    const on = toggle.checked && !sessionFallback;
    writeAutofillPref(on);
    toggle.checked = on;
  });
  const toggleLabel = el('label', 'live-calc-toggle');
  toggleLabel.appendChild(toggle);
  toggleLabel.appendChild(el('span', null, 'auto-fill'));
  head.appendChild(toggleLabel);
  const columnToggle = el('button', 'live-calc-show', 'Hide');
  columnToggle.type = 'button';
  columnToggle.setAttribute('aria-pressed', 'true');
  columnToggle.title = 'Show or hide the live calc column';
  head.appendChild(columnToggle);

  const empty = el('div', 'live-calc-empty');
  empty.appendChild(el('p', null, 'Calc results appear here, level with the line they belong to.'));
  const hint = el('p', 'live-calc-hint', 'Try writing ');
  hint.appendChild(el('code', null, 'P_out := 3.3 V * 1.2 A | W = 3.96 W'));
  hint.appendChild(el('span', null, ' in the text.'));
  empty.appendChild(hint);

  const divider = el('div', 'body-box-split live-calc-split');
  divider.setAttribute('role', 'separator');
  divider.setAttribute('aria-orientation', 'vertical');
  divider.title = 'Drag to resize the calc column';

  const rowsBox = el('div', 'live-calc-rows');
  panel.appendChild(rowsBox);

  const notes = el('div', 'live-calc-notes');
  const footer = el('p', 'live-calc-note muted');
  footer.hidden = true;
  notes.appendChild(footer);
  // The Case B line (§3.5): insertText has proven to fail in this session,
  // so every fill is a .value splice and native undo may not cover it.
  const undoWarn = el('p', 'live-calc-note warn', 'native undo may not cover these fills');
  undoWarn.hidden = true;
  notes.appendChild(undoWarn);
  // The session stand-down line (§3.5), shown whenever auto-fill is off.
  const sessionOff = el(
    'p',
    'live-calc-note warn',
    'auto-fill is off for this session (undo is unavailable here); Fill still works',
  );
  sessionOff.hidden = !sessionFallback;
  notes.appendChild(sessionOff);

  let area = null;
  let destroyed = false;
  let timer = null;
  let inflight = null;
  let rows = [];
  let snapshotText = null; // the textarea value the visible rows were computed from
  let rowEls = []; // rendered row nodes, in `rows` order (D10 placement)
  let layout = null; // { box, source, column, area, userWidth } once item.js mounts it
  let mirror = null; // hidden text mirror for D10's wrapped-span measurement
  let dragState = null;
  let rowHotId = null; // the row under the pointer (W8b cross-highlight)
  let pointerInsideRows = false;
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
  // W8b: outline the row whose id matches (null clears all); highlight.js calls
  // this after re-applying the band half, and the row hover calls it directly.
  function paintCalcHot(id) {
    for (const line of rowEls) {
      const on = id != null && line.dataset && String(line.dataset.calcId) === String(id);
      setClass(line, 'live-calc-hot', on);
    }
  }
  // Force-close (Escape/scroll/typing): clear the row outline and pointer state
  // a re-render can leave stale when it replaced the hovered node.
  function resetCalcHot() {
    pointerInsideRows = false;
    rowHotId = null;
    paintCalcHot(null);
  }
  // A row hover lights the pair through the highlight layer, which owns the id.
  function onRowEnter(line) {
    if (!line || !line.dataset || line.dataset.calcId === undefined) return;
    pointerInsideRows = true;
    const id = String(line.dataset.calcId);
    if (id === rowHotId) return;
    rowHotId = id;
    const highlight = area && area._refdesHighlight;
    const found = highlight && typeof highlight.setCalcHot === 'function'
      ? highlight.setCalcHot(id) : false;
    // A row with no band lights nothing -- and must also clear any row that was
    // outlined before it, so the pair never half-survives.
    paintCalcHot(found ? id : null);
  }
  function onRowLeave(line) {
    if (!line || !line.dataset || line.dataset.calcId === undefined) return;
    if (rowHotId !== String(line.dataset.calcId)) return;
    pointerInsideRows = false;
    rowHotId = null;
    paintCalcHot(null);
    const highlight = area && area._refdesHighlight;
    if (highlight && typeof highlight.clearCalcHot === 'function') highlight.clearCalcHot();
  }
  function readColumnPref() {
    try { return localStorage.getItem(COLUMN_KEY) !== 'off'; } catch (_) { return true; }
  }
  function writeColumnPref(on) {
    try { localStorage.setItem(COLUMN_KEY, on ? 'on' : 'off'); } catch (_) { /* no store */ }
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
    return typeof box.getBoundingClientRect === 'function' ? box.getBoundingClientRect().width || 0 : box.clientWidth || 0;
  }
  function applyWidth(width) {
    if (layout && layout.box && width > 0) {
      layout.box.style.setProperty('--livecalc-width', `${width}px`);
    }
  }
  function fitDefaultWidth() {
    const width = boxWidth();
    if (width > 0) applyWidth(defaultColumnWidth(width));
  }
  // Same font, padding, clientWidth and wrapping as the textarea (D10).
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
    if (areaNode.value !== snapshotText) { scrollSync(); return; }
    const doc = document;
    if (!doc || !doc.body || typeof doc.createTextNode !== 'function') return;
    const mir = mirrorFor(areaNode);
    mir.textContent = '';
    const byLine = new Map();
    rows.forEach((row, index) => {
      if (!byLine.has(row.line)) byLine.set(row.line, []);
      byLine.get(row.line).push({ row, index });
    });
    const markers = new Map();
    areaNode.value.split('\n').forEach((lineText, lineIndex) => {
      const lineEl = el('div', 'live-calc-mline');
      let pos = 0;
      for (const entry of (byLine.get(lineIndex) || []).slice().sort((a, b) => a.row.start - b.row.start)) {
        const start = cpToUnits(lineText, entry.row.start);
        const end = cpToUnits(lineText, entry.row.end);
        if (start > pos) lineEl.appendChild(doc.createTextNode(lineText.slice(pos, start)));
        const marker = el('span', 'live-calc-mspan');
        marker.textContent = lineText.slice(start, end);
        marker.dataset.calcRow = String(entry.index);
        markers.set(entry.index, marker);
        lineEl.appendChild(marker);
        pos = end;
      }
      if (pos < lineText.length) lineEl.appendChild(doc.createTextNode(lineText.slice(pos)));
      if (!lineEl.firstChild) lineEl.appendChild(doc.createTextNode(' '));
      mir.appendChild(lineEl);
    });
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
    const cs = getComputedStyle(areaNode);
    rowEls.forEach((node) => { node.style.font = cs.font; });
    const heights = rowEls.map((node) => node.offsetHeight || Math.round(lineHeight));
    stackRowTops(desired, heights).forEach((top, i) => { rowEls[i].style.top = `${top}px`; });
    scrollSync();
  }
  // Shift the track by -scrollTop so rows stay level with scrolling text.
  function scrollSync() {
    if (layout && layout.area) rowsBox.style.transform = `translateY(${-(layout.area.scrollTop || 0)}px)`;
  }
  function onDrag(event) {
    if (!dragState) return;
    if (event && event.buttons === 0) { endDrag(); return; }
    const rect = dragState.box.getBoundingClientRect();
    applyWidth(clampColumnWidth(rect.width, rect.right - event.clientX - 3));
    layout.userWidth = true;
    recompute();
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
  function onResize() {
    if (!layout) return;
    const width = boxWidth();
    const current = parseFloat(layout.box.style.getPropertyValue('--livecalc-width')) || 0;
    if (width > 0) applyWidth(layout.userWidth && current ? clampColumnWidth(width, current) : defaultColumnWidth(width));
    recompute();
  }
  function bindLayout({ box, source, column, area: areaNode }) {
    layout = { box, source, column, area: areaNode, userWidth: false, observer: null };
    applyColumnVisibility(readColumnPref(), false);
    columnToggle.addEventListener('click', () => {
      applyColumnVisibility(hasClass(layout.box, 'calc-hidden'), true);
      recompute();
    });
    divider.addEventListener('pointerdown', startDrag);
    if (areaNode && typeof areaNode.addEventListener === 'function') areaNode.addEventListener('scroll', scrollSync);
    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') window.addEventListener('resize', onResize);
    if (typeof ResizeObserver !== 'undefined' && box) {
      try { layout.observer = new ResizeObserver(() => onResize()); layout.observer.observe(box); } catch (_) { layout.observer = null; }
    }
    if (typeof MutationObserver === 'function') {
      layout.styleObserver = new MutationObserver(() => recompute());
      layout.styleObserver.observe(areaNode, { attributes: true, attributeFilter: ['style'] });
    }
    fitDefaultWidth();
    recompute();
  }

  function autofillActive() {
    return toggle.checked && !sessionFallback;
  }

  function renderRows(truncated) {
    rowsBox.textContent = '';
    rowEls = [];
    panel.hidden = rows.length === 0;
    summary.textContent = summaryText(rows);
    empty.hidden = rows.length !== 0;
    for (const span of rows) {
      const kind = statusKind(span);
      const line = el('div', `live-calc-row live-calc-${kind}`);
      const chip = kind === 'ok' ? '✓' : kind === 'new' ? 'new' : kind === 'stale' ? 'stale' : 'error';
      line.appendChild(el('span', `calc-chip calc-chip-${kind}`, chip));
      line.appendChild(el('span', 'live-calc-name', span.name));
      if (span.computed) line.appendChild(el('span', 'live-calc-computed', span.computed));
      // D10: an amber row says why it is amber; blue is the not-stored to-do.
      if (kind === 'stale') line.appendChild(el('span', 'live-calc-delta', '≠ stored'));
      if (span.message && kind !== 'ok') {
        const diagKind = kind === 'stale' ? 'warning' : kind === 'new' ? 'info' : 'error';
        line.appendChild(el('span', `diag diag-${diagKind}`, span.message));
        line.title = span.message;
      }
      // Fill rides stale rows with a result slot only (§3.5): the checker's
      // own verdict makes that the safe scope; ok rows are display-only.
      // A span with only one boundary is not fillable — the apply path
      // needs the full pair, so the button appears on the pair alone.
      if (fillable(span)) {
        const fill = el('button', 'btn live-calc-fill', 'Fill');
        fill.addEventListener('click', () => applySpan(span, true));
        line.appendChild(fill);
      }
      // W8b: the row carries the same id its calc span band does, so hovering
      // either outlines both.
      line.dataset.calcId = calcRowId(span);
      line.addEventListener('mouseenter', () => onRowEnter(line));
      line.addEventListener('mouseleave', () => onRowLeave(line));
      rowsBox.appendChild(line);
      rowEls.push(line);
    }
    footer.hidden = !truncated;
    if (truncated) footer.textContent = `showing the first ${PREVIEW_SPAN_LIMIT} spans`;
    pushCalcMarks();
    // Re-apply the row half of the cross-highlight after the rows are rebuilt.
    // pushCalcMarks has already dropped a hovered id whose span is now gone, so
    // reading it back here clears the rows in the same paint (no flash).
    const highlight = area && area._refdesHighlight;
    const hot = highlight && typeof highlight.calcHotId === 'function' ? highlight.calcHotId() : null;
    // Only an id highlight still finds a band for is painted; never fall back
    // to rowHotId, so a row whose span has no offsets stays unlit on re-render.
    paintCalcHot(hot);
    recompute();
  }

  function clearPanel() {
    rows = [];
    snapshotText = null;
    renderRows(false);
  }

  // W7a's only hook into the styled source: hand highlight.js the calc bands
  // for the text the visible rows were computed from. It draws nothing before
  // a response arrives, and nothing once the textarea has moved past the
  // snapshot -- the band positions are the server's, never a fresh parse.
  function pushCalcMarks() {
    const highlight = area && area._refdesHighlight;
    if (!highlight || typeof highlight.setCalcMarks !== 'function') return;
    if (snapshotText === null || area.value !== snapshotText) {
      highlight.setCalcMarks(null);
      return;
    }
    const starts = lineStarts(snapshotText);
    const ranges = [];
    for (const span of rows) {
      const off = spanDocOffsets(starts, snapshotText, span);
      // A span with no document offsets still gets a result row, but no band;
      // the id rides the band only, so a row hover with no band lights neither
      // side (W8b). Each range carries its row's id and the row itself.
      if (off) ranges.push({ ...off, id: calcRowId(span), row: span });
    }
    highlight.setCalcMarks({ text: snapshotText, ranges });
  }

  // The one request closure every trigger runs through — debounce, blur
  // flush, focus flush, open flush (§3.1): identical, guards included.
  function run() {
    if (destroyed || !area || isSaving()) return;
    const text = area.value;
    if (!text.includes(':=')) {
      clearPanel(); // client pre-gate: no request, no panel, no churn
      return;
    }
    if (inflight) inflight.abort(); // §3.6 guard 1: supersede the in-flight request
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
      // §3.6 guard 2 (the correctness one): typing beat the network.
      if (area.value !== sent) return;
      // §3.6 guard 3: computed against an old model — the revision of the form,
      // never app.js's unassigned openRevision (§1). Dropping stays silent, but
      // the drop proves the form's baseline trails the served model (a rebuild
      // can land between the view's GET and the poll's baseline capture), so
      // tell the shell to re-sync: it re-renders the view behind the draft
      // (drafts.js survives it) and the next request carries a fresh revision.
      // While a save is running the signal is suppressed: the editor advances
      // the form's own revision after saveAll's first op, so a pre-save
      // response is LEGITIMATELY stale, and re-rendering the pane now would
      // leave saveAll writing against detached DOM (a conflict box would
      // render invisibly). The save re-renders at its end and the next
      // request carries the fresh revision — skipping loses nothing.
      // The same reasoning covers a DRAFT-backed baseline (dropAppliedOp
      // persists draft.revision after a partial save + 409): the form
      // INTENTIONALLY trails the model while the author resolves the
      // conflict, so every response is legitimately stale and a re-render
      // only destroys the conflict box and re-fires the drop forever.
      // Belt: fire at most once per distinct dropped revision per handle —
      // if the re-sync did not fix it, it will not.
      if (payload.revision !== getRevision()) {
        if (!isSaving() && !revisionFromDraft() && window.dispatchEvent
            && lastStaleSync.get(handle) !== payload.revision) {
          lastStaleSync.set(handle, payload.revision);
          window.dispatchEvent(new CustomEvent('refdes:stale-calc', { detail: payload.revision }));
        }
        return;
      }
      rows = Array.isArray(payload.spans) ? payload.spans : [];
      snapshotText = sent;
      renderRows(payload.truncated === true);
      autoFill();
      // A fill moves the text; re-push so bands follow it (or vanish until the
      // next response when auto-fill already changed the snapshot).
      pushCalcMarks();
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

  function autoFill() {
    // §3.5 focus rule: mutation runs only while the textarea is focused;
    // an unfocused response is display-only (rows, chips, armed Fill).
    if (!autofillActive() || isSaving() || document.activeElement !== area) return;
    const text = area.value;
    const starts = lineStarts(text); // once per batch: every span converts against it
    const targets = [];
    for (const span of rows) {
      // Auto-fill's stale gate: a non-stale row is never touched, and a
      // span missing either boundary of its result pair is skipped -- the
      // apply path needs the full pair to splice.
      if (span.status !== 'stale' || span.result_start === undefined || span.result_end === undefined) continue;
      const off = spanOffsets(starts, text, span);
      if (!off) continue;
      if (text.slice(off.resultStart, off.resultEnd) === span.computed) continue;
      if (selectionSkips(off)) continue;
      targets.push({ span, off });
    }
    applyRanges(targets, false);
  }

  // The author's live selection owns any text it touches (§3.5 caret rule):
  // a caret parked anywhere in a result range, inclusive of both boundaries,
  // counts as inside -- a pause never overwrites a result being typed. A
  // NON-collapsed selection is inside anything it overlaps: bytes selected
  // at the moment a fill lands are bytes the author is working on.
  function selectionSkips(off) {
    const s = area.selectionStart;
    const e = area.selectionEnd;
    if (typeof s !== 'number') return false;
    if (s === e) return off.resultStart <= s && s <= off.resultEnd;
    return s < off.resultEnd && e > off.resultStart;
  }

  // The Fill entry (§3.5): one row through the shared apply path, consented —
  // the author invoked the insertion, so focusing the body is their request.
  function applySpan(span, consented) {
    if (isSaving() || snapshotText === null || area.value !== snapshotText) return;
    const off = spanOffsets(lineStarts(area.value), area.value, span);
    if (!off) return;
    if (area.value.slice(off.resultStart, off.resultEnd) === span.computed) return;
    applyRanges([{ span, off }], consented);
  }

  function applyRanges(targets, consented) {
    if (!targets.length) return;
    const caret0 = typeof area.selectionStart === 'number' ? area.selectionStart : area.value.length;
    let shift = 0;
    let applied = 0;
    let spliced = false;
    // Last-to-first, so every earlier offset stays valid in the same pass.
    for (const target of targets.slice().reverse()) {
      const outcome = applyOne(target, consented);
      if (!outcome) continue;
      if (outcome === 'splice') spliced = true;
      applied += 1;
      // Caret restore (§3.5): ranges ending before the caret move it by
      // their length delta; ranges after it contribute zero. Compare the
      // original caret — the deltas are cumulative and monotone ranges
      // below it all qualify against caret0, not against a shifted value.
      if (target.off.resultEnd < caret0) shift += target.span.computed.length - (target.off.resultEnd - target.off.resultStart);
    }
    if (!applied) return;
    area.setSelectionRange(caret0 + shift, caret0 + shift);
    if (consented) area.focus();
    // One commit for the whole batch: the draft, dirty flag and mirror
    // behave exactly as for typed text (editor.js's contract).
    if (area._refdesCommit) area._refdesCommit();
    // Case B changes .value without an input event: redraw the styled source
    // (the snapshot no longer matches, so the calc bands clear until the next
    // response places them again).
    pushCalcMarks();
    // A Case B splice fires no input event, so nothing would re-request on
    // its own: schedule the recalculation the commit cannot, keeping the
    // panel (and a focused textarea's auto-fill) current with the text.
    if (spliced) schedule();
  }

  function applyOne(target, consented) {
    const { span, off } = target;
    if (consented) area.focus();
    area.setSelectionRange(off.resultStart, off.resultEnd);
    let ok = false;
    try {
      // Case A: the native-undo-protected edit (editor.js's copy button is
      // the in-tree precedent for using execCommand).
      ok = document.execCommand('insertText', false, span.computed) === true;
    } catch (_) {
      ok = false;
    }
    if (ok) return true;
    // Case B: insertText has proven it fails here. The splice is not
    // undo-protected, so it says so and auto-fill stands down for the
    // SESSION (its mutation shares this path): the flag goes to
    // sessionStorage, so the next controller the shell builds is born
    // stood down. Entered only after a proven failure, never preemptively.
    if (!sessionFallback) {
      sessionFallback = true;
      writeFallbackFlag();
      undoWarn.hidden = false;
      sessionOff.hidden = false;
    }
    area.value = area.value.slice(0, off.resultStart) + span.computed + area.value.slice(off.resultEnd);
    return 'splice';
  }

  // Typing re-requests the verdict (debounced) and re-places the rows.
  const scheduleFromInput = () => {
    schedule();
    recompute();
  };
  // Blur flushes the pending schedule (§3.1): the verdict refreshes the panel,
  // arm the Fill rows — never apply text while unfocused (§3.5 focus rule).
  const flushOnBlur = () => {
    if (timer !== null) flushNow();
  };
  // Focus is a trigger of its own (§3.1): the request fires focused and —
  // text unchanged, guards passed — applies under the normal typing rules.
  const focusFlush = () => flushNow();

  const ctrl = {
    node: panel,
    // D10 pieces item.js mounts in the body box: the strip's right side, the
    // empty-state hint, and the draggable divider.
    head,
    empty,
    divider,
    notes,
    bindLayout,
    // Bind once per textarea and re-arm on bodyControl (§3.8): a re-render
    // carries the node over, so a new editor instance takes it from the old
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
      flushNow(); // one flush on editor open: pre-existing stale spans show at once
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
    // A field edit is a calc input (design §3.2/§6.4, slice C): the same
    // debounced request re-fires through the identical closure, and the
    // fresh bag rides it (§3.3). With the textarea unfocused the response
    // is display-only by §3.5's focus rule -- rows and Fill refresh, no
    // text mutates.
    fieldsChanged() {
      if (area) schedule();
    },
    // W8b's card hooks: the same gate the Fill button uses, the same apply
    // path a row click takes, and the row half of the cross-highlight. The
    // highlight layer reads calcHotId() after a rebuild.
    canFill: (span) => fillable(span),
    fillSpan: (span) => applySpan(span, true),
    paintCalcHot,
    resetCalcHot,
    pointerInRows: () => pointerInsideRows,
  };
  // The teardown sweep of the item view looks up the controller from the mounted
  // panel node (§3.8: abort the in-flight request across a rebuild).
  panel._refdesLiveCalc = ctrl;
  return ctrl;
}
