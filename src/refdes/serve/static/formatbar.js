// The formatting bar's body-text mutation layer
// (in-prog-logs/editor-format-toolbar-design-20261029.md §B, slice 1;
// §C refdes row, slice 2).
//
// The bar inserts markdown through the same textarea pipeline as typing:
// Case A uses `execCommand('insertText')` so the native input event fires and
// the draft/panel listeners see one ordinary insertion; Case B splices
// `.value` and dispatches one synthetic input event. The shared fallback flag
// is live-calc's session key, so a browser that has proven `insertText`
// broken for the panel stands the bar down too.

import { candidatesFor, displayId, matchesFilter, rowLabel } from './pickers.js';
import { el } from './dom.js';
import { icon } from './icons.js';

const FALLBACK_KEY = 'refdes.live-calc.fallback';
const FALLBACK_NOTE = 'Undo may need more than one step in this browser.';
const TABLE = '| a | b |\n|---|---|\n|   |   |';
const FENCE_OPEN = new RegExp('^[ ]{0,3}(`{3,}|~{3,})([^\\n]*)$');
const BLOCKQUOTE_PREFIX = new RegExp('^[ \\t]*(?:>[ \\t]?)+');
const HEADING = new RegExp('^(#{1,6})\\s+([\\s\\S]*)$');
const URL = new RegExp('^https?:\\/\\/', 'i');

// The refdes skeletons (design §C/§H-4). The span and fence skeletons are
// DECIDED to fail the build on purpose -- "the author cannot forget to fill
// it in" -- and tests/test_editor_skeletons.py parses THESE constants, runs
// the parsed strings through the real build, and pins the measured messages
// (`inline calc name := 0 | V: stored result missing; write '= <quantity>'`
// and `calc 'name': unknown name 'expr'`). Editing a string here fails that
// test; the strings are the contract. The figure/value skeletons stay below
// error (warnings only, design §C).
export const SPAN_SKELETON = '`name := 0 | V`';
export const FENCE_SKELETON = '```calc\nname = expr | V\n```';
// The plain code-fence button's caret skeleton: an empty fenced block whose
// middle line receives the caret (typing goes inside). tests/ pins it through
// the real build -- an unbalanced fence fails there.
export const FENCE_EMPTY_SKELETON = '```\n\n```';
export const FIGURE_SKELETON = '[[fig:]]';
export const VALUE_SKELETON = '{{}}';
// The Navi skeleton is KEYLESS on purpose: the next writable command mints
// the key (navis.py). JS never mints -- tests/test_editor_skeletons.py runs
// this string through the real parser, which recognises it as one closed
// single-line marker with an empty key.
export const NAVI_SKELETON = '<!--navi: text-->';

function readFallbackFlag() {
  try {
    return sessionStorage.getItem(FALLBACK_KEY) === 'on';
  } catch (_) {
    return false;
  }
}

function writeFallbackFlag() {
  try {
    sessionStorage.setItem(FALLBACK_KEY, 'on');
  } catch (_) {
    /* the one-line note still shows; only persistence is lost */
  }
}

function clamp(value, length) {
  if (typeof value !== 'number' || Number.isNaN(value)) return length;
  return Math.max(0, Math.min(length, value));
}

function codePointBoundary(text, pos) {
  if (pos <= 0 || pos >= text.length) return pos;
  const prev = text.charCodeAt(pos - 1);
  const next = text.charCodeAt(pos);
  if (prev >= 0xD800 && prev <= 0xDBFF && next >= 0xDC00 && next <= 0xDFFF) {
    return pos - 1;
  }
  return pos;
}

function selectionIn(area) {
  const text = area.value;
  const length = text.length;
  const start = codePointBoundary(text, clamp(area.selectionStart, length));
  const end = Math.max(start, codePointBoundary(text, clamp(area.selectionEnd, length)));
  return { start, end };
}

function setSelection(area, start, end) {
  const text = area.value;
  const length = text.length;
  const a = codePointBoundary(text, clamp(start, length));
  const b = Math.max(a, codePointBoundary(text, clamp(end, length)));
  area.setSelectionRange(a, b);
}

