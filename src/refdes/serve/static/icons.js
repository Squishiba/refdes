// The editor's 1-bit pixel icon set (design D13, docs/design/editor-compact-layout.md).
//
// Each grid is 12x12, drawn at 2 px per cell so it fills a 24x24 viewBox:
// '#' is ink (currentColor) and 'o' is the accent (var(--accent)). The grids
// are copied VERBATIM from docs/design/editor-compact-layout/icons.js, the
// canonical set agreed in the mockup -- do not redraw them here. Centring is
// done at build time (trim the bounding box, then floor the offsets) so the
// source grids stay exactly as the design has them.
//
// The DOM is built with createElementNS/textContent, never innerHTML (the same
// discipline as every other served module: the static modules render text that
// came from project files).

const SVG_NS = 'http://www.w3.org/2000/svg';

const RAW = {
  bold: ['............', '.#######....', '.##...###...', '.##....##...', '.##...###...', '.#######....', '.##....###..', '.##.....##..', '.##....###..', '.########...', '............', '............'],
  italic: ['............', '....######..', '......##....', '......##....', '.....##.....', '.....##.....', '....##......', '....##......', '...##.......', '.######.....', '............', '............'],
  strike: ['............', '...######...', '..##....##..', '..##........', '...#####....', 'oooooooooooo', '........##..', '..##....##..', '...######...', '............', '............', '............'],
  code: ['............', '............', '...#....#...', '..##....##..', '.##......##.', '##........##', '.##......##.', '..##....##..', '...#....#...', '............', '............', '............'],
  codeblock: ['............', '..##....##..', '.#........#.', '.#.ooo..o.#.', '.#.o.o.oo.#.', '#..o.o..o..#', '#..o.o..o..#', '.#.o.o..o.#.', '.#.ooo..o.#.', '.#........#.', '..##....##..', '............'],
  heading: ['............', '##..##......', '##..##......', '##..##......', '######...o..', '######..oo..', '##..##...o..', '##..##...o..', '##..##...o..', '##..##..ooo.', '............', '............'],
  bullets: ['............', '##..########', '##..........', '............', '............', '##..########', '##..........', '............', '............', '##..########', '##..........', '............'],
  numbered: ['.#..........', '##..........', '.#..########', '.#..........', '###.........', '............', '##..........', '..#.........', '.#..########', '#...........', '###.........', '............'],
  quote: ['............', '............', '.####..####.', '.####..####.', '.####..####.', '...##....##.', '..##....##..', '.##....##...', '............', '............', '............', '............'],
  link: ['............', '............', '............', '.####..####.', '#....##....#', '#...#oo#...#', '#...#oo#...#', '#....##....#', '.####..####.', '............', '............', '............'],
  table: ['############', '############', '#....#.....#', '#....#.....#', '############', '#....#ooooo#', '#....#ooooo#', '############', '#....#.....#', '#....#.....#', '############', '............'],
  hr: ['##########..', '............', '#######.....', '............', '............', 'ooo.ooo.ooo.', 'ooo.ooo.ooo.', '............', '............', '##########..', '............', '######......'],
  image: ['############', '#..........#', '#.......oo.#', '#.......oo.#', '#...#......#', '#..###..#..#', '#.#####.####', '############', '............', '............', '............', '............'],
  source: ['............', '###......###', '#..##..##..#', '#....##....#', '#.##.##.##.#', '#....##....#', '#.##.##.##.#', '#....##....#', '####.##.####', '....####....', '............', '............'],
  calc: ['.##########.', '.#........#.', '.#.oooooo.#.', '.#.oooooo.#.', '.#........#.', '.#.##..##.#.', '.#........#.', '.#.##..##.#.', '.#........#.', '.#.##..##.#.', '.#........#.', '.##########.'],
  links: ['.........###', '.........#.#', '........####', '......##....', '....##......', 'ooo#........', 'ooo.........', 'ooo#........', '....##......', '......##.###', '........##.#', '.........###'],
  navis: ['..........##', '........###.', '......##.##.', '....##..##..', '..##..#oo#..', '##...#oo#...', '..###oo#....', '....#oo#....', '.....##.....', '.....##.....', '.....#......', '............'],
  filter: ['............', '############', '.##########.', '..########..', '...######...', '....####....', '.....##.....', '.....##.....', '.....##.....', '.....oo.....', '.....oo.....', '............'],
  collapse: ['############', '#.......#oo#', '#...#...#oo#', '#....#..#oo#', '#.....#.#oo#', '#....#..#oo#', '#...#...#oo#', '#.......#oo#', '############', '............', '............', '............'],
  save: ['##########..', '#..###..#.#.', '#..###..#..#', '#..######..#', '#..........#', '#..........#', '#.########.#', '#.#......#.#', '#.#.oooo.#.#', '#.#......#.#', '#.#......#.#', '############'],
  discard: ['............', '...#........', '..##........', '.#########..', '..##......#.', '...#.......#', '...........#', '..........#.', '....######..', '............', '............', '............'],
  search: ['..####......', '.#....#.....', '#......#....', '#..oo..#....', '#..oo..#....', '#......#....', '.#....##....', '..####.##...', '.......###..', '........###.', '.........###', '..........##'],
  checks: ['............', '..........##', '.........##.', '........##..', '##.....##...', '.##...##....', '..##.##.....', '...###......', '....#.......', '............', '............', '............'],
  coverage: ['............', '............', '############', '#oooooo....#', '#oooooo....#', '#oooooo....#', '############', '............', '#.#.#.#.#.#.', '............', '............', '............'],
  preview: ['............', '....####....', '..##....##..', '.#...##...#.', '#...#oo#...#', '#...#oo#...#', '.#...##...#.', '..##....##..', '....####....', '............', '............', '............'],
  expand: ['############', '#.......#oo#', '#.....#.#oo#', '#....#..#oo#', '#...#...#oo#', '#....#..#oo#', '#.....#.#oo#', '#.......#oo#', '############', '............', '............', '............'],
  add: ['............', '.....##.....', '.....##.....', '.....##.....', '.....##.....', '############', '############', '.....##.....', '.....##.....', '.....##.....', '.....##.....', '............'],
};

