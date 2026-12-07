// Styled source (design docs/design/editor-compact-layout.md, D11, slice W7a):
// a highlighted copy of the body markdown behind a see-through textarea. This
// module owns the tokeniser and the layer only -- never the draft, the save
// path or the calc grammar. Every character is emitted once (tokenize(text)
// joins back to text), so copy and textarea glyphs coincide. W7a draws
// bold/italic/strike, inline code, headings and the calc bands live-calc.js
// hands over; W7b extends the marked LINE TOKENS / INLINE TOKENS points. The
// D11 constraint holds because nothing here changes glyph advance: markers
// are recoloured, bold/headings set font-weight, and bands are backgrounds.

import { el } from './dom.js';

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
// INLINE TOKENS (W7a): bold, italic, strike, inline code. W7b adds [[REF]],
// [text](url) and Navi markers here. Code is consumed whole (so ** and := in
// it stay literal) and bold is tried before italic.
function inline(text) {
  const out = [];
  let i = 0;
  let plain = '';
  const flush = () => { if (plain) { tokens(out, plain, ''); plain = ''; } };
  while (i < text.length) {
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
        for (const tok of inline(text.slice(i + 2, close))) tokens(out, tok.text, tok.cls ? `${cls} ${tok.cls}` : cls);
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
        for (const tok of inline(text.slice(i + 1, close))) tokens(out, tok.text, tok.cls ? `hl-italic ${tok.cls}` : 'hl-italic');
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
// LINE TOKENS (W7a): headings. W7b adds fences, rules and list/quote markers.
function line(text, out) {
  const head = /^(#{1,6})[ \t]+/.exec(text);
  if (!head) {
    for (const tok of inline(text)) tokens(out, tok.text, tok.cls);
    return;
  }
  tokens(out, head[1], MARK);
  tokens(out, head[0].slice(head[1].length), MARK);
  for (const tok of inline(text.slice(head[0].length))) {
    // A marker keeps its own colour; the heading styling lands on the words.
    if (tok.cls.split(' ').includes(MARK)) tokens(out, tok.text, tok.cls);
    else tokens(out, tok.text, tok.cls ? `hl-head ${tok.cls}` : 'hl-head');
  }
}

// A calc band is drawn exactly where a range live-calc.js handed over falls
// inside an inline-code token; the ranges arrive only for their own text.
function bands(list, ranges) {
  if (!ranges || !ranges.length) return list;
  const out = [];
  let at = 0;
  for (const tok of list) {
    const start = at;
    const end = at + tok.text.length;
    at = end;
    if (!tok.cls.split(' ').includes('hl-code')) { tokens(out, tok.text, tok.cls); continue; }
    const hits = ranges
      .map((r) => ({ s: Math.max(start, r.start), e: Math.min(end, r.end) }))
      .filter((r) => r.e > r.s)
      .sort((a, b) => a.s - b.s);
    let cursor = start;
    for (const hit of hits) {
      if (hit.s > cursor) tokens(out, tok.text.slice(cursor - start, hit.s - start), tok.cls);
      tokens(out, tok.text.slice(hit.s - start, hit.e - start), 'hl-calc');
      cursor = hit.e;
    }
    if (cursor < end) tokens(out, tok.text.slice(cursor - start), tok.cls);
  }
  return out;
}

export function tokenize(text, calc = null) {
  const value = text == null ? '' : String(text);
  const out = [];
  value.split('\n').forEach((row, index) => {
    if (index) tokens(out, '\n', '');
    line(row, out);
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
    for (const tok of tokenize(text, state)) inner.appendChild(el('span', tok.cls, tok.text));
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
  return ctrl;
}
