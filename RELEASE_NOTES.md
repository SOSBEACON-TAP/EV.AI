EV AI 1.0.59 (build 98)

FIXED
- Switching to Jarvis no longer fails with "no attribute set_mode_tools" (the tools list was attached to the wrong panel).
- Settings getting reset after an update: settings are now saved safely (a half-written or briefly locked file can no longer wipe them; a backup copy is kept and used if the main file is damaged), and saved values are no longer thrown away because of a number type change between versions.
- When Focus is on, the button now reads TURN FOCUS OFF, and it switches back by itself if you pick another mode.

NEW
- Insights > SEND REPORT: an optional second email address. It gets the same report, and every week after the first send too.

