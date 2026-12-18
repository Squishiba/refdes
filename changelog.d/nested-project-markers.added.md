- **Nested project markers are named, not silently obeyed.** A
  `refdes-project.yaml` ABOVE the project you are building (a `refdes init`
  run inside a project writes a blank stub, and every command from that
  directory then builds the stub — the real project goes invisible), and a
  `refdes-project.yaml` inside `items/` (the builder ignores it, which is
  invisible unless you list the directory), now surface as warnings on
  every command that loads the project. Deliberate nesting (a monorepo of
  projects) keeps working — the warning is information, never a block.
