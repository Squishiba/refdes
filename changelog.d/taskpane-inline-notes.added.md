- The Tasks pane's Save can now answer a task, not just tick it: a tick
  whose second element is a mapping (`[task id, {state, note}]` or a
  note-only `[task id, {note}]`) writes that task row's `note:` on the
  continuation entry. A note that trims to empty removes the row's note;
  a non-string note is refused, and untouched rows carry every field they
  had (`severity`, `location`, `note` alike) into the continuation
  verbatim. The route's pair shape is unchanged.
- The interactive preview Tasks pane grows a per-row inline Note field
  (a `Note` toggle opening a one-line input, prefilled from the row's
  `data-refdes-task-note`): a drafted note rides the tab's draft like a
  tick does, counts toward the unsaved count, Discard and Save, and
  travels in the same Save request. A note-only draft saves on its own;
  a conflict's Keep mine restamps the drafted note with its row.
