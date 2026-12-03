# Bambu X2D Apple Watch Status: Design

Status: approved by the user in conversation on 2026-12-03.

## Intent and why
The user wants to see their Bambu Lab X2D's status on their Apple Watch. Bambu Handy's Live Activity shows
only "Printing" and a small progress bar on the Watch, with no percentage or time left, and there is no
native Watch app. The user has Bambu Studio on Windows and Handy on an iPhone, and no Mac.

## Goals
- Push alerts to iPhone and Watch through ntfy for: print finished (job name, total time), failed or error
  (HMS code), paused or needs attention (filament runout, AMS), and progress milestones (25/50/75%).
- A read-only status page showing progress, time left, layer, nozzle(s)/bed/chamber current and target
  temperatures, AMS state and active errors, laid out for a small screen.
- Reachable away from home through Tailscale (private to the user's own devices).
- A watcher that runs as a Windows background service started at login.

## Non-goals
- No print control (pause, stop, start) from the status page.
- No native watchOS app or complication (later, would need a Mac and a paid Apple Developer account).
- No Developer Mode / LAN-only mode: Bambu Handy must keep working.

## Anti-goals
- Anything that breaks Handy or the printer's cloud connection.
- Exposing the printer or status page to the public internet.
- Storing the access code or ntfy topic in the repository.

## Constraints
- Windows PC is the host and must be on while printing.
- Config (printer IP, serial, access code, ntfy topic) lives in a local, git-ignored file.
- The ntfy topic is a long random string, since topics are effectively public to anyone who knows the name.

## Approaches considered
1. Python watcher + ntfy + status page. **Chosen.** Small, free, editable.
2. Home Assistant with the Bambu integration. More powerful, heavy to run for this need.
3. Native Watch app. Best glanceability, needs a Mac and paid Apple account. Deferred.

## Decisions made together
- Python; ntfy as push service; Tailscale for remote access; Windows background service.
- Read-only status over the printer's local MQTT feed using the LAN access code, cloud mode kept.
- Status page opened from the Watch via an iPhone/Watch Shortcut (the Watch has no Safari).

## Open risk
Unverified: whether the X2D allows local MQTT status reads while remaining in cloud mode. Build step 1 is
a connection test. Fallback: read status through Bambu's cloud MQTT feed (needs the user's Bambu account
login and a token), which avoids LAN mode.

## Left to the builder
Project layout, MQTT client library, the web framework for the page, the service wrapper for Windows,
alert de-duplication and debouncing, and message wording.
