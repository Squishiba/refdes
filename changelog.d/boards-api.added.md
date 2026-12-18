# Boards API fragment

`refdes serve` gained `GET/POST /api/boards`: the editor can now read the
board registry and manage it — add a board, remove one (with a `not_empty`
409 naming the item count, and a `force` that drops only the config entry),
reorder the registry, and rename one (name and/or `path:`). A rename rewrites
every `board:` pin that names the board (block-style item pins, `defaults:`
pins in flow style, Markdown front matter), renames the board's seal file,
and — for an explicit repath only — moves the board's folder under `items/`,
refusing `folder_exists` when the target directory is already there. Config
edits keep comments and formatting outside the `boards:` block, go through
the editor's write journal, and honour `--no-write`, the launch token, and
the Origin check.
