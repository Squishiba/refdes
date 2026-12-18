### Fixed
- The VS Code "Open in editor" CodeLens no longer does nothing when the
  editor server cannot start. The click now says why (no project root, a
  server that failed to boot earlier in the background) and offers
  **Retry** / **Show server log** in the same message, so a sticky failed
  boot cannot silently swallow every later click.
