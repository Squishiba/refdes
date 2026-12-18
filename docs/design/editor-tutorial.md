# Interactive editor tutorial (browser editor, 2026-12)

Status: **Decided — implementing tonight** (2026-12-18). Branches:
`feat/editor-tutorial` (engine: `tour.js`, `tour.css`, icons, wiring) and
`feat/tutorial-content` (content: `tutcontent.js`, `tour-content.css`).
Build order is the phases in §7.

## 1. Goal

Owner request (2026-12):

> an interactive tutorial of the editor; each object on screen gets a hovered
> explanation of what everything does, with animations and worked examples.
> As clear and intuitive as possible. Use the same bulky pixel stylization
> the icons already use.

One overlay, three things: a **guided tour** (a spotlit walk over the live
editor), **hover-help mode** (Shift+H: hover any labeled surface, get its
explanation where it sits), and **worked examples** (steps carry a real
snippet — a `calc` fence, a link line — applicable to the live editor with
one click). Success: a first-timer finishes a 3-step tour unaided, and
hover-help answers "what is this?" for every §2 surface.

## 2. Surface inventory

Every entry is a live module in `src/refdes/serve/static/` (verified
against the listing); the §7 phase 2 content pass covers all of them.

| Surface | Module (entry point) |
| --- | --- |
| App shell: topbar, routes `#/items`, `#/new`, banner | `app.js` (route table app.js:26-40; sole module entry, index.html:20) |
| Filters / scope sidebar | `filters.js` (`renderSidebar` filters.js:409, `renderScope` :213) |
| Item list, recents, draft markers | `list.js` (`renderList` list.js:154, `loadRecent` :57) |
| Item view (header, body textarea, detail pane) | `item.js` (`renderItem`, mounted app.js:9) |
| Format bar (ops + shortcut keys) | `formatbar.js` (`createFormatBar` formatbar.js:847, `SHORTCUTS` :773) |
| Live-calc panel | `live-calc.js` (`createLiveCalc`, mounted by `editor.js`) |
| Side panel (links/checks/coverage/preview tabs, rail) | `sidepanel.js` (`createSidePanel` sidepanel.js:111, tabs :22) |
| Links editor | `links.js` (`createLinksSection` links.js:378) |
| Image picker | `images.js` (`createImagePicker` images.js:61) |
| Source picker | `sourcepicker.js` (`createSourcePicker` sourcepicker.js:14) |
| Save bar | `editor.js:112` (`el('div', 'edit-bar savebar')`), styled itemheader.css:42 |
| Conflict screen (keep-mine / keep-theirs) | `editor.js:404` (`showConflict`) |
| Create form | `create.js` (`createForm` create.js:23) |
| Review panel | `review.js` (`createReviewPanel` review.js:25) |
| Navis toggle + panel | `navis-panel.js`, `navis-preview.js` |
| Boards management | not merged; PR **#529** (`feat/boards-ui`, OPEN). See §9 Q1 |

## 3. Architecture

Four new files, no module rewrite. Engine: `tour.js` + `tour.css`; content:
`tutcontent.js` + `tour-content.css` (so the content branch touches no
engine file).

**Content contract** (`tutcontent.js`) — frozen data only; the engine is
content-agnostic and testable without it:

```js
export const HELP_TEXTS = Object.freeze({          // keyed by surface id (§2)
  filters: Object.freeze({
    title: 'Filters',                              // popover heading
    text: 'Narrow the list by type, board, tag, …',  // 1–3 sentences
    target: '#sidebar',                            // live-DOM selector
    example: null,                                 // or {snippet, apply}
  }), /* …one entry per surface */ });
export const TOUR_STEPS = Object.freeze([          // ordered, each frozen
  Object.freeze({
    id: 'tour-filters',                            // unique
    surface: 'filters',                            // → HELP_TEXTS key
    placement: 'right',                            // popover side of ring
    require: null,                                 // or () => bool (§9 Q1)
    before: null,                                  // optional () => event
  }),
]);
```

A step resolves `HELP_TEXTS[step.surface].target` against the **live DOM
at show-time** (no cached nodes); an unresolved target skips the step.
`example.apply` receives the current view's body textarea and writes via
`applyEdit` (formatbar.js:94) so `drafts.js` stays authoritative.

**Engine** (`tour.js`) exports `createTour({ helpTexts, steps })` and
`mountTour()` (called once from `app.js` after the first `renderRoute`);
returns `{ start, stop, toggleHoverHelp, chip }`:

- **overlay**: fixed full-viewport scrim at **z-index 40** (§5), built
  once, `hidden` when idle — self-clearing, never part of pane teardown;
- **spotlight ring**: pixel-cornered 2 px frame (solid `box-shadow`
  accent blocks, no rounded corners) on the target's `getBoundingClientRect()`;