// The three isSaving() gates (applyEdit, run(), and the keydown handler) are
// deliberate. applyEdit is exported for editor.js's non-bar insert paths; run()
// gates button clicks; the keydown handler gates shortcuts before preventDefault.
export function applyEdit(area, start, end, text, selStart, selEnd, opts = {}) {
  if (opts.isSaving && opts.isSaving()) return false;

  const length = area.value.length;
  const from = clamp(start, length);
  const to = Math.max(from, clamp(end, length));

  if (!readFallbackFlag()) {
    try {
      area.focus();
      setSelection(area, from, to);
      if (document.execCommand('insertText', false, text) === true) {
        setSelection(area, selStart, selEnd);
        return true;
      }
    } catch (_) {
      /* Case A is best-effort; any throw is treated as a proven failure. */
    }
    writeFallbackFlag();
    if (opts.fallback) opts.fallback();
  }

  area.value = area.value.slice(0, from) + text + area.value.slice(to);
  setSelection(area, selStart, selEnd);
  area.focus();
  area.dispatchEvent(new Event('input', { bubbles: true }));
  return 'splice';
}

function lineRange(text, caret) {
  const start = caret === 0 ? 0 : text.lastIndexOf('\n', caret - 1) + 1;
  const end = text.indexOf('\n', start);
  return [start, end === -1 ? text.length : end];
}

function expandedLineRange(text, start, end) {
  const [lineStart] = lineRange(text, start);
  const probe = end > start ? end - 1 : start;
  const [, lineEnd] = lineRange(text, probe);
  return [lineStart, lineEnd];
}

function strippedFenceLine(line) {
  const prefix = line.match(BLOCKQUOTE_PREFIX);
  return prefix ? line.slice(prefix[0].length) : line;
}

function fenceCloser(marker) {
  const char = marker[0] === '~' ? '\\~' : '`';
  return new RegExp(`^[ ]{0,3}${char}{${marker.length},}[ \\t]*$`);
}

// CommonMark fence scan: a line opener (up to 3 spaces, ``` or ~~~, blockquote
// markers stripped for the markdown-it renderer's own rules) owns every line
// through its closing fence. A backtick fence's info string cannot contain a
// backtick; a longer same-character run closes. An unclosed opener owns the
// rest of the body, exactly as markdown renders it. `i` advances monotonically
// (to j + 1, the text end, or i + 1), so the scan terminates.
function fenceBlocks(text) {
  const rawLines = text.split('\n');
  const lines = [];
  let pos = 0;
  for (const line of rawLines) {
    lines.push({ start: pos, end: pos + line.length });
    pos += line.length + 1;
  }
  const stripped = rawLines.map(strippedFenceLine);
  const blocks = [];
  let i = 0;
  while (i < lines.length) {
    const opener = FENCE_OPEN.exec(stripped[i]);
    if (opener && !(opener[1][0] === '`' && opener[2].includes('`'))) {
      const closer = fenceCloser(opener[1]);
      let j = i + 1;
      while (j < lines.length && !closer.test(stripped[j])) j += 1;
      const end = j < lines.length ? lines[j].end : text.length;
      blocks.push({ start: lines[i].start, end, endLine: end });
      if (j < lines.length) {
        i = j + 1;
        continue;
      }
      return blocks;
    }
    i += 1;
  }
  return blocks;
}

// The fenced block whose span (opener line start through closing fence end)
// contains `caret` -- fence marker lines included. ONE geometry, shared by the
// caret-after-fence rule and the selection refuse rule so they can never
// disagree about what "inside a fence" means.
function fenceAt(text, caret) {
  for (const block of fenceBlocks(text)) {
    if (caret >= block.start && caret < block.end) return block;
  }
  return null;
}

function fenceInsertAfter(text, caret) {
  const block = fenceAt(text, caret);
  return block ? block.endLine : null;
}

// A NON-EMPTY selection is refused when EITHER endpoint falls inside a fenced
// block: one endpoint inside and one outside would drop the blockInsertPlan
// range (duplicated text) or wrap half a fence (an orphan closer), and both
// inside nests fences. A selection whose endpoints are both OUTSIDE is allowed
// even when it encloses a whole fence -- fenceMarkerFor makes the wrapper
// longer than any fence it swallows, so the enclosed text survives once.
function selectionInFence(text, start, end) {
  return start < end && (fenceAt(text, start) !== null || fenceAt(text, end) !== null);
}

