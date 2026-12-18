- **Id'd continuations' pages move to their id slug — redirected for one
  release.** An entry that was minted a display id now gets `<slug>.html`
  (e.g. `log-002.html`) where it used to live at `<key>.html` (e.g.
  `bk8059gzh97.html`). For this release only, every site build also writes
  the entry's old key-slug page as a redirect stub to the id page, so old
  links keep working. The stubs are manifest-tracked, so the next release
  retires them with no cleanup step — update permanent links (PR
  descriptions, external docs) to the id slug during this window.
  The dev server is unaffected: `/items/<key>` always resolves keys.
