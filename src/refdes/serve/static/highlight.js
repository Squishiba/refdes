// Styled source (design docs/design/editor-compact-layout.md, D11, slices W7a
// and W7b): a highlighted copy of the body markdown behind a see-through
// textarea. This module owns the tokeniser and the layer only -- never the
// draft, the save path or the calc grammar. Every character is emitted once
// (tokenize(text) joins back to text), so copy and textarea glyphs coincide.
// W7a draws bold/italic/strike, inline code, headings and the calc bands
// live-calc.js hands over; W7b adds [[REF]] references (red when unknown),
// [text](url) links, Navi markers, fenced code, `---` dividers, and list and
// quote markers. The D11 constraint holds because nothing here changes glyph
// advance: markers are recoloured, bold/headings set font-weight, and bands
// are backgrounds.

import { el } from './dom.js';
import { api } from './api.js';
import { createHoverCard } from './hovercard.js';
// W8b reuses live-calc's own status vocabulary for the calc card's badge, so
// the card and the result row never disagree on what "new" means.
import { statusKind } from './live-calc.js';

// The known ids are a second `/api/items?limit=5000` request (the item list
// itself asks for its default 500), cached here -- never a query per
// keystroke. Until it lands knownIds stays null, which means "mark nothing
// unknown"; a truncated page also stays null because it cannot prove which
// ids are missing.
const KNOWN_LIMIT = 5000;
let knownIds = null;
let knownFetch = null;
let knownSeq = 0;
let knownStale = false; // a rebuild landed; the next mount must refetch
const layers = new Set();
// The rows behind the id set, keyed by id, handle and key: a hover card reads
// its fields from here, never with a per-hover request (D12, slice W8a).
const rowsById = new Map();

// A reference is known when its id, its display half or its composite key is
// in the project. A namespace form (`fig:`, `cite:`) names something other
// than an item, so it is never reported red.
function refKnown(id, known = knownIds) {
  if (!known) return true;
  if (id.includes(':')) return true;
  if (known.has(id)) return true;
  const at = id.lastIndexOf('@');
  return at > 0 && (known.has(id.slice(0, at)) || known.has(id.slice(at + 1)));
}

function renderLayers() {
  for (const ctrl of layers) ctrl.render(true);
}

export function setKnownIds(ids) {
  knownSeq += 1; // a response already in flight must not overwrite this
  knownStale = false;
  knownIds = new Set();
  rowsById.clear();
  for (const id of ids || []) {
    const text = id == null ? '' : String(id).trim();
    if (text) knownIds.add(text);
  }
  renderLayers();
}

// A page shorter than the server's `total` is truncated: we cannot prove
// which ids are missing, so nothing is marked unknown. A malformed payload
// changes no state at all and is retried on the next mount or rebuild.
function applyKnownIds(payload) {
  if (!payload || !Array.isArray(payload.items)) return;
  const total = Number(payload.total);
  if (Number.isFinite(total) && payload.items.length < total) {
    knownIds = null;
    rowsById.clear();
    renderLayers();
    return;
  }
  const ids = new Set();
  rowsById.clear();
  for (const row of payload.items) {
    for (const id of [row.id, row.handle, row.key]) {
      const text = id == null ? '' : String(id).trim();
      if (text) { ids.add(text); rowsById.set(text, row); }
    }
  }
  knownIds = ids;
  renderLayers();
}

// The row a reference names, by its id or by either half of a composite
// `DISPLAY-ID@key`. null means the id set is incomplete or the id is absent;
// the caller decides whether that proves "unknown" (knownIds !== null).
function refRow(id) {
  if (!id) return null;
  const direct = rowsById.get(id);
  if (direct) return direct;
  const at = id.lastIndexOf('@');
  if (at > 0) return rowsById.get(id.slice(0, at)) || rowsById.get(id.slice(at + 1)) || null;
  return null;
}

// D12's web-link rule: only http, https and mailto are openable. Anything else
// (javascript:, data:, a relative path) is shown as text with no open action.
function openableUrl(url) {
  return /^(https?:|mailto:)/i.test(String(url == null ? '' : url).trim());
}

// ------------------------------------------------------------- calc cards (W8b)