export const ICONS = Object.freeze(
  Object.fromEntries(
    Object.entries(RAW).map(([name, grid]) => [name, Object.freeze(grid.slice())]),
  ),
);

// Trim the bounding box of the lit cells, then centre it in `size` with a
// floor offset -- the design's _center(grid, 12), kept binary-identical in
// behaviour so the mockup and the editor draw the same pixels.
export function center(grid, size = 12) {
  const rows = grid.map((row) => row.padEnd(size, '.').slice(0, size));
  let top = size;
  let bottom = -1;
  let left = size;
  let right = -1;
  rows.forEach((row, y) => [...row].forEach((cell, x) => {
    if (cell !== '.') {
      top = Math.min(top, y);
      bottom = Math.max(bottom, y);
      left = Math.min(left, x);
      right = Math.max(right, x);
    }
  }));
  if (bottom < 0) return rows;
  const dy = Math.floor((size - (bottom - top + 1)) / 2) - top;
  const dx = Math.floor((size - (right - left + 1)) / 2) - left;
  const out = Array.from({ length: size }, () => Array(size).fill('.'));
  rows.forEach((row, y) => [...row].forEach((cell, x) => {
    if (cell !== '.') out[y + dy][x + dx] = cell;
  }));
  return out.map((row) => row.join(''));
}

// A test DOM (the node harnesses) may not implement namespaces; the browser
// always does. Prefer createElementNS so the real editor builds a proper SVG
// tree, and fall back only when the stub has no createElementNS at all.
function svgNode(tag) {
  if (typeof document.createElementNS === 'function') {
    return document.createElementNS(SVG_NS, tag);
  }
  return document.createElement(tag);
}

// icon(name) -> an <svg class="ico"> with one 2x2 <rect> per lit pixel, or
// null for an unknown name (callers then keep their text label).
export function icon(name) {
  const grid = ICONS[name];
  if (!grid) return null;
  const svg = svgNode('svg');
  svg.setAttribute('class', 'ico');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('width', '24');
  svg.setAttribute('height', '24');
  svg.setAttribute('shape-rendering', 'crispEdges');
  svg.setAttribute('aria-hidden', 'true');
  center(grid).forEach((row, y) => {
    [...row].forEach((cell, x) => {
      if (cell === '.') return;
      const rect = svgNode('rect');
      rect.setAttribute('x', String(x * 2));
      rect.setAttribute('y', String(y * 2));
      rect.setAttribute('width', '2');
      rect.setAttribute('height', '2');
      rect.setAttribute('fill', cell === '#' ? 'currentColor' : 'var(--accent)');
      svg.appendChild(rect);
    });
  });
  return svg;
}
