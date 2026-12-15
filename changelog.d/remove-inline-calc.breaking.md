- **Breaking:** the inline calc span — a single-backtick code span of the
  form `name := expr [| unit] = result` whose stored result the build
  verified — is removed. A code span containing `:=` is ordinary code again.
  The release-gate rule `release_gate.inline_calc_results`, the editor's
  `:=` format-bar button, and the Live Calc column's **Fill**/**auto-fill**
  go with it. Write the calculation in a ```` ```calc ```` block and put the
  value in the sentence with `{{name}}` interpolation (docs/math.md).
- The browser editor's Live Calc column now evaluates the draft's
  ```` ```calc ```` blocks live, Calcpad-style, beside the text: each
  `name = computed` row sits level with its equation line, and the column
  wraps cleanly when the editor is resized narrower (fixing the clipped
  text and header).