// The fence a wrapped selection needs: longer than the longest backtick run
// that opens any of its lines (CommonMark: a fence closes only on a run of its
// own length or longer, so a 3-tick fence with an inner ``` line closes early).
function fenceMarkerFor(text) {
  let maxRun = 0;
  for (const line of text.split('\n')) {
    const stripped = line.replace(/^[ ]{0,3}/, '');
    let run = 0;
    while (stripped[run] === '`') run += 1;
    if (run > maxRun) maxRun = run;
  }
  return '`'.repeat(Math.max(3, maxRun + 1));
}

export function blockInsertPlan(area, text, start, end) {
  const value = area.value;
  const current = selectionIn(area);
  let from = typeof start === 'number' ? clamp(start, value.length) : current.start;
  let to = typeof end === 'number' ? Math.max(from, clamp(end, value.length)) : from;
  const afterFence = fenceInsertAfter(value, from);
  if (afterFence !== null) {
    from = afterFence;
    to = afterFence;
  }
  const before = value.slice(0, from);
  const after = value.slice(to);
  const open = before === '' || before.endsWith('\n\n') ? '' : '\n\n';
  const close = after === '' || after.startsWith('\n\n') ? '' : '\n\n';
  const chunk = open + text + close;
  return {
    start: from,
    end: to,
    open,
    chunk,
    caret: before.length + chunk.length,
  };
}

// markerRuns: every marker match advances i by a positive run length, and a
// non-match advances by 1, so the scan terminates.
function markerRuns(line, marker) {
  const runs = [];
  let i = 0;
  while (i < line.length) {
    if (line.startsWith(marker, i)) {
      let length = 0;
      while (line.startsWith(marker, i + length)) length += marker.length;
      runs.push({ start: i, length });
      i += length;
    } else {
      i += 1;
    }
  }
  return runs;
}

// Every marker-run scan below is bounded by a position predicate, not by
// startsWith()'s silent clamping of negative indices. Each step advances the
// probe by marker.length, so the loop terminates.
function leadingMarkerRun(text, marker) {
  let length = 0;
  while (length + marker.length <= text.length
    && text.startsWith(marker, length)) {
    length += marker.length;
  }
  return length;
}

function trailingMarkerRun(text, marker) {
  let length = 0;
  while (text.length - length - marker.length >= 0
    && text.startsWith(marker, text.length - length - marker.length)) {
    length += marker.length;
  }
  return length;
}

function markerRunEndingAt(text, pos, marker) {
  let length = 0;
  while (pos - length - marker.length >= 0
    && text.startsWith(marker, pos - length - marker.length)) {
    length += marker.length;
  }
  return length;
}

function markerRunStartingAt(text, pos, marker) {
  let length = 0;
  while (pos + length + marker.length <= text.length
    && text.startsWith(marker, pos + length)) {
    length += marker.length;
  }
  return length;
}

function hasMarkerLayer(op, length, markerLength = 1) {
  if (op === 'bold') return length >= 2;
  if (op === 'italic') return length > 0 && length % 2 === 1;
  return length === markerLength;
}

function unwrapInlineRange(text, caret, op, marker) {
  const [lineStart, lineEnd] = lineRange(text, caret);
  const line = text.slice(lineStart, lineEnd);
  const runs = markerRuns(line, marker);
  const caretInLine = caret - lineStart;
  let left = null;
  for (const run of runs) {
    if (run.start + run.length <= caretInLine) left = run;
  }
  if (!left) return null;
  const right = runs.find((run) => run.start >= caretInLine);
  if (!right
    || !hasMarkerLayer(op, left.length, marker.length)
    || !hasMarkerLayer(op, right.length, marker.length)) return null;
  const start = lineStart + left.start;
  const openEnd = start + left.length;
  const closeStart = lineStart + right.start;
  const end = closeStart + right.length;
  if (!(openEnd <= caret && caret <= closeStart)) return null;
  const inner = text.slice(openEnd, closeStart);
  const openRun = text.slice(start, start + left.length - marker.length);
  const closeRun = text.slice(closeStart + marker.length, end);
  const replacement = openRun + inner + closeRun;
  const selectStart = start + openRun.length;
  return {
    start,
    end,
    replacement,
    selectStart,
    selectEnd: selectStart + inner.length,
  };
}

