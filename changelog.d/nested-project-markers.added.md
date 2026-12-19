- **Nested project markers are named, not silently obeyed.** A
  `refdes-project.yaml` ABOVE the project you are building (a `refdes init`
  run inside a project writes a blank stub, and every command from that
  directory then builds the stub — the real project goes invisible) now
  surfaces as a warning naming both files; deliberate nesting (a monorepo
  of projects) keeps working — the warning is information, never a block.
  A `refdes-project.yaml` inside `items/` is never legitimate and still
  blocks the build, with an error naming the cause (a stray init in a
  subdirectory) where it used to fail as a cryptic parse error.
