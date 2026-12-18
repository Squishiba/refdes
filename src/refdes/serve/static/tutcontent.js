// Tutorial content: the registry of hover-help entries and tour steps that
// tour.js walks. The engine reads exactly these two arrays (the contract,
// fixed here):
//
//   HELP_TEXTS:  [{ sel, title, text }]
//     sel: a CSS selector for a live editor element.
//   TOUR_STEPS:  [{ id, sel, title, text, nav?, demo? }]
//     id:    unique string, stable across edits.
//     sel:   CSS selector for a live editor element; a missing target skips
//            the step (the engine records the id as skipped).
//     nav:   a hash to set before highlighting (e.g. "#/new"); the engine
//            awaits hashchange + one frame, then queries sel.
//     demo:  (host, ctx) => cleanupFn. host is a detached div the engine
//            mounts into the popover for a worked example; ctx is the exact
//            object { api, el, icons, storage }. The engine calls cleanupFn
//            on step change and on exit.
//
// The three entries below are real (their selectors exist in index.html) so
// the engine is testable end to end; the content branch's full file
// supersedes this skeleton at merge.

export const HELP_TEXTS = [
  {
    sel: '#rail-toggle',
    title: 'The item rail',
    text: 'Collapse or expand the left column (filters and the item list) with this button. The browser remembers your choice.',
  },
  {
    sel: '#list',
    title: 'The item list',
    text: 'Every item the current filters match. Click one to open it; the scope row above counts what each group holds.',
  },
  {
    sel: '#detail',
    title: 'The item view',
    text: 'The opened item: its fields, body editor, links and checks. Edits are kept as a draft as you type.',
  },
];

export const TOUR_STEPS = [
  {
    id: 'welcome',
    sel: '.topbar',
    title: 'Welcome to the refdes editor',
    text: 'This bar is the whole shell: the project title, the Items / New item / Rendered site links, and the Tour button you pressed to get here.',
  },
  {
    id: 'new-form',
    nav: '#/new',
    sel: '#detail',
    title: 'Creating an item',
    text: 'The New item route opens the create form here: choose a type, a board and a workspace, fill the fields, and Save appends the item to its file.',
  },
  {
    id: 'list-tour',
    sel: '#list',
    title: 'A worked example',
    text: 'The list answers to the filter query in the URL, so the view you are looking at is a link you can send to a teammate.',
    demo: (host, ctx) => {
      host.appendChild(ctx.el('p', 'tour-demo-note', 'Example: #/items?type=log lists every log entry.'));
      return () => {
        host.textContent = '';
      };
    },
  },
];
