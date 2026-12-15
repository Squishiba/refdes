// Hover cards in the body (design docs/design/editor-compact-layout.md, D12,
// slice W8a): the card element, placement, the quarter-second delay and the
// close rules. The caller supplies `anchorAt` (what is under the pointer) and
// `render` (what the card says), so W8b's calc cards can reuse it unchanged.
import { el } from './dom.js';

const SHOW_MS = 250;
const HIDE_MS = 200;

export function createHoverCard({
  area, anchorAt, render, onShow, onHide, showDelay = SHOW_MS, hideDelay = HIDE_MS,
  placement = 'below', anchorPanel = null,
}) {
  const node = el('div', 'hovercard');
  node.hidden = true;
  if (typeof document !== 'undefined' && document.body && document.body.appendChild) {
    document.body.appendChild(node);
  }

  let last = null;    // the anchor last under the pointer (span identity)
  let current = null; // the anchor the visible card describes
  let pending = null;
  let showTimer = null;
  let hideTimer = null;
  let overCard = false;
  let frame = null;
  let point = null;

  const clearShow = () => {
    if (showTimer !== null) { clearTimeout(showTimer); showTimer = null; }
    pending = null;
  };
  const clearHide = () => {
    if (hideTimer !== null) { clearTimeout(hideTimer); hideTimer = null; }
  };

  function hide() {
    clearShow();
    clearHide();
    const anchor = current;
    current = null;
    node.hidden = true;
    node.textContent = '';
    if (anchor && onHide) onHide(anchor);
  }

  function scheduleHide() {
    clearHide();
    hideTimer = setTimeout(() => { hideTimer = null; if (!overCard) hide(); }, hideDelay);
  }

  function anchorRects(anchor) {
    if (anchor && anchor.getClientRects) {
      const rects = anchor.getClientRects();
      if (rects && rects.length) return rects;
    }
    if (anchor && anchor.getBoundingClientRect) {
      const rect = anchor.getBoundingClientRect();
      if (rect && (rect.width || rect.height || rect.left || rect.top || rect.right || rect.bottom)) {
        return [rect];
      }
    }
    return [];
  }

  function panelRect() {
    if (!anchorPanel) return null;
    const panel = typeof anchorPanel === 'function' ? anchorPanel() : anchorPanel;
    if (!panel) return null;
    if (typeof panel.getBoundingClientRect === 'function') return panel.getBoundingClientRect();
    if (panel.left !== undefined) return panel;
    return null;
  }

  function placeBelow(first, bottom, vw, vh, width, height) {
    let left = Math.min(first.left, vw - width - 8);
    if (left < 8) left = 8;
    let top = bottom.bottom + 6;
    if (top + height > vh - 8) top = first.top - height - 6;
    if (top < 8) top = 8;
    return { left, top };
  }

  // Fixed placement beside the span's own client rects: below it, flipped
  // above when the card would leave the viewport, and clamped horizontally.
  // `placement: 'left'` puts the card beside the anchor's left edge (or an
  // explicit panel's), falling back to the below/above rules when too narrow.
  function place(anchor) {
    const rects = anchorRects(anchor);
    const first = rects[0] || { top: 0, left: 0, bottom: 0 };
    const bottom = rects[rects.length - 1] || first;
    const vw = (typeof window !== 'undefined' && window.innerWidth) || 1024;
    const vh = (typeof window !== 'undefined' && window.innerHeight) || 768;
    const width = node.offsetWidth || 330;
    const height = node.offsetHeight || 0;
    let left;
    let top;
    if (placement === 'left') {
      const panel = panelRect();
      const panelEdge = panel && typeof panel.left === 'number'
        && (panel.right > panel.left || panel.bottom > panel.top || panel.width || panel.height)
        ? panel.left
        : null;
      const edge = panelEdge !== null ? panelEdge : first.left;
      const candidate = edge - width - 8;
      if (candidate >= 8) {
        left = candidate;
        top = Math.max(8, Math.min(first.top, vh - height - 8));
      } else {
        ({ left, top } = placeBelow(first, bottom, vw, vh, width, height));
      }
    } else {
      ({ left, top } = placeBelow(first, bottom, vw, vh, width, height));
    }
    node.style.left = `${left}px`;
    node.style.top = `${top}px`;
  }

  function refresh() {
    if (current && !node.hidden) place(current);
  }

  function show(anchor) {
    node.textContent = '';
    if (render(node, anchor) === false) {
      // No card for this anchor: report the anchor the attempt ended for (a
      // caller may have begun its highlight on hover) and drop any old card.
      const stale = current;
      current = null;
      node.hidden = true;
      node.textContent = '';
      if (stale && stale !== anchor && onHide) onHide(stale);
      if (onHide) onHide(anchor);
      return;
    }
    current = anchor;
    node.hidden = false;
    place(anchor);
    if (onShow) onShow(anchor);
  }

  function pump(x, y, event) {
    const anchor = anchorAt ? anchorAt(x, y, event) : null;
    if (anchor === last) return;
    last = anchor;
    clearShow();
    clearHide();
    if (!anchor) {
      // A miss (including the 6 px gap to the card) starts the grace timer;
      // entering the card or returning to the span cancels it, else it closes.
      if (current) scheduleHide();
      return;
    }
    if (anchor === current) return;
    if (current) hide(); // a different span replaces the card at once
    pending = anchor;
    showTimer = setTimeout(() => {
      showTimer = null;
      const target = pending;
      pending = null;
      if (target && last === target) show(target);
    }, showDelay);
  }

  function handleMove(event) {
    point = { x: event.clientX, y: event.clientY, event };
    if (typeof requestAnimationFrame === 'function') {
      if (frame === null) {
        frame = requestAnimationFrame(() => { frame = null; pump(point.x, point.y, point.event); });
      }
    } else {
      pump(point.x, point.y, point.event);
    }
  }

  // The textarea overlays the copy, so leaving a span is a hit-test miss, not a
  // mouseleave on the span. Leaving the textarea starts the same short timer as
  // a miss; entering the card cancels it, so a card can be read and clicked.
  const handleLeave = () => { clearShow(); last = null; if (current) scheduleHide(); };
  const handleEscape = (event) => { if (event && event.key === 'Escape') hide(); };
  const handleScroll = () => hide();
  const handleInput = () => hide();
  const handleCardEnter = () => { overCard = true; clearHide(); };
  const handleCardLeave = () => { overCard = false; scheduleHide(); };

  if (area && area.addEventListener) {
    area.addEventListener('mousemove', handleMove);
    area.addEventListener('mouseleave', handleLeave);
    area.addEventListener('input', handleInput);
    area.addEventListener('scroll', handleScroll);
  }
  node.addEventListener('mouseenter', handleCardEnter);
  node.addEventListener('mouseleave', handleCardLeave);
  if (typeof window !== 'undefined' && window.addEventListener) {
    window.addEventListener('keydown', handleEscape);
    window.addEventListener('scroll', handleScroll, true);
  }

  return {
    node,
    hide,
    refresh,
    reposition: refresh,
    destroy() {
      hide();
      last = null;
      if (area && area.removeEventListener) {
        area.removeEventListener('mousemove', handleMove);
        area.removeEventListener('mouseleave', handleLeave);
        area.removeEventListener('input', handleInput);
        area.removeEventListener('scroll', handleScroll);
      }
      node.removeEventListener('mouseenter', handleCardEnter);
      node.removeEventListener('mouseleave', handleCardLeave);
      if (typeof window !== 'undefined' && window.removeEventListener) {
        window.removeEventListener('keydown', handleEscape);
        window.removeEventListener('scroll', handleScroll, true);
      }
      if (frame !== null && typeof cancelAnimationFrame === 'function') {
        cancelAnimationFrame(frame);
        frame = null;
      }
      if (node.parentNode && node.parentNode.removeChild) node.parentNode.removeChild(node);
    },
  };
}
