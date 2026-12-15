- New optional LLM review workflow: `refdes review template` prints a prompt
  and YAML skeleton an LLM answers with (optionally scoped with `--board` /
  `--workspace`, `--json` for tooling), and `refdes review import
  <file|->` turns the model's YAML reply into a `log` entry with one task per
  finding — severity/location/note ride along as task-row keys, tags land in
  the `tags` field when the type declares one and are folded into the body
  when it does not. `refdes review import --dry-run` shows the planned id,
  destination and tasks without touching the disk; a bad review exits
  non-zero and prints every validation error.
