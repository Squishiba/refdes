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
    renderLayers();
    return;
  }
  const ids = new Set();
  for (const row of payload.items) {
    for (const id of [row.id, row.handle, row.key]) {
      const text = id == null ? '' : String(id).trim();
      if (text) ids.add(text);
    }
  }
  knownIds = ids;
  renderLayers();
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
    .catch(() => {}) // a failed attempt is retried on the next mount/rebuild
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
const tokens = (out, text, cls) => {
  if (!text) return;
  const last = out[out.length - 1];
  if (last && last.cls === (cls || '')) { last.text += text; return; }
  out.push({ text, cls: cls || '' });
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
// The composite `DISPLAY-ID@key` is accepted here too (docs/ids.md); the key
// half decides the target, so refKnown tests both halves.
const REF_RE = /^\s*([A-Za-z0-9\-_:@]+)(?:#([A-Za-z0-9_\-]+(?::[A-Za-z0-9_\-]+)?))?\s*(?:\|\s*(.+?)\s*)?$/;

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
        tokens(out, text.slice(i + 2, ref.end - 2), refKnown(ref.id, known) ? 'hl-ref' : 'hl-ref hl-ref-bad');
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
        tokens(out, link.label, 'hl-link');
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
        for (const tok of inline(text.slice(i + 2, close), known)) tokens(out, tok.text, tok.cls ? `${cls} ${tok.cls}` : cls);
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
        for (const tok of inline(text.slice(i + 1, close), known)) tokens(out, tok.text, tok.cls ? `hl-italic ${tok.cls}` : 'hl-italic');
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
      if (tok.cls.split(' ').includes(MARK)) tokens(out, tok.text, tok.cls);
      else tokens(out, tok.text, tok.cls ? `hl-head ${tok.cls}` : 'hl-head');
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
    for (const tok of inline(quote[2], known)) tokens(out, tok.text, tok.cls ? `hl-quote ${tok.cls}` : 'hl-quote');
    return;
  }
  const item = /^(\s*(?:[-*+]|\d+\.)[ \t]+)(.*)$/.exec(text);
  if (item) {
    tokens(out, item[1], 'hl-li');
    for (const tok of inline(item[2], known)) tokens(out, tok.text, tok.cls);
    return;
  }
  for (const tok of inline(text, known)) tokens(out, tok.text, tok.cls);
}

// The offsets are normalized first: sort, drop empties, merge overlaps. An
// unmerged pair would emit one slice twice and break the byte-identical
// invariant (the W7a review's finding). Each band keeps the token's own
// classes, so a calc inside a heading stays a heading.
function normalizeRanges(ranges) {
  const clean = ranges
    .map((r) => ({ start: Math.max(0, Number(r.start) || 0), end: Math.max(0, Number(r.end) || 0) }))
    .filter((r) => r.end > r.start)
    .sort((a, b) => a.start - b.start || a.end - b.end);
  const out = [];
  for (const r of clean) {
    const last = out[out.length - 1];
    if (last && r.start <= last.end) last.end = Math.max(last.end, r.end);
    else out.push({ start: r.start, end: r.end });
  }
  return out;
}

// A calc band is drawn exactly where a range live-calc.js handed over falls
// inside an inline-code token; the ranges arrive only for their own text.
function bands(list, ranges) {
  if (!ranges || !ranges.length) return list;
  const merged = normalizeRanges(ranges);
  const out = [];
  let at = 0;
  for (const tok of list) {
    const start = at;
    const end = at + tok.text.length;
    at = end;
    if (!tok.cls.split(' ').includes('hl-code')) { tokens(out, tok.text, tok.cls); continue; }
    const hits = merged
      .map((r) => ({ s: Math.max(start, r.start), e: Math.min(end, r.end) }))
      .filter((r) => r.e > r.s);
    let cursor = start;
    for (const hit of hits) {
      if (hit.s > cursor) tokens(out, tok.text.slice(cursor - start, hit.s - start), tok.cls);
      tokens(out, tok.text.slice(hit.s - start, hit.e - start), `${tok.cls} hl-calc`);
      cursor = hit.e;
    }
    if (cursor < end) tokens(out, tok.text.slice(cursor - start), tok.cls);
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

function createLayer(area, layer, inner) {
  let calc = null;
  let lastKey = null;
  let resize = null;
  let styleWatch = null;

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

  function render(force) {
    paint();
    const text = area.value == null ? '' : String(area.value);
    const width = area.clientWidth || 0;
    const calcKey = calc && calc.text === text && Array.isArray(calc.ranges)
      ? calc.ranges.map((r) => `${r.start}:${r.end}`).join(',')
      : '';
    const key = `${text}\u0000${width}\u0000${calcKey}`;
    if (!force && key === lastKey) { sync(); return; }
    lastKey = key;
    const state = calc && calc.text === text ? calc : null;
    inner.textContent = '';
    for (const tok of tokenize(text, state, knownIds)) inner.appendChild(el('span', tok.cls, tok.text));
    // A pre-wrap box drops a trailing newline's empty line; a zero-width
    // glyph keeps the height right without a visible character.
    if (text.endsWith('\n')) inner.appendChild(el('span', '', '\u200b'));
    sync();
  }

  const handleInput = () => render(false), handleScroll = () => sync(), handleResize = () => render(false);
  const ctrl = {
    node: layer,
    render,
    // live-calc.js's one hook: the /calc response's document offsets (or null
    // while its snapshot no longer matches the text), never a second parse.
    setCalcMarks(state) {
      calc = state && Array.isArray(state.ranges) ? state : null;
      render(false);
    },
    detach() {
      layers.delete(ctrl);
      if (area.removeEventListener) {
        area.removeEventListener('input', handleInput);
        area.removeEventListener('scroll', handleScroll);
      }
      if (typeof window !== 'undefined' && window.removeEventListener) window.removeEventListener('resize', handleResize);
      if (resize) resize.disconnect();
      if (styleWatch) styleWatch.disconnect();
      if (area._refdesHighlight === ctrl) area._refdesHighlight = null;
      if (layer._refdesHighlight === ctrl) layer._refdesHighlight = null;
    },
  };
  if (area.addEventListener) {
    area.addEventListener('input', handleInput);
    area.addEventListener('scroll', handleScroll);
  }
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
