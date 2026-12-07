- The browser editor's link popup now scrolls: with many matches it is capped
  and scrolls inside its own box (arrow-key selection scrolls the chosen row
  into view) instead of growing off the bottom of a short window.
- Opening a link popup, searching, then navigating to another item and back no
  longer reopens the popup with the old search: the popup state is kept only
  across a same-item refresh, not across item navigation.
- The incoming-links title fetch now runs only when the Links tab is shown, and
  its result is reused across items in the same revision, so opening items that
  never show the Links tab no longer fetches the whole item list each time.
