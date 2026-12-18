- **The rendered site's 404 page explains itself.** A missing page now
  names the path it was asked for, and the one shape that produces pages
  nobody can find — a link pinning the target's surrogate key
  (`ID@key.html`, pre-0.9.0 sites) — is named as such, with a link to the
  page the link wanted and the rebuild that fixes the site. A stale page
  gets the same `refdes build` pointer. Traversal attempts and missing
  launch tokens keep the generic refusal: the description helps a reader
  following a real link, not a probe.
