- **The rendered site's 404 page explains itself.** A missing page now
  names the path it was asked for, and the one page shape that produces
  links nobody can follow — a link pinning the target's surrogate key
  (`ID@key.html`: written by pre-0.9.0 sites, and by current builds when
  the link's key no longer resolves to an item) — is named as such. The
  page links the target's page when it exists; only when it does not
  does it say the key is not in the project, matching the builder's own
  diagnostic (the loss is the key, never the label, whose display half
  may be stale). A stale site gets the `refdes build` pointer; an asset
  name with a plain `@` (`logo@2x.png`) gets the plain page, not the
  lecture. Traversal attempts and missing launch tokens keep the generic
  refusal: the description helps a reader following a real link, not a
  probe.
