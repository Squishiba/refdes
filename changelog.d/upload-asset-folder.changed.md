### Changed
- Image uploads from the browser editor are filed into an `assets/`
  subfolder of the item's own directory (created on first upload) instead
  of landing beside every item's markdown file, so the folder you browse
  and review stays clean. The inserted reference (`assets/<name>`) is
  updated automatically. An explicit destination directory behaves as
  before: it must already exist. Existing uploads are left where they are.