function allMarkerRunReplacement(chosen, op, marker) {
  if (chosen.length === 0) return null;
  const markerChar = marker[0];
  for (let i = 0; i < chosen.length; i += 1) {
    if (chosen[i] !== markerChar) return null;
  }
  if (!hasMarkerLayer(op, chosen.length, marker.length)) return null;
  const layer = marker.length;
  const removed = chosen.length >= 2 * layer
    ? 2 * layer
    : Math.min(layer, chosen.length);
  const lead = Math.ceil(removed / 2);
  const trail = removed - lead;
  return chosen.slice(lead, chosen.length - trail);
}

function unwrapInlineSelection(text, start, end, op, marker) {
  if (start >= end) return null;
  const chosen = text.slice(start, end);
  if (chosen.includes('\n')) return null;

  const exactRun = allMarkerRunReplacement(chosen, op, marker);
  if (exactRun !== null) {
    return {
      start,
      end,
      replacement: exactRun,
      selectStart: start,
      selectEnd: start + exactRun.length,
    };
  }

  const leading = leadingMarkerRun(chosen, marker);
  const trailing = trailingMarkerRun(chosen, marker);
  if (leading >= marker.length && trailing >= marker.length
    && hasMarkerLayer(op, leading, marker.length)
    && hasMarkerLayer(op, trailing, marker.length)) {
    const inner = chosen.slice(marker.length, chosen.length - marker.length);
    return {
      start,
      end,
      replacement: inner,
      selectStart: start,
      selectEnd: start + inner.length,
    };
  }

  const left = markerRunEndingAt(text, start, marker);
  const right = markerRunStartingAt(text, end, marker);
  if (left >= marker.length && right >= marker.length
    && hasMarkerLayer(op, left, marker.length)
    && hasMarkerLayer(op, right, marker.length)) {
    const rangeStart = start - marker.length;
    const rangeEnd = end + marker.length;
    return {
      start: rangeStart,
      end: rangeEnd,
      replacement: chosen,
      selectStart: rangeStart,
      selectEnd: rangeStart + chosen.length,
    };
  }
  return null;
}

function applyInline(area, op, marker, placeholder, opts) {
  const text = area.value;
  const { start, end } = selectionIn(area);
  if (start === end) {
    const off = unwrapInlineRange(text, start, op, marker);
    if (off) {
      applyEdit(area, off.start, off.end, off.replacement, off.selectStart, off.selectEnd, opts);
      return;
    }
    const chunk = marker + placeholder + marker;
    applyEdit(
      area,
      start,
      end,
      chunk,
      start + marker.length,
      start + marker.length + placeholder.length,
      opts,
    );
    return;
  }

  const off = unwrapInlineSelection(text, start, end, op, marker);
  if (off) {
    applyEdit(area, off.start, off.end, off.replacement, off.selectStart, off.selectEnd, opts);
    return;
  }

  const chosen = text.slice(start, end);
  const chunk = marker + chosen + marker;
  applyEdit(area, start, end, chunk, start + marker.length, start + marker.length + chosen.length, opts);
}

function applyHeading(area, opts) {
  const text = area.value;
  const { start } = selectionIn(area);
  const [lineStart, lineEnd] = lineRange(text, start);
  const line = text.slice(lineStart, lineEnd);
  const match = line.match(HEADING);
  let replacement;
  let caret;
  if (!match) {
    replacement = '# ' + line;
    caret = 2;
  } else if (match[1].length < 6) {
    const hashes = '#'.repeat(match[1].length + 1);
    replacement = hashes + ' ' + match[2];
    caret = hashes.length + 1;
  } else {
    replacement = match[2];
    caret = 0;
  }
  applyEdit(area, lineStart, lineEnd, replacement, lineStart + caret, lineStart + caret, opts);
}

function applyLineMarker(area, marker, pattern, opts, numbered = false) {
  const text = area.value;
  const { start, end } = selectionIn(area);
  const [lineStart, lineEnd] = expandedLineRange(text, start, end);
  const lines = text.slice(lineStart, lineEnd).split('\n');
  const allFormatted = lines.every((line) => pattern.test(line));
  const replacement = allFormatted
    ? lines.map((line) => line.replace(pattern, ''))
    : lines.map((line, index) => (numbered ? `${index + 1}. ${line}` : marker + line));
  const textReplacement = replacement.join('\n');
  applyEdit(
    area,
    lineStart,
    lineEnd,
    textReplacement,
    lineStart,
    lineStart + textReplacement.length,
    opts,
  );
}