const CALC_STATUS = { ok: 'up to date', stale: 'stale', new: 'no stored result', error: 'error' };
// "text says ..." comes from the server's stale message (greedy: a stored
// literal may hold a comma); expr/unit split the span text for display only.
function calcStored(row) {
  const m = /stored result says (.*), now computes /.exec((row && row.message) || '');
  return m ? m[1] : '';
}
// The last top-level `=` that is not a comparison; the server allows both
// `= 4 V` and the compact `=4 V`.
function lastResultEq(b) {
  for (let i = b.length - 1; i >= 0; i -= 1) {
    if (b[i] !== '=') continue;
    const p = b[i - 1] || ' ', n = b[i + 1] || ' ';
    if (!'=!<>'.includes(p) && !'=<>'.includes(n)) return i;
  }
  return -1;
}
function calcExprUnit(text) {
  let body = String(text == null ? '' : text);
  const colon = body.indexOf(':=');
  if (colon >= 0) body = body.slice(colon + 2);
  const eq = lastResultEq(body);
  if (eq >= 0) body = body.slice(0, eq);
  const bar = body.indexOf('|');
  const expr = (bar >= 0 ? body.slice(0, bar) : body).trim();
  return { expr, unit: bar >= 0 ? body.slice(bar + 1).trim() : '' };
}
// The row rides the band span as `_calcRow`; ctx.area reaches live-calc and
// ctx.hide closes the card on Fill.
function fillCalcCard(cardNode, span, ctx) {
  const row = span && span._calcRow;
  if (!row) return false;
  const kind = statusKind(row);
  const head = el('div', 'hovercard-head');
  head.appendChild(el('span', 'hovercard-id', row.name || 'calc'));
  head.appendChild(el('span', `hovercard-chip hovercard-status hovercard-status-${kind}`, CALC_STATUS[kind] || kind));
  cardNode.appendChild(head);
  const value = el('div', 'hovercard-calc-value');
  if (row.computed) value.appendChild(document.createTextNode(`= ${row.computed}`));
  else value.textContent = row.message || 'error';
  if (kind === 'stale') {
    const stored = calcStored(row);
    if (stored) value.appendChild(el('span', 'hovercard-calc-stored', `text says ${stored}`));
  }
  cardNode.appendChild(value);
  const { expr, unit } = calcExprUnit(span.textContent);
  if (expr || unit) cardNode.appendChild(el('div', 'hovercard-calc-expr', unit ? `${expr}  | ${unit}` : expr));
  const note = kind === 'ok' ? 'The stored result matches.'
    : kind === 'new' ? 'Add a stored result: `= <value>`.'
      : kind === 'error' ? 'Fix the expression to get a result.'
        : 'Fill writes the computed value into the text.';
  const foot = el('div', 'hovercard-foot');
  foot.appendChild(el('span', 'hovercard-calc-note', note));
  const live = ctx && ctx.area && ctx.area._refdesLiveCalc;
  if (live && typeof live.canFill === 'function' && live.canFill(row)) {
    const button = el('button', 'btn hovercard-fill', 'Fill');
    button.type = 'button';
    button.addEventListener('click', () => { if (ctx && typeof ctx.hide === 'function') ctx.hide(); live.fillSpan(row); });
    foot.appendChild(button);
  }
  cardNode.appendChild(foot);
  return true;
}

// The D12 footer: the keyboard hint, built from elements and text only.
function hoverHint() {
  const foot = el('div', 'hovercard-foot');
  const line = el('span', 'hovercard-hint');
  line.appendChild(el('kbd', null, 'Ctrl'));
  line.appendChild(el('span', null, '/'));
  line.appendChild(el('kbd', null, '\u2318'));
  line.appendChild(el('span', null, ' + click to open'));
  foot.appendChild(line);
  return foot;
}

// Fill the card from the rows the id request already returned (never a request
// per hover). Returning false keeps the card hidden: an id set that has not
// loaded -- or a truncated one -- cannot prove an id is absent, so it shows no
// "unknown" card.
function fillHoverCard(cardNode, span) {
  const data = span.dataset || {};
  if (data.url !== undefined) {
    cardNode.appendChild(el('div', 'hovercard-kind', 'Link'));
    cardNode.appendChild(el('div', 'hovercard-address', data.url));
    if (openableUrl(data.url)) cardNode.appendChild(hoverHint());
    return true;
  }
  const id = data.ref || '';
  const row = refRow(id);
  if (row) {
    const head = el('div', 'hovercard-head');
    head.appendChild(el('span', 'hovercard-id', row.id || row.handle || id));
    if (row.type) head.appendChild(el('span', 'hovercard-chip', row.type));
    if (row.board) head.appendChild(el('span', 'hovercard-chip', row.board));
    cardNode.appendChild(head);
    if (row.title) cardNode.appendChild(el('div', 'hovercard-title', row.title));
    const meta = el('div', 'hovercard-meta');
    const dot = el('span', 'hovercard-dot');
    if (row.check === 'fail') dot.className = 'hovercard-dot bad';
    else if (row.stage === 'open') dot.className = 'hovercard-dot warn';
    meta.appendChild(dot);
    meta.appendChild(el('span', null,
      `stage: ${row.stage || '\u2014'} \u00b7 check: ${row.check || '\u2014'}`));
    cardNode.appendChild(meta);
    const foot = hoverHint();
    const open = el('a', 'hovercard-open', 'Open');
    open.href = `#/items/${encodeURIComponent(row.handle || row.id)}`;
    foot.appendChild(open);
    cardNode.appendChild(foot);
    return true;
  }
  // No row: show "unknown" only when the set proves the id absent. An id that
  // setKnownIds() supplied without a row is known but has nothing to show, so
  // no card (never a false "No item").
  if (knownIds !== null && id && !refKnown(id)) {
    cardNode.appendChild(el('div', 'hovercard-id', id));
    cardNode.appendChild(el('div', 'hovercard-bad', 'No item with this id in the project.'));
    return true;
  }
  return false;
}

