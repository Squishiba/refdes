- The editor's item list can now find items by id. The `q` search covers
  item ids as well as titles and tags (the same haystack `refdes ls`
  searches), and a dedicated `?number=` filter selects items by the
  trailing numeric entry number of their id — a single number (`7`,
  `007`), an inclusive range (`10-25`), or a comma-separated list of
  both (`3, 7, 10-15`). It combines with every other filter and
  cross-filters the sidebar facets and the group counts like them; a
  malformed value is a 400 naming the bad token, never an empty list.