function linkRange(text, caret) {
  const pair = text.lastIndexOf('](', Math.max(0, caret - 1));
  if (pair < 0) return null;
  let depth = 0;
  let open = -1;
  for (let i = pair - 1; i >= 0; i -= 1) {
    if (text[i] === ']') depth += 1;
    else if (text[i] === '[') {
      if (depth === 0) {
        open = i;
        break;
      }
      depth -= 1;
    }
  }
  const close = text.indexOf(')', pair + 2);
  if (open < 0 || close < 0 || depth !== 0) return null;
  if (!(pair < caret && caret <= close)) return null;
  const inner = text.slice(open + 1, pair);
  if (inner.startsWith('[')) return null;
  return {
    start: open,
    end: close + 1,
    replacement: inner,
    selectStart: open,
    selectEnd: open + inner.length,
  };
}

function applyLink(area, opts) {
  const text = area.value;
  const { start, end } = selectionIn(area);
  if (start === end) {
    const off = linkRange(text, start);
    if (off) {
      applyEdit(area, off.start, off.end, off.replacement, off.selectStart, off.selectEnd, opts);
      return;
    }
    const chunk = '[link text](url)';
    applyEdit(area, start, end, chunk, start + 12, start + 15, opts);
    return;
  }

  const chosen = text.slice(start, end);
  if (URL.test(chosen)) {
    const chunk = `[link text](${chosen})`;
    applyEdit(area, start, end, chunk, start + 1, start + 10, opts);
  } else {
    const chunk = `[${chosen}](url)`;
    const urlStart = start + chosen.length + 3;
    applyEdit(area, start, end, chunk, urlStart, urlStart + 3, opts);
  }
}

function applyTable(area, opts) {
  const plan = blockInsertPlan(area, TABLE);
  const textStart = plan.start + plan.open.length;
  applyEdit(area, plan.start, plan.end, plan.chunk, textStart + 2, textStart + 3, opts);
}

function applyRule(area, opts) {
  const plan = blockInsertPlan(area, '---');
  applyEdit(area, plan.start, plan.end, plan.chunk, plan.caret, plan.caret, opts);
}

// Plain code fence. Caret inserts an empty fenced block (caret on the empty
// line, so typing goes inside); a selection is wrapped in a fence that keeps it
// selected; a selection inside a fence is refused silently (no-op).
function applyFence(area, opts) {
  const text = area.value;
  const { start, end } = selectionIn(area);
  if (start === end) {
    const plan = blockInsertPlan(area, FENCE_EMPTY_SKELETON);
    const caret = plan.start + plan.open.length + 4; // after '```', on the empty line
    applyEdit(area, plan.start, plan.end, plan.chunk, caret, caret, opts);
    return;
  }
  if (selectionInFence(text, start, end)) return;
  const chosen = text.slice(start, end);
  const marker = fenceMarkerFor(chosen);
  const block = `${marker}\n${chosen}\n${marker}`;
  const plan = blockInsertPlan(area, block, start, end);
  const innerStart = plan.start + plan.open.length + marker.length + 1;
  applyEdit(area, plan.start, plan.end, plan.chunk, innerStart, innerStart + chosen.length, opts);
}

// refdes row (slice 2, design §C). Every op runs through the same applyEdit
// pipeline as the core row; the skeletons place their `name` placeholder
// SELECTED (typing replaces it) and the figure/value skeletons leave the
// caret INSIDE the brackets.
function applySpan(area, opts) {
  const { start, end } = selectionIn(area);
  // SPAN_SKELETON is `name := 0 | V`: the name sits at offset 1, four chars.
  applyEdit(area, start, end, SPAN_SKELETON, start + 1, start + 5, opts);
}

function applyCalcFence(area, opts) {
  // Block insert: blank-line padded, and AFTER the enclosing fence when the
  // caret sits inside one (the §B fence rule) -- fences stay balanced.
  const plan = blockInsertPlan(area, FENCE_SKELETON);
  const textStart = plan.start + plan.open.length;
  const nameAt = textStart + '```calc\n'.length;
  applyEdit(area, plan.start, plan.end, plan.chunk, nameAt, nameAt + 'name'.length, opts);
}