// `force` is the rebuild path: fetch again even though a set is loaded. The
// old set stays until the response lands, so no reference flashes red, and a
// stale response is ignored when a newer request has started (`knownSeq`).
// A rebuild with no body mounted marks the set stale instead, so the next
// mount fetches rather than reusing ids from before the rebuild.
function loadKnownIds(force = false) {
  if (knownStale) force = true;
  if (!force && (knownIds || knownFetch)) return knownFetch;
  knownStale = false;
  const seq = ++knownSeq;
  knownFetch = api(`/api/items?limit=${KNOWN_LIMIT}`)
    .then((payload) => { if (seq === knownSeq) applyKnownIds(payload); })
    // A failed attempt is retried on the next mount/rebuild -- including a
    // forced refetch, whose old set would otherwise short-circuit the retry
    // (the review of #516): re-mark the set stale so the next mount refetches.
    .catch(() => { if (seq === knownSeq) knownStale = true; })
    .finally(() => { if (seq === knownSeq) knownFetch = null; });
  return knownFetch;
}

// A rebuild can mint an item, which is an id-set change: refetch (now if a
// body is open, else on the next mount), so a reference to the new item turns
// blue without a page reload.
if (typeof window !== 'undefined' && window.addEventListener) {
  window.addEventListener('refdes:rebuilt', () => {
    knownStale = true;
    if (layers.size) loadKnownIds(true);
  });
}

const MARK = 'hl-mark';
// `data` (a reference id or a link URL) rides the token so the render can put
// it on the span for the hover cards; two data tokens never merge.
const tokens = (out, text, cls, data) => {
  if (!text) return;
  const last = out[out.length - 1];
  if (last && last.cls === (cls || '') && !data && !last.data) { last.text += text; return; }
  out.push(data ? { text, cls: cls || '', data } : { text, cls: cls || '' });
};

// End of the backtick run at `i`, or -1 when it never closes (a run closes on
// a run of exactly its length, CommonMark's code-span rule).
function codeSpanEnd(text, i) {
  let run = 1;
  while (text[i + run] === '`') run += 1;
  let j = i + run;
  while (j < text.length) {
    if (text[j] !== '`') { j += 1; continue; }
    let end = j;
    while (text[end] === '`') end += 1;
    if (end - j === run) return end;
    j = end;
  }
  return -1;
}

// The next `marker` at or after `at`, skipping code spans; -1 means the
// opening marker is unterminated and stays plain text.
function findClose(text, at, marker) {
  let i = at;
  while (i < text.length) {
    if (text[i] === '`') {
      const end = codeSpanEnd(text, i);
      if (end < 0) { i += 1; continue; }
      i = end;
      continue;
    }
    if (text.startsWith(marker, i)) return i;
    i += 1;
  }
  return -1;
}
// A Navi marker is one closed HTML comment on the exact `<!--navi:` prefix
// (src/refdes/navis.py MARKER_OPEN/COMMENT_CLOSE), single line by definition
// of the line tokeniser. It is an amber band; a marker in code stays code.
const NAVI_OPEN = '<!--navi:';
const NAVI_CLOSE = '-->';

