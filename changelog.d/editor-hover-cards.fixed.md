- The browser editor's styled source no longer paints `[[ID|x]y]]` or a
  bare/broken `@` as a reference when the server would reject it; only a
  composite `DISPLAY-ID@key` is kept as the deliberate extension.
- A forced id-set refetch that fails after a rebuild is retried on the next
  mount instead of the old set short-circuiting the retry.
