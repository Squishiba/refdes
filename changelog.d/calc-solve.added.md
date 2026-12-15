- **Solving for an unknown in a ```calc block.** A line can now ask for the
  value that makes an equation true instead of stating one:

  ````markdown
  ```calc
  Vin  = 0.8 V
  Rtop = 10 kohm
  Rbot = ? Vin * (1 + Rtop/Rbot) = 3.3 V over 1 kohm .. 1 Mohm
  ```
  ````

  The search is a bisection inside the written range (`..`, the ASCII spelling
  of `…`, the same symbol tolerance intervals print with), so the bracket is
  required and a range containing no crossing is an error naming both ends
  rather than a guess. The unknown takes the range's low unit, and the root is
  an ordinary calc value: the item's calc table, `{{Rbot}}`, cross-item
  references, the live editor's calc panel and the content hash all read it the
  way they read any assignment. Adding `near E24` or `near E96` to the line
  reports the two series values flanking the root and what the expression gives
  at each, labelling the one that does not undershoot the target with `prefer`;
  those are presentation on the row's note, never the stored value. See
  `docs/math.md`, "Solving for an unknown".