// The server's explicit reference (src/refdes/build.py EXPLICIT_REF_RE):
// `[[ID]]`, `[[ID#field]]`, `[[ID|label]]`, with a `fig:`/`cite:` namespace.
// The one deliberate extension is a composite `DISPLAY-ID@key` (docs/ids.md),
// so `@` is a single separator between two non-empty halves, not an id
// character; the key half decides the target, so refKnown tests both. The
// label excludes `]` as the server's does (`\x5d` here), so `[[ID|a]b]]` stays
// plain text.
const REF_RE = /^\s*([A-Za-z0-9\-_:]+(?:@[A-Za-z0-9\-_:]+)?)(?:#([A-Za-z0-9_\-]+(?::[A-Za-z0-9_\-]+)?))?\s*(?:\|\s*([^\x5d]+?)\s*)?$/;

function refAt(text, i) {
  const end = text.indexOf(']]', i + 2);
  if (end < 0) return null;
  const m = REF_RE.exec(text.slice(i + 2, end));
  return m ? { end: end + 2, id: m[1] } : null;
}

// `[text](url)` with no newline and no `]` in the label. The address is not
// validated here -- the renderer's own rules own that.
function linkAt(text, i) {
  let close = -1;
  for (let j = i + 1; j < text.length; j += 1) {
    if (text[j] === ']') { close = j; break; }
  }
  if (close < 0 || text[close + 1] !== '(') return null;
  for (let j = close + 2; j < text.length; j += 1) {
    if (text[j] === ')') {
      return { close, end: j + 1, label: text.slice(i + 1, close), url: text.slice(close + 2, j) };
    }
  }
  return null;
}

// INLINE TOKENS: W7a's bold, italic, strike and inline code, then W7b's
// Navi markers, [[REF]] and [text](url). Code is consumed whole (so ** and :=
// in it stay literal) and bold is tried before italic.
function inline(text, known = knownIds) {
  const out = [];
  let i = 0;
  let plain = '';
  const flush = () => { if (plain) { tokens(out, plain, ''); plain = ''; } };
  while (i < text.length) {
    if (text.startsWith(NAVI_OPEN, i)) {
      const close = text.indexOf(NAVI_CLOSE, i + NAVI_OPEN.length);
      if (close >= 0) {
        flush();
        tokens(out, text.slice(i, close + NAVI_CLOSE.length), 'hl-navi');
        i = close + NAVI_CLOSE.length;
        continue;
      }
    }
    if (text.startsWith('[[', i)) {
      const ref = refAt(text, i);
      if (ref) {
        flush();
        tokens(out, '[[', MARK);
        tokens(out, text.slice(i + 2, ref.end - 2), refKnown(ref.id, known) ? 'hl-ref' : 'hl-ref hl-ref-bad', { ref: ref.id });
        tokens(out, ']]', MARK);
        i = ref.end;
        continue;
      }
      plain += '[[';
      i += 2;
      continue;
    }
    if (text[i] === '[') {
      const link = linkAt(text, i);
      if (link) {
        flush();
        tokens(out, '[', MARK);
        tokens(out, link.label, 'hl-link', { url: link.url });
        tokens(out, text.slice(link.close, link.end), MARK);
        i = link.end;
        continue;
      }
    }
    if (text[i] === '`') {
      const end = codeSpanEnd(text, i);
      if (end >= 0) {
        let run = 1;
        while (text[i + run] === '`') run += 1;
        flush();
        tokens(out, text.slice(i, i + run), MARK);
        tokens(out, text.slice(i + run, end - run), 'hl-code');
        tokens(out, text.slice(end - run, end), MARK);
        i = end;
        continue;
      }
      plain += text.slice(i, i + 1);
      i += 1;
      continue;
    }
    const pair = text.startsWith('**', i) ? '**' : text.startsWith('~~', i) ? '~~' : '';
    if (pair) {
      const close = findClose(text, i + 2, pair);
      if (close >= 0) {
        flush();
        const cls = pair === '**' ? 'hl-bold' : 'hl-strike';
        tokens(out, pair, MARK);
        for (const tok of inline(text.slice(i + 2, close), known)) tokens(out, tok.text, tok.cls ? `${cls} ${tok.cls}` : cls, tok.data);
        tokens(out, pair, MARK);
        i = close + 2;
        continue;
      }
    }
    if (text[i] === '*') {
      const close = findClose(text, i + 1, '*');
      if (close > i + 1) {
        flush();
        tokens(out, '*', MARK);
        for (const tok of inline(text.slice(i + 1, close), known)) tokens(out, tok.text, tok.cls ? `hl-italic ${tok.cls}` : 'hl-italic', tok.data);
        tokens(out, '*', MARK);
        i = close + 1;
        continue;
      }
    }
    plain += text[i];
    i += 1;
  }
  flush();
  return out;
}
// LINE TOKENS: W7a's headings, then W7b's `---` dividers and list/quote
// markers. Fences are handled by tokenize, which suppresses inline styling
// across their lines.
function line(text, out, known = knownIds) {
  const head = /^(#{1,6})[ \t]+/.exec(text);
  if (head) {
    tokens(out, head[1], MARK);
    tokens(out, head[0].slice(head[1].length), MARK);
    for (const tok of inline(text.slice(head[0].length), known)) {
      // A marker keeps its own colour; the heading styling lands on the words.
      if (tok.cls.split(' ').includes(MARK)) tokens(out, tok.text, tok.cls, tok.data);
      else tokens(out, tok.text, tok.cls ? `hl-head ${tok.cls}` : 'hl-head', tok.data);
    }
    return;
  }
  // D11 spells the divider `---` (three or more hyphens, up to 3 leading
  // spaces, as CommonMark's thematic break allows).
  if (/^ {0,3}-{3,}[ \t]*$/.test(text)) {
    tokens(out, text, 'hl-hr');
    return;
  }
  const quote = /^(\s*>[ \t]?)(.*)$/.exec(text);
  if (quote) {
    tokens(out, quote[1], 'hl-qmk');
    for (const tok of inline(quote[2], known)) tokens(out, tok.text, tok.cls ? `hl-quote ${tok.cls}` : 'hl-quote', tok.data);
    return;
  }
  const item = /^(\s*(?:[-*+]|\d+\.)[ \t]+)(.*)$/.exec(text);
  if (item) {
    tokens(out, item[1], 'hl-li');
    for (const tok of inline(item[2], known)) tokens(out, tok.text, tok.cls, tok.data);
    return;
  }
  for (const tok of inline(text, known)) tokens(out, tok.text, tok.cls, tok.data);
}

// Sort, drop empties, and merge only consecutive ranges with the SAME id: two
// different spans that touch stay two bands; a same-id merge still collapses
// one span's slices (the byte-identical invariant the W7a review found).
function normalizeRanges(ranges) {
  const clean = ranges
    .map((r) => ({
      start: Math.max(0, Number(r.start) || 0),
      end: Math.max(0, Number(r.end) || 0),
      id: r.id,
      row: r.row,
    }))
    .filter((r) => r.end > r.start)
    .sort((a, b) => a.start - b.start || a.end - b.end);
  const out = [];
  for (const r of clean) {
    const last = out[out.length - 1];
    if (last && last.id === r.id && r.start <= last.end) last.end = Math.max(last.end, r.end);
    else out.push({ start: r.start, end: r.end, id: r.id, row: r.row });
  }
  return out;
}

// Draw a calc band where a handed-over range falls inside an inline-code token;
// the id rides the band as data-calc-id. Clipping against the cursor keeps the
// no-duplicated-glyph invariant even if two different-id ranges overlapped.
function bands(list, ranges) {
  if (!ranges || !ranges.length) return list;
  const merged = normalizeRanges(ranges);
  const out = [];
  let at = 0;
  for (const tok of list) {
    const start = at;
    const end = at + tok.text.length;
    at = end;
    if (!tok.cls.split(' ').includes('hl-code')) { tokens(out, tok.text, tok.cls, tok.data); continue; }
    const hits = merged
      .map((r) => ({ s: Math.max(start, r.start), e: Math.min(end, r.end), id: r.id, row: r.row }))
      .filter((r) => r.e > r.s)
      .sort((a, b) => a.s - b.s || a.e - b.e);
    let cursor = start;
    for (const hit of hits) {
      const s = Math.max(hit.s, cursor);
      if (hit.e <= s) continue;
      if (s > cursor) tokens(out, tok.text.slice(cursor - start, s - start), tok.cls, tok.data);
      tokens(out, tok.text.slice(s - start, hit.e - start), `${tok.cls} hl-calc`, { calc: hit.id, row: hit.row });
      cursor = hit.e;
    }
    if (cursor < end) tokens(out, tok.text.slice(cursor - start), tok.cls, tok.data);
  }
  return out;
}

// Fences are the server's own grammar (src/refdes/inline_calc.py FENCE_OPEN_RE
// / FENCE_CLOSE_RE): up to three leading spaces, ``` or ~~~, a close of the
// same character and at least the same length. Inside one nothing is inline.
const FENCE_OPEN = /^ {0,3}(`{3,}|~{3,})(.*)$/;
const FENCE_CLOSE = /^ {0,3}(`{3,}|~{3,})[ \t]*$/;

export function tokenize(text, calc = null, known = knownIds) {
  const value = text == null ? '' : String(text);
  const out = [];
  let fence = null;
  value.split('\n').forEach((row, index) => {
    if (index) tokens(out, '\n', '');
    if (fence) {
      const close = FENCE_CLOSE.exec(row);
      if (close && close[1][0] === fence[0] && close[1].length >= fence.length) {
        tokens(out, row, 'hl-fence');
        fence = null;
      } else {
        tokens(out, row, 'hl-codeblk');
      }
      return;
    }
    const open = FENCE_OPEN.exec(row);
    if (open) {
      fence = open[1];
      tokens(out, row, 'hl-fence');
      return;
    }
    line(row, out, known);
  });
  return calc && calc.text === value && Array.isArray(calc.ranges)
    ? bands(out, calc.ranges)
    : out;
}
const has = (node, cls) => !!node && (node.className || '').split(/\s+/).includes(cls);
const px = (value) => { const n = parseFloat(value); return Number.isFinite(n) ? n : 0; };
// classList is the browser's; the node-test DOMs only expose className.
function setClass(node, cls, on) {
  if (!node) return;
  const tokens = (node.className || '').split(/\s+/).filter((t) => t && t !== cls);
  if (on) tokens.push(cls);
  node.className = tokens.join(' ');
}
const calcIdOf = (span) => (span && span.dataset && span.dataset.calcId !== undefined
  ? String(span.dataset.calcId) : null);

function createLayer(area, layer, inner) {
  let calc = null;
  let lastKey = null;
  let resize = null;
  let styleWatch = null;
  let hotCalcId = null; // the paired calc span/row id currently outlined
  let openCalcId = null; // the calc span whose card is open (for content refresh)
  let hoverClearTimer = null; // grace after the pointer leaves a calc span

  // Copy the textarea's font/padding/border; the right pad absorbs the border
  // and scrollbar so a scrollbar never moves a wrap.
  function paint() {
    const cs = typeof getComputedStyle === 'function' ? getComputedStyle(area) : null;
    if (!cs) return;
    const borderL = px(cs.borderLeftWidth);
    const gap = Math.max(0, (area.offsetWidth || 0) - (area.clientWidth || 0));
    Object.assign(inner.style, {
      fontFamily: cs.fontFamily || 'monospace',
      fontSize: cs.fontSize || '12px',
      fontWeight: cs.fontWeight || '400',
      fontStyle: cs.fontStyle || 'normal',
      lineHeight: cs.lineHeight || '1.5',
      letterSpacing: cs.letterSpacing || 'normal',
      tabSize: cs.tabSize || '4',
      paddingTop: `${px(cs.paddingTop) + px(cs.borderTopWidth)}px`,
      paddingLeft: `${px(cs.paddingLeft) + borderL}px`,
      paddingRight: `${px(cs.paddingRight) + Math.max(0, gap - borderL)}px`,
      paddingBottom: `${px(cs.paddingBottom) + px(cs.borderBottomWidth)}px`,
    });
  }

  function sync() {
    inner.style.transform = `translate(-${area.scrollLeft || 0}px, -${area.scrollTop || 0}px)`;
  }

  // W8b cross-highlight: one id is "hot"; band and row are painted from it so it
  // survives a rebuild of either side (D12). paintCalcHot re-applies after one.
  function paintBandsHot() {
    let found = false;
    for (const span of inner.children || []) {
      if (!span.dataset || span.dataset.calcId === undefined) continue;
      const on = hotCalcId !== null && String(span.dataset.calcId) === hotCalcId;
      if (on) found = true;
      setClass(span, 'hl-calc-hot', on);
    }
    return found;
  }
  function paintHotRows(id) {
    const live = area._refdesLiveCalc;
    if (live && typeof live.paintCalcHot === 'function') live.paintCalcHot(id);
  }
  function dropHot() { hotCalcId = null; paintBandsHot(); paintHotRows(null); }
  function paintCalcHot() { // after a rebuild; clear if the span vanished
    if (hotCalcId === null) return;
    if (paintBandsHot()) { paintHotRows(hotCalcId); return; }
    dropHot();
    if (card && typeof card.hide === 'function') card.hide();
  }
  const calcHotId = () => hotCalcId;
  function cancelHoverClear() {
    if (hoverClearTimer !== null) { clearTimeout(hoverClearTimer); hoverClearTimer = null; }
  }
  // The outline is its own pointer state (D12: outline on hover, card after the
  // delay); a miss uses the card's grace, cancelled by entering card or row.
  function scheduleHoverClear() {
    cancelHoverClear();
    hoverClearTimer = setTimeout(() => { hoverClearTimer = null; clearCalcHot(); }, 200);
  }
  function clearCalcHot() { // force both sides down, reset stale row pointer state
    cancelHoverClear();
    dropHot();
    const live = area._refdesLiveCalc;
    if (live && typeof live.resetCalcHot === 'function') live.resetCalcHot();
  }
  function setCalcHot(id) { // row hover; rows paint only if a band exists
    cancelHoverClear();
    hotCalcId = id == null ? null : String(id);
    const found = paintBandsHot();
    if (!found) hotCalcId = null;
    return found;
  }
  function showCalcHot(span) {
    const id = calcIdOf(span);
    if (id === null) return;
    cancelHoverClear();
    hotCalcId = id;
    paintBandsHot();
    paintHotRows(id);
  }
  function hideCalcHot(span) {
    if (calcIdOf(span) === null) return;
    const live = area._refdesLiveCalc;
    if (live && typeof live.pointerInRows === 'function' && live.pointerInRows()) return;
    cancelHoverClear();
    dropHot();
  }
  function handleCardHide(span) { openCalcId = null; hideCalcHot(span); }
  // After a rebuild, re-render an open card from the fresh row: a field edit can
  // change status/computed without moving the span.
  function refreshOpenCalcCard() {
    if (openCalcId === null) return;
    for (const span of inner.children || []) {
      if (!span.dataset || String(span.dataset.calcId) !== openCalcId) continue;
      card.node.textContent = '';
      fillCalcCard(card.node, span, { area, hide: () => card.hide() });
      return;
    }
  }

  function render(force) {
    paint();
    const text = area.value == null ? '' : String(area.value);
    const width = area.clientWidth || 0;
    // Include each row's content, not just offsets: a field edit can change
    // status/computed without moving the span, and a stale key would keep the
    // old row (and its Fill value) on the span forever.
    const calcKey = calc && calc.text === text && Array.isArray(calc.ranges)
      ? calc.ranges.map((r) => `${r.start}:${r.end}:${r.id}:${r.row ? `${r.row.status}:${r.row.computed}:${r.row.message}:${r.row.result_start}:${r.row.result_end}` : ''}`).join(',')
      : '';
    const key = `${text}\u0000${width}\u0000${calcKey}`;
    if (!force && key === lastKey) { sync(); return; }
    lastKey = key;
    const state = calc && calc.text === text ? calc : null;
    inner.textContent = '';
    for (const tok of tokenize(text, state, knownIds)) {
      const span = el('span', tok.cls, tok.text);
      if (tok.data) {
        if (tok.data.ref !== undefined) span.dataset.ref = tok.data.ref;
        if (tok.data.url !== undefined) span.dataset.url = tok.data.url;
        if (tok.data.calc !== undefined && tok.data.calc !== null) {
          span.dataset.calcId = String(tok.data.calc);
          span._calcRow = tok.data.row;
        }
      }
      inner.appendChild(span);
    }
    // A pre-wrap box drops a trailing newline's empty line; a zero-width
    // glyph keeps the height right without a visible character.
    if (text.endsWith('\n')) inner.appendChild(el('span', '', '\u200b'));
    paintCalcHot();
    sync();
  }

  // The copy is inert (the textarea covers it), so hit-test the token spans' own
  // client rects; a wrapped span has several.
  function spanAt(x, y, match) {
    for (const span of inner.children || []) {
      if (!match((span.className || '').split(/\s+/))) continue;
      const rects = span.getClientRects ? span.getClientRects() : [];
      for (const r of rects) if (x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) return span;
    }
    return null;
  }
  const tokenAt = (x, y) => spanAt(x, y, (c) => c.includes('hl-ref') || c.includes('hl-ref-bad')
    || c.includes('hl-link') || c.includes('hl-calc'));
  const calcSpanAt = (x, y) => spanAt(x, y, (c) => c.includes('hl-calc'));
  // A calc span gets its own card and cross-highlight; a ref or link keeps
  // W8a's card. Callbacks are assigned after the literal so the CSP lint's
  // inline-handler pattern does not mistake the keys for `onclick=`.
  const cardOptions = {
    area,
    anchorAt: tokenAt,
    render: (node, span) => {
      const d = span && span.dataset;
      if (d && d.calcId !== undefined) {
        openCalcId = String(d.calcId);
        return fillCalcCard(node, span, { area, hide: () => card.hide() });
      }
      openCalcId = null;
      return fillHoverCard(node, span);
    },
  };
  cardOptions.onShow = showCalcHot;
  cardOptions.onHide = handleCardHide;
  const card = createHoverCard(cardOptions);
  // Ctrl/Cmd+click opens: a reference goes to its item the way every id link
  // does (a hash change; drafts survive per handle), a link opens a new tab
  // only for an openable scheme. A plain click is left alone to place the caret.
  const handleCtrlClick = (event) => {
    if (!(event.ctrlKey || event.metaKey)) return;
    const span = tokenAt(event.clientX, event.clientY);
    if (!span || !span.dataset) return;
    if (span.dataset.url !== undefined) {
      const url = String(span.dataset.url).trim();
      if (!openableUrl(url)) return;
      event.preventDefault();
      card.hide();
      if (typeof window !== 'undefined' && typeof window.open === 'function') window.open(url, '_blank', 'noopener');
      return;
    }
    const row = refRow(span.dataset.ref);
    if (!row) return;
    event.preventDefault();
    card.hide();
    if (typeof location !== 'undefined') location.hash = `#/items/${encodeURIComponent(row.handle || row.id)}`;
  };

  // Immediate span-side outline (the card still waits); rAF-throttled like
  // W8a's hit-test and skipped when there are no calc marks.
  let calcFrame = null;
  let calcPoint = null;
  function pumpCalcHover(x, y) {
    const span = calcSpanAt(x, y);
    if (!span) { if (hotCalcId !== null) scheduleHoverClear(); return; }
    if (calcIdOf(span) !== hotCalcId) showCalcHot(span); else cancelHoverClear();
  }
  const handleCalcMove = (event) => {
    if (!calc) return;
    calcPoint = { x: event.clientX, y: event.clientY };
    if (typeof requestAnimationFrame !== 'function') { pumpCalcHover(calcPoint.x, calcPoint.y); return; }
    if (calcFrame === null) {
      calcFrame = requestAnimationFrame(() => { calcFrame = null; pumpCalcHover(calcPoint.x, calcPoint.y); });
    }
  };
  const handleCalcLeave = scheduleHoverClear;
  const handleCalcForceClose = clearCalcHot;
  const handleCalcEscape = (event) => { if (event && event.key === 'Escape') handleCalcForceClose(); };
  // Typing/scrolling force the outline down via the listeners this layer owns.
  const handleInput = () => { handleCalcForceClose(); render(false); };
  const handleScroll = () => { handleCalcForceClose(); sync(); };
  const handleResize = () => render(false);
  const ctrl = {
    node: layer,
    render,
    // live-calc.js's one hook: the /calc response's document offsets (or null
    // while its snapshot no longer matches the text), never a second parse.
    setCalcMarks(state) {
      calc = state && Array.isArray(state.ranges) ? state : null;
      render(false);
      refreshOpenCalcCard();
    },
    // W8b's pairing hooks: live-calc drives the result-row hover through these,
    // and reads calcHotId() after its own re-render to re-apply its half.
    setCalcHot,
    clearCalcHot,
    calcHotId,
    detach() {
      layers.delete(ctrl);
      cancelHoverClear();
      if (calcFrame !== null && typeof cancelAnimationFrame === 'function') {
        cancelAnimationFrame(calcFrame);
        calcFrame = null;
      }
      card.destroy(); // never leave a card behind when the item view goes
      if (area.removeEventListener) {
        area.removeEventListener('input', handleInput);
        area.removeEventListener('scroll', handleScroll);
        area.removeEventListener('mousedown', handleCtrlClick);
        area.removeEventListener('mousemove', handleCalcMove);
        area.removeEventListener('mouseleave', handleCalcLeave);
      }
      if (card.node && card.node.removeEventListener) {
        card.node.removeEventListener('mouseenter', cancelHoverClear);
        card.node.removeEventListener('mouseleave', scheduleHoverClear);
      }
      if (typeof window !== 'undefined' && window.removeEventListener) {
        window.removeEventListener('resize', handleResize);
        window.removeEventListener('keydown', handleCalcEscape);
      }
      if (resize) resize.disconnect();
      if (styleWatch) styleWatch.disconnect();
      if (area._refdesHighlight === ctrl) area._refdesHighlight = null;
      if (layer._refdesHighlight === ctrl) layer._refdesHighlight = null;
    },
  };
  if (area.addEventListener) {
    area.addEventListener('input', handleInput);
    area.addEventListener('scroll', handleScroll);
    area.addEventListener('mousedown', handleCtrlClick);
    area.addEventListener('mousemove', handleCalcMove);
    area.addEventListener('mouseleave', handleCalcLeave);
  }
  if (card.node && card.node.addEventListener) {
    card.node.addEventListener('mouseenter', cancelHoverClear);
    card.node.addEventListener('mouseleave', scheduleHoverClear);
  }
  if (typeof window !== 'undefined' && window.addEventListener) window.addEventListener('keydown', handleCalcEscape);
  if (typeof window !== 'undefined' && window.addEventListener) window.addEventListener('resize', handleResize);
  if (typeof ResizeObserver === 'function') {
    resize = new ResizeObserver(handleResize);
    resize.observe(area);
  }
  if (typeof MutationObserver === 'function') {
    // fontsetting.js writes --refdes-editor-* inline; follow it live.
    styleWatch = new MutationObserver(handleResize);
    styleWatch.observe(area, { attributes: true, attributeFilter: ['style'] });
  }
  layers.add(ctrl);
  return ctrl;
}
// Wrap (or re-adopt on a carried-over re-render) the textarea: copy behind.
export function mountHighlight(area) {
  if (!area) return null;
  const layer = has(area.parentNode, 'hl-layer') ? area.parentNode : el('div', 'hl-layer');
  if (!layer._refdesInner) {
    const copy = el('div', 'hl-copy');
    copy.setAttribute('aria-hidden', 'true');
    layer._refdesInner = el('div', 'hl-inner');
    copy.appendChild(layer._refdesInner);
    layer.appendChild(copy);
  }
  if (area.parentNode !== layer) {
    if (area.parentNode && area.parentNode.insertBefore) area.parentNode.insertBefore(layer, area);
    layer.appendChild(area);
  }
  const previous = area._refdesHighlight;
  if (previous) previous.detach();
  const ctrl = createLayer(area, layer, layer._refdesInner);
  area._refdesLayer = layer;
  area._refdesHighlight = ctrl;
  layer._refdesHighlight = ctrl;
  ctrl.render(true);
  loadKnownIds();
  return ctrl;
}