function applyFigure(area, opts) {
  const { start, end } = selectionIn(area);
  const chosen = area.value.slice(start, end);
  const chunk = '[[fig:' + chosen + ']]';
  const idStart = start + '[[fig:'.length;
  applyEdit(area, start, end, chunk, idStart, idStart + chosen.length, opts);
}

function applyValue(area, opts) {
  const { start, end } = selectionIn(area);
  const chosen = area.value.slice(start, end);
  const chunk = '{{' + chosen + '}}';
  const nameStart = start + 2;
  applyEdit(area, start, end, chunk, nameStart, nameStart + chosen.length, opts);
}

function applyNavi(area, opts) {
  const { start, end } = selectionIn(area);
  const chosen = area.value.slice(start, end);
  // A Navi is a one-line HTML comment: `--` (hence `-->`) inside the text
  // and a newline inside the selection both make an unsafe marker. The
  // refusal is the bar's silent no-op (the run()/gate convention): the
  // text, the selection and the draft stay untouched.
  if (chosen.includes('--') || chosen.includes('\n')) return;
  if (start === end) {
    // NAVI_SKELETON is `<!--navi: text-->`: `text` sits at offset 10, four chars.
    applyEdit(area, start, end, NAVI_SKELETON, start + 10, start + 14, opts);
    return;
  }
  const chunk = '<!--navi: ' + chosen + '-->';
  const textStart = start + 10;
  applyEdit(area, start, end, chunk, textStart, textStart + chosen.length, opts);
}

export const REFDES_OPS = {
  figure: applyFigure,
  calc: applyCalcFence,
  span: applySpan,
  value: applyValue,
  navi: applyNavi,
};

// The `[[ID]]` reference picker (design §C/§H-5): a popover over ALL items
// with a type-ahead filter -- the links.js convention, now shared in
// pickers.js. It shows display ids (`row.id || row.handle`) and never the
// `@key` composite half (docs/design/keys.md: body refs are plain display
// ids). Picking inserts at the textarea's current selection: `[[ID]]` with
// a caret, `[[ID|sel]]` with a selection. Focus returns to the textarea on
// pick, on Escape, and on close.
function createReferencePicker({ getArea, isSaving, fallback, setExpanded }) {
  const popover = el('div', 'fmt-picker fmt-picker-reference');
  popover.hidden = true;
  popover.setAttribute('role', 'dialog');
  popover.setAttribute('aria-label', 'Insert a reference: pick an item');

  const filter = el('input', 'fmt-picker-filter');
  filter.type = 'search';
  filter.placeholder = 'filter items…';
  const list = el('div', 'fmt-picker-list');
  popover.appendChild(filter);
  popover.appendChild(list);

  let all = [];
  let total = null;
  let visible = [];
  let activeIndex = -1;

  function render() {
    list.textContent = '';
    visible = [];
    activeIndex = -1;
    const want = filter.value.trim().toLowerCase();
    for (const row of all) {
      if (want && !matchesFilter(row, want)) continue;
      const line = el('button', 'fmt-picker-row', rowLabel(row));
      line.type = 'button';
      line.addEventListener('mousedown', (event) => event.preventDefault());
      line.addEventListener('click', () => pick(row));
      list.appendChild(line);
      visible.push(line);
    }
    if (!visible.length) list.appendChild(el('p', 'muted', 'no items match'));
    // Count what is pickable against the full list (the links.js rule):
    // rows past the page are unreachable, and the filter cannot find them.
    if (total !== null && all.length < total) {
      list.appendChild(el('p', 'muted', `showing the first ${all.length} of ${total} items -- the filter searches only these`));
    }
  }

  function setActive(index) {
    if (activeIndex >= 0 && visible[activeIndex]) visible[activeIndex].className = 'fmt-picker-row';
    activeIndex = index;
    if (activeIndex >= 0 && visible[activeIndex]) visible[activeIndex].className = 'fmt-picker-row active';
  }

  function load() {
    all = [];
    total = null;
    visible = [];
    activeIndex = -1;
    list.textContent = '';
    list.appendChild(el('p', 'muted', 'loading items…'));
    candidatesFor(null)
      .then((found) => {
        all = found.items;
        total = found.total;
        render();
      })
      .catch((err) => {
        list.textContent = '';
        list.appendChild(el('p', 'banner bad', `items failed: ${err.message}`));
      });
  }

  function pick(row) {
    const area = getArea();
    if (!area || isSaving()) return;
    close();
    // The selection the author had when the picker opened is still the
    // textarea's selection (blur preserves it); read it fresh at pick time.
    const { start, end } = selectionIn(area);
    const chosen = area.value.slice(start, end);
    const id = displayId(row);
    const chunk = chosen ? `[[${id}|${chosen}]]` : `[[${id}]]`;
    const caret = start + chunk.length;
    applyEdit(area, start, end, chunk, caret, caret, { isSaving, fallback });
    area.focus();
  }

  function open() {
    if (!getArea()) return;
    popover.hidden = false;
    filter.value = '';
    load();
    filter.focus();
    setExpanded(true);
  }

  function close() {
    popover.hidden = true;
    setExpanded(false);
    const area = getArea();
    if (area) area.focus();
  }

  filter.addEventListener('input', () => render());
  popover.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      close();
    } else if (event.key === 'ArrowDown') {
      event.preventDefault();
      if (visible.length) setActive(Math.min(visible.length - 1, activeIndex + 1));
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      if (visible.length) setActive(Math.max(0, activeIndex - 1));
    } else if (event.key === 'Enter') {
      event.preventDefault();
      const target = visible[activeIndex >= 0 ? activeIndex : 0];
      if (target) target.click(); // Enter activates like a click on the row
      else close();
    }
  });

  return { node: popover, open, close };
}

