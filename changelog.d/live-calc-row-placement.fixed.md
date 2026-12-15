Fixed: the live calc column's rows are placed level with the lines of a
fence anywhere in the body, not only in the first screenful. The 0.7.2
refactor mirrored only the fenced lines for placement, so in any body
taller than the visible box the whole row stack rendered off-screen
(the summary counted the results; the rows were invisible).
