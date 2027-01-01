---
name: session-end
description: "Alias only. Ending a session is agent-ops:session-update, steps 1 to 6. Run that command."
---

# Session End (joined to session-update)

Run `/agent-ops:session-update`, step 6 included. Then set `status: completed` in the file and take its line out of `$CURRENT_SESSION`.
