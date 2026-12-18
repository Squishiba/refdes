### Fixed
- The design-log timeline's "amends"/"addresses" links to key-pinned
  targets (`ID@key`, the form a writable load writes into link text)
  addressed `id@key.html`, which is a 404; the address, link text, and
  `data-ref` now carry the target's display id, like every other link
  surface (issue #532). A malformed key-pinned `checks: against:` row
  likewise showed the raw composite; it now shows the display half.