const REFDES_BUTTONS = [
  ['reference', '[[ID]]', 'Reference: pick an item and insert [[ID]]'],
  ['figure', '[[fig:]]', 'Figure reference [[fig:]]'],
  ['calc', 'calc', 'Calc fence skeleton (fill the name and expression)'],
  ['span', ':=', 'Inline calc span skeleton (fill the name and result)'],
  ['value', '{{}}', 'Calc value {{name}}'],
  ['navi', 'Navi', 'Navi: insert a <!--navi: text--> marker'],
  ['image', 'Image', 'Open the images panel'],
  ['source', 'Source', 'Open the sources panel'],
];

export const OPS = {
  bold: (area, opts) => applyInline(area, 'bold', '**', 'bold text', opts),
  italic: (area, opts) => applyInline(area, 'italic', '*', 'italic text', opts),
  strike: (area, opts) => applyInline(area, 'strike', '~~', 'text', opts),
  code: (area, opts) => applyInline(area, 'code', '`', 'code', opts),
  fence: applyFence,
  heading: applyHeading,
  list: (area, opts) => applyLineMarker(area, '- ', /^\s*[-*+]\s+/, opts),
  numbered: (area, opts) => applyLineMarker(area, '1. ', /^\s*\d+\.\s+/, opts, true),
  quote: (area, opts) => applyLineMarker(area, '> ', /^\s*>\s?/, opts),
  link: applyLink,
  table: applyTable,
  hr: applyRule,
};

