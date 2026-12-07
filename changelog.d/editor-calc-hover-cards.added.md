- The browser editor's body now shows a hover card for a live-calc span after a
  quarter of a second: the calc's name and a status badge, the computed value in
  large type (`text says …` when the span is stale), the expression and its
  unit, and a **Fill** button exactly when the live-calc row has one. While the
  card is open the span and its result row are outlined together, and hovering
  a result row outlines it and its span together the other way (no card from
  the results side). The outline is keyed to the calc's id, so it survives a
  debounced recompute and a field edit without flickering; auto-fill and
  **Fill** rewrite the text, which clears it the same way typing does, and it
  clears when the hovered span is deleted or edited away. Cards and outlines
  close on scroll, **Escape**, typing, or leaving both span and card. The card
  omits `uses` / `used by`: the `/calc` response carries no dependency data.