- **popover**: `role="dialog"` + `aria-label` (§6), `icon('tour')` header,
  text via `el()`/`textContent`, example block with **Apply**, Back / Next
  / Finish, Skip;
- **hover-help mode** (Shift+H): a `data-tour-id` marking pass tags §2
  surfaces once per render (MutationObserver on the panes); hovering one
  shows a compact card styled from `hovercard.css` at **z-index 38**
  (above hovercard 30, under tour 40); Shift+H again / Escape / `stop()`
  removes listeners and card;
- **persistence**: `localStorage['refdes.editor.tour']` =
  `{done: 0|1, hover: 0|1, step: N}` via `browserStorage()` (storage.js:5
  — null ⇒ chip always shows, tour starts at 0, nothing throws); key
  style matches `refdes.editor.font` (fontsetting.js:11),
  `refdes.editor.filtersopen` (filters.js:284), not the unprefixed
  `refdes.sidepanel.tab` (sidepanel.js:20);
- **entry points**: an `icon('tour')` "Take the tour" chip in the topbar
  (index.html:23-31) shown when `done` is unset; hover-help is advertised
  in the tour's last step and the chip's title.

**Why an overlay and never a route:** the tour spotlights the *real* UI,
so it must not navigate away from it. The detail-pane clear accounting is
pinned: `tests/test_serve_static.py:711-747` asserts every
`container.textContent = ''` path has a matching `destroyLiveCalc` and
counts them exactly; a tour mounted *into* a pane (or a hash route that
re-rendered it) would add clear/destroy pairs to `item.js`/`app.js` and
break those pins. A self-clearing overlay keeps those clears untouched —
the only `app.js` change is importing + calling `mountTour()`, and
`index.html` gains two stylesheet links (index.html:8-19, 20).

## 4. The pixel language

- Grid format (icons.js:3-5): each glyph is a **12×12** grid of `.`/`#`/`o`
  at 2 px per cell in a 24×24 viewBox; `#` is ink (`currentColor`), `o`
  the accent (`var(--accent)`); `.ico` is 24 px, `shape-rendering:
  crispEdges` (icons.css:5-11; the 2×2-rect build: test_editor_pixel_icons.py:486-499).
- The **registry / design-source / test triangle**: registry
  `src/refdes/serve/static/icons.js` (`ICONS` frozen, icons.js:52), grids
  copied **verbatim** from canonical
  `docs/design/editor-compact-layout/icons.js` (icons.js:5-6), and
  `tests/test_editor_pixel_icons.py:459-501` asserting names, frozen-ness,
  12×12-ness and **zero drift** from the design file. The new glyphs —
  **`tour`** (a signpost) and **`help`** (a pixel `?`), neither existing
  today (`RAW` block, icons.js:16-50) — are drawn in the design file
  first, copied verbatim into the registry, added to
  `EXPECTED_ICON_NAMES` (test_editor_pixel_icons.py:442) and the design
  `keys` assertion (:471).
- **Animation**: the editor has **zero `@keyframes` today** (verified:
  `grep -rn "@keyframes" src/refdes/serve/static/` → no matches). The tour
  is the first, so it sets the rule: every animation ships with a
  `prefers-reduced-motion: reduce` override that removes it. Vocabulary:
  ring "stamps in" (one 120 ms pixel-quantized step, no sub-pixel easing),
  popover slides by whole pixels, `help` blinks its accent row once.
- **Palette**: only the `style.css:1` tokens (`--fg --muted --line --bg
  --accent --warn --bad --ok`); the scrim is solid `--fg` at
  `opacity: .45` — hard edges, solid fills, no gradients, no blur.

## 5. Constraints inherited

- **CSP**: editor pages send `EDITOR_CSP` (security.py:71-81),
  `script-src 'self'` — no inline script/handler, no `javascript:`. The
  lint `test_no_inline_handlers_or_dynamic_code_in_served_js`
  (test_serve_static.py:82-88; `INLINE_HANDLER = /\son[a-z]+\s*[:=]/` at
  :21, plus eval/`new Function`) is **auto-parametrized over every served
  `.js`** (`js_files()`, test_serve_static.py:28) — new modules are
  covered the moment they exist; `addEventListener` only.
- **DOM**: `el()` (dom.js:6) + `textContent` only, never `innerHTML`
  (dom.js:1-5); SVG via `createElementNS` like icons.js.
- **Storage**: `browserStorage()` (storage.js:5) is the only localStorage
  access; it returns `null` in locked-down browsers, so persistence is
  best-effort, never a precondition.
- **Network**: the tour makes **zero requests**; editor modules talk to
  Python only via `api.js:1-2` (`taskpane-save.js:116` is the task pane).