export const SHORTCUTS = [
  {
    op: 'bold',
    label: 'Bold',
    match: (event) => (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey
      && String(event.key).toLowerCase() === 'b',
  },
  {
    op: 'italic',
    label: 'Italic',
    match: (event) => (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey
      && String(event.key).toLowerCase() === 'i',
  },
  {
    op: 'link',
    label: 'Link',
    match: (event) => (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey
      && String(event.key).toLowerCase() === 'k',
  },
  {
    op: 'strike',
    label: 'Strikethrough',
    match: (event) => event.altKey && event.shiftKey && !event.ctrlKey && !event.metaKey
      && String(event.code) === 'Digit5',
  },
];

const BUTTONS = [
  ['bold', 'B', 'Bold'],
  ['italic', 'I', 'Italic'],
  ['strike', 'S', 'Strikethrough'],
  ['code', 'code', 'Code'],
  ['fence', '```', 'Code block'],
  ['heading', 'H', 'Heading'],
  ['list', '•', 'Bulleted list'],
  ['numbered', '1.', 'Numbered list'],
  ['quote', '❝', 'Block quote'],
  ['link', 'Link', 'Link'],
  ['table', 'Table', 'Table'],
  ['hr', 'HR', 'Horizontal rule'],
];

// The op -> icon map for the buttons that have a matching pixel icon (D13).
// The rest (reference, figure, span, value, navi) keep their text label.
const ICON_OPS = {
  bold: 'bold',
  italic: 'italic',
  strike: 'strike',
  code: 'code',
  fence: 'codeblock',
  heading: 'heading',
  list: 'bullets',
  numbered: 'numbered',
  quote: 'quote',
  link: 'link',
  table: 'table',
  hr: 'hr',
  calc: 'calc',
  image: 'image',
  source: 'source',
};

// An icon button shows the icon instead of its label but keeps its accessible
// name (aria-label) and gains a title tooltip, as D13 requires.
function makeButton(op, label, aria) {
  const cls = `fmt-btn fmt-${op}`;
  const svg = ICON_OPS[op] ? icon(ICON_OPS[op]) : null;
  if (!svg) return el('button', cls, label);
  const button = el('button', cls);
  button.appendChild(svg);
  button.setAttribute('title', aria);
  return button;
}

export function createFormatBar({ isSaving = () => false, focusPanel = null } = {}) {
  const node = el('div', 'format-bar');
  const core = el('div', 'fmt-core');
  node.appendChild(core);
  const note = el('p', 'format-bar-note warn', FALLBACK_NOTE);
  note.hidden = !readFallbackFlag();
  node.appendChild(note);

  let area = null;
  let boundArea = null;
  let boundHandler = null;

  function showFallbackNote() {
    note.hidden = false;
  }

  const reference = createReferencePicker({
    getArea: () => area,
    isSaving,
    fallback: showFallbackNote,
    setExpanded: (open) => {
      if (referenceButton) referenceButton.setAttribute('aria-expanded', open ? 'true' : 'false');
    },
  });

  function run(op) {
    if (!area || (isSaving && isSaving())) return;
    if (op === 'reference') {
      reference.open();
      return;
    }
    if (op === 'image' || op === 'source') {
      // Reuse the panels below the textarea (design §C: a second image/source
      // picker is a non-goal); these buttons focus/open, never mutate.
      if (focusPanel) focusPanel(op === 'image' ? 'images' : 'source');
      return;
    }
    const apply = REFDES_OPS[op] || OPS[op];
    apply(area, { isSaving, fallback: showFallbackNote });
  }

  for (const [op, label, aria] of BUTTONS) {
    const button = makeButton(op, label, aria);
    button.type = 'button';
    button.setAttribute('aria-label', aria);
    button.addEventListener('mousedown', (event) => event.preventDefault());
    button.addEventListener('click', () => run(op));
    core.appendChild(button);
  }

  // The refdes row sits in the same bar, visually separated (design §B).
  const refdes = el('div', 'fmt-refdes');
  node.appendChild(refdes);
  node.appendChild(reference.node);
  let referenceButton = null;
  for (const [op, label, aria] of REFDES_BUTTONS) {
    const button = makeButton(op, label, aria);
    button.type = 'button';
    button.setAttribute('aria-label', aria);
    if (op === 'reference') {
      button.setAttribute('aria-haspopup', 'dialog');
      button.setAttribute('aria-expanded', 'false');
      referenceButton = button;
    }
    button.addEventListener('mousedown', (event) => event.preventDefault());
    button.addEventListener('click', () => run(op));
    refdes.appendChild(button);
  }

  function detach() {
    if (boundArea && boundHandler) boundArea.removeEventListener('keydown', boundHandler);
    boundArea = null;
    boundHandler = null;
    if (!reference.node.hidden) reference.close();
  }

  const ctrl = {
    node,
    attach(areaNode) {
      const previous = areaNode._refdesFormatBarCtl;
      if (previous && previous !== ctrl) previous.detach();
      detach();
      area = areaNode;
      boundArea = areaNode;
      boundHandler = (event) => {
        if (isSaving && isSaving()) return;
        const shortcut = SHORTCUTS.find((entry) => entry.match(event));
        if (!shortcut) return;
        event.preventDefault();
        run(shortcut.op);
      };
      areaNode.addEventListener('keydown', boundHandler);
      areaNode._refdesFormatBarCtl = ctrl;
    },
    detach,
  };
  node._refdesFormatBar = ctrl;
  return ctrl;
}
