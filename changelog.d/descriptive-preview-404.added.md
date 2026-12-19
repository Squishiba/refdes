- **The rendered site's 404 page explains itself.** A missing page now
  names the path it was asked for, and the one page shape that produces
  links nobody can follow — a link pinning the target's surrogate key
  (`ID@key.html`: written by pre-0.9.0 sites, and by current builds when
  the link's target item is missing) — is named as such, with a link to
  the page the link wanted when it exists, the rebuild that fixes a stale
  site, and the target-missing cause when a rebuild cannot. Asset names
  with a plain `@` (`logo@2x.png`) get the plain page, not the lecture.
  Traversal attempts and missing launch tokens keep the generic refusal:
  the description helps a reader following a real link, not a probe.