- **Z-order budget** (verified in css): popups 3-9, navis 11-12, savebar
  5, side panel 6, hovercard **30** (hovercard.css:4), save toast
  `2147483647` (bar.css:3). The tour takes **40**, hover-help card **38** —
  above the hovercard: hovering link chips is where users ask about things.
- **Preview iframe untouched**: the Preview tab lazy-loads its iframe
  (pinned: test_editor_side_panel.py:1169, :1180). The tour **never opens
  the Preview tab, never writes `refdes.sidepanel.tab`** (sidepanel.js:20).

## 6. Accessibility

Copy the editor's existing patterns (verified in-tree):

- live regions: `role="status"` (navis-panel.js:390, navis-preview.js:82,
  taskpane-ticks.js:159; shell banner index.html:32) — the step counter
  ("Step 2 of 9") announces through one;
- modal: `role="dialog"` + `aria-label` + Escape (fontsetting.js:109-115,
  181; formatbar.js:633, 728); toggles carry `aria-haspopup="dialog"` +
  `aria-expanded` (formatbar.js:907-908; filters.js:327, sidepanel.js:190).

Keyboard map: **Enter** = Next (Finish on last step), **←/→** = Back/Next,
**Escape** = quit (no partial persist; `done` unchanged), **Shift+H** =
toggle hover-help — safe: the only shift binding today is `Alt+Shift+5`,
no `h` binding anywhere (formatbar.js:773-795, verified).

Focus: on open move focus into the popover (Next button); on close return
it to the opener (chip) — `item.js` carries the `captureFocus`/`restoreFocus`
convention (pinned test_serve_static.py:334, 741). The ring is
`aria-hidden` decoration; the hover card is not focusable (hover
affordance); the chip is the keyboard entry point.

## 7. Phases

1. **Engine** (`feat/editor-tutorial`): `tour.js`, `tour.css`, `tour` +
   `help` glyphs through the §4 triangle, `index.html` links, `app.js`
   mount, persistence, **3 sample steps** (filters, format bar, save bar).
2. **Content pass** (`feat/tutorial-content`): HELP_TEXTS + steps for
   every §2 surface; worked examples for format bar, live-calc, links,
   source picker; content review.
3. **Polish + parities**: reduced-motion pass, class-parity test green,
   copy edit, chip discoverability.
4. **Release-gate simulation**: full user-simulation run of the tour
   against a checked-in example project on a scratch copy, saving nothing
   (docs/design/browser-editor.md:266's tour posture); findings filed.

## 8. Test plan (no browser; repo conventions)

- **Node harness**: new `tests/test_editor_tour.py` runs the real
  `tutcontent.js` + `tour.js` under node with a DOM stub — the pattern of
  `_run_harness()` (test_editor_pixel_icons.py:427, harness from :40) and
  the format-bar harness (test_editor_format_bar.py:1678). Asserts: unique
  step ids; every step's `surface` has a HELP_TEXTS entry with
  `title`/`text`/`target`; data frozen; unresolved target ⇒ skip;
  persistence round-trips, a throwing storage degrades to no-persistence.
- **Content validation**: every §2 surface id has a HELP_TEXTS entry; each
  `example.snippet` is non-empty and contains its op's skeleton
  (formatbar.js:31-42).
- **Pane-clear untouched**: run the existing pins
  `test_serve_static.py:711-747` unchanged (the overlay-not-route gate).
- **Icon registry triangle**: new glyphs pass
  `test_editor_pixel_icons.py:459-501` once `EXPECTED_ICON_NAMES` grows.
- **Class parity**: every tour.css class is one tour.js builds (mirror of
  the existing css/js parity tests).
- **CSP lint**: needs no new code — the `js_files()` parametrize
  (test_serve_static.py:28, 82) picks up the new modules; `ruff check .`
  is not a valid gate (AGENTS.md).

## 9. Open questions

1. **Boards steps and #529.** #529 (`feat/boards-ui`) is OPEN; its surface
   has no stable selectors. Proposal: ship the boards step behind
   `require: () => !!document.querySelector('.boards-editor')` (inert
   until merged, else land the step after #529 merges).
2. **Tour auto-open for brand-new projects.** Detect "empty" as
   `payload.items.length === 0` (list.js:175) on first visit
   (`refdes.editor.tour` unset): auto-open step 1, or show the chip
   prominently and leave first-click to the user? Auto-open risks feeling
   hijacky on a demo project.
3. **Language.** English-only, matching `index.html:2`
   (`<html lang="en">`) and every existing UI string; confirm no
   translation budget now (if i18n ever lands, HELP_TEXTS values become
   keyed maps — the §3 shape is the v1 contract).
